package org.itemsadder.port.r406.geyser.extension;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.UUID;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.plugin.Plugin;
import org.geysermc.event.subscribe.Subscribe;
import org.geysermc.geyser.api.command.Command;
import org.geysermc.geyser.api.command.CommandExecutor;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.bedrock.SessionDisconnectEvent;
import org.geysermc.geyser.api.event.bedrock.SessionJoinEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineCommandsEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineResourcePacksEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserRegisterPermissionsEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserShutdownEvent;
import org.geysermc.geyser.api.extension.Extension;
import org.geysermc.geyser.api.pack.PackCodec;
import org.geysermc.geyser.api.pack.ResourcePack;
import org.geysermc.geyser.api.util.Identifier;
import org.geysermc.geyser.api.util.PlatformType;
import org.geysermc.geyser.api.util.TriState;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.GeneratedR406Catalog;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.geyser.R406BukkitArmorStandCarrierFactory;
import org.itemsadder.port.r406.geyser.R406GeyserBridge;
import org.itemsadder.port.r406.geyser.R406GeyserSnapshotTransport;

/**
 * One-actor, operator-limited staging probe for the pinned TEST5/Geyser source.
 * It bootstraps the Bukkit carrier factory and per-viewer Geyser lifecycle, and
 * can submit synthetic single-bone frames. This is deliberately NOT a
 * ModelEngine instance producer, Java display translator, or full conversion.
 */
public final class Test5ProbeExtension implements Extension {
    private static final String CARRIER = "minecraft:armor_stand";
    private static final String PERMISSION = "ia_port.test5_probe";
    private static final long ARM_WINDOW_NANOS = 10_000_000_000L;
    private static final DisplayPose.Limits LIMITS = new DisplayPose.Limits(128f, 16f);
    private static final String CARRIER_BONE = "ia_port_carrier_probe";
    private static final String CARRIER_ITEM = "minecraft:leather_horse_armor";
    private static final int CARRIER_CMD = 26;

    private final ProbeContract contract;
    private final R406GeyserBridge bridge;
    private final Map<GeyserConnection, Probe> probes = new IdentityHashMap<>();
    private final Map<GeyserConnection, CarrierProbe> carrierProbes = new IdentityHashMap<>();
    private volatile Plugin bukkitPlugin;
    private volatile R406BukkitArmorStandCarrierFactory carrierFactory;
    private volatile R406GeyserSnapshotTransport carrierTransport;
    private BukkitProbeLifecycle bukkitLifecycle;
    private volatile boolean packReady;

    public Test5ProbeExtension() {
        this.contract = ProbeContract.load();
        var actor = new R406GeyserBridge.ActorSpec(
                contract.actorIdentifier,
                contract.actorContext,
                contract.sourceModel,
                contract.sourceSha256);
        this.bridge = new R406GeyserBridge(List.of(actor), LIMITS, 64);
        this.bukkitPlugin = resolveBukkitHost();
    }

    private Plugin resolveBukkitHost() {
        try {
            if (!PlatformType.SPIGOT.equals(geyserApi().platformType())) return null;
            return Bukkit.getPluginManager().getPlugin("Geyser-Spigot");
        } catch (RuntimeException | LinkageError unavailable) {
            return null;
        }
    }

    @Subscribe
    public void onDefineEntities(GeyserDefineEntitiesEvent event) {
        bridge.defineEntities(event, CustomEntityDefinition::of);
        logger().info("Registered one TEST5 actor for the explicit ArmorStand probe; no ModelEngine instances are hooked.");
    }

    @Subscribe
    public void onDefineEntityProperties(GeyserDefineEntityPropertiesEvent event) {
        bridge.defineProperties(event);
        logger().info("Registered the isolated TEST5 probe actor properties (16 per entity type).");
    }

    @Subscribe
    public void onSessionJoin(SessionJoinEvent event) {
        GeyserConnection connection = event.connection();
        dispatchBukkit(connection, "join", () -> {
            if (!bridge.ready()) return;
            ensureCarrierRuntime();
            Player player = currentBukkitPlayer(connection);
            if (player != null) openViewer(player, connection);
        });
    }

    private void dispatchBukkit(GeyserConnection connection, String operation, Runnable task) {
        Plugin plugin = bukkitPlugin;
        if (plugin == null) {
            plugin = resolveBukkitHost();
            bukkitPlugin = plugin;
        }
        if (plugin == null) {
            connection.sendMessage("The carrier probe requires this extension to run inside Geyser-Spigot on Paper.");
            return;
        }
        Plugin schedulerOwner = plugin;
        Runnable guarded = () -> {
            if (!schedulerOwner.isEnabled()) {
                connection.sendMessage("The Bukkit host is disabling; the " + operation + " action was not run.");
                return;
            }
            try {
                task.run();
            } catch (RuntimeException failure) {
                logger().error("TEST5 Bukkit carrier probe failed during " + operation + ".", failure);
                connection.sendMessage("TEST5 Bukkit carrier probe failed during " + operation + "; inspect the Paper/Geyser log.");
            }
        };
        try {
            if (Bukkit.isPrimaryThread()) guarded.run();
            else schedulerOwner.getServer().getScheduler().runTask(schedulerOwner, guarded);
        } catch (RuntimeException failure) {
            logger().error("Could not schedule TEST5 carrier probe on Bukkit's primary thread.", failure);
            connection.sendMessage("Could not schedule the carrier probe. Check Paper's log and retry only in staging.");
        }
    }

    private Player currentBukkitPlayer(GeyserConnection connection) {
        UUID playerId = connection.javaUuid();
        if (playerId == null || geyserApi().connectionByUuid(playerId) != connection) return null;
        Player player = Bukkit.getPlayer(playerId);
        if (player == null || !player.isOnline() || !playerId.equals(player.getUniqueId()) || player.getWorld() == null) return null;
        return player;
    }

    private void openViewer(Player player, GeyserConnection connection) {
        if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Viewer lifecycle must run on Bukkit's primary thread");
        if (currentBukkitPlayer(connection) != player) return;
        carrierTransport.openViewer(player.getUniqueId(), player.getWorld().getUID(), connection);
    }

    private void refreshViewer(UUID playerId, boolean worldChanged) {
        if (!Bukkit.isPrimaryThread() || carrierTransport == null || !carrierTransport.ready()) return;
        GeyserConnection connection = geyserApi().connectionByUuid(playerId);
        if (connection == null || !playerId.equals(connection.javaUuid())) return;
        Player player = Bukkit.getPlayer(playerId);
        if (player == null || !player.isOnline() || !playerId.equals(player.getUniqueId()) || player.getWorld() == null) return;
        if (worldChanged) carrierProbes.remove(connection);
        openViewer(player, connection);
    }

    private final class BukkitProbeLifecycle implements Listener {
        @EventHandler(priority = EventPriority.MONITOR)
        public void onPlayerJoin(PlayerJoinEvent event) {
            refreshViewer(event.getPlayer().getUniqueId(), false);
        }

        @EventHandler(priority = EventPriority.MONITOR)
        public void onPlayerChangedWorld(PlayerChangedWorldEvent event) {
            refreshViewer(event.getPlayer().getUniqueId(), true);
        }
    }

    private void ensureCarrierRuntime() {
        if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Carrier runtime must initialize on Bukkit's primary thread");
        if (!bridge.ready()) throw new IllegalStateException("Geyser actor/property definitions are not ready");
        if (carrierTransport != null) {
            if (!carrierTransport.ready()) throw new IllegalStateException("The carrier transport already faulted; restart the test extension");
            return;
        }
        Plugin plugin = bukkitPlugin;
        if (plugin == null || !plugin.isEnabled()) throw new IllegalStateException("Geyser-Spigot is not enabled as the Bukkit task owner");
        R406DisplayCatalog catalog = GeneratedR406Catalog.create();
        R406DisplayCatalog.Selection selected = catalog.select(CARRIER_ITEM, CARRIER_ITEM, (float) CARRIER_CMD, null);
        if (selected == null || selected.piece() == null
                || !contract.actorIdentifier.equals(selected.piece().nativeIdentifier())) {
            throw new IllegalStateException("Pinned probe CMD no longer resolves to the selected TEST5 actor");
        }
        R406BukkitArmorStandCarrierFactory factory = new R406BukkitArmorStandCarrierFactory(plugin, bridge, 64);
        try {
            carrierTransport = new R406GeyserSnapshotTransport(catalog, factory, 4096, 1024, 4096, 64);
            carrierFactory = factory;
            BukkitProbeLifecycle listener = new BukkitProbeLifecycle();
            plugin.getServer().getPluginManager().registerEvents(listener, plugin);
            bukkitLifecycle = listener;
        } catch (RuntimeException | Error failure) {
            BukkitProbeLifecycle listener = bukkitLifecycle;
            bukkitLifecycle = null;
            if (listener != null) try { HandlerList.unregisterAll(listener); }
            catch (RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            R406GeyserSnapshotTransport transport = carrierTransport;
            carrierTransport = null; carrierFactory = null;
            if (transport != null) try { transport.close(); }
            catch (RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            try { factory.close(); }
            catch (RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            throw failure;
        }
        logger().info("TEST5 staging carrier factory is ready: real Bukkit ArmorStand, exact Geyser route, synthetic single-bone frame; no ModelEngine instance is claimed.");
    }

    @Subscribe
    public void onDefineResourcePacks(GeyserDefineResourcePacksEvent event) {
        Path packPath = geyserApi().packDirectory().resolve(contract.packFile).normalize();
        try {
            if (Files.isSymbolicLink(packPath)
                    || !Files.isRegularFile(packPath, LinkOption.NOFOLLOW_LINKS)
                    || Files.size(packPath) != contract.packBytes
                    || !sha256(packPath).equals(contract.packSha256)) {
                packReady = false;
                logger().warning("TEST5 probe pack is missing or has the wrong SHA-256. Place the exact "
                        + contract.packFile + " in Geyser's packs directory; the probe command will stay disabled.");
                return;
            }

            UUID expectedUuid = UUID.fromString(contract.packUuid);
            for (ResourcePack existing : event.resourcePacks()) {
                if (!expectedUuid.equals(existing.uuid())) continue;
                if (existing.codec().size() != contract.packBytes
                        || !HexFormat.of().formatHex(existing.codec().sha256()).equals(contract.packSha256)) {
                    packReady = false;
                    logger().error("A resource pack already uses the TEST5 probe UUID but its bytes do not match; refusing it.");
                    return;
                }
                packReady = true;
                logger().info("Exact TEST5 actor probe resource pack is already registered with Geyser.");
                return;
            }

            event.register(ResourcePack.create(PackCodec.path(packPath)));
            packReady = true;
            logger().info("Registered the exact one-actor TEST5 probe pack from Geyser's packs directory.");
        } catch (IOException | RuntimeException failure) {
            packReady = false;
            logger().error("Could not register the TEST5 actor probe pack; no carrier will be spawned by the probe command.", failure);
        }
    }

    @Subscribe
    public void onRegisterPermissions(GeyserRegisterPermissionsEvent event) {
        event.register(PERMISSION, TriState.NOT_SET);
    }

    @Subscribe
    public void onDefineCommands(GeyserDefineCommandsEvent event) {
        event.register(command("probe", "Spawn one temporary TEST5 actor route probe", (source, command, args) -> runProbe(source)));
        event.register(command("clear", "Remove this connection's temporary route probe", (source, command, args) -> clearProbe(source)));
        event.register(command("carrier", "Spawn a real Bukkit ArmorStand through the per-viewer carrier factory", (source, command, args) -> runCarrierProbe(source)));
        event.register(command("move", "Move and rotate the active Bukkit carrier probe", (source, command, args) -> moveCarrierProbe(source)));
        event.register(command("clear-carrier", "Remove this connection's Bukkit carrier probe", (source, command, args) -> clearCarrierProbe(source)));
    }

    @Subscribe
    public void onServerSpawnEntity(ServerSpawnEntityEvent event) {
        if (event == null || event.connection() == null || event.entityType() == null
                || !CARRIER.equals(key(event.entityType().identifier()))) return;

        // The Bukkit carrier factory declares the exact connection/entity route
        // before this spawn event. Consume that route before the legacy
        // operator-armed fallback, which only exists for its separate probe.
        try {
            if (bridge.onSpawn(event)) return;
        } catch (RuntimeException failure) {
            logger().error("Could not apply a predeclared TEST5 carrier route.", failure);
            return;
        }

        GeyserConnection connection = event.connection();
        Probe probe;
        boolean expired;
        synchronized (probes) {
            probe = probes.get(connection);
            if (probe == null) return;
            expired = probe.expired();
            if (expired) {
                probes.remove(connection);
            } else {
                if (probe.claimed) return;
                probe.claimed = true;
            }
        }
        if (expired) {
            requestCarrierCleanup(connection, probe);
            connection.sendMessage("TEST5 probe window expired before a carrier was bound. If cleanup did not run, use "
                    + "/kill @e[type=minecraft:armor_stand,tag=" + probe.tag + "].");
            return;
        }

        R406GeyserBridge.Route route = null;
        try {
            DisplayPose initial = new DisplayPose(
                    0,
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    new DisplayPose.Vec3(1f, 1f, 1f),
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    contract.defaultRgb,
                    true);
            route = bridge.declare(connection, event.entityId(), event.uuid(), CARRIER,
                    contract.actorIdentifier, initial);
            probe.route = route;
            if (!bridge.onSpawn(event)) {
                route.close();
                forget(connection, probe);
                requestCarrierCleanup(connection, probe);
                connection.sendMessage("TEST5 probe did not bind to this spawn; cleanup was requested for tag "
                        + probe.tag + ". Check Geyser logs before retrying in a quiet test area.");
                return;
            }
            connection.sendMessage("TEST5 actor spawn was accepted by Geyser. Check the Bedrock view, then use "
                    + "/ia-port-test5-probe clear to remove the temporary carrier. Cleanup tag: " + probe.tag + ".");
        } catch (RuntimeException failure) {
            if (route != null) route.close();
            forget(connection, probe);
            requestCarrierCleanup(connection, probe);
            logger().error("TEST5 probe carrier could not be bound; cleanup was requested. This is not a Java display conversion.", failure);
            connection.sendMessage("TEST5 probe binding failed. Cleanup was requested for tag " + probe.tag
                    + ". Check the Geyser server log; no full conversion is active.");
        }
    }

    @Subscribe
    public void onDisconnect(SessionDisconnectEvent event) {
        GeyserConnection connection = event.connection();
        Probe probe;
        synchronized (probes) {
            probe = probes.remove(connection);
        }
        if (probe != null && probe.route != null) probe.route.close();
        bridge.closeViewer(connection);
        // Best effort only: the Java-side temporary marker can outlive a network disconnect.
        if (probe != null) requestCarrierCleanup(connection, probe);
        if (carrierTransport != null) dispatchBukkit(connection, "disconnect", () -> {
            carrierProbes.remove(connection);
            if (carrierTransport != null && carrierTransport.ready()) carrierTransport.disconnectConnection(connection);
        });
    }

    @Subscribe
    public void onShutdown(GeyserShutdownEvent event) {
        synchronized (probes) {
            probes.clear();
        }
        Plugin plugin = bukkitPlugin;
        Runnable retire = () -> {
            try { closeCarrierServices(); }
            catch (RuntimeException failure) { logger().error("Could not close the TEST5 Bukkit carrier factory cleanly.", failure); }
        };
        try {
            if (Bukkit.isPrimaryThread()) retire.run();
            else if (plugin != null && plugin.isEnabled()) plugin.getServer().getScheduler().runTask(plugin, retire);
            else logger().warning("Geyser shutdown could not schedule Bukkit carrier cleanup; verify no probe ArmorStand remains.");
        } catch (RuntimeException failure) {
            logger().error("Could not schedule TEST5 carrier cleanup during Geyser shutdown.", failure);
        }
        bridge.close();
    }

    private Command command(String name, String description, CommandExecutor<GeyserConnection> executor) {
        return Command.<GeyserConnection>builder(this)
                .source(GeyserConnection.class)
                .name(name)
                .description(description)
                .permission(PERMISSION)
                .playerOnly(true)
                .bedrockOnly(true)
                .executor(executor)
                .build();
    }

    private void runCarrierProbe(GeyserConnection connection) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to run this test.");
            return;
        }
        if (!packReady) {
            connection.sendMessage("The exact TEST5 probe pack is not registered; the carrier probe stays disabled.");
            return;
        }
        dispatchBukkit(connection, "carrier spawn", () -> {
            if (carrierProbes.containsKey(connection)) {
                connection.sendMessage("A Bukkit carrier probe is already active. Run /ia-port-test5-probe clear-carrier first.");
                return;
            }
            synchronized (probes) {
                if (probes.containsKey(connection)) {
                    connection.sendMessage("The basic route probe is active. Clear it before starting the Bukkit carrier probe.");
                    return;
                }
            }
            ensureCarrierRuntime();
            Player player = currentBukkitPlayer(connection);
            if (player == null) {
                connection.sendMessage("The exact Java player for this Geyser connection is not online; retry after the session settles.");
                return;
            }
            UUID stream = UUID.randomUUID();
            CarrierProbe state = new CarrierProbe(stream, UUID.randomUUID(), Integer.MAX_VALUE - 31,
                    player.getUniqueId(), player.getWorld().getUID());
            carrierTransport.openViewer(state.player, state.world, connection);
            R406GeyserSnapshotTransport.Report report = carrierTransport.accept(carrierFrame(state, player, 0));
            if (report.created() != 1 || report.activeCarriers() < 1) {
                String reason = report.holds().isEmpty() ? "no carrier was created" : String.join(",", report.holds().get(0).reasons());
                if (carrierTransport.ready()) carrierTransport.accept(new RenderSnapshot.End(stream, 1, RenderSnapshot.EndReason.DESTROYED));
                connection.sendMessage("Carrier factory did not create the expected one-bone route (" + reason + "). Check the Paper log.");
                return;
            }
            state.sequence = 0;
            carrierProbes.put(connection, state);
            connection.sendMessage("TEST-ONLY Bukkit ArmorStand carrier spawned and routed to this Geyser session. "
                    + "Use /ia-port-test5-probe move, observe Bedrock, then /ia-port-test5-probe clear-carrier.");
        });
    }

    private void moveCarrierProbe(GeyserConnection connection) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to run this test.");
            return;
        }
        dispatchBukkit(connection, "carrier move", () -> {
            CarrierProbe state = carrierProbes.get(connection);
            if (state == null || carrierTransport == null || !carrierTransport.ready()) {
                connection.sendMessage("No live Bukkit carrier probe exists for this connection.");
                return;
            }
            Player player = currentBukkitPlayer(connection);
            if (player == null || !state.world.equals(player.getWorld().getUID())) {
                connection.sendMessage("Player is offline or changed world; clear the old probe before retrying.");
                return;
            }
            long nextSequence = Math.addExact(state.sequence, 1);
            R406GeyserSnapshotTransport.Report report = carrierTransport.accept(carrierFrame(state, player, nextSequence));
            state.sequence = nextSequence;
            if (report.updated() != 1 || report.activeCarriers() < 1) {
                connection.sendMessage("Carrier move was not applied as one complete target. Inspect the Paper/Geyser log.");
                return;
            }
            connection.sendMessage("Carrier moved one block and changed yaw/pose through the snapshot transport; check Bedrock and a second Java viewer.");
        });
    }

    private void clearCarrierProbe(GeyserConnection connection) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to run this test.");
            return;
        }
        dispatchBukkit(connection, "carrier cleanup", () -> {
            CarrierProbe state = carrierProbes.remove(connection);
            if (state == null) {
                connection.sendMessage("No Bukkit carrier probe is active for this connection.");
                return;
            }
            if (carrierTransport != null && carrierTransport.ready()) {
                carrierTransport.accept(new RenderSnapshot.End(state.stream, Math.addExact(state.sequence, 1),
                        RenderSnapshot.EndReason.DESTROYED));
            }
            connection.sendMessage("Bukkit carrier entity removed and its Geyser route retired. Verify it is gone from Bedrock and other Java players.");
        });
    }

    private RenderSnapshot.Frame carrierFrame(CarrierProbe state, Player player, long sequence) {
        Location playerLocation = player.getLocation();
        boolean moved = sequence > 0;
        Location anchor = playerLocation.clone().add(2.0 + (moved ? 1.0 : 0.0), 0, 0);
        float yaw = playerLocation.getYaw() + (moved ? 45.0f : 0.0f);
        DisplayPose.Quaternion identity = new DisplayPose.Quaternion(0, 0, 0, 1);
        DisplayPose.Quaternion left = moved
                ? new DisplayPose.Quaternion(0, 0.38268343f, 0, 0.9238795f) : identity;
        DisplayPose.Vec3 translation = moved ? new DisplayPose.Vec3(0.25f, 0, 0) : new DisplayPose.Vec3(0, 0, 0);
        RenderSnapshot.EntityKey base = new RenderSnapshot.EntityKey(player.getEntityId(), state.player);
        RenderSnapshot.Bone bone = new RenderSnapshot.Bone(CARRIER_BONE,
                new RenderSnapshot.EntityKey(state.boneJavaId, state.boneUuid),
                new RenderSnapshot.Tracked<>(translation, true),
                new RenderSnapshot.Tracked<>(left, true),
                new RenderSnapshot.Tracked<>(new DisplayPose.Vec3(1, 1, 1), true),
                new RenderSnapshot.Tracked<>(identity, true),
                new RenderSnapshot.Tracked<>(new RenderSnapshot.Item(CARRIER_ITEM, 1, CARRIER_CMD, null, false), true),
                new RenderSnapshot.Tracked<>("FIXED", true),
                new RenderSnapshot.Tracked<>(true, true),
                new RenderSnapshot.Tracked<>(false, true),
                new RenderSnapshot.Tracked<>(true, true),
                new RenderSnapshot.Tracked<>(false, true),
                new RenderSnapshot.Tracked<>(0, true),
                new RenderSnapshot.Tracked<>(-1, true));
        RenderSnapshot.Pivot pivot = new RenderSnapshot.Pivot(base,
                new RenderSnapshot.Tracked<>(new DisplayPose.Vec3((float) anchor.getX(), (float) anchor.getY(),
                        (float) anchor.getZ()), true), List.of(), true);
        return new RenderSnapshot.Frame(state.stream, sequence, (int) sequence, System.nanoTime(), state.world,
                base, yaw, pivot, Map.of(CARRIER_BONE, bone), Map.of(), Map.of(),
                new RenderSnapshot.Audience(Map.of(state.player, RenderSnapshot.Cull.NO_CULL), Set.of(), Set.of()), Set.of());
    }

    private void closeCarrierServices() {
        carrierProbes.clear();
        BukkitProbeLifecycle listener = bukkitLifecycle;
        bukkitLifecycle = null;
        if (listener != null) HandlerList.unregisterAll(listener);
        R406GeyserSnapshotTransport transport = carrierTransport;
        R406BukkitArmorStandCarrierFactory factory = carrierFactory;
        carrierTransport = null; carrierFactory = null;
        RuntimeException first = null;
        if (transport != null) try { transport.close(); } catch (RuntimeException failure) { first = failure; }
        if (factory != null) try { factory.close(); } catch (RuntimeException failure) {
            if (first == null) first = failure; else first.addSuppressed(failure);
        }
        if (first != null) throw first;
    }

    private void runProbe(GeyserConnection connection) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to run this test.");
            return;
        }
        if (!packReady) {
            connection.sendMessage("The exact TEST5 probe pack is not registered. Check the Geyser startup log and packs directory.");
            return;
        }

        Probe next = new Probe("ia_port_probe_" + UUID.randomUUID().toString().replace("-", ""),
                System.nanoTime() + ARM_WINDOW_NANOS);
        synchronized (probes) {
            if (probes.containsKey(connection)) {
                connection.sendMessage("A TEST5 probe is already armed or active. Run /ia-port-test5-probe clear first.");
                return;
            }
            probes.put(connection, next);
        }

        try {
            connection.sendCommand("summon minecraft:armor_stand ^ ^1 ^2 {NoGravity:1b,Marker:1b,Tags:[\"" + next.tag + "\"]}");
            connection.sendMessage("TEST-ONLY probe armed for 10 seconds. A tagged marker ArmorStand will appear; "
                    + "use /ia-port-test5-probe clear afterwards. Test in a quiet staging area. Cleanup tag: " + next.tag + ".");
        } catch (RuntimeException failure) {
            forget(connection, next);
            logger().error("Could not request the temporary TEST5 probe ArmorStand.", failure);
            connection.sendMessage("Could not summon the probe carrier. Check summon permission and the Java server log.");
        }
    }

    private void clearProbe(GeyserConnection connection) {
        Probe probe;
        synchronized (probes) {
            probe = probes.remove(connection);
        }
        if (probe == null) {
            connection.sendMessage("There is no armed or active TEST5 probe for this connection.");
            return;
        }
        closeProbe(connection, probe, true);
        connection.sendMessage("Closed the TEST5 Geyser route and requested cleanup of its uniquely tagged temporary ArmorStand.");
    }

    private void closeProbe(GeyserConnection connection, Probe probe, boolean removeCarrier) {
        if (probe.route != null) probe.route.close();
        if (removeCarrier) requestCarrierCleanup(connection, probe);
    }

    private void requestCarrierCleanup(GeyserConnection connection, Probe probe) {
        try {
            connection.sendCommand(killCommand(probe.tag));
        } catch (RuntimeException failure) {
            logger().warning("Could not remove the TEST5 probe ArmorStand through the player's connection. "
                    + "If it remains, run /kill @e[type=minecraft:armor_stand,tag=" + probe.tag + "] on the Java server.");
        }
    }

    private void forget(GeyserConnection connection, Probe expected) {
        synchronized (probes) {
            if (probes.get(connection) == expected) probes.remove(connection);
        }
    }

    private static String killCommand(String tag) {
        return "kill @e[type=minecraft:armor_stand,tag=" + tag + "]";
    }

    private static String key(Identifier identifier) {
        return identifier.namespace() + ":" + identifier.path();
    }

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = Files.newInputStream(path)) {
                byte[] buffer = new byte[16_384];
                int read;
                while ((read = input.read(buffer)) >= 0) {
                    if (read > 0) digest.update(buffer, 0, read);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("Java runtime has no SHA-256 provider", impossible);
        }
    }

    private static final class CarrierProbe {
        private final UUID stream, boneUuid, player, world;
        private final int boneJavaId;
        private long sequence;
        private CarrierProbe(UUID stream, UUID boneUuid, int boneJavaId, UUID player, UUID world) {
            this.stream = stream; this.boneUuid = boneUuid; this.boneJavaId = boneJavaId;
            this.player = player; this.world = world;
        }
    }

    private static final class Probe {
        private final String tag;
        private final long deadlineNanos;
        private boolean claimed;
        private volatile R406GeyserBridge.Route route;

        private Probe(String tag, long deadlineNanos) {
            this.tag = tag;
            this.deadlineNanos = deadlineNanos;
        }

        private boolean expired() {
            return !claimed && System.nanoTime() - deadlineNanos >= 0;
        }
    }

    private static final class ProbeContract {
        private final String packFile;
        private final String packUuid;
        private final String packSha256;
        private final long packBytes;
        private final String actorIdentifier;
        private final String actorContext;
        private final String sourceModel;
        private final String sourceSha256;
        private final int defaultRgb;

        private ProbeContract(Properties properties) {
            this.packFile = required(properties, "pack.file");
            this.packUuid = required(properties, "pack.uuid");
            this.packSha256 = required(properties, "pack.sha256");
            this.packBytes = Long.parseLong(required(properties, "pack.bytes"));
            this.actorIdentifier = required(properties, "actor.identifier");
            this.actorContext = required(properties, "actor.context_id");
            this.sourceModel = required(properties, "actor.source_model");
            this.sourceSha256 = required(properties, "actor.source_sha256");
            this.defaultRgb = Integer.parseInt(required(properties, "actor.default_rgb"));
            UUID.fromString(packUuid);
            if (!packFile.matches("[A-Za-z0-9._-]+\\.mcpack") || packBytes <= 0
                    || !packSha256.matches("[0-9a-f]{64}")
                    || !actorContext.matches("[0-9a-f]{32}")
                    || !actorIdentifier.equals("ia_port:me4_" + actorContext)
                    || !sourceSha256.matches("[0-9a-f]{64}")
                    || defaultRgb < 0 || defaultRgb > 0xFFFFFF) {
                throw new IllegalArgumentException("Invalid embedded TEST5 probe contract");
            }
        }

        private static ProbeContract load() {
            try (InputStream stream = Test5ProbeExtension.class.getResourceAsStream("/META-INF/ia-port-test5-probe.properties")) {
                if (stream == null) throw new IOException("Embedded TEST5 probe contract is missing");
                Properties properties = new Properties();
                properties.load(stream);
                return new ProbeContract(properties);
            } catch (IOException | RuntimeException failure) {
                throw new ExceptionInInitializerError(failure);
            }
        }

        private static String required(Properties properties, String key) {
            String value = properties.getProperty(key);
            if (value == null || value.isBlank()) throw new IllegalArgumentException("Missing embedded property " + key);
            return value.trim();
        }
    }
}
