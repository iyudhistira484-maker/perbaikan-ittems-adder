package org.itemsadder.port.r406.geyser;

import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.GeneratedR406Catalog;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.R406FrameQueue;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.ViewerLifecycle;

/** Public-API transport tests use a carrier fake; they do not spawn Bukkit entities or run Geyser. */
public final class R406GeyserSnapshotTransportSelfTest {
    private static int cases, checks;
    private static final UUID STREAM = new UUID(406, 1);
    private static final UUID PLAYER = new UUID(406, 2);
    private static final UUID WORLD = new UUID(406, 3);
    private static final String CONTEXT = "8afbbeee9a77f19a312ba7e02617c744";
    private static final String ACTOR = "ia_port:me4_" + CONTEXT;
    private static final R406DisplayCatalog CATALOG = GeneratedR406Catalog.create();

    @FunctionalInterface private interface Action { void run(); }
    private static void check(boolean condition) { check(condition, "transport check " + (checks + 1)); }
    private static void check(boolean condition, String message) { checks++; if (!condition) throw new AssertionError(message); }
    private static void run(Action action) { action.run(); cases++; }

    private static GeyserConnection connection() {
        return (GeyserConnection) Proxy.newProxyInstance(GeyserConnection.class.getClassLoader(),
                new Class<?>[]{GeyserConnection.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "snapshot-transport-test-connection";
                        default -> throw new AssertionError(method);
                    };
                    if (method.getName().equals("javaUuid")) return PLAYER;
                    Class<?> result = method.getReturnType();
                    if (!result.isPrimitive()) return null;
                    if (result == boolean.class) return false;
                    if (result == char.class) return '\0';
                    if (result == byte.class) return (byte) 0;
                    if (result == short.class) return (short) 0;
                    if (result == int.class) return 0;
                    if (result == long.class) return 0L;
                    if (result == float.class) return 0f;
                    if (result == double.class) return 0d;
                    throw new AssertionError(method);
                });
    }

    private static final class FakeCarrier implements R406GeyserSnapshotTransport.Carrier {
        final String actor;
        DisplayPose pose;
        RenderSnapshot.Frame frame;
        int updates;
        int closes;
        boolean open = true;
        FakeCarrier(String actor, RenderSnapshot.Frame frame, DisplayPose pose) { this.actor = actor; this.frame = frame; this.pose = pose; }
        @Override public String actorIdentifier() { return actor; }
        @Override public boolean isOpen() { return open; }
        @Override public boolean offer(RenderSnapshot.Frame nextFrame, DisplayPose next) {
            if (!open || next.revision() <= pose.revision() || !nextFrame.world().equals(frame.world())) return false;
            frame = nextFrame; pose = next; updates++; return true;
        }
        @Override public void close() { open = false; closes++; }
    }

    private static final class FakeFactory implements R406GeyserSnapshotTransport.CarrierFactory {
        final Map<GeyserConnection, Map<String, FakeCarrier>> byConnection = new java.util.IdentityHashMap<>();
        final Map<String, FakeCarrier> byBone = new HashMap<>();
        int calls;
        @Override public R406GeyserSnapshotTransport.Carrier create(GeyserConnection connection,
                ViewerLifecycle.Desired desired, String boneName, R406DisplayCatalog.Target target) {
            if (!desired.current() || target.holds().size() != 0 || !target.pose().visible()) {
                throw new AssertionError("factory received stale/held/hidden pose");
            }
            FakeCarrier carrier = new FakeCarrier(target.nativeIdentifier(), desired.frame(), target.pose());
            byConnection.computeIfAbsent(connection, ignored -> new HashMap<>()).put(boneName, carrier);
            byBone.put(boneName, carrier); calls++;
            return carrier;
        }
        FakeCarrier get(GeyserConnection connection, String bone) {
            Map<String, FakeCarrier> values = byConnection.get(connection);
            return values == null ? null : values.get(bone);
        }
    }

    private static R406GeyserSnapshotTransport transport(FakeFactory factory, int maxCarriers) {
        return new R406GeyserSnapshotTransport(CATALOG, factory, 8, 16, 16, maxCarriers);
    }

    private static RenderSnapshot.Bone bone(String name, long sequence, int cmd, String display, boolean visible) {
        int id = switch (name) { case "bone" -> 100; case "first" -> 101; case "second" -> 102; default -> 103; };
        return new RenderSnapshot.Bone(name, new RenderSnapshot.EntityKey(id, UUID.nameUUIDFromBytes(name.getBytes(java.nio.charset.StandardCharsets.UTF_8))),
                tracked(new DisplayPose.Vec3(1 + sequence, 2, 3)), tracked(new DisplayPose.Quaternion(0, 0, 0, 1)),
                tracked(new DisplayPose.Vec3(1, 1, 1)), tracked(new DisplayPose.Quaternion(0, 0, 0, 1)),
                tracked(new RenderSnapshot.Item("minecraft:leather_horse_armor", 1, cmd, 0x556677, false)),
                tracked(display), tracked(true), tracked(false), tracked(visible), tracked(false), tracked(0), tracked(-1));
    }

    private static <T> RenderSnapshot.Tracked<T> tracked(T value) { return new RenderSnapshot.Tracked<>(value, false); }

    private static RenderSnapshot.Frame frame(long sequence, RenderSnapshot.Cull cull,
            Map<String, RenderSnapshot.Bone> rendered, Map<String, RenderSnapshot.Bone> spawning,
            Map<String, RenderSnapshot.EntityKey> destroying, Set<UUID> stopping) {
        return frame(sequence, cull, rendered, spawning, destroying, stopping, 0.0f);
    }

    private static RenderSnapshot.Frame frame(long sequence, RenderSnapshot.Cull cull,
            Map<String, RenderSnapshot.Bone> rendered, Map<String, RenderSnapshot.Bone> spawning,
            Map<String, RenderSnapshot.EntityKey> destroying, Set<UUID> stopping, float baseYaw) {
        Map<UUID, RenderSnapshot.Cull> tracking = cull == null ? Map.of() : Map.of(PLAYER, cull);
        return new RenderSnapshot.Frame(STREAM, sequence, (int) sequence, 1000 + sequence, WORLD,
                new RenderSnapshot.EntityKey(1, new UUID(406, 10)), baseYaw,
                new RenderSnapshot.Pivot(new RenderSnapshot.EntityKey(2, new UUID(406, 11)),
                        tracked(new DisplayPose.Vec3(10 + sequence, 64, -4)), List.of(), false),
                rendered, spawning, destroying,
                new RenderSnapshot.Audience(tracking, Set.of(), stopping), Set.of());
    }

    private static RenderSnapshot.Frame one(long sequence, RenderSnapshot.Cull cull, String display) {
        return one(sequence, cull, display, 0.0f);
    }

    private static RenderSnapshot.Frame one(long sequence, RenderSnapshot.Cull cull, String display, float baseYaw) {
        return frame(sequence, cull, Map.of("bone", bone("bone", sequence, 26, display, true)), Map.of(), Map.of(), Set.of(), baseYaw);
    }

    private static void targetUpdatesAndCulling() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection);
            var initial = transport.accept(one(0, RenderSnapshot.Cull.NO_CULL, "NONE"));
            FakeCarrier carrier = factory.get(connection, "bone");
            check(initial.created() == 1 && initial.activeCarriers() == 1 && carrier != null && carrier.actor.equals(ACTOR),
                    "eligible complete TEST5 target creates one carrier for the exact viewer identity");
            check(carrier.pose.revision() == 0 && carrier.pose.positionPixels().x() == -16, "initial complete pose accompanies carrier creation");
            var update = transport.accept(one(1, RenderSnapshot.Cull.NO_CULL, "NONE", 37.5f));
            check(update.updated() == 1 && update.activeCarriers() == 1 && carrier.updates == 1,
                    "same actor receives one newer target without replacing its route");
            check(carrier.pose.revision() == 1 && carrier.pose.positionPixels().x() == -32,
                    "monotonic pose revision and transform are forwarded unchanged");
            check(carrier.frame.sequence() == 1 && carrier.frame.pivot().worldPosition().value().x() == 11
                    && carrier.frame.baseYaw() == 37.5f,
                    "supported carrier receives the same sampled world origin and yaw as the local pose");
            var culled = transport.accept(one(2, RenderSnapshot.Cull.CULLED, "NONE"));
            check(culled.closed() == 1 && culled.held() == 1 && culled.activeCarriers() == 0 && !carrier.open,
                    "culled viewer carrier is retired rather than forced visible");
            var reentry = transport.accept(one(3, RenderSnapshot.Cull.NO_CULL, "NONE"));
            check(reentry.created() == 1 && reentry.activeCarriers() == 1 && factory.calls == 2,
                    "visible re-entry creates a fresh carrier from the complete target");
            transport.close(); check(transport.activeCarriers() == 0 && !transport.ready(), "close retires all per-viewer state");
        });
    }

    private static void producerBatchHandoffAndFaultRetirement() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection);
            R406FrameQueue queue = new R406FrameQueue(1, 4);
            check(queue.offer(one(0, RenderSnapshot.Cull.NO_CULL, "NONE")) == R406FrameQueue.Result.ACCEPTED,
                    "producer FIFO accepts the initial snapshot");
            var reports = transport.acceptBatch(queue.drain());
            FakeCarrier carrier = factory.get(connection, "bone");
            check(reports.size() == 1 && reports.get(0).created() == 1 && carrier != null && carrier.open,
                    "serialized batch drain reaches the actual per-viewer carrier projector");
            check(queue.offer(one(1, RenderSnapshot.Cull.NO_CULL, "NONE")) == R406FrameQueue.Result.ACCEPTED
                            && queue.offer(one(2, RenderSnapshot.Cull.NO_CULL, "NONE")) == R406FrameQueue.Result.FAULTED,
                    "upstream FIFO overflow is latched instead of dropping a frame");
            try {
                transport.acceptBatch(queue.drain());
                throw new AssertionError("retired producer batch accepted");
            } catch (IllegalStateException expected) { checks++; }
            check(!transport.ready() && transport.activeCarriers() == 0 && !carrier.open,
                    "producer FIFO fault invalidates and closes every downstream carrier");
        });
    }

    private static void holdsAndEntityLifetime() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection);
            var unsupported = transport.accept(one(0, RenderSnapshot.Cull.NO_CULL, "GUI"));
            check(unsupported.held() == 1 && unsupported.created() == 0 && unsupported.activeCarriers() == 0,
                    "unreviewed display context remains an explicit hold");
            var valid = transport.accept(one(1, RenderSnapshot.Cull.NO_CULL, "FIXED"));
            check(valid.created() == 1 && valid.held() == 0, "reviewed fixed context can create its complete actor route");
            RenderSnapshot.Bone bone = bone("bone", 2, 26, "FIXED", true);
            RenderSnapshot.Frame empty = frame(2, RenderSnapshot.Cull.NO_CULL, Map.of(), Map.of(),
                    Map.of("bone", bone.entity()), Set.of());
            var destroyed = transport.accept(empty);
            check(destroyed.closed() == 1 && destroyed.activeCarriers() == 0,
                    "destroy queue removes the matching carrier lease");
            transport.close();
        });
    }

    private static void reconnectAndStaleDisconnect() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8);
            GeyserConnection oldConnection = connection(), newConnection = connection();
            ViewerLifecycle.Viewer oldViewer = transport.openViewer(PLAYER, WORLD, oldConnection);
            transport.accept(one(0, RenderSnapshot.Cull.NO_CULL, "NONE"));
            FakeCarrier old = factory.get(oldConnection, "bone");
            ViewerLifecycle.Viewer duplicateJoin = transport.openViewer(PLAYER, WORLD, oldConnection);
            check(duplicateJoin == oldViewer && oldViewer.current() && old != null && old.open
                            && transport.activeCarriers() == 1,
                    "duplicate same-connection/world join reuses the live viewer token and carrier");
            ViewerLifecycle.Viewer replacement = transport.openViewer(PLAYER, WORLD, newConnection);
            check(old != null && !old.open && transport.activeCarriers() == 0 && !oldViewer.current(),
                    "reconnect/dimension token retires the old route before replacement");
            check(!transport.disconnect(oldViewer) && replacement.current(),
                    "a delayed old viewer-token disconnect cannot close the new incarnation");
            check(!transport.disconnectConnection(oldConnection) && replacement.current(),
                    "a delayed old Geyser connection disconnect cannot close the new session");
            var current = transport.accept(one(1, RenderSnapshot.Cull.NO_CULL, "NONE"));
            check(current.created() == 1 && factory.get(newConnection, "bone") != null,
                    "replacement connection receives only its own new route");
            check(transport.disconnectConnection(newConnection) && transport.activeCarriers() == 0,
                    "exact current Geyser connection disconnect closes all connection carriers");
            transport.close();
        });
    }

    private static void audienceAndFaultContainment() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection); transport.accept(one(0, RenderSnapshot.Cull.NO_CULL, "NONE"));
            FakeCarrier carrier = factory.get(connection, "bone");
            var stopped = transport.accept(frame(1, RenderSnapshot.Cull.NO_CULL,
                    Map.of("bone", bone("bone", 1, 26, "NONE", true)), Map.of(), Map.of(), Set.of(PLAYER)));
            check(stopped.closed() == 1 && stopped.activeCarriers() == 0 && !carrier.open,
                    "stopping audience state closes this viewer lease");
            transport.close();
        });
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 8); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection); transport.accept(one(0, RenderSnapshot.Cull.NO_CULL, "NONE"));
            FakeCarrier carrier = factory.get(connection, "bone");
            try { transport.accept(one(2, RenderSnapshot.Cull.NO_CULL, "NONE")); throw new AssertionError("sequence gap accepted"); }
            catch (IllegalStateException expected) { checks++; }
            check(!transport.ready() && transport.failure() != null && transport.activeCarriers() == 0 && !carrier.open,
                    "missing frame faults the ledger and retires every partial carrier");
            try { transport.accept(one(3, RenderSnapshot.Cull.NO_CULL, "NONE")); throw new AssertionError("faulted transport accepted another frame"); }
            catch (IllegalStateException expected) { checks++; }
        });
    }

    private static void carrierBudgetIsAtomic() {
        run(() -> {
            FakeFactory factory = new FakeFactory(); var transport = transport(factory, 1); GeyserConnection connection = connection();
            transport.openViewer(PLAYER, WORLD, connection);
            RenderSnapshot.Frame two = frame(0, RenderSnapshot.Cull.NO_CULL,
                    Map.of("first", bone("first", 0, 26, "NONE", true), "second", bone("second", 0, 26, "NONE", true)),
                    Map.of(), Map.of(), Set.of());
            try { transport.accept(two); throw new AssertionError("carrier budget exceeded without fault"); }
            catch (IllegalStateException expected) { checks++; }
            check(!transport.ready() && transport.activeCarriers() == 0 && factory.calls == 1,
                    "carrier budget failure retires the first route instead of leaving a partial actor");
        });
    }

    public static void main(String[] args) {
        targetUpdatesAndCulling(); producerBatchHandoffAndFaultRetirement(); holdsAndEntityLifetime(); reconnectAndStaleDisconnect();
        audienceAndFaultContainment(); carrierBudgetIsAtomic();
        System.out.println("{\"result\":\"R406_FRAME_TO_GEYSER_CARRIER_ROUTE_PROJECTION_TESTS_PASSED_NOT_CARRIER_SPAWNER_OR_LIVE_SERVER\","
                + "\"cases\":" + cases + ",\"checks\":" + checks + ",\"server_or_client_started\":false}");
    }
}
