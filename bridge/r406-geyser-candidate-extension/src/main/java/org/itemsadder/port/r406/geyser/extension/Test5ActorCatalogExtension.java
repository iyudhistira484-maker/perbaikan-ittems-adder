package org.itemsadder.port.r406.geyser.extension;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import org.geysermc.event.subscribe.Subscribe;
import org.geysermc.geyser.api.command.Command;
import org.geysermc.geyser.api.command.CommandExecutor;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.event.bedrock.SessionDisconnectEvent;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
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
import org.geysermc.geyser.api.util.TriState;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.GeneratedR406Catalog;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.geyser.R406GeyserBridge;

/**
 * Registers the reviewed 1,075-actor TEST5 catalog and serves as an explicit
 * operator-driven catalog preview. This is not an automatic ModelEngine
 * producer, Java item_display translator, item mapping, or full-port claim.
 */
public final class Test5ActorCatalogExtension implements Extension, AutoCloseable {
    private static final String CARRIER = "minecraft:armor_stand";
    private static final String PERMISSION = "ia_port.test5_actor_probe";
    private static final String DEFAULT_CONTEXT = "8afbbeee9a77f19a312ba7e02617c744";
    private static final long ARM_WINDOW_NANOS = 10_000_000_000L;
    private static final int MAX_ROUTES = 4096;
    private static final DisplayPose.Limits LIMITS = new DisplayPose.Limits(128f, 16f);

    private final CatalogContract contract;
    private final R406DisplayCatalog catalog;
    private final List<R406GeyserBridge.ActorSpec> actorSpecs;
    private final Map<String, ActorPreview> actorsByContext;
    private final R406GeyserBridge bridge;
    private final Map<GeyserConnection, Probe> probes = new IdentityHashMap<>();
    private volatile boolean packReady;

    public Test5ActorCatalogExtension() {
        this.contract = CatalogContract.load();
        this.catalog = GeneratedR406Catalog.create();
        this.actorSpecs = R406GeyserBridge.actorsFromCatalog(catalog);
        this.actorsByContext = indexActors(catalog, actorSpecs);
        this.bridge = new R406GeyserBridge(actorSpecs, LIMITS, MAX_ROUTES);
        if (actorSpecs.size() != contract.nativeActors || actorsByContext.size() != contract.nativeActors
                || catalog.entries().size() != contract.graphEntries
                || contract.wholeHolds != R406GeyserBridge.EXPECTED_WHOLE_HOLDS
                || !actorsByContext.containsKey(DEFAULT_CONTEXT)) {
            throw new ExceptionInInitializerError("Embedded TEST5 actor catalog differs from its pinned build contract");
        }
    }

    private static Map<String, ActorPreview> indexActors(R406DisplayCatalog catalog,
                                                          List<R406GeyserBridge.ActorSpec> actorSpecs) {
        var byIdentifier = new java.util.HashMap<String, R406GeyserBridge.ActorSpec>();
        for (var spec : actorSpecs) byIdentifier.put(spec.identifier(), spec);
        var byContext = new java.util.TreeMap<String, ActorPreview>();
        for (R406DisplayCatalog.Entry entry : catalog.entries()) {
            R406DisplayCatalog.Piece piece = entry.piece();
            if (piece == null || !piece.holds().isEmpty()) continue;
            R406GeyserBridge.ActorSpec spec = byIdentifier.get(piece.nativeIdentifier());
            if (spec == null || !spec.contextId().equals(piece.contextId())
                    || !spec.sourceModel().equals(piece.sourceModel())
                    || !spec.sourceSha256().equals(piece.sourceSha256())) {
                throw new IllegalStateException("Generated Geyser actor registration differs from the full CMD catalog");
            }
            ActorPreview preview = new ActorPreview(spec, entry.defaultRgb());
            ActorPreview previous = byContext.putIfAbsent(piece.contextId(), preview);
            if (previous != null && !previous.equals(preview)) {
                throw new IllegalStateException("A TEST5 context has conflicting default color/model metadata");
            }
        }
        if (byContext.size() != R406GeyserBridge.EXPECTED_NATIVE_ACTORS) {
            throw new IllegalStateException("Full actor catalog did not retain exactly 1,075 native-eligible contexts");
        }
        return Map.copyOf(byContext);
    }

    @Subscribe
    public void onDefineEntities(GeyserDefineEntitiesEvent event) {
        bridge.defineEntities(event, CustomEntityDefinition::of);
        logger().info("Registered " + bridge.actorCount() + " reviewed TEST5 actor definitions; 49 source-held actors remain inactive.");
    }

    @Subscribe
    public void onDefineEntityProperties(GeyserDefineEntityPropertiesEvent event) {
        bridge.defineProperties(event);
        logger().info("Registered the 16-property dual-rotation ABI for " + bridge.actorCount()
                + " TEST5 actor types. Total new per-type property declarations: " + (bridge.actorCount() * 16) + ".");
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
                logger().warning("The exact TEST5 actor-candidate pack is missing or has the wrong SHA-256. "
                        + "Install only " + contract.packFile + " in Geyser's packs directory; preview commands stay disabled.");
                return;
            }

            UUID expectedUuid = UUID.fromString(contract.packUuid);
            for (ResourcePack existing : event.resourcePacks()) {
                if (!expectedUuid.equals(existing.uuid())) continue;
                if (existing.codec().size() != contract.packBytes
                        || !HexFormat.of().formatHex(existing.codec().sha256()).equals(contract.packSha256)) {
                    packReady = false;
                    logger().error("A different pack already uses the TEST5 actor-candidate UUID. Remove the old TEST5 pack "
                            + "from Geyser's packs directory; refusing an ambiguous pack stack.");
                    return;
                }
                packReady = true;
                logger().info("Exact TEST5 combined base+actor candidate pack is already registered with Geyser.");
                return;
            }

            event.register(ResourcePack.create(PackCodec.path(packPath)));
            packReady = true;
            logger().info("Registered the exact TEST5 combined base+actor candidate pack from Geyser's packs directory.");
        } catch (IOException | RuntimeException failure) {
            packReady = false;
            logger().error("Could not register the TEST5 actor-candidate pack; actor previews remain disabled.", failure);
        }
    }

    @Subscribe
    public void onRegisterPermissions(GeyserRegisterPermissionsEvent event) {
        event.register(PERMISSION, TriState.NOT_SET);
    }

    @Subscribe
    public void onDefineCommands(GeyserDefineCommandsEvent event) {
        event.register(command("probe", "Preview one eligible TEST5 actor by context ID", (source, command, args) -> runProbe(source, args)));
        event.register(command("list", "Show TEST5 actor-catalog coverage and preview syntax", (source, command, args) -> listActors(source)));
        event.register(command("clear", "Close this connection's temporary TEST5 actor preview", (source, command, args) -> clearProbe(source)));
    }

    @Subscribe
    public void onServerSpawnEntity(ServerSpawnEntityEvent event) {
        if (event == null || event.connection() == null || event.entityType() == null
                || !CARRIER.equals(key(event.entityType().identifier()))) return;

        GeyserConnection connection = event.connection();
        Probe probe;
        boolean expired;
        synchronized (probes) {
            probe = probes.get(connection);
            if (probe == null) return;
            expired = probe.expired();
            if (expired) probes.remove(connection);
            else {
                if (probe.claimed) return;
                probe.claimed = true;
            }
        }
        if (expired) {
            requestCarrierCleanup(connection, probe);
            connection.sendMessage("TEST5 actor preview window expired before a carrier was bound. If cleanup failed, use "
                    + "/kill @e[type=minecraft:armor_stand,tag=" + probe.tag + "].");
            return;
        }

        R406GeyserBridge.Route route = null;
        try {
            DisplayPose initial = new DisplayPose(0,
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    new DisplayPose.Vec3(1f, 1f, 1f),
                    new DisplayPose.Vec3(0f, 0f, 0f),
                    probe.actor.defaultRgb, true);
            route = bridge.declare(connection, event.entityId(), event.uuid(), CARRIER,
                    probe.actor.spec.identifier(), initial);
            probe.route = route;
            if (!bridge.onSpawn(event)) {
                route.close();
                forget(connection, probe);
                requestCarrierCleanup(connection, probe);
                connection.sendMessage("TEST5 actor preview did not bind to this spawn; cleanup was requested. "
                        + "Try again in a quiet staging area and inspect the Geyser log.");
                return;
            }
            connection.sendMessage("TEST5 actor preview accepted by Geyser: " + probe.actor.spec.sourceModel()
                    + " (" + probe.actor.spec.contextId() + "). Check the Bedrock view, then run "
                    + "/ia-port-test5-actors clear. Cleanup tag: " + probe.tag + ".");
        } catch (RuntimeException failure) {
            if (route != null) route.close();
            forget(connection, probe);
            requestCarrierCleanup(connection, probe);
            logger().error("TEST5 actor preview carrier could not be bound; cleanup was requested.", failure);
            connection.sendMessage("TEST5 actor preview failed for " + probe.actor.spec.contextId()
                    + ". Cleanup was requested for tag " + probe.tag + ". Check the Geyser log.");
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
        // Best effort only. A Java-side marker can outlive a network disconnect.
        if (probe != null) requestCarrierCleanup(connection, probe);
    }

    @Subscribe
    public void onShutdown(GeyserShutdownEvent event) {
        close();
    }

    @Override
    public void close() {
        synchronized (probes) {
            probes.clear();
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

    private void runProbe(GeyserConnection connection, String[] args) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to preview TEST5 actors.");
            return;
        }
        if (!packReady || !bridge.ready()) {
            connection.sendMessage("The exact TEST5 actor-candidate pack or catalog is not ready. Check Geyser startup logs.");
            return;
        }
        if (args.length > 1) {
            connection.sendMessage("Usage: /ia-port-test5-actors probe [32-character-context-id]. Run /ia-port-test5-actors list for details.");
            return;
        }
        String context = args.length == 0 ? DEFAULT_CONTEXT : args[0].toLowerCase(java.util.Locale.ROOT);
        if (!context.matches("[0-9a-f]{32}")) {
            connection.sendMessage("Context ID must be 32 lowercase hexadecimal characters. Run /ia-port-test5-actors list.");
            return;
        }
        ActorPreview actor = actorsByContext.get(context);
        if (actor == null) {
            connection.sendMessage("No native-eligible actor exists for that ID; 49 held actors are deliberately excluded. Run /ia-port-test5-actors list.");
            return;
        }

        Probe next = new Probe(actor, "ia_port_actor_probe_" + UUID.randomUUID().toString().replace("-", ""),
                System.nanoTime() + ARM_WINDOW_NANOS);
        synchronized (probes) {
            if (probes.containsKey(connection)) {
                connection.sendMessage("A TEST5 actor preview is already armed or active. Run /ia-port-test5-actors clear first.");
                return;
            }
            probes.put(connection, next);
        }
        try {
            connection.sendCommand("summon minecraft:armor_stand ^ ^1 ^2 {NoGravity:1b,Marker:1b,Tags:[\"" + next.tag + "\"]}");
            connection.sendMessage("TEST5 actor preview armed for 10 seconds: " + actor.spec.sourceModel()
                    + " (" + actor.spec.contextId() + "). A temporary marker ArmorStand will appear. Inspect it in Bedrock, "
                    + "then run /ia-port-test5-actors clear. Test in a quiet staging area. Tag: " + next.tag + ".");
        } catch (RuntimeException failure) {
            forget(connection, next);
            logger().error("Could not request a temporary TEST5 actor-preview ArmorStand.", failure);
            connection.sendMessage("Could not summon preview carrier. Check summon permission and the Java server log.");
        }
    }

    private void listActors(GeyserConnection connection) {
        if (!connection.hasPermission(PERMISSION)) {
            connection.sendMessage("You need the operator-only permission " + PERMISSION + " to inspect the TEST5 actor catalog.");
            return;
        }
        connection.sendMessage("TEST5 candidate catalog: " + actorsByContext.size() + " eligible actors; "
                + contract.wholeHolds + " held source actors are excluded. Preview one with "
                + "/ia-port-test5-actors probe <32-character-context-id>. Default preview: " + DEFAULT_CONTEXT
                + " (modelengine:chest_aqua/button). This is a static resource/route preview, not live ModelEngine rendering.");
        connection.sendMessage("Pack/mapping base assets are included. Actor transforms/animation are identity/static in this preview; full runtime integration remains separate.");
    }

    private void clearProbe(GeyserConnection connection) {
        Probe probe;
        synchronized (probes) {
            probe = probes.remove(connection);
        }
        if (probe == null) {
            connection.sendMessage("There is no armed or active TEST5 actor preview for this connection.");
            return;
        }
        closeProbe(connection, probe);
        connection.sendMessage("Closed the TEST5 actor route and requested cleanup of its uniquely tagged temporary ArmorStand.");
    }

    private void closeProbe(GeyserConnection connection, Probe probe) {
        if (probe.route != null) probe.route.close();
        requestCarrierCleanup(connection, probe);
    }

    private void requestCarrierCleanup(GeyserConnection connection, Probe probe) {
        try {
            connection.sendCommand("kill @e[type=minecraft:armor_stand,tag=" + probe.tag + "]");
        } catch (RuntimeException failure) {
            logger().warning("Could not remove the TEST5 preview ArmorStand. If it remains, run /kill @e[type=minecraft:armor_stand,tag="
                    + probe.tag + "] on the Java server.");
        }
    }

    private void forget(GeyserConnection connection, Probe expected) {
        synchronized (probes) {
            if (probes.get(connection) == expected) probes.remove(connection);
        }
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
                while ((read = input.read(buffer)) >= 0) if (read > 0) digest.update(buffer, 0, read);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("Java runtime has no SHA-256 provider", impossible);
        }
    }

    private record ActorPreview(R406GeyserBridge.ActorSpec spec, int defaultRgb) { }

    private static final class Probe {
        private final ActorPreview actor;
        private final String tag;
        private final long deadlineNanos;
        private boolean claimed;
        private volatile R406GeyserBridge.Route route;

        private Probe(ActorPreview actor, String tag, long deadlineNanos) {
            this.actor = actor;
            this.tag = tag;
            this.deadlineNanos = deadlineNanos;
        }

        private boolean expired() {
            return !claimed && System.nanoTime() - deadlineNanos >= 0;
        }
    }

    private static final class CatalogContract {
        private final String packFile;
        private final String packUuid;
        private final String packSha256;
        private final long packBytes;
        private final int nativeActors;
        private final int wholeHolds;
        private final int graphEntries;

        private CatalogContract(Properties properties) {
            this.packFile = required(properties, "pack.file");
            this.packUuid = required(properties, "pack.uuid");
            this.packSha256 = required(properties, "pack.sha256");
            this.packBytes = Long.parseLong(required(properties, "pack.bytes"));
            this.nativeActors = Integer.parseInt(required(properties, "catalog.native_actors"));
            this.wholeHolds = Integer.parseInt(required(properties, "catalog.whole_holds"));
            this.graphEntries = Integer.parseInt(required(properties, "catalog.graph_entries"));
            UUID.fromString(packUuid);
            if (!packFile.matches("[A-Za-z0-9._-]+\\.mcpack") || packBytes <= 0
                    || !packSha256.matches("[0-9a-f]{64}") || nativeActors != 1075
                    || wholeHolds != 49 || graphEntries != 1135) {
                throw new IllegalArgumentException("Invalid embedded TEST5 full-candidate contract");
            }
        }

        private static CatalogContract load() {
            try (InputStream stream = Test5ActorCatalogExtension.class.getResourceAsStream(
                    "/META-INF/ia-port-test5-actor-candidate.properties")) {
                if (stream == null) throw new IOException("Embedded TEST5 actor-candidate contract is missing");
                Properties properties = new Properties();
                properties.load(stream);
                return new CatalogContract(properties);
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
