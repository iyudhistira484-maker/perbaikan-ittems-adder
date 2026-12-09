package org.itemsadder.port.r406.geyser;

import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.plugin.Plugin;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.ViewerLifecycle;

/**
 * Concrete per-Geyser-viewer carrier strategy using a real Bukkit ArmorStand,
 * whose spawn translator is present in the pinned Geyser source. Before the
 * initial Java spawn is published, the factory declares the exact
 * (connection-identity, Java ID, UUID) route in R406GeyserBridge and hides the
 * stand from every other online Bukkit player. Geyser's ServerSpawnEntityEvent
 * adapter must call R406GeyserBridge.onSpawn so this one stand is replaced by
 * the registered TEST5 custom Bedrock actor for its intended connection.
 *
 * This class is a library adapter, not a plugin bootstrap. Construct and call
 * it on the Bukkit primary thread, pass the same GeyserConnection used to open
 * the ViewerLifecycle token, and close it before disabling the host plugin.
 * The Bukkit World.spawn Consumer is used as the pre-spawn preparation hook;
 * if a platform does not guarantee that callback before entity tracking, do not
 * use this adapter there. Java visibility for players who join later is guarded
 * with PlayerJoinEvent/PlayerChangedWorldEvent. No Java client, installed
 * Geyser, or Bedrock visual acceptance is implied by the compile/self-tests.
 *
 * Carriers are deliberately non-invisible: Geyser must not inherit an
 * invisibility flag that hides the custom Bedrock model. Non-target players are
 * hidden at the Bukkit entity-tracking layer instead. ArmorStand metadata is
 * minimized, but this route still needs live visual and side-effect review.
 */
public final class R406BukkitArmorStandCarrierFactory
        implements R406GeyserSnapshotTransport.CarrierFactory, AutoCloseable {
    public static final String JAVA_CARRIER_IDENTIFIER = "minecraft:armor_stand";

    public record Anchor(UUID world, double x, double y, double z, float yaw) {
        public Anchor {
            Objects.requireNonNull(world);
            if (!Double.isFinite(x) || !Double.isFinite(y) || !Double.isFinite(z) || !Float.isFinite(yaw)) {
                throw new IllegalArgumentException("Carrier anchor must be finite");
            }
        }
    }

    @FunctionalInterface
    public interface BeforeSpawn {
        void declare(int javaId, UUID uuid);
    }

    public interface SpawnedEntity {
        int javaId();
        UUID uuid();
        boolean isValid();
        boolean move(Anchor anchor);
        void remove();
    }

    /**
     * Small server boundary so the real Bukkit adapter can be exercised with a
     * deterministic fake without pretending to boot a server.
     */
    public interface ServerAccess extends AutoCloseable {
        boolean isPrimaryThread();
        boolean viewerReady(UUID player, UUID world);
        SpawnedEntity spawnArmorStand(Anchor anchor, UUID visibleViewer, BeforeSpawn beforeSpawn);
        void track(SpawnedEntity entity, UUID visibleViewer);
        void hideFromOthers(SpawnedEntity entity, UUID visibleViewer);
        void untrack(SpawnedEntity entity);
        /** Defer route-table retirement until the ordered spawn/remove packets can drain. */
        void deferRouteRetirement(Runnable retirement);
        @Override void close();
    }

    public interface RouteLease {
        int javaId();
        UUID uuid();
        String actorIdentifier();
        boolean isOpen();
        boolean offer(DisplayPose pose);
        void close();
    }

    @FunctionalInterface
    public interface RouteFactory {
        RouteLease declare(GeyserConnection connection, int javaId, UUID uuid,
                           String javaCarrierIdentifier, String actorIdentifier, DisplayPose initialPose);
    }

    private final ServerAccess server;
    private final RouteFactory routes;
    private final int maxCarriers;
    private final Map<SpawnedEntity, BukkitCarrier> active = new IdentityHashMap<>();
    private boolean closed;

    /** Use this constructor from a host plugin after the Geyser bridge is ready. */
    public R406BukkitArmorStandCarrierFactory(Plugin plugin, R406GeyserBridge bridge, int maxCarriers) {
        Objects.requireNonNull(plugin); Objects.requireNonNull(bridge); checkBudget(maxCarriers);
        this.server = new BukkitServerAccess(plugin);
        this.routes = bridgeRoutes(bridge);
        this.maxCarriers = maxCarriers;
        requirePrimaryThread();
    }

    /** Platform/test seam; a production implementation must preserve pre-spawn and visibility semantics. */
    public R406BukkitArmorStandCarrierFactory(ServerAccess server, RouteFactory routes, int maxCarriers) {
        this.server = Objects.requireNonNull(server);
        this.routes = Objects.requireNonNull(routes);
        checkBudget(maxCarriers);
        this.maxCarriers = maxCarriers;
        requirePrimaryThread();
    }

    private static void checkBudget(int maxCarriers) {
        if (maxCarriers < 1 || maxCarriers > 65536) throw new IllegalArgumentException("Explicit carrier budget required");
    }

    private static RouteFactory bridgeRoutes(R406GeyserBridge bridge) {
        Objects.requireNonNull(bridge);
        return (connection, javaId, uuid, carrier, actor, pose) -> {
            R406GeyserBridge.Route route = bridge.declare(connection, javaId, uuid, carrier, actor, pose);
            return new RouteLease() {
                @Override public int javaId() { return route.javaId(); }
                @Override public UUID uuid() { return route.uuid(); }
                @Override public String actorIdentifier() { return route.actorIdentifier(); }
                @Override public boolean isOpen() { return route.isOpen(); }
                @Override public boolean offer(DisplayPose next) { return route.offer(next); }
                @Override public void close() { route.close(); }
            };
        };
    }

    public static Anchor anchor(RenderSnapshot.Frame frame) {
        Objects.requireNonNull(frame);
        DisplayPose.Vec3 position = frame.pivot().worldPosition().value();
        return new Anchor(frame.world(), position.x(), position.y(), position.z(), frame.baseYaw());
    }

    @Override
    public synchronized R406GeyserSnapshotTransport.Carrier create(
            GeyserConnection connection, ViewerLifecycle.Desired desired, String boneName,
            org.itemsadder.port.r406.R406DisplayCatalog.Target target) {
        requirePrimaryThread();
        if (closed) throw new IllegalStateException("Bukkit carrier factory is closed");
        Objects.requireNonNull(connection); Objects.requireNonNull(desired); Objects.requireNonNull(target);
        if (!desired.current()) throw new IllegalStateException("Cannot spawn a carrier for a stale viewer lease");
        if (desired.lease().viewer().connection() != connection
                || !desired.lease().viewer().player().equals(connection.javaUuid())) {
            throw new IllegalArgumentException("Carrier requires the exact current viewer connection identity");
        }
        if (boneName == null || boneName.isBlank() || boneName.length() > 1024 || target.holds().size() != 0
                || target.nativeIdentifier() == null || target.pose() == null) {
            throw new IllegalArgumentException("Carrier requires a complete, unheld native target");
        }
        if (active.size() >= maxCarriers) throw new IllegalStateException("Bukkit carrier budget exceeded");
        UUID viewer = Objects.requireNonNull(connection.javaUuid(), "Geyser connection has no Java player UUID");
        Anchor initialAnchor = anchor(desired.frame());
        if (!server.viewerReady(viewer, initialAnchor.world())) {
            throw new IllegalStateException("Geyser viewer is offline or not in the snapshot world");
        }

        RouteLease[] route = new RouteLease[1];
        SpawnedEntity[] spawned = new SpawnedEntity[1];
        try {
            spawned[0] = Objects.requireNonNull(server.spawnArmorStand(initialAnchor, viewer, (javaId, uuid) -> {
                if (route[0] != null) throw new IllegalStateException("Pre-spawn route callback invoked more than once");
                route[0] = Objects.requireNonNull(routes.declare(connection, javaId, uuid,
                        JAVA_CARRIER_IDENTIFIER, target.nativeIdentifier(), target.pose()),
                        "Route factory returned null");
                if (!route[0].isOpen() || !target.nativeIdentifier().equals(route[0].actorIdentifier())) {
                    route[0].close();
                    throw new IllegalStateException("Route factory returned a closed or wrong-actor lease");
                }
            }), "Bukkit carrier spawn returned null");
            if (route[0] == null) throw new IllegalStateException("Server adapter did not run the pre-spawn route callback");
            if (spawned[0].javaId() < 0 || route[0].javaId() != spawned[0].javaId()
                    || !spawned[0].uuid().equals(route[0].uuid())) {
                throw new IllegalStateException("Spawned Java entity identity differs from its pre-spawn route");
            }
            server.track(spawned[0], viewer);
            server.hideFromOthers(spawned[0], viewer);
            BukkitCarrier carrier = new BukkitCarrier(connection, viewer, initialAnchor.world(), spawned[0], route[0]);
            active.put(spawned[0], carrier);
            return carrier;
        } catch (RuntimeException | Error failure) {
            SpawnedEntity entity = spawned[0];
            RouteLease lease = route[0];
            if (entity != null) {
                try { server.untrack(entity); } catch (RuntimeException cleanup) { failure.addSuppressed(cleanup); }
                try { entity.remove(); } catch (RuntimeException cleanup) { failure.addSuppressed(cleanup); }
            }
            if (lease != null) {
                try { server.deferRouteRetirement(lease::close); }
                catch (RuntimeException cleanup) { try { lease.close(); } catch (RuntimeException closeFailure) { cleanup.addSuppressed(closeFailure); } failure.addSuppressed(cleanup); }
            }
            throw failure;
        }
    }

    private void requirePrimaryThread() {
        if (!server.isPrimaryThread()) throw new IllegalStateException("Bukkit carrier access must run on the primary server thread");
    }

    public synchronized int activeCarriers() { return active.size(); }

    @Override public synchronized void close() {
        requirePrimaryThread();
        if (closed) return;
        closed = true;
        RuntimeException first = null;
        for (BukkitCarrier carrier : new ArrayList<>(active.values())) {
            try { carrier.closeNow(); }
            catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
        }
        try { server.close(); }
        catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
        if (first != null) throw first;
    }

    private final class BukkitCarrier implements R406GeyserSnapshotTransport.Carrier {
        private final GeyserConnection connection;
        private final UUID viewer;
        private final UUID world;
        private final SpawnedEntity entity;
        private final RouteLease route;
        private boolean open = true;

        private BukkitCarrier(GeyserConnection connection, UUID viewer, UUID world,
                              SpawnedEntity entity, RouteLease route) {
            this.connection = connection; this.viewer = viewer; this.world = world;
            this.entity = entity; this.route = route;
        }

        @Override public String actorIdentifier() { return route.actorIdentifier(); }
        @Override public boolean isOpen() {
            requirePrimaryThread();
            return open && entity.isValid() && route.isOpen();
        }

        @Override public boolean offer(RenderSnapshot.Frame frame, DisplayPose pose) {
            requirePrimaryThread(); Objects.requireNonNull(frame); Objects.requireNonNull(pose);
            if (!isOpen() || !world.equals(frame.world())) return false;
            Anchor next = anchor(frame);
            if (!entity.move(next)) return false;
            return route.offer(pose);
        }

        @Override public void close() { closeCarrier(true); }

        private void closeNow() { closeCarrier(false); }

        private void closeCarrier(boolean deferRoute) {
            requirePrimaryThread();
            if (!open) return;
            open = false;
            active.remove(entity, this);
            RuntimeException first = null;
            try { server.untrack(entity); }
            catch (RuntimeException problem) { first = problem; }
            try { entity.remove(); }
            catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
            try {
                if (deferRoute) server.deferRouteRetirement(route::close);
                else route.close();
            } catch (RuntimeException problem) {
                try { route.close(); } catch (RuntimeException closeFailure) { problem.addSuppressed(closeFailure); }
                if (first == null) first = problem; else first.addSuppressed(problem);
            }
            if (first != null) throw first;
        }
    }

    private static final class BukkitServerAccess implements ServerAccess, Listener {
        private record VisibleEntity(SpawnedEntity entity, UUID viewer) { }
        private final Plugin plugin;
        private final Map<UUID, VisibleEntity> visible = new java.util.HashMap<>();
        private boolean closed;

        BukkitServerAccess(Plugin plugin) {
            this.plugin = Objects.requireNonNull(plugin);
            if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Construct Bukkit carrier factory on the primary thread");
            plugin.getServer().getPluginManager().registerEvents(this, plugin);
        }

        @Override public boolean isPrimaryThread() { return Bukkit.isPrimaryThread(); }

        @Override public boolean viewerReady(UUID player, UUID world) {
            requireOpen();
            Player target = Bukkit.getPlayer(Objects.requireNonNull(player));
            return target != null && target.isOnline() && target.getWorld().getUID().equals(world);
        }

        @Override public SpawnedEntity spawnArmorStand(Anchor anchor, UUID visibleViewer, BeforeSpawn beforeSpawn) {
            requireOpen(); Objects.requireNonNull(anchor); Objects.requireNonNull(visibleViewer); Objects.requireNonNull(beforeSpawn);
            World world = Bukkit.getWorld(anchor.world());
            if (world == null) throw new IllegalStateException("Snapshot world is not loaded");
            Player target = Bukkit.getPlayer(visibleViewer);
            if (target == null || !target.isOnline() || !target.getWorld().getUID().equals(anchor.world())) {
                throw new IllegalStateException("Target Geyser player left the carrier world before spawn");
            }
            SpawnedEntity[] result = new SpawnedEntity[1];
            Location location = location(world, anchor);
            ArmorStand returned = world.spawn(location, ArmorStand.class, stand -> {
                stand.setGravity(false);
                stand.setInvulnerable(true);
                stand.setPersistent(false);
                stand.setSilent(true);
                stand.setBasePlate(false);
                stand.setArms(false);
                stand.setCanPickupItems(false);
                BukkitSpawnedEntity handle = new BukkitSpawnedEntity(stand, world);
                try {
                    // Hide and declare before this spawn callback returns; the
                    // exact platform callback ordering must be verified at staging.
                    hideFromOthers(handle, visibleViewer);
                    beforeSpawn.declare(handle.javaId(), handle.uuid());
                    result[0] = handle;
                } catch (RuntimeException | Error failure) {
                    stand.remove();
                    throw failure;
                }
            });
            if (result[0] == null) {
                returned.remove();
                throw new IllegalStateException("Bukkit did not run its pre-spawn initializer");
            }
            if (returned != unwrap(result[0])) {
                returned.remove();
                throw new IllegalStateException("Bukkit spawn callback identity differs from returned ArmorStand");
            }
            return result[0];
        }

        @Override public void track(SpawnedEntity entity, UUID visibleViewer) {
            requireOpen();
            if (visible.putIfAbsent(entity.uuid(), new VisibleEntity(entity, visibleViewer)) != null) {
                throw new IllegalStateException("Duplicate carrier entity UUID");
            }
        }

        @Override public void hideFromOthers(SpawnedEntity entity, UUID visibleViewer) {
            requireOpen();
            Entity bukkit = unwrap(entity);
            for (Player player : Bukkit.getOnlinePlayers()) {
                if (!player.getUniqueId().equals(visibleViewer)) player.hideEntity(plugin, bukkit);
            }
        }

        @Override public void untrack(SpawnedEntity entity) {
            requireOpen(); visible.remove(entity.uuid());
        }

        @EventHandler public void onPlayerJoin(PlayerJoinEvent event) { hideFromOthers(event.getPlayer()); }
        @EventHandler public void onPlayerWorldChange(PlayerChangedWorldEvent event) { hideFromOthers(event.getPlayer()); }

        private void hideFromOthers(Player player) {
            UUID playerId = player.getUniqueId();
            for (VisibleEntity row : new ArrayList<>(visible.values())) {
                if (!row.viewer().equals(playerId) && row.entity().isValid()) {
                    player.hideEntity(plugin, unwrap(row.entity()));
                }
            }
        }

        @Override public void deferRouteRetirement(Runnable retirement) {
            Objects.requireNonNull(retirement);
            if (closed || !plugin.isEnabled()) { retirement.run(); return; }
            try { plugin.getServer().getScheduler().runTask(plugin, retirement); }
            catch (RuntimeException unavailable) { retirement.run(); }
        }

        @Override public void close() {
            if (closed) return;
            closed = true; visible.clear(); HandlerList.unregisterAll(this);
        }

        private void requireOpen() {
            if (closed) throw new IllegalStateException("Bukkit carrier host is closed");
            if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Bukkit carrier access must run on the primary server thread");
        }

        private static Entity unwrap(SpawnedEntity entity) {
            if (!(entity instanceof BukkitSpawnedEntity bukkit)) throw new IllegalArgumentException("Foreign Bukkit carrier handle");
            return bukkit.stand;
        }

        private static Location location(World world, Anchor anchor) {
            return new Location(world, anchor.x(), anchor.y(), anchor.z(), anchor.yaw(), 0.0f);
        }

        private static final class BukkitSpawnedEntity implements SpawnedEntity {
            private final ArmorStand stand;
            private final World world;
            private BukkitSpawnedEntity(ArmorStand stand, World world) { this.stand = stand; this.world = world; }
            @Override public int javaId() { return stand.getEntityId(); }
            @Override public UUID uuid() { return stand.getUniqueId(); }
            @Override public boolean isValid() { return stand.isValid() && !stand.isDead(); }
            @Override public boolean move(Anchor anchor) {
                if (!world.getUID().equals(anchor.world())) return false;
                return stand.teleport(location(world, anchor));
            }
            @Override public void remove() { if (!stand.isDead()) stand.remove(); }
        }
    }
}
