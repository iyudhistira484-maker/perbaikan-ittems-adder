package org.itemsadder.port.runtime;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.entity.type.GeyserEntity;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;

/**
 * Public-API-only in-process pose sink for Geyser-Spigot. Not a ModelEngine
 * producer or an installable plugin: no reflection into Geyser internals,
 * guessed entity IDs, packet injection, plugin-message handler or bootstrap.
 *
 * The owner must wire lifecycle/spawn/disconnect events and provide verified
 * actor-local poses BEFORE spawn. Each independently tinted/transformed actor
 * needs its own verified native entity/controller/mesh. The existing 312 full
 * rigs are NOT automatically split or routed by this class.
 */
public final class PoseBridge implements AutoCloseable {
    public record ActorType(String bedrockIdentifier, String javaIdentifier, PoseProperties.Limits limits) {
        public ActorType {
            identifier(bedrockIdentifier); identifier(javaIdentifier);
            if (bedrockIdentifier.startsWith("minecraft:")) {
                throw new IllegalArgumentException("Custom actor must not replace a vanilla definition");
            }
            Objects.requireNonNull(limits);
        }
        private static void identifier(String value) {
            if (value == null || !value.matches("[a-z0-9_.-]+:[a-z0-9_./-]+")) {
                throw new IllegalArgumentException("Invalid actor identifier");
            }
        }
    }

    private enum Phase { NEW, DEFINED, READY, FAILED, CLOSED }
    private record Registered(ActorType type, CustomEntityDefinition definition, PoseProperties properties) { }
    private record Key(GeyserConnection connection, int javaId, UUID entityUuid) {
        @Override public boolean equals(Object object) {
            return object instanceof Key key && connection == key.connection && javaId == key.javaId && entityUuid.equals(key.entityUuid);
        }
        @Override public int hashCode() {
            return 31 * (31 * System.identityHashCode(connection) + javaId) + entityUuid.hashCode();
        }
    }

    private final List<ActorType> types;
    private final int maxRoutes;
    private final Map<String, Registered> registered = new LinkedHashMap<>();
    private final Map<Key, Route> routes = new LinkedHashMap<>();
    private Phase phase = Phase.NEW;

    public PoseBridge(List<ActorType> types, int maxRoutes) {
        if (types == null || types.isEmpty() || types.size() > 4096 || maxRoutes < 1 || maxRoutes > 65536) {
            throw new IllegalArgumentException("Explicit bounded actor catalog and route budget required");
        }
        this.types = List.copyOf(types);
        this.maxRoutes = maxRoutes;
        if (types.stream().map(ActorType::bedrockIdentifier).distinct().count() != types.size()) {
            throw new IllegalArgumentException("Duplicate native actor identifiers");
        }
    }

    public synchronized void defineEntities(GeyserDefineEntitiesEvent event) {
        require(Phase.NEW);
        for (var existing : event.entities()) {
            if (types.stream().anyMatch(t -> t.bedrockIdentifier().equals(PoseProperties.key(existing.identifier())))) {
                throw new IllegalStateException("Actor identifier already registered by another owner");
            }
        }
        try {
            for (ActorType type : types) {
                CustomEntityDefinition definition = CustomEntityDefinition.of(type.bedrockIdentifier());
                event.register(definition);
                registered.put(type.bedrockIdentifier(), new Registered(type, definition, null));
            }
            phase = Phase.DEFINED;
        } catch (RuntimeException failure) {
            phase = Phase.FAILED;
            throw failure;
        }
    }

    public synchronized void defineProperties(GeyserDefineEntityPropertiesEvent event) {
        require(Phase.DEFINED);
        // Preflight the ENTIRE catalog before making any property mutations.
        for (Registered entry : registered.values()) {
            PoseProperties.preflight(event, entry.definition().identifier());
        }
        try {
            for (var item : new ArrayList<>(registered.entrySet())) {
                Registered entry = item.getValue();
                var properties = PoseProperties.register(event, entry.definition().identifier(), entry.type().limits());
                registered.put(item.getKey(), new Registered(entry.type(), entry.definition(), properties));
            }
            phase = Phase.READY;
        } catch (RuntimeException failure) {
            phase = Phase.FAILED;
            throw failure;
        }
    }

    /**
     * Announce one server-known actor before its spawn event. Exact connection
     * identity + Java ID + UUID prevents cross-viewer state and ID-reuse leaks.
     * No catalog selection by a similar bone/model/texture name is performed.
     */
    public synchronized Route declare(GeyserConnection viewer, int javaId, UUID entityUuid,
                                       String bedrockIdentifier, PoseFrame initial) {
        require(Phase.READY);
        Objects.requireNonNull(viewer); Objects.requireNonNull(entityUuid);
        if (javaId < 0) throw new IllegalArgumentException("Java entity ID must be nonnegative");
        Registered entry = registered.get(bedrockIdentifier);
        if (entry == null || !entry.definition().registered()) throw new IllegalArgumentException("Unknown/unregistered native actor");
        entry.properties().validate(initial);
        Key key = new Key(viewer, javaId, entityUuid);
        if (routes.containsKey(key)) throw new IllegalStateException("Route already announced");
        if (routes.size() >= maxRoutes) throw new IllegalStateException("Route budget exceeded");
        Route route = new Route(key, entry, initial);
        routes.put(key, route);
        return route;
    }

    /** Returns false without modifying unrelated, cancelled, or conflicting spawns. */
    public synchronized boolean onSpawn(ServerSpawnEntityEvent event) {
        if (phase != Phase.READY || event.isCancelled() || event.definition() == null) return false;
        Route route = routes.get(new Key(event.connection(), event.entityId(), event.uuid()));
        if (route == null || !route.entry.type().javaIdentifier().equals(PoseProperties.key(event.entityType().identifier()))) return false;
        var original = event.entityType().defaultBedrockDefinition();
        if (original == null || !PoseProperties.key(original.identifier()).equals(PoseProperties.key(event.definition().identifier()))) return false;
        if (!route.claim()) return false;
        event.definition(route.entry.definition());
        event.preSpawnConsumer(route::bind);
        return true;
    }

    /** Invoke on viewer disconnect/dimension teardown, not just on Java-ID reuse. */
    public synchronized void closeViewer(GeyserConnection connection) {
        for (Route route : new ArrayList<>(routes.values())) {
            if (route.key.connection() == connection) route.close();
        }
    }

    public synchronized int routeCount() { return routes.size(); }

    @Override public synchronized void close() {
        for (Route route : new ArrayList<>(routes.values())) route.close();
        phase = Phase.CLOSED;
    }

    private void require(Phase required) {
        if (phase != required) throw new IllegalStateException("Bridge lifecycle is " + phase + ", required " + required);
    }

    public final class Route implements AutoCloseable {
        private final Key key;
        private final Registered entry;
        private PoseFrame latest;
        private boolean open = true;
        private boolean claimed;
        private GeyserEntity bound;
        private long lastApplied = -1;

        private Route(Key key, Registered entry, PoseFrame initial) {
            this.key = key; this.entry = entry; this.latest = initial;
        }
        private synchronized boolean claim() {
            if (!open || claimed) return false;
            claimed = true;
            return true;
        }
        public synchronized boolean isBound() { return open && bound != null; }

        private void bind(GeyserEntity entity) {
            synchronized (this) {
                if (!open || bound != null) return;
                if (entity.javaId() != key.javaId() || !key.entityUuid().equals(entity.uuid())
                        || !entry.type().bedrockIdentifier().equals(PoseProperties.key(entity.definition().identifier()))) return;
                bound = entity;
            }
            enqueue(entity);
        }

        /**
         * Complete snapshots only. Out-of-order/duplicate revisions return
         * false; malformed snapshots throw BEFORE replacing the good state.
         * This may be called by a backend producer thread.
         */
        public boolean offer(PoseFrame next) {
            entry.properties().validate(next);
            GeyserEntity target;
            synchronized (this) {
                if (!open || next.revision() <= latest.revision()) return false;
                latest = next;
                target = bound;
            }
            if (target != null) enqueue(target);
            return true;
        }

        private void enqueue(GeyserEntity target) {
            // The pinned Geyser public implementation marshals this callback
            // onto its session event loop. Re-read the current snapshot there
            // so a queued older update cannot win over a newer pose or close.
            target.updatePropertiesBatched(updater -> {
                synchronized (Route.this) {
                    if (!open || bound != target || latest.revision() <= lastApplied) return;
                    entry.properties().apply(updater, latest);
                    lastApplied = latest.revision();
                }
            }, false);
        }

        /** Stops updates. Entity despawn remains the Java producer's job. */
        @Override public void close() {
            // Keep lock order bridge -> route, matching spawn/disconnect.
            synchronized (PoseBridge.this) {
                synchronized (this) {
                    open = false;
                    bound = null;
                    routes.remove(key, this);
                }
            }
        }
    }
}
