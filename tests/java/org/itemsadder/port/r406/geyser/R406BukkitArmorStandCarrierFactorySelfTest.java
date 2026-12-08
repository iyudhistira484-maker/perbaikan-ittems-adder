package org.itemsadder.port.r406.geyser;

import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.ViewerLifecycle;

/** Tests the carrier coordinator with fake Bukkit/route edges; no server is booted. */
public final class R406BukkitArmorStandCarrierFactorySelfTest {
    private static int cases, checks;
    private static final UUID PLAYER = new UUID(406, 41);
    private static final UUID WORLD = new UUID(406, 42);
    private static final String ACTOR = "ia_port:me4_0123456789abcdef0123456789abcdef";

    @FunctionalInterface private interface Action { void run(); }
    private static void check(boolean value) { checks++; if (!value) throw new AssertionError("carrier-factory check " + checks); }
    private static void rejects(Action action) {
        checks++;
        try { action.run(); } catch (IllegalArgumentException | IllegalStateException expected) { return; }
        throw new AssertionError("expected carrier-factory refusal");
    }
    private static void run(Action action) { action.run(); cases++; }

    private static GeyserConnection connection(UUID player) {
        return (GeyserConnection) Proxy.newProxyInstance(GeyserConnection.class.getClassLoader(),
                new Class<?>[]{GeyserConnection.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "carrier-factory-connection";
                        default -> throw new AssertionError(method);
                    };
                    if (method.getName().equals("javaUuid")) return player;
                    Class<?> type = method.getReturnType();
                    if (!type.isPrimitive()) return null;
                    if (type == boolean.class) return false;
                    if (type == char.class) return '\0';
                    if (type == byte.class) return (byte) 0;
                    if (type == short.class) return (short) 0;
                    if (type == int.class) return 0;
                    if (type == long.class) return 0L;
                    if (type == float.class) return 0f;
                    if (type == double.class) return 0d;
                    throw new AssertionError(method);
                });
    }

    private static RenderSnapshot.Frame frame(long sequence, UUID world, double x, double y, double z, float yaw) {
        return new RenderSnapshot.Frame(new UUID(406, 43), sequence, (int) sequence, 1000 + sequence,
                world, new RenderSnapshot.EntityKey(1, new UUID(406, 44)), yaw,
                new RenderSnapshot.Pivot(new RenderSnapshot.EntityKey(2, new UUID(406, 45)),
                        tracked(new DisplayPose.Vec3((float) x, (float) y, (float) z)), List.of(), false),
                Map.of(), Map.of(), Map.of(),
                new RenderSnapshot.Audience(Map.of(PLAYER, RenderSnapshot.Cull.NO_CULL), Set.of(), Set.of()), Set.of());
    }

    private static <T> RenderSnapshot.Tracked<T> tracked(T value) { return new RenderSnapshot.Tracked<>(value, false); }

    private static DisplayPose pose(long revision, float px) {
        return new DisplayPose(revision, new DisplayPose.Vec3(px, 2, 3), new DisplayPose.Vec3(0, 0, 0),
                new DisplayPose.Vec3(1, 1, 1), new DisplayPose.Vec3(0, 0, 0), 0x556677, true);
    }

    private record Prepared(GeyserConnection connection, ViewerLifecycle lifecycle, ViewerLifecycle.Desired desired) { }

    private static Prepared prepared() {
        GeyserConnection connection = connection(PLAYER);
        ViewerLifecycle lifecycle = new ViewerLifecycle(4, 4, 4);
        lifecycle.open(PLAYER, WORLD, connection);
        List<ViewerLifecycle.Change> changes = lifecycle.accept(frame(0, WORLD, 10, 64, -4, 37.5f));
        if (changes.size() != 1 || !(changes.get(0) instanceof ViewerLifecycle.Desired desired)) {
            throw new AssertionError("expected one current viewer desired state");
        }
        return new Prepared(connection, lifecycle, desired);
    }

    private static R406DisplayCatalog.Target target(DisplayPose pose) {
        return new R406DisplayCatalog.Target(
                new R406DisplayCatalog.Selection("modelengine:test/carrier", null, pose.rgb()), ACTOR, pose, List.of());
    }

    private static final class FakeEntity implements R406BukkitArmorStandCarrierFactory.SpawnedEntity {
        final int id;
        final UUID uuid;
        R406BukkitArmorStandCarrierFactory.Anchor anchor;
        boolean valid = true;
        int moves, removals;
        FakeEntity(int id, UUID uuid, R406BukkitArmorStandCarrierFactory.Anchor anchor) {
            this.id = id; this.uuid = uuid; this.anchor = anchor;
        }
        @Override public int javaId() { return id; }
        @Override public UUID uuid() { return uuid; }
        @Override public boolean isValid() { return valid; }
        @Override public boolean move(R406BukkitArmorStandCarrierFactory.Anchor next) {
            if (!valid || !anchor.world().equals(next.world())) return false;
            anchor = next; moves++; return true;
        }
        @Override public void remove() { valid = false; removals++; }
    }

    private static final class FakeServer implements R406BukkitArmorStandCarrierFactory.ServerAccess {
        boolean primary = true, ready = true, runPreSpawn = true;
        int nextId = 70;
        UUID nextUuid = new UUID(406, 46);
        R406BukkitArmorStandCarrierFactory.Anchor anchor;
        FakeEntity entity;
        UUID viewer;
        int spawnCalls, trackCalls, hideCalls, untrackCalls, closeCalls;
        final List<Runnable> deferred = new ArrayList<>();
        @Override public boolean isPrimaryThread() { return primary; }
        @Override public boolean viewerReady(UUID player, UUID world) { return ready && PLAYER.equals(player) && WORLD.equals(world); }
        @Override public R406BukkitArmorStandCarrierFactory.SpawnedEntity spawnArmorStand(
                R406BukkitArmorStandCarrierFactory.Anchor at, UUID visibleViewer,
                R406BukkitArmorStandCarrierFactory.BeforeSpawn beforeSpawn) {
            spawnCalls++; anchor = at; viewer = visibleViewer;
            entity = new FakeEntity(nextId, nextUuid, at);
            if (runPreSpawn) {
                try { beforeSpawn.declare(nextId, nextUuid); }
                catch (RuntimeException | Error failure) { entity.remove(); throw failure; }
            }
            return entity;
        }
        @Override public void track(R406BukkitArmorStandCarrierFactory.SpawnedEntity value, UUID visibleViewer) {
            check(value == entity && visibleViewer.equals(viewer)); trackCalls++;
        }
        @Override public void hideFromOthers(R406BukkitArmorStandCarrierFactory.SpawnedEntity value, UUID visibleViewer) {
            check(value == entity && visibleViewer.equals(viewer)); hideCalls++;
        }
        @Override public void untrack(R406BukkitArmorStandCarrierFactory.SpawnedEntity value) { check(value == entity); untrackCalls++; }
        @Override public void deferRouteRetirement(Runnable retirement) { deferred.add(retirement); }
        @Override public void close() { closeCalls++; }
        void drainDeferred() { for (Runnable task : List.copyOf(deferred)) task.run(); deferred.clear(); }
    }

    private static final class FakeRoute implements R406BukkitArmorStandCarrierFactory.RouteLease {
        final int id;
        final UUID uuid;
        final String actor;
        DisplayPose latest;
        boolean open = true;
        int offers, closes;
        FakeRoute(int id, UUID uuid, String actor, DisplayPose initial) {
            this.id = id; this.uuid = uuid; this.actor = actor; latest = initial;
        }
        @Override public int javaId() { return id; }
        @Override public UUID uuid() { return uuid; }
        @Override public String actorIdentifier() { return actor; }
        @Override public boolean isOpen() { return open; }
        @Override public boolean offer(DisplayPose pose) {
            if (!open || pose.revision() <= latest.revision()) return false;
            latest = pose; offers++; return true;
        }
        @Override public void close() { if (open) { open = false; closes++; } }
    }

    private static final class FakeRoutes implements R406BukkitArmorStandCarrierFactory.RouteFactory {
        String javaCarrier, actor = ACTOR;
        int javaId = 70, calls;
        UUID uuid = new UUID(406, 46);
        int routeIdOffset;
        boolean routeOpen = true;
        GeyserConnection connection;
        FakeRoute last;
        @Override public R406BukkitArmorStandCarrierFactory.RouteLease declare(GeyserConnection connection,
                int javaId, UUID uuid, String javaCarrier, String actorIdentifier, DisplayPose initialPose) {
            this.connection = connection; this.javaId = javaId; this.uuid = uuid;
            this.javaCarrier = javaCarrier; this.actor = actorIdentifier; calls++;
            last = new FakeRoute(javaId + routeIdOffset, uuid, actorIdentifier, initialPose);
            last.open = routeOpen;
            return last;
        }
    }

    private static void createsBeforeSpawnAndTracksViewerOnly() {
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            var carrier = factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1)));
            check(routes.calls == 1 && routes.javaCarrier.equals("minecraft:armor_stand"));
            check(routes.javaId == 70 && routes.uuid.equals(server.entity.uuid) && routes.connection == prepared.connection());
            check(server.anchor.equals(new R406BukkitArmorStandCarrierFactory.Anchor(WORLD, 10, 64, -4, 37.5f)));
            check(server.trackCalls == 1 && server.hideCalls == 1 && factory.activeCarriers() == 1);
            check(carrier.isOpen() && carrier.actorIdentifier().equals(ACTOR));
            factory.close(); prepared.lifecycle().close();
            check(server.entity.removals == 1 && routes.last.closes == 1 && server.closeCalls == 1);
        });
    }

    private static void movesWorldAnchorAndForwardsPose() {
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            var carrier = factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1)));
            RenderSnapshot.Frame moved = frame(1, WORLD, 20.5, 65, 9, -91.25f);
            check(carrier.offer(moved, pose(1, 4)));
            check(server.entity.moves == 1 && server.entity.anchor.equals(
                    new R406BukkitArmorStandCarrierFactory.Anchor(WORLD, 20.5, 65, 9, -91.25f)));
            check(routes.last.offers == 1 && routes.last.latest.positionPixels().x() == 4);
            carrier.close(); check(server.entity.removals == 1 && routes.last.open);
            server.drainDeferred(); check(!routes.last.open && routes.last.closes == 1);
            factory.close(); prepared.lifecycle().close();
        });
    }

    private static void refusesStaleWrongConnectionAndWorld() {
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            GeyserConnection impostor = connection(PLAYER);
            rejects(() -> factory.create(impostor, prepared.desired(), "bone", target(pose(0, 1))));
            check(server.spawnCalls == 0);
            prepared.lifecycle().disconnect(prepared.desired().lease().viewer());
            rejects(() -> factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1))));
            check(server.spawnCalls == 0);
            factory.close(); prepared.lifecycle().close();
        });
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            var carrier = factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1)));
            check(!carrier.offer(frame(1, new UUID(406, 99), 1, 2, 3, 0), pose(1, 2)));
            check(server.entity.moves == 0 && routes.last.offers == 0);
            factory.close(); prepared.lifecycle().close();
        });
    }

    private static void failsClosedOnIdentityAndPreSpawnFailures() {
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            routes.routeIdOffset = 1;
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            rejects(() -> factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1))));
            server.drainDeferred();
            check(server.entity.removals == 1 && server.untrackCalls == 1 && routes.last.closes == 1);
            factory.close(); prepared.lifecycle().close();
        });
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            server.runPreSpawn = false;
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            rejects(() -> factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1))));
            check(server.entity.removals == 1 && routes.calls == 0 && factory.activeCarriers() == 0);
            factory.close(); prepared.lifecycle().close();
        });
    }

    private static void refusesClosedRouteAndOffThreadAccess() {
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes(); routes.routeOpen = false;
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            rejects(() -> factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1))));
            check(server.entity.removals == 1 && !routes.last.open && factory.activeCarriers() == 0);
            factory.close(); prepared.lifecycle().close();
        });
        run(() -> {
            Prepared prepared = prepared(); FakeServer server = new FakeServer(); FakeRoutes routes = new FakeRoutes();
            var factory = new R406BukkitArmorStandCarrierFactory(server, routes, 4);
            server.primary = false;
            rejects(() -> factory.create(prepared.connection(), prepared.desired(), "bone", target(pose(0, 1))));
            check(server.spawnCalls == 0);
            server.primary = true; factory.close(); prepared.lifecycle().close();
        });
    }

    public static void main(String[] args) {
        createsBeforeSpawnAndTracksViewerOnly(); movesWorldAnchorAndForwardsPose();
        refusesStaleWrongConnectionAndWorld(); failsClosedOnIdentityAndPreSpawnFailures();
        refusesClosedRouteAndOffThreadAccess();
        System.out.println("{\"result\":\"R406_BUKKIT_ARMOR_STAND_CARRIER_FACTORY_CONTRACT_TESTS_PASSED_NOT_LIVE_BUKKIT_GEYSER_OR_BEDROCK\","
                + "\"cases\":" + cases + ",\"checks\":" + checks + ",\"server_or_client_started\":false}");
    }
}
