package org.itemsadder.port.r406;

import com.ticxo.modelengine.api.model.ActiveModel;
import com.ticxo.modelengine.api.model.bone.render.BehaviorRenderer;
import com.ticxo.modelengine.api.model.bone.render.BehaviorRendererParser;
import com.ticxo.modelengine.api.model.render.DisplayRenderer;
import com.ticxo.modelengine.api.model.render.ModelRenderer;
import com.ticxo.modelengine.api.model.render.ModelRendererParser;
import com.ticxo.modelengine.api.nms.RenderParsers;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;
import java.util.function.LongSupplier;
import java.util.function.Predicate;
import org.bukkit.entity.Player;

/**
 * Public-factory integration, not a global registry patch or a Bukkit task.
 * Wrap the DisplayRenderer when the ActiveModel is CREATED. Its own
 * sendToClient calls the supplied parser lookup at the correct queue boundary;
 * we observe there, then invoke the original Java parser exactly once.
 *
 * No reflection, competing HashMap predicates, renderer replacement on a live
 * model, pollFullUpdate/pollFirstSpawn consumption, or dirty-state mutation.
 * Existing models/factories do NOT become intercepted just by loading this class.
 *
 * Sink/diagnostic callbacks must be nonblocking and must not call renderer
 * lifecycle methods. Only copied snapshots cross to a downstream thread.
 */
public final class R406ObservedRenderer implements DisplayRenderer, AutoCloseable {
    public record Failure(RenderSnapshot.End terminal, Throwable cause) {
        public Failure { Objects.requireNonNull(terminal); Objects.requireNonNull(cause); }
    }

    private final DisplayRenderer delegate;
    private final R406SnapshotReader reader;
    private final UUID stream;
    private final Consumer<RenderSnapshot.Event> sink;
    private final Consumer<Failure> diagnostics;
    private final LongSupplier clock;
    private final AtomicBoolean callback = new AtomicBoolean();
    private final Object state = new Object();
    private boolean open = true;
    private long sequence;
    private volatile Failure failure;

    public R406ObservedRenderer(DisplayRenderer delegate, R406SnapshotReader reader, UUID stream,
                                LongSupplier clock, Consumer<RenderSnapshot.Event> sink, Consumer<Failure> diagnostics) {
        this.delegate = Objects.requireNonNull(delegate); this.reader = Objects.requireNonNull(reader);
        this.stream = Objects.requireNonNull(stream); this.clock = Objects.requireNonNull(clock);
        this.sink = Objects.requireNonNull(sink); this.diagnostics = Objects.requireNonNull(diagnostics);
        if (delegate instanceof R406ObservedRenderer) throw new IllegalArgumentException("Double observer wrapping refused");
    }

    public UUID stream() { return stream; }
    public Failure failure() { return failure; }
    public boolean observing() { synchronized (state) { return open; } }

    @Override public void sendToClient(RenderParsers parsers) {
        Objects.requireNonNull(parsers);
        boolean owned = callback.compareAndSet(false, true);
        if (!owned) retire(RenderSnapshot.EndReason.OVERLAPPING_CALLBACK, new IllegalStateException("Overlapping renderer callback"));
        try {
            // The delegate decides whether/when a parser is called; in
            // particular uninitialized renderers do not emit snapshots.
            delegate.sendToClient(owned ? new ObservingParsers(parsers) : parsers);
        } catch (RuntimeException | LinkageError original) {
            retire(RenderSnapshot.EndReason.JAVA_PARSER_FAILED, original);
            throw original;
        } finally {
            if (owned) callback.set(false);
        }
    }

    @Override public void destroy(RenderParsers parsers) {
        Objects.requireNonNull(parsers);
        boolean owned = callback.compareAndSet(false, true);
        if (!owned) retire(RenderSnapshot.EndReason.OVERLAPPING_CALLBACK, new IllegalStateException("Overlapping renderer destroy"));
        try { delegate.destroy(parsers); }
        catch (RuntimeException | LinkageError original) {
            retire(RenderSnapshot.EndReason.JAVA_PARSER_FAILED, original); throw original;
        } finally {
            retire(RenderSnapshot.EndReason.DESTROYED, null);
            if (owned) callback.set(false);
        }
    }

    private void observe() {
        synchronized (state) {
            if (!open) return;
            RenderSnapshot.Frame frame;
            try {
                if (sequence == Long.MAX_VALUE) throw new IllegalStateException("Stream sequence exhausted");
                frame = reader.capture(delegate, stream, sequence, clock.getAsLong());
            } catch (RuntimeException | LinkageError bad) {
                retire(RenderSnapshot.EndReason.CAPTURE_FAILED, bad); return;
            }
            sequence++;
            try { sink.accept(frame); }
            catch (RuntimeException | LinkageError bad) { retire(RenderSnapshot.EndReason.SINK_FAILED, bad); }
        }
    }

    private void retire(RenderSnapshot.EndReason reason, Throwable cause) {
        synchronized (state) {
            if (!open) return;
            open = false;
            var end = new RenderSnapshot.End(stream, sequence, reason);
            try { sink.accept(end); }
            catch (RuntimeException | LinkageError sinkFailure) {
                if (cause == null) cause = sinkFailure;
            }
            if (cause != null) {
                failure = new Failure(end, cause);
                // Diagnostics must never replace an original Java parser
                // exception or prevent Java cleanup. failure() stays queryable.
                try { diagnostics.accept(failure); }
                catch (RuntimeException | LinkageError ignored) { /* retained in failure() */ }
            }
        }
    }

    /** Detach observation only; never destroy the user's Java model on disable. */
    @Override public void close() { retire(RenderSnapshot.EndReason.DETACHED, null); }

    private final class ObservingParsers extends RenderParsers {
        private final RenderParsers original;
        private boolean observed;
        ObservingParsers(RenderParsers original) { this.original = original; }

        @Override public <T extends ModelRenderer> ModelRendererParser<T> getModelParser(T renderer) {
            ModelRendererParser<T> parser = original.getModelParser(renderer);
            if (renderer != delegate || parser == null) return parser;
            return new ModelRendererParser<T>() {
                @Override public void sendToClients(T target) {
                    if (target == delegate) {
                        if (!observed) { observed = true; observe(); }
                        else retire(RenderSnapshot.EndReason.OVERLAPPING_CALLBACK, new IllegalStateException("Repeated parser callback in one renderer send"));
                    }
                    // Observation failures are quarantined; the Java parser
                    // still gets its original renderer and original state.
                    parser.sendToClients(target);
                }
                @Override public void destroy(T target) { parser.destroy(target); }
            };
        }
        @Override public <T extends BehaviorRenderer> BehaviorRendererParser<T> getBehaviorParser(T renderer) {
            return original.getBehaviorParser(renderer);
        }
        @Override public void registerModelParser(Predicate<ModelRenderer> predicate, ModelRendererParser<?> parser) {
            original.registerModelParser(predicate, parser);
        }
        @Override public void registerBehaviorParser(Predicate<BehaviorRenderer> predicate, BehaviorRendererParser<?> parser) {
            original.registerBehaviorParser(predicate, parser);
        }
    }

    // Transparent API forwarding. Only an ORIGINAL caller can choose to poll
    // or modify these objects; the observation path above never does so.
    @Override public ActiveModel getActiveModel() { return delegate.getActiveModel(); }
    @Override public boolean isInitialized() { return delegate.isInitialized(); }
    @Override public void initialize() { delegate.initialize(); }
    @Override public void readModelData() { delegate.readModelData(); }
    @Override public void createRealEntities() { delegate.createRealEntities(); }
    @Override public boolean pollFirstSpawn() { return delegate.pollFirstSpawn(); }
    @Override public int getTick() { return delegate.getTick(); }
    @Override public Pivot getPivot() { return delegate.getPivot(); }
    @Override public Hitbox getHitbox() { return delegate.getHitbox(); }
    @Override public void pushFullUpdate(Player player) { delegate.pushFullUpdate(player); }
    @Override public boolean pollFullUpdate(Player player) { return delegate.pollFullUpdate(player); }
    @Override public Map<String, Bone> getSpawnQueue() { return delegate.getSpawnQueue(); }
    @Override public Map<String, Bone> getRendered() { return delegate.getRendered(); }
    @Override public Map<String, Bone> getDestroyQueue() { return delegate.getDestroyQueue(); }
}
