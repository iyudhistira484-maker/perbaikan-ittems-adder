package org.itemsadder.port.r406;

import com.ticxo.modelengine.api.ModelEngineAPI;
import com.ticxo.modelengine.api.animation.handler.AnimationHandler;
import com.ticxo.modelengine.api.generator.blueprint.ModelBlueprint;
import com.ticxo.modelengine.api.model.ActiveModel;
import com.ticxo.modelengine.api.model.render.DisplayRenderer;
import com.ticxo.modelengine.api.model.render.ModelRenderer;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.HashSet;
import java.util.Set;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.LongSupplier;
import java.util.function.Supplier;

/**
 * Bounded factory decorator that starts an R4.0.6 snapshot producer as each
 * host-created ActiveModel obtains its renderer. It preserves the caller's
 * renderer factory and delegates every Java renderer callback unchanged.
 *
 * This is automatic only for model factories that the host explicitly routes
 * through {@link #rendererFactory(Function)}. ModelEngine R4.0.6 has no public
 * global factory-replacement hook; this class does not intercept models made
 * through another plugin's default factory or rewrite a live model renderer.
 * Non-DisplayRenderer implementations pass through untouched.
 *
 * Renderer callbacks can be dispatched away from the Bukkit primary thread.
 * The callback only snapshots into the bounded FIFO; the host must drain it on
 * its serialized downstream owner and retire all routes on a queue fault.
 */
public final class R406ModelEngineProducer implements AutoCloseable {
    private final Object lock = new Object();
    private final R406SnapshotReader reader;
    private final R406FrameQueue frames;
    private final LongSupplier clock;
    private final Supplier<UUID> streamIds;
    private final Consumer<R406ObservedRenderer.Failure> diagnostics;
    private final int maxModels;
    private final Map<ActiveModel, R406ObservedRenderer> observed = new IdentityHashMap<>();
    private final Set<UUID> streams = new HashSet<>();
    private boolean closed;

    public R406ModelEngineProducer(R406SnapshotReader reader, R406FrameQueue frames,
                                   LongSupplier clock, Supplier<UUID> streamIds,
                                   Consumer<R406ObservedRenderer.Failure> diagnostics,
                                   int maxModels) {
        this.reader = Objects.requireNonNull(reader);
        this.frames = Objects.requireNonNull(frames);
        this.clock = Objects.requireNonNull(clock);
        this.streamIds = Objects.requireNonNull(streamIds);
        this.diagnostics = Objects.requireNonNull(diagnostics);
        if (maxModels < 1 || maxModels > 65536) throw new IllegalArgumentException("Explicit bounded model budget required");
        this.maxModels = maxModels;
    }

    /**
     * Create an ActiveModel through the exact public R4.0.6 factory overload,
     * passing the producer-decorated renderer factory into ModelEngine itself.
     * Hosts must provide the same renderer and animation factories they would
     * otherwise pass at this creation site. This does not retrofit models made
     * by another plugin or by ModelEngine's default overload.
     */
    public ActiveModel createActiveModel(ModelEngineAPI api, String blueprintId,
                                         Function<ActiveModel, ? extends ModelRenderer> actualRendererFactory,
                                         Function<ActiveModel, AnimationHandler> actualAnimationFactory) {
        Objects.requireNonNull(api); Objects.requireNonNull(blueprintId);
        return api.createActiveModel(blueprintId, rendererFactory(actualRendererFactory),
                Objects.requireNonNull(actualAnimationFactory));
    }

    /** Equivalent binding for a host that already resolved the exact blueprint object. */
    public ActiveModel createActiveModel(ModelEngineAPI api, ModelBlueprint blueprint,
                                         Function<ActiveModel, ? extends ModelRenderer> actualRendererFactory,
                                         Function<ActiveModel, AnimationHandler> actualAnimationFactory) {
        Objects.requireNonNull(api); Objects.requireNonNull(blueprint);
        return api.createActiveModel(blueprint, rendererFactory(actualRendererFactory),
                Objects.requireNonNull(actualAnimationFactory));
    }

    /**
     * Decorate the renderer factory passed to ModelEngineAPI's public
     * createActiveModel(..., rendererFactory, ...) overload. The factory result
     * must be the renderer that ModelEngine will initialize and tick.
     */
    public Function<ActiveModel, ModelRenderer> rendererFactory(
            Function<ActiveModel, ? extends ModelRenderer> delegateFactory) {
        Objects.requireNonNull(delegateFactory);
        return model -> {
            Objects.requireNonNull(model);
            ModelRenderer delegate = Objects.requireNonNull(delegateFactory.apply(model), "Renderer factory returned null");
            if (!(delegate instanceof DisplayRenderer display)) return delegate;

            synchronized (lock) {
                if (closed) return delegate;
                if (observed.containsKey(model)) throw new IllegalStateException("ActiveModel already has an observed renderer");
                if (observed.size() >= maxModels) throw new IllegalStateException("R4.0.6 producer model budget exceeded");
                UUID stream = Objects.requireNonNull(streamIds.get(), "Stream ID supplier returned null");
                if (!streams.add(stream)) {
                    throw new IllegalStateException("R4.0.6 producer stream ID must be unique per renderer incarnation");
                }
                R406ObservedRenderer[] self = new R406ObservedRenderer[1];
                Consumer<RenderSnapshot.Event> sink = event -> {
                    try {
                        frames.accept(event);
                    } finally {
                        if (event instanceof RenderSnapshot.End) forget(model, self[0]);
                    }
                };
                try {
                    R406ObservedRenderer wrapper = new R406ObservedRenderer(
                            display, reader, stream, clock, sink, diagnostics);
                    self[0] = wrapper;
                    observed.put(model, wrapper);
                    return wrapper;
                } catch (RuntimeException | Error failure) {
                    streams.remove(stream);
                    throw failure;
                }
            }
        };
    }

    /** True only while this exact ActiveModel identity owns a live wrapper. */
    public boolean observing(ActiveModel model) {
        synchronized (lock) {
            R406ObservedRenderer renderer = observed.get(model);
            return renderer != null && renderer.observing();
        }
    }

    public int activeModels() {
        synchronized (lock) { return observed.size(); }
    }

    /** Immutable FIFO handoff for a host-owned, serialized transport drain. */
    public R406FrameQueue.Batch drain() { return frames.drain(); }

    private void forget(ActiveModel model, R406ObservedRenderer renderer) {
        synchronized (lock) {
            if (renderer != null && observed.get(model) == renderer) {
                observed.remove(model);
                streams.remove(renderer.stream());
            }
        }
    }

    @Override public void close() {
        List<R406ObservedRenderer> detach;
        synchronized (lock) {
            if (closed) return;
            closed = true;
            detach = new ArrayList<>(observed.values());
        }
        // Emit terminal events before retiring the bounded queue. Consumers
        // that drain after close receive the queue fault and must retire all
        // downstream routes, even if the final End did not fit in the FIFO.
        for (R406ObservedRenderer renderer : detach) renderer.close();
        frames.close();
    }
}
