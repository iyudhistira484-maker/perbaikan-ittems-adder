package org.itemsadder.port.r406;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

/**
 * Connection/world-scoped route planning for immutable snapshots. No player
 * objects, Bukkit calls, guessed fake entity IDs or packet emission. Consumers
 * must key native instances by Lease OBJECT IDENTITY, not by UUID/Java ID alone,
 * and marshal the plan to that connection's own event loop.
 *
 * A Desired message retains raw cull/start state. It does not claim to emulate
 * Java's movement-only/culled/force-update or interpolation behavior. Invalidate
 * this ledger if its upstream R406FrameQueue reports retireAll().
 */
public final class ViewerLifecycle implements AutoCloseable {
    public enum Removal { NOT_TRACKED, STOP_TRACKING, WORLD_CHANGED, RENDERER_ENDED }
    public sealed interface Change permits Desired, Removed { Lease lease(); }
    public record Desired(Lease lease, RenderSnapshot.Frame frame, RenderSnapshot.Cull cull,
                          boolean starting, boolean initial) implements Change {
        public Desired { Objects.requireNonNull(lease); Objects.requireNonNull(frame); }
        /** Test again on the connection's event loop, not just when queued. */
        public boolean current() { return lease.current(); }
    }
    public record Removed(Lease lease, Removal reason) implements Change {
        public Removed { Objects.requireNonNull(lease); Objects.requireNonNull(reason); }
        // A removal targets the OLD lease even after a new same-stream route
        // exists. Do not test lease.current() before cleaning up that old key.
        public boolean connectionCurrent() { return lease.viewer().current(); }
    }

    public static final class Viewer {
        private final UUID player, world;
        private final Object connection;
        private volatile boolean current = true;
        private final Map<UUID, Lease> routes = new HashMap<>();
        private Viewer(UUID player, UUID world, Object connection) {
            this.player = player; this.world = world; this.connection = connection;
        }
        public UUID player() { return player; }
        public UUID world() { return world; }
        public Object connection() { return connection; }
        public boolean current() { return current; }
    }
    public static final class Lease {
        private final Viewer viewer;
        private final UUID stream;
        private volatile boolean current = true;
        private Lease(Viewer viewer, UUID stream) { this.viewer = viewer; this.stream = stream; }
        public Viewer viewer() { return viewer; }
        public UUID stream() { return stream; }
        public boolean current() { return current && viewer.current(); }
    }
    private record Cursor(long sequence, boolean ended) { }
    private final int maxViewers, maxRoutes, maxStreams;
    private final Map<UUID, Viewer> viewers = new HashMap<>();
    private final Map<UUID, Cursor> streams = new HashMap<>();
    private int routes;
    private boolean closed;

    public ViewerLifecycle(int maxViewers, int maxRoutes, int maxStreams) {
        if (maxViewers < 1 || maxViewers > 4096 || maxRoutes < 1 || maxRoutes > 65536 || maxStreams < 1 || maxStreams > 65536) {
            throw new IllegalArgumentException("Explicit lifecycle budgets required");
        }
        this.maxViewers = maxViewers; this.maxRoutes = maxRoutes; this.maxStreams = maxStreams;
    }

    /** Also use for dimension change. Never recycle an old Viewer token. */
    public synchronized Viewer open(UUID player, UUID world, Object connection) {
        requireOpen(); Objects.requireNonNull(player); Objects.requireNonNull(world); Objects.requireNonNull(connection);
        Viewer previous = viewers.get(player);
        if (previous == null && viewers.size() == maxViewers) throw new IllegalStateException("Viewer budget exceeded");
        if (previous != null) disconnect(previous);
        Viewer viewer = new Viewer(player, world, connection); viewers.put(player, viewer); return viewer;
    }

    /** An old disconnect callback cannot close the player's newer connection. */
    public synchronized boolean disconnect(Viewer viewer) {
        Objects.requireNonNull(viewer);
        if (viewers.get(viewer.player()) != viewer) return false;
        viewers.remove(viewer.player()); viewer.current = false;
        for (Lease lease : viewer.routes.values()) lease.current = false;
        routes -= viewer.routes.size(); viewer.routes.clear(); return true;
    }

    /** Consume the upstream FIFO in order. Stale/duplicate events return no changes. */
    public synchronized List<Change> accept(RenderSnapshot.Event event) {
        requireOpen(); Objects.requireNonNull(event);
        Cursor cursor = streams.get(event.stream());
        if (cursor != null) {
            if (event.sequence() <= cursor.sequence()) {
                if (event instanceof RenderSnapshot.End && !cursor.ended()) throw new IllegalStateException("Conflicting terminal sequence; invalidate the ledger");
                return List.of();
            }
            if (cursor.ended()) throw new IllegalStateException("Retired producer incarnation cannot revive");
            if (cursor.sequence() == Long.MAX_VALUE || event.sequence() != cursor.sequence() + 1) throw new IllegalStateException("Missing lifecycle event; invalidate the ledger");
        } else if (streams.size() == maxStreams) throw new IllegalStateException("Stream ledger budget exceeded");

        if (event instanceof RenderSnapshot.Frame frame) {
            int projected = routes;
            for (Viewer viewer : viewers.values()) {
                boolean had = viewer.routes.containsKey(frame.stream()), wants = wants(viewer, frame);
                if (had && !wants) projected--; else if (!had && wants) projected++;
            }
            if (projected > maxRoutes) throw new IllegalStateException("Route budget exceeded; no partial viewer plan");
        }
        // All budget checks precede every state change, including sequence.
        streams.put(event.stream(), new Cursor(event.sequence(), event instanceof RenderSnapshot.End));
        var changes = new ArrayList<Change>();
        for (Viewer viewer : viewers.values()) {
            Lease lease = viewer.routes.get(event.stream());
            if (event instanceof RenderSnapshot.End) {
                if (lease != null) remove(viewer, lease, Removal.RENDERER_ENDED, changes);
            } else {
                var frame = (RenderSnapshot.Frame) event;
                if (!wants(viewer, frame)) {
                    if (lease != null) remove(viewer, lease,
                            !viewer.world().equals(frame.world()) ? Removal.WORLD_CHANGED :
                                    frame.audience().stopping().contains(viewer.player()) ? Removal.STOP_TRACKING : Removal.NOT_TRACKED, changes);
                    continue;
                }
                boolean initial = lease == null;
                if (initial) {
                    lease = new Lease(viewer, event.stream()); viewer.routes.put(event.stream(), lease); routes++;
                }
                changes.add(new Desired(lease, frame, frame.audience().tracking().get(viewer.player()),
                        frame.audience().starting().contains(viewer.player()), initial));
            }
        }
        return List.copyOf(changes);
    }

    private static boolean wants(Viewer viewer, RenderSnapshot.Frame frame) {
        var audience = frame.audience();
        return viewer.world().equals(frame.world()) && !audience.stopping().contains(viewer.player())
                && (audience.tracking().containsKey(viewer.player()) || audience.starting().contains(viewer.player()));
    }
    private void remove(Viewer viewer, Lease lease, Removal reason, List<Change> changes) {
        viewer.routes.remove(lease.stream()); lease.current = false; routes--; changes.add(new Removed(lease, reason));
    }
    public synchronized int routeCount() { return routes; }
    public synchronized int viewerCount() { return viewers.size(); }
    private void requireOpen() { if (closed) throw new IllegalStateException("Lifecycle retired; create a new ledger and resnapshot"); }
    @Override public synchronized void close() {
        for (Viewer viewer : new ArrayList<>(viewers.values())) disconnect(viewer);
        streams.clear(); closed = true;
    }
}
