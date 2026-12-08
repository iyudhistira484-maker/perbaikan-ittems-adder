package org.itemsadder.port.r406.geyser;

import java.util.Objects;
import java.util.UUID;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.geysermc.geyser.api.GeyserApi;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.event.EventBus;
import org.geysermc.geyser.api.event.EventRegistrar;
import org.geysermc.geyser.api.event.bedrock.SessionDisconnectEvent;
import org.geysermc.geyser.api.event.bedrock.SessionJoinEvent;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;

/**
 * Opt-in public Geyser event-bus wiring for the TEST5 custom actors and carrier
 * route. The owner must subscribe before Geyser fires its entity/property
 * definition lifecycle events (normally from a Geyser extension enable hook).
 * This does not itself register a plugin/extension entrypoint or create the
 * Bukkit-side viewer/transport/carrier services.
 */
public final class R406GeyserApiSubscriptions implements AutoCloseable {
    @FunctionalInterface
    public interface JoinHandler {
        /** Called on Geyser's join event thread; marshal Bukkit viewer/world reads to the server thread. */
        void onJoin(GeyserConnection connection);
    }

    @FunctionalInterface
    public interface DisconnectHandler {
        /** Called on Geyser's disconnect event thread; marshal Bukkit work to the server thread. */
        void onDisconnect(GeyserConnection connection);
    }

    /**
     * Opens a viewer for an exact Geyser join after resolving its live Bukkit player/world on the primary thread.
     * A queued stale join is discarded if Geyser now maps the UUID to a different connection.
     */
    public static JoinHandler bukkitJoinHandler(Plugin plugin, R406GeyserSnapshotTransport transport) {
        Objects.requireNonNull(plugin); Objects.requireNonNull(transport);
        return connection -> dispatchBukkit(plugin, () -> {
            if (!plugin.isEnabled() || !transport.ready()) return;
            UUID playerId = connection.javaUuid();
            if (playerId == null || GeyserApi.api().connectionByUuid(playerId) != connection) return;
            Player player = plugin.getServer().getPlayer(playerId);
            if (player == null || !player.isOnline() || !playerId.equals(player.getUniqueId()) || player.getWorld() == null) return;
            transport.openViewer(playerId, player.getWorld().getUID(), connection);
        });
    }

    /** Ready-to-use host callback that removes this exact connection's viewer/carriers on Bukkit's primary thread. */
    public static DisconnectHandler bukkitDisconnectHandler(Plugin plugin, R406GeyserSnapshotTransport transport) {
        Objects.requireNonNull(plugin); Objects.requireNonNull(transport);
        return connection -> dispatchBukkit(plugin, () -> {
            if (plugin.isEnabled() && transport.ready()) transport.disconnectConnection(connection);
        });
    }

    private static void dispatchBukkit(Plugin plugin, Runnable task) {
        if (Bukkit.isPrimaryThread()) task.run();
        else if (plugin.isEnabled()) plugin.getServer().getScheduler().runTask(plugin, task);
    }

    private final EventBus<EventRegistrar> bus;
    private final EventRegistrar owner;
    private final R406GeyserBridge bridge;
    private boolean closed;

    public R406GeyserApiSubscriptions(Object owner, R406GeyserBridge bridge,
                                      DisconnectHandler disconnectHandler) {
        this(owner, bridge, connection -> { }, disconnectHandler);
    }

    public R406GeyserApiSubscriptions(Object owner, R406GeyserBridge bridge,
                                      JoinHandler joinHandler, DisconnectHandler disconnectHandler) {
        Objects.requireNonNull(owner); this.bridge = Objects.requireNonNull(bridge);
        Objects.requireNonNull(joinHandler); Objects.requireNonNull(disconnectHandler);
        this.bus = Objects.requireNonNull(GeyserApi.api().eventBus());
        this.owner = Objects.requireNonNull(EventRegistrar.of(owner));
        try {
            bus.subscribe(this.owner, GeyserDefineEntitiesEvent.class,
                    event -> this.bridge.defineEntities(event, CustomEntityDefinition::of));
            bus.subscribe(this.owner, GeyserDefineEntityPropertiesEvent.class, this.bridge::defineProperties);
            bus.subscribe(this.owner, ServerSpawnEntityEvent.class, event -> this.bridge.onSpawn(event));
            bus.subscribe(this.owner, SessionJoinEvent.class, event -> joinHandler.onJoin(event.connection()));
            bus.subscribe(this.owner, SessionDisconnectEvent.class, event -> {
                GeyserConnection connection = event.connection();
                this.bridge.closeViewer(connection);
                disconnectHandler.onDisconnect(connection);
            });
        } catch (RuntimeException | Error failure) {
            try { bus.unregisterAll(this.owner); }
            catch (RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            throw failure;
        }
    }

    @Override public synchronized void close() {
        if (closed) return;
        closed = true;
        bus.unregisterAll(owner);
    }
}
