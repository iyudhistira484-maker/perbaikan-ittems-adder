package org.itemsadder.port.r406.geyser;

import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.bukkit.Bukkit;
import org.bukkit.Server;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitScheduler;
import org.bukkit.World;
import java.util.function.Consumer;
import org.geysermc.api.Geyser;
import org.geysermc.geyser.api.GeyserApi;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.event.EventBus;
import org.geysermc.geyser.api.event.EventRegistrar;
import org.geysermc.geyser.api.event.bedrock.SessionDisconnectEvent;
import org.geysermc.geyser.api.event.bedrock.SessionJoinEvent;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.ViewerLifecycle;

/** Tests public Geyser event-bus subscription wiring with a proxy bus, not a live Geyser. */
public final class R406GeyserApiSubscriptionsSelfTest {
    private static int cases, checks;
    private static final UUID PLAYER = new UUID(406, 33);
    private static final UUID WORLD = new UUID(406, 34);
    private static final AtomicReference<GeyserConnection> ACTIVE_CONNECTION = new AtomicReference<>();
    @FunctionalInterface private interface Action { void run(); }
    private static void check(boolean value) { checks++; if (!value) throw new AssertionError("Geyser subscription check " + checks); }
    private static void rejects(Action action) {
        checks++;
        try { action.run(); } catch (IllegalStateException expected) { return; }
        throw new AssertionError("expected subscription construction failure");
    }
    private static void run(Action action) { action.run(); cases++; }

    private record Subscription(EventRegistrar owner, Class<?> eventType, Consumer<Object> consumer) { }
    private static final List<Subscription> SUBSCRIPTIONS = new ArrayList<>();
    private static final AtomicInteger UNREGISTERS = new AtomicInteger();
    private static final AtomicInteger FAIL_AT = new AtomicInteger(-1);
    private static final AtomicInteger SUBSCRIBE_CALLS = new AtomicInteger();
    private static final Object[] REGISTERED_OWNER = new Object[3];
    private static boolean apiInstalled;

    private static void reset(int failAt) {
        SUBSCRIPTIONS.clear(); UNREGISTERS.set(0); FAIL_AT.set(failAt); SUBSCRIBE_CALLS.set(0);
        Arrays.fill(REGISTERED_OWNER, null);
    }

    private static EventRegistrar registrar(Object owner) {
        return (EventRegistrar) Proxy.newProxyInstance(EventRegistrar.class.getClassLoader(),
                new Class<?>[]{EventRegistrar.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "fake-event-registrar:" + System.identityHashCode(owner);
                        default -> throw new AssertionError(method);
                    };
                    throw new AssertionError(method);
                });
    }

    private static GeyserConnection connection() {
        return (GeyserConnection) Proxy.newProxyInstance(GeyserConnection.class.getClassLoader(),
                new Class<?>[]{GeyserConnection.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "subscription-test-connection";
                        default -> throw new AssertionError(method);
                    };
                    if (method.getName().equals("javaUuid")) return PLAYER;
                    return null;
                });
    }

    private static R406GeyserBridge bridge() {
        var actor = new R406GeyserBridge.ActorSpec(
                "ia_port:me4_0123456789abcdef0123456789abcdef",
                "0123456789abcdef0123456789abcdef", "modelengine:test/bone",
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
        return new R406GeyserBridge(List.of(actor), new DisplayPose.Limits(128, 16), 8);
    }

    @SuppressWarnings("unchecked") private static void installApi() {
        if (apiInstalled) return;
        EventBus<EventRegistrar> bus = (EventBus<EventRegistrar>) Proxy.newProxyInstance(EventBus.class.getClassLoader(),
                new Class<?>[]{EventBus.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "fake-public-geyser-event-bus";
                        default -> throw new AssertionError(method);
                    };
                    if (method.getName().equals("subscribe")) {
                        int call = SUBSCRIBE_CALLS.incrementAndGet();
                        if (call == FAIL_AT.get()) throw new IllegalStateException("injected subscribe failure");
                        @SuppressWarnings("unchecked") Consumer<Object> consumer = (Consumer<Object>) args[2];
                        SUBSCRIPTIONS.add(new Subscription((EventRegistrar) args[0], (Class<?>) args[1], consumer));
                        return null;
                    }
                    if (method.getName().equals("unregisterAll")) { UNREGISTERS.incrementAndGet(); REGISTERED_OWNER[0] = args[0]; return null; }
                    throw new AssertionError(method);
                });
        GeyserApi api = (GeyserApi) Proxy.newProxyInstance(GeyserApi.class.getClassLoader(),
                new Class<?>[]{GeyserApi.class}, (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                        case "hashCode" -> System.identityHashCode(proxy);
                        case "equals" -> proxy == args[0];
                        case "toString" -> "fake-geyser-api";
                        default -> throw new AssertionError(method);
                    };
                    if (method.getName().equals("eventBus")) return bus;
                    if (method.getName().equals("connectionByUuid")) return ACTIVE_CONNECTION.get();
                    if (method.getName().equals("provider")) {
                        Object[] values = (Object[]) args[1];
                        if (args[0] == EventRegistrar.class) {
                            REGISTERED_OWNER[1] = values[0];
                            EventRegistrar owner = registrar(values[0]); REGISTERED_OWNER[2] = owner; return owner;
                        }
                    }
                    throw new AssertionError(method);
                });
        Geyser.set(api); apiInstalled = true;
    }

    private static void registersAllRequiredEventsAndDisconnectOwner() {
        run(() -> {
            reset(-1); Object owner = new Object(); R406GeyserBridge bridge = bridge();
            AtomicInteger joins = new AtomicInteger(), disconnects = new AtomicInteger();
            GeyserConnection[] joined = new GeyserConnection[1], disconnected = new GeyserConnection[1];
            R406GeyserApiSubscriptions binding = new R406GeyserApiSubscriptions(owner, bridge, connection -> {
                joined[0] = connection; joins.incrementAndGet();
            }, connection -> {
                disconnected[0] = connection; disconnects.incrementAndGet();
            });
            check(SUBSCRIPTIONS.size() == 5);
            check(SUBSCRIPTIONS.stream().map(Subscription::eventType).collect(java.util.stream.Collectors.toSet()).equals(Set.of(
                    GeyserDefineEntitiesEvent.class, GeyserDefineEntityPropertiesEvent.class,
                    ServerSpawnEntityEvent.class, SessionJoinEvent.class, SessionDisconnectEvent.class)));
            check(REGISTERED_OWNER[1] == owner && SUBSCRIPTIONS.stream().allMatch(row -> row.owner() == REGISTERED_OWNER[2]));
            GeyserConnection connection = connection();
            SUBSCRIPTIONS.stream().filter(row -> row.eventType() == SessionJoinEvent.class).findFirst().orElseThrow()
                    .consumer().accept(new SessionJoinEvent(connection));
            check(joins.get() == 1 && joined[0] == connection);
            SUBSCRIPTIONS.stream().filter(row -> row.eventType() == SessionDisconnectEvent.class).findFirst().orElseThrow()
                    .consumer().accept(new SessionDisconnectEvent(connection, "test"));
            check(disconnects.get() == 1 && disconnected[0] == connection);
            binding.close(); check(UNREGISTERS.get() == 1 && REGISTERED_OWNER[0] == SUBSCRIPTIONS.get(0).owner());
            binding.close(); check(UNREGISTERS.get() == 1);
            bridge.close();
        });
    }

    private static void partialRegistrationIsUnregisteredOnFailure() {
        run(() -> {
            reset(3); Object owner = new Object();
            rejects(() -> new R406GeyserApiSubscriptions(owner, bridge(), connection -> { }));
            check(SUBSCRIPTIONS.size() == 2 && UNREGISTERS.get() == 1 && REGISTERED_OWNER[0] == SUBSCRIPTIONS.get(0).owner());
        });
    }

    private static R406GeyserSnapshotTransport transport() {
        var catalog = new R406DisplayCatalog("minecraft:stick", "minecraft:stick", "minecraft:stick", 0,
                List.of(new R406DisplayCatalog.Entry(0f, "minecraft:stick", 0, null)), new DisplayPose.Limits(128, 16));
        return new R406GeyserSnapshotTransport(catalog,
                (connection, desired, boneName, target) -> { throw new AssertionError("No frame should spawn in a disconnect test"); },
                4, 4, 4, 4);
    }

    private static void bukkitDisconnectHandlerMarshalsToPrimaryThread() {
        run(() -> {
            AtomicBoolean primary = new AtomicBoolean(true), enabled = new AtomicBoolean(true), playerOnline = new AtomicBoolean(true);
            AtomicReference<Server> serverRef = new AtomicReference<>();
            AtomicReference<Plugin> pluginRef = new AtomicReference<>();
            AtomicReference<Runnable> scheduled = new AtomicReference<>();
            World testWorld = (World) Proxy.newProxyInstance(World.class.getClassLoader(), new Class<?>[]{World.class},
                    (proxy, method, args) -> {
                        if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == args[0];
                            case "toString" -> "subscription-test-world";
                            default -> throw new AssertionError(method);
                        };
                        if (method.getName().equals("getUID")) return WORLD;
                        throw new AssertionError("Unexpected world call: " + method);
                    });
            Player testPlayer = (Player) Proxy.newProxyInstance(Player.class.getClassLoader(), new Class<?>[]{Player.class},
                    (proxy, method, args) -> {
                        if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == args[0];
                            case "toString" -> "subscription-test-player";
                            default -> throw new AssertionError(method);
                        };
                        if (method.getName().equals("getUniqueId")) return PLAYER;
                        if (method.getName().equals("isOnline")) return playerOnline.get();
                        if (method.getName().equals("getWorld")) return testWorld;
                        throw new AssertionError("Unexpected player call: " + method);
                    });
            BukkitScheduler scheduler = (BukkitScheduler) Proxy.newProxyInstance(BukkitScheduler.class.getClassLoader(),
                    new Class<?>[]{BukkitScheduler.class}, (proxy, method, args) -> {
                        if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == args[0];
                            case "toString" -> "subscription-test-scheduler";
                            default -> throw new AssertionError(method);
                        };
                        if (method.getName().equals("runTask")) {
                            check(args[0] == pluginRef.get());
                            scheduled.set((Runnable) args[1]);
                            return null;
                        }
                        throw new AssertionError("Unexpected scheduler call: " + method);
                    });
            Plugin plugin = (Plugin) Proxy.newProxyInstance(Plugin.class.getClassLoader(), new Class<?>[]{Plugin.class},
                    (proxy, method, args) -> {
                        if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == args[0];
                            case "toString" -> "subscription-test-plugin";
                            default -> throw new AssertionError(method);
                        };
                        if (method.getName().equals("isEnabled")) return enabled.get();
                        if (method.getName().equals("getServer")) return serverRef.get();
                        throw new AssertionError("Unexpected plugin call: " + method);
                    });
            Server server = (Server) Proxy.newProxyInstance(Server.class.getClassLoader(), new Class<?>[]{Server.class},
                    (proxy, method, args) -> {
                        if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "equals" -> proxy == args[0];
                            case "toString" -> "subscription-test-server";
                            default -> throw new AssertionError(method);
                        };
                        if (method.getName().equals("isPrimaryThread")) return primary.get();
                        if (method.getName().equals("getScheduler")) return scheduler;
                        if (method.getName().equals("getPlayer")) return PLAYER.equals(args[0]) && playerOnline.get() ? testPlayer : null;
                        if (method.getName().equals("getLogger")) {
                            var logger = java.util.logging.Logger.getLogger("r406-subscription-test");
                            logger.setLevel(java.util.logging.Level.OFF);
                            return logger;
                        }
                        if (method.getName().equals("getName") || method.getName().equals("getVersion")
                                || method.getName().equals("getBukkitVersion")) return "subscription-test";
                        throw new AssertionError("Unexpected server call: " + method);
                    });
            pluginRef.set(plugin); serverRef.set(server); Bukkit.setServer(server);

            R406GeyserSnapshotTransport immediateTransport = transport();
            GeyserConnection immediateConnection = connection();
            ViewerLifecycle.Viewer immediateViewer = immediateTransport.openViewer(PLAYER, WORLD, immediateConnection);
            check(immediateViewer.current());
            R406GeyserApiSubscriptions.bukkitDisconnectHandler(plugin, immediateTransport).onDisconnect(immediateConnection);
            check(!immediateViewer.current() && scheduled.get() == null);
            immediateTransport.close();

            R406GeyserSnapshotTransport immediateJoinTransport = transport();
            GeyserConnection immediateJoin = connection(); ACTIVE_CONNECTION.set(immediateJoin);
            R406GeyserApiSubscriptions.bukkitJoinHandler(plugin, immediateJoinTransport).onJoin(immediateJoin);
            check(immediateJoinTransport.disconnectConnection(immediateJoin));
            immediateJoinTransport.close();

            primary.set(false);
            R406GeyserSnapshotTransport staleJoinTransport = transport();
            GeyserConnection staleJoin = connection(); ACTIVE_CONNECTION.set(staleJoin);
            R406GeyserApiSubscriptions.bukkitJoinHandler(plugin, staleJoinTransport).onJoin(staleJoin);
            Runnable staleJoinTask = scheduled.getAndSet(null);
            check(staleJoinTask != null);
            ACTIVE_CONNECTION.set(connection());
            staleJoinTask.run();
            check(!staleJoinTransport.disconnectConnection(staleJoin));
            staleJoinTransport.close();

            R406GeyserSnapshotTransport queuedTransport = transport();
            GeyserConnection queuedConnection = connection();
            ViewerLifecycle.Viewer queuedViewer = queuedTransport.openViewer(PLAYER, WORLD, queuedConnection);
            R406GeyserApiSubscriptions.DisconnectHandler handler =
                    R406GeyserApiSubscriptions.bukkitDisconnectHandler(plugin, queuedTransport);
            handler.onDisconnect(queuedConnection);
            check(queuedViewer.current());
            Runnable cleanup = scheduled.getAndSet(null);
            check(cleanup != null);
            cleanup.run();
            check(!queuedViewer.current());
            queuedTransport.close();

            enabled.set(false);
            R406GeyserSnapshotTransport stoppingTransport = transport();
            GeyserConnection stoppingConnection = connection();
            ViewerLifecycle.Viewer stoppingViewer = stoppingTransport.openViewer(PLAYER, WORLD, stoppingConnection);
            R406GeyserApiSubscriptions.bukkitDisconnectHandler(plugin, stoppingTransport).onDisconnect(stoppingConnection);
            check(stoppingViewer.current() && scheduled.get() == null);
            stoppingTransport.close();
            check(!stoppingViewer.current());

            enabled.set(true);
            R406GeyserSnapshotTransport queuedJoinTransport = transport();
            GeyserConnection queuedJoin = connection(); ACTIVE_CONNECTION.set(queuedJoin);
            R406GeyserApiSubscriptions.bukkitJoinHandler(plugin, queuedJoinTransport).onJoin(queuedJoin);
            Runnable joinTask = scheduled.getAndSet(null);
            check(joinTask != null);
            joinTask.run();
            check(queuedJoinTransport.disconnectConnection(queuedJoin));
            queuedJoinTransport.close();
            ACTIVE_CONNECTION.set(null);
        });
    }

    public static void main(String[] args) {
        installApi(); registersAllRequiredEventsAndDisconnectOwner(); partialRegistrationIsUnregisteredOnFailure();
        bukkitDisconnectHandlerMarshalsToPrimaryThread();
        System.out.println("{\"result\":\"PINNED_GEYSER_PUBLIC_EVENT_SUBSCRIPTION_TESTS_PASSED_NOT_LIVE_GEYSER_STARTUP_OR_SERVER\","
                + "\"cases\":" + cases + ",\"checks\":" + checks + ",\"server_or_client_started\":false}");
    }
}
