package org.itemsadder.port.r406.geyser;

import com.ticxo.modelengine.api.events.AddModelEvent;
import com.ticxo.modelengine.api.events.RemoveModelEvent;
import com.ticxo.modelengine.api.model.ActiveModel;
import com.ticxo.modelengine.api.model.ModeledEntity;
import java.util.Objects;
import java.util.function.BiConsumer;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.Plugin;

/**
 * Optional, host-registered ModelEngine R4.0.6 lifecycle observer.
 *
 * AddModelEvent and RemoveModelEvent are cancellable requests, not committed
 * state notifications. ModelEngine dispatches them inline before it adds or
 * removes the model. These callbacks therefore report only non-cancelled
 * requests seen at MONITOR priority; they do not prove that model generation or
 * the subsequent mutation completed. They are not a renderer-factory hook and
 * cannot replace an existing ModelRenderer.
 *
 * Observer callbacks run on the same thread used for Bukkit event dispatch; do
 * not assume that every caller is the primary server thread. They must be
 * bounded/nonblocking and should hand off immutable identity data to other
 * threads. This class never modifies ModelEngine state, spawns a carrier,
 * registers a Geyser definition, or performs Geyser/network work.
 */
public final class R406ModelEngineEvents implements Listener, AutoCloseable {
    public interface Observer {
        void onAddRequested(ModeledEntity target, ActiveModel model, boolean overrideHitbox);
        void onRemoveRequested(ModeledEntity target, ActiveModel model);
    }

    private final Observer observer;
    private final BiConsumer<String, RuntimeException> observerFailure;
    private volatile boolean closed;
    private boolean registered;

    /** Uses no-op failure reporting; hosts that need diagnostics should use the overload. */
    public R406ModelEngineEvents(Observer observer) {
        this(observer, (operation, failure) -> { });
    }

    public R406ModelEngineEvents(Observer observer, BiConsumer<String, RuntimeException> observerFailure) {
        this.observer = Objects.requireNonNull(observer);
        this.observerFailure = Objects.requireNonNull(observerFailure);
    }

    /** Register only when an already-running host plugin explicitly opts in. */
    public synchronized void register(Plugin owner) {
        Objects.requireNonNull(owner);
        if (closed) throw new IllegalStateException("ModelEngine event observer is closed");
        if (registered) throw new IllegalStateException("ModelEngine event observer is already registered");
        try {
            Objects.requireNonNull(owner.getServer(), "Host plugin server unavailable")
                    .getPluginManager().registerEvents(this, owner);
            registered = true;
        } catch (RuntimeException | Error failure) {
            closed = true;
            try { HandlerList.unregisterAll(this); }
            catch (RuntimeException | Error cleanupFailure) { failure.addSuppressed(cleanupFailure); }
            throw failure;
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public synchronized void onAddModel(AddModelEvent event) {
        if (closed || event == null || event.isCancelled()) return;
        dispatch("add-request", () -> observer.onAddRequested(
                Objects.requireNonNull(event.getTarget()), Objects.requireNonNull(event.getModel()), event.isOverrideHitbox()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public synchronized void onRemoveModel(RemoveModelEvent event) {
        if (closed || event == null || event.isCancelled()) return;
        dispatch("remove-request", () -> observer.onRemoveRequested(
                Objects.requireNonNull(event.getTarget()), Objects.requireNonNull(event.getModel())));
    }

    private void dispatch(String operation, Runnable callback) {
        try {
            callback.run();
        } catch (RuntimeException failure) {
            // A telemetry/integration failure must not cancel or abort ModelEngine's
            // own add/remove call. Failure reporting is isolated for the same reason.
            try { observerFailure.accept(operation, failure); }
            catch (RuntimeException ignored) { }
        }
    }

    public boolean isClosed() { return closed; }
    public synchronized boolean isRegistered() { return registered; }

    @Override public synchronized void close() {
        closed = true;
        try { HandlerList.unregisterAll(this); }
        finally { registered = false; }
    }
}
