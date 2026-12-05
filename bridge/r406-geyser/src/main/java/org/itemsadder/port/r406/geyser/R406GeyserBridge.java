package org.itemsadder.port.r406.geyser;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.entity.definition.GeyserEntityDefinition;
import org.geysermc.geyser.api.entity.property.BatchPropertyUpdater;
import org.geysermc.geyser.api.entity.type.GeyserEntity;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.util.Identifier;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.display.DisplayProperties;
import org.itemsadder.port.r406.R406DisplayCatalog;

/**
 * Public Geyser-API entity registration and per-connection property transport
 * for the separate TEST5 me4 actor ABI. This does NOT make an unsupported Java
 * item_display spawnable: a caller must provide an actual, already-supported
 * Java carrier entity and its real Java ID/UUID for each Geyser connection.
 * No fake IDs, packet injection, server entity creation, reflection, or NMS.
 *
 * Definitions/properties are startup events. Routes are declared before the
 * supported carrier's spawn event, and callers close them on carrier removal,
 * dimension teardown, disconnect, producer retirement, or any upstream fault.
 * Normal target updates are passed in FIFO order by the caller's bounded queue.
 */
public final class R406GeyserBridge implements AutoCloseable {
    public static final int PROPERTY_COUNT = DisplayProperties.COUNT;
    public static final int EXPECTED_NATIVE_ACTORS = 1075;
    public static final int EXPECTED_WHOLE_HOLDS = 49;

    @FunctionalInterface
    public interface DefinitionFactory {
        CustomEntityDefinition create(Identifier identifier);
    }

    /** Exact static pack binding and provenance for one whole actor. */
    public record ActorSpec(String identifier, String contextId, String sourceModel, String sourceSha256) {
        public ActorSpec {
            Objects.requireNonNull(identifier); Objects.requireNonNull(contextId);
            Objects.requireNonNull(sourceModel); Objects.requireNonNull(sourceSha256);
            if (!identifier.equals("ia_port:me4_" + contextId) || !contextId.matches("[0-9a-f]{32}")
                    || !sourceModel.startsWith("modelengine:") || !sourceModel.matches("[a-z0-9_.-]+:[a-z0-9_./-]+")
                    || !sourceSha256.matches("[0-9a-f]{64}")) {
                throw new IllegalArgumentException("Actor spec must match the pinned me4 context and source bytes");
            }
        }
    }

    private enum Phase { NEW, ENTITIES, READY, FAILED, CLOSED }
    private record Registered(ActorSpec spec, CustomEntityDefinition definition, DisplayProperties properties) { }

    /** Geyser connection identity is deliberate; equals() is not a session key. */
    private static final class RouteKey {
        private final GeyserConnection connection;
        private final int javaId;
        private final UUID uuid;
        RouteKey(GeyserConnection connection, int javaId, UUID uuid) {
            this.connection = Objects.requireNonNull(connection); this.javaId = javaId; this.uuid = Objects.requireNonNull(uuid);
        }
        @Override public boolean equals(Object other) {
            return other instanceof RouteKey key && connection == key.connection && javaId == key.javaId && uuid.equals(key.uuid);
        }
        @Override public int hashCode() {
            return 31 * (31 * System.identityHashCode(connection) + javaId) + uuid.hashCode();
        }
    }

    private final List<ActorSpec> actors;
    private final Map<String, ActorSpec> actorsById;
    private final DisplayPose.Limits limits;
    private final int maxRoutes;
    private final Map<String, Registered> registered = new HashMap<>();
    private final Map<RouteKey, Route> routes = new ConcurrentHashMap<>();
    private Phase phase = Phase.NEW;

    public R406GeyserBridge(List<ActorSpec> actors, DisplayPose.Limits limits, int maxRoutes) {
        if (actors == null || actors.isEmpty() || actors.size() > 4096 || maxRoutes < 1 || maxRoutes > 65536) {
            throw new IllegalArgumentException("Explicit bounded actor catalog and route budget required");
        }
        this.actors = List.copyOf(actors); this.limits = Objects.requireNonNull(limits); this.maxRoutes = maxRoutes;
        Map<String, ActorSpec> byId = new HashMap<>(); Set<String> contexts = new HashSet<>();
        for (ActorSpec actor : actors) {
            Objects.requireNonNull(actor);
            if (byId.putIfAbsent(actor.identifier(), actor) != null || !contexts.add(actor.contextId())) {
                throw new IllegalArgumentException("Duplicate native actor identity");
            }
        }
        this.actorsById = Map.copyOf(byId);
    }

    /** Derive only exact, native-eligible leaf identities from the complete graph. */
    public static List<ActorSpec> actorsFromCatalog(R406DisplayCatalog catalog) {
        Objects.requireNonNull(catalog);
        Map<String, R406DisplayCatalog.Piece> pieces = new HashMap<>();
        int holds = 0;
        for (R406DisplayCatalog.Entry entry : catalog.entries()) {
            R406DisplayCatalog.Piece piece = entry.piece();
            if (piece == null) continue;
            R406DisplayCatalog.Piece previous = pieces.putIfAbsent(piece.contextId(), piece);
            if (previous != null && !previous.equals(piece)) throw new IllegalArgumentException("Conflicting piece identity in complete graph");
        }
        var result = new ArrayList<ActorSpec>();
        for (R406DisplayCatalog.Piece piece : pieces.values()) {
            if (!piece.holds().isEmpty()) { holds++; continue; }
            if (piece.nativeIdentifier() == null) throw new IllegalArgumentException("Eligible actor has no native identifier");
            result.add(new ActorSpec(piece.nativeIdentifier(), piece.contextId(), piece.sourceModel(), piece.sourceSha256()));
        }
        if (pieces.size() != EXPECTED_NATIVE_ACTORS + EXPECTED_WHOLE_HOLDS
                || result.size() != EXPECTED_NATIVE_ACTORS || holds != EXPECTED_WHOLE_HOLDS) {
            throw new IllegalArgumentException("Complete TEST5 graph must retain 1,075 actors and all 49 whole holds");
        }
        result.sort(java.util.Comparator.comparing(ActorSpec::identifier));
        return List.copyOf(result);
    }

    /**
     * Register all 1,075 custom Bedrock actor definitions in the Geyser startup
     * event. All collisions are checked before the first event mutation.
     */
    public synchronized void defineEntities(GeyserDefineEntitiesEvent event, DefinitionFactory factory) {
        require(Phase.NEW); Objects.requireNonNull(event); Objects.requireNonNull(factory);
        try {
            Set<String> existing = new HashSet<>();
            for (GeyserEntityDefinition definition : event.entities()) {
                if (definition == null || definition.identifier() == null) throw new IllegalStateException("Invalid existing Geyser definition");
                existing.add(key(definition.identifier()));
            }
            for (ActorSpec actor : actors) if (existing.contains(actor.identifier())) {
                throw new IllegalStateException("Bedrock actor identifier already owned: " + actor.identifier());
            }
            Map<String, Registered> prepared = new HashMap<>();
            for (ActorSpec actor : actors) {
                Identifier identifier = identifier(actor.identifier());
                CustomEntityDefinition definition = Objects.requireNonNull(factory.create(identifier));
                if (!actor.identifier().equals(key(definition.identifier())) || definition.vanilla() || definition.registered()) {
                    throw new IllegalStateException("Custom entity factory returned an invalid/pre-registered definition");
                }
                prepared.put(actor.identifier(), new Registered(actor, definition, null));
            }
            for (ActorSpec actor : actors) event.register(prepared.get(actor.identifier()).definition());
            for (ActorSpec actor : actors) {
                if (!prepared.get(actor.identifier()).definition().registered()) {
                    throw new IllegalStateException("Geyser did not mark a registered custom definition");
                }
            }
            registered.putAll(prepared); phase = Phase.ENTITIES;
        } catch (RuntimeException failure) {
            phase = Phase.FAILED;
            throw failure;
        }
    }

    /** Preflight the full 16-property catalog before making the first mutation. */
    public synchronized void defineProperties(GeyserDefineEntityPropertiesEvent event) {
        require(Phase.ENTITIES); Objects.requireNonNull(event);
        try {
            for (ActorSpec actor : actors) {
                Registered item = registered.get(actor.identifier());
                DisplayProperties.preflight(event, item.definition().identifier());
            }
            for (ActorSpec actor : actors) {
                Registered item = registered.get(actor.identifier());
                DisplayProperties properties = DisplayProperties.register(event, item.definition().identifier(), limits);
                registered.put(actor.identifier(), new Registered(actor, item.definition(), properties));
            }
            phase = Phase.READY;
        } catch (RuntimeException failure) {
            phase = Phase.FAILED;
            throw failure;
        }
    }

    /**
     * Declare a route before a real, supported Java carrier is spawned for this
     * connection. The API event cannot create a Java entity or synthesize an ID.
     */
    public synchronized Route declare(GeyserConnection connection, int javaId, UUID uuid,
                                      String javaCarrierIdentifier, String actorIdentifier,
                                      DisplayPose initial) {
        require(Phase.READY); Objects.requireNonNull(connection); Objects.requireNonNull(uuid);
        identifier(javaCarrierIdentifier); Objects.requireNonNull(initial); limits.validate(initial);
        if (javaId < 0) throw new IllegalArgumentException("Java entity ID must be nonnegative");
        if (unsupportedJavaDisplay(javaCarrierIdentifier)) {
            throw new IllegalArgumentException("Pinned Geyser has no Java spawn translator for this display type");
        }
        Registered actor = registered.get(actorIdentifier);
        if (actor == null || !actor.definition().registered() || actor.properties() == null) {
            throw new IllegalArgumentException("Unknown/unregistered native actor");
        }
        RouteKey key = new RouteKey(connection, javaId, uuid);
        if (routes.containsKey(key)) throw new IllegalStateException("Route already declared for this connection/entity incarnation");
        if (routes.size() >= maxRoutes) throw new IllegalStateException("Route budget exceeded");
        Route route = new Route(key, actor, javaCarrierIdentifier, initial);
        routes.put(key, route); return route;
    }

    /** Only replaces a supported Java entity's default definition, never unrelated custom spawns. */
    public synchronized boolean onSpawn(ServerSpawnEntityEvent event) {
        if (phase != Phase.READY || event == null || event.isCancelled() || event.definition() == null
                || event.connection() == null || event.entityType() == null || event.uuid() == null) return false;
        Route route = routes.get(new RouteKey(event.connection(), event.entityId(), event.uuid()));
        if (route == null || !route.javaCarrierIdentifier.equals(key(event.entityType().identifier()))) return false;
        GeyserEntityDefinition original = event.entityType().defaultBedrockDefinition();
        if (original == null || !key(original.identifier()).equals(key(event.definition().identifier()))) return false;
        if (!route.claim()) return false;
        try {
            event.definition(route.actor.definition());
            event.preSpawnConsumer(route::bind);
            return true;
        } catch (RuntimeException failure) {
            route.close();
            throw failure;
        }
    }

    /** The producer must close each route when the actual carrier is destroyed. */
    public synchronized boolean closeCarrier(GeyserConnection connection, int javaId, UUID uuid) {
        Route route = routes.get(new RouteKey(connection, javaId, uuid));
        if (route == null) return false;
        route.close(); return true;
    }

    /** Call with the exact connection object from SessionDisconnectEvent. */
    public synchronized void closeViewer(GeyserConnection connection) {
        for (Route route : new ArrayList<>(routes.values())) if (route.key.connection == connection) route.close();
    }

    public synchronized int routeCount() { return routes.size(); }
    public synchronized int actorCount() { return actorsById.size(); }
    public synchronized boolean ready() { return phase == Phase.READY; }

    @Override public synchronized void close() {
        for (Route route : new ArrayList<>(routes.values())) route.close();
        registered.clear(); phase = Phase.CLOSED;
    }

    private void remove(Route route) { routes.remove(route.key, route); }
    private void require(Phase expected) {
        if (phase != expected) throw new IllegalStateException("Geyser bridge lifecycle is " + phase + ", required " + expected);
    }

    public final class Route implements AutoCloseable {
        private final RouteKey key;
        private final Registered actor;
        private final String javaCarrierIdentifier;
        private DisplayPose latest;
        private boolean open = true;
        private boolean claimed;
        private GeyserEntity bound;
        private long lastApplied = -1;

        private Route(RouteKey key, Registered actor, String javaCarrierIdentifier, DisplayPose initial) {
            this.key = key; this.actor = actor; this.javaCarrierIdentifier = javaCarrierIdentifier; this.latest = initial;
        }

        private synchronized boolean claim() {
            if (!open || claimed) return false;
            claimed = true; return true;
        }

        private void bind(GeyserEntity entity) {
            Objects.requireNonNull(entity);
            RuntimeException failure = null;
            synchronized (this) {
                if (!open || bound != null || entity.javaId() != key.javaId || !key.uuid.equals(entity.uuid())
                        || !actor.spec().identifier().equals(key(entity.definition().identifier()))) return;
                bound = entity;
                try {
                    apply(entity, latest, true);
                } catch (RuntimeException problem) {
                    bound = null; open = false; failure = problem;
                }
            }
            if (failure != null) { remove(this); throw failure; }
        }

        /** Complete, monotonically versioned snapshots only. No clamping. */
        public boolean offer(DisplayPose next) {
            Objects.requireNonNull(next); limits.validate(next);
            RuntimeException failure = null;
            synchronized (this) {
                if (!open || next.revision() <= latest.revision()) return false;
                latest = next;
                if (bound != null) {
                    try { apply(bound, next, false); }
                    catch (RuntimeException problem) { open = false; bound = null; failure = problem; }
                }
            }
            if (failure != null) { remove(this); throw failure; }
            return true;
        }

        /**
         * Geyser's pinned public implementation marshals this API callback to
         * its session event loop. The exact captured pose is applied per FIFO
         * callback; it is not replaced by a newer target. Lease/bound identity
         * are checked again inside that loop before any property is updated.
         */
        private void apply(GeyserEntity entity, DisplayPose pose, boolean immediate) {
            entity.updatePropertiesBatched((BatchPropertyUpdater updater) -> {
                RuntimeException failure = null;
                synchronized (Route.this) {
                    if (!open || bound != entity || pose.revision() <= lastApplied) return;
                    try {
                        actor.properties().apply(updater, pose);
                        lastApplied = pose.revision();
                    } catch (RuntimeException problem) {
                        open = false; bound = null; failure = problem;
                    }
                }
                // Route table is concurrent so an event-loop callback can retire
                // itself without lock inversion against disconnect teardown.
                if (failure != null) { remove(Route.this); throw failure; }
            }, immediate);
        }

        public synchronized boolean isOpen() { return open; }
        public synchronized boolean isBound() { return open && bound != null; }
        public int javaId() { return key.javaId; }
        public UUID uuid() { return key.uuid; }
        public String actorIdentifier() { return actor.spec().identifier(); }

        @Override public void close() {
            synchronized (R406GeyserBridge.this) {
                synchronized (this) {
                    if (!open && bound == null) { routes.remove(key, this); return; }
                    open = false; bound = null; routes.remove(key, this);
                }
            }
        }
    }

    private static boolean unsupportedJavaDisplay(String identifier) {
        return identifier.equals("minecraft:item_display") || identifier.equals("minecraft:block_display")
                || identifier.equals("minecraft:marker");
    }

    private static String key(Identifier identifier) {
        return Objects.requireNonNull(identifier).namespace() + ":" + identifier.path();
    }

    private static Identifier identifier(String text) {
        if (text == null || !text.matches("[a-z0-9_.-]+:[a-z0-9_./-]+")) throw new IllegalArgumentException("Invalid resource identifier");
        return Identifier.of(text);
    }
}
