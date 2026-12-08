package org.itemsadder.port.r406.geyser;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.R406FrameQueue;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.ViewerLifecycle;

/**
 * Projects complete R4.0.6 frame events into per-viewer, supported-carrier
 * leases. The injected CarrierFactory must create a real Java entity supported
 * by the pinned Geyser translator and register its exact connection/entity
 * route before that carrier's spawn packet is processed. This class never
 * invents IDs, injects packets, or treats an item_display as a supported spawn.
 *
 * Calls to openViewer, disconnect, accept and close must be serialized by the
 * host's downstream owner (normally the Bukkit primary thread). The upstream
 * renderer callback must hand events through R406FrameQueue first. Route.offer
 * can then marshal property writes onto Geyser's connection event loop.
 *
 * Cull states other than NO_CULL retire the current carrier set. A later
 * NO_CULL frame explicitly rebuilds it; movement-only/freeze/re-entry timing
 * is not inferred. Any gap, overflow, carrier failure or invalid target faults
 * the entire transport and closes all leases so no partial model survives.
 */
public final class R406GeyserSnapshotTransport implements AutoCloseable {
    public interface Carrier extends AutoCloseable {
        String actorIdentifier();
        boolean isOpen();
        /** Move the supported Java carrier to this sampled world anchor and accept a complete newer pose. */
        boolean offer(RenderSnapshot.Frame frame, DisplayPose pose);
        @Override void close();
    }

    @FunctionalInterface
    public interface CarrierFactory {
        /**
         * Create a per-viewer route for this bone target. Implementations must
         * bind a supported Java carrier and arrange pre-spawn route declaration.
         */
        Carrier create(GeyserConnection connection, ViewerLifecycle.Desired desired,
                       String boneName, R406DisplayCatalog.Target target);
    }

    public record Hold(UUID stream, UUID viewer, String boneName, List<String> reasons) {
        public Hold {
            Objects.requireNonNull(stream); Objects.requireNonNull(viewer);
            if (boneName == null || boneName.isBlank()) throw new IllegalArgumentException("Bounded bone/hold name required");
            reasons = List.copyOf(reasons);
            if (reasons.isEmpty()) throw new IllegalArgumentException("A hold must explain why it was withheld");
        }
    }

    public record Report(int created, int updated, int closed, int held, int activeCarriers, List<Hold> holds) {
        public Report { holds = List.copyOf(holds); }
    }

    private enum Phase { READY, FAILED, CLOSED }
    private static final class Counts {
        int created, updated, closed;
        final List<Hold> holds = new ArrayList<>();
        Report report(int active) { return new Report(created, updated, closed, holds.size(), active, holds); }
    }

    private final R406DisplayCatalog catalog;
    private final CarrierFactory factory;
    private final ViewerLifecycle lifecycle;
    private final int maxCarriers;
    private final Map<UUID, ViewerLifecycle.Viewer> viewers = new HashMap<>();
    private final Map<ViewerLifecycle.Lease, Map<String, Carrier>> carriers = new IdentityHashMap<>();
    private Phase phase = Phase.READY;
    private RuntimeException failure;
    private int activeCount;

    public R406GeyserSnapshotTransport(R406DisplayCatalog catalog, CarrierFactory factory,
                                       int maxViewers, int maxModelsPerViewer,
                                       int maxStreams, int maxCarriers) {
        this.catalog = Objects.requireNonNull(catalog);
        this.factory = Objects.requireNonNull(factory);
        this.lifecycle = new ViewerLifecycle(maxViewers, maxModelsPerViewer, maxStreams);
        if (maxCarriers < 1 || maxCarriers > 65536) throw new IllegalArgumentException("Explicit carrier budget required");
        this.maxCarriers = maxCarriers;
    }

    /** Reuses an exact current connection/world token; reconnect or world replacement retires the old one first. */
    public synchronized ViewerLifecycle.Viewer openViewer(UUID player, UUID world, GeyserConnection connection) {
        requireReady(); Objects.requireNonNull(connection);
        Objects.requireNonNull(player); Objects.requireNonNull(world);
        if (!player.equals(connection.javaUuid())) throw new IllegalArgumentException("Viewer UUID must match the exact Geyser Java identity");
        for (ViewerLifecycle.Viewer active : viewers.values()) {
            if (active.connection() == connection && !active.player().equals(player)) {
                throw new IllegalArgumentException("One Geyser connection cannot own multiple viewer identities");
            }
        }
        ViewerLifecycle.Viewer previous = viewers.get(player);
        if (previous != null && previous.current() && previous.connection() == connection && previous.world().equals(world)) {
            return previous;
        }
        if (previous != null) {
            Counts counts = new Counts();
            try {
                closeViewer(previous, counts);
                lifecycle.disconnect(previous);
            } catch (RuntimeException problem) {
                throw fail(problem);
            }
        }
        try {
            ViewerLifecycle.Viewer viewer = lifecycle.open(player, world, connection);
            viewers.put(player, viewer);
            return viewer;
        } catch (RuntimeException problem) {
            throw fail(problem);
        }
    }

    /** A stale disconnect token cannot close the player's newer session. */
    public synchronized boolean disconnect(ViewerLifecycle.Viewer viewer) {
        requireReady(); Objects.requireNonNull(viewer);
        if (viewers.get(viewer.player()) != viewer) return false;
        Counts counts = new Counts();
        try {
            closeViewer(viewer, counts);
            boolean removed = lifecycle.disconnect(viewer);
            viewers.remove(viewer.player(), viewer);
            return removed;
        } catch (RuntimeException problem) {
            throw fail(problem);
        }
    }

    /** Disconnect callback lookup uses connection object identity, never a recycled UUID. Must run on the downstream owner. */
    public synchronized boolean disconnectConnection(GeyserConnection connection) {
        requireReady(); Objects.requireNonNull(connection);
        ViewerLifecycle.Viewer match = null;
        for (ViewerLifecycle.Viewer viewer : viewers.values()) {
            if (viewer.connection() == connection) {
                if (match != null) throw new IllegalStateException("Geyser connection identity is aliased by multiple viewers");
                match = viewer;
            }
        }
        return match != null && disconnect(match);
    }

    /** Consume strictly ordered immutable producer events on the serialized downstream owner. */
    public synchronized Report accept(RenderSnapshot.Event event) {
        requireReady(); Objects.requireNonNull(event);
        Counts counts = new Counts();
        try {
            for (ViewerLifecycle.Change change : lifecycle.accept(event)) {
                if (change instanceof ViewerLifecycle.Removed removed) {
                    closeLease(removed.lease(), counts);
                } else {
                    apply((ViewerLifecycle.Desired) change, counts);
                }
            }
            return counts.report(carrierCount());
        } catch (RuntimeException problem) {
            throw fail(problem);
        }
    }

    /** Drain a producer FIFO batch on this same serialized owner; a retired FIFO invalidates all routes. */
    public synchronized List<Report> acceptBatch(R406FrameQueue.Batch batch) {
        requireReady(); Objects.requireNonNull(batch);
        if (batch.retireAll()) {
            throw fail(new IllegalStateException("R4.0.6 producer FIFO retired: " + batch.fault()));
        }
        var reports = new ArrayList<Report>(batch.events().size());
        for (RenderSnapshot.Event event : batch.events()) reports.add(accept(event));
        return List.copyOf(reports);
    }

    private void apply(ViewerLifecycle.Desired desired, Counts counts) {
        ViewerLifecycle.Lease lease = desired.lease();
        if (!desired.current()) return;
        RenderSnapshot.Frame frame = desired.frame();
        if (desired.cull() != RenderSnapshot.Cull.NO_CULL) {
            String reason = desired.cull() == null ? "viewer_starting_without_cull_state"
                    : "viewer_cull_state_not_emulated:" + desired.cull().name();
            counts.holds.add(new Hold(frame.stream(), lease.viewer().player(), "*", List.of(reason)));
            closeLease(lease, counts);
            return;
        }
        if (!(lease.viewer().connection() instanceof GeyserConnection connection)) {
            throw new IllegalStateException("Viewer lease does not contain the exact GeyserConnection object");
        }

        Map<String, RenderSnapshot.Bone> bones = new LinkedHashMap<>(frame.rendered());
        for (var entry : frame.spawning().entrySet()) {
            if (bones.putIfAbsent(entry.getKey(), entry.getValue()) != null) {
                throw new IllegalStateException("Rendered/spawning bone name collision reached transport");
            }
        }
        Map<String, Carrier> current = carriers.computeIfAbsent(lease, ignored -> new HashMap<>());
        for (var entry : bones.entrySet()) {
            String boneName = entry.getKey();
            R406DisplayCatalog.Target target = catalog.targetV1_20_R1(entry.getValue(), frame.sequence());
            Carrier bound = current.get(boneName);
            if (!target.holds().isEmpty()) {
                counts.holds.add(new Hold(frame.stream(), lease.viewer().player(), boneName, target.holds()));
                if (bound != null) closeOne(current, boneName, counts);
                continue;
            }
            if (target.nativeIdentifier() == null || target.pose() == null) {
                throw new IllegalStateException("Unheld target is missing its reviewed actor or complete pose");
            }
            if (bound != null && bound.isOpen()
                    && target.nativeIdentifier().equals(bound.actorIdentifier())) {
                if (!bound.offer(frame, target.pose())) throw new IllegalStateException("Carrier refused a newer complete pose or world anchor");
                counts.updated++;
                continue;
            }
            if (bound != null) closeOne(current, boneName, counts);
            if (carrierCount() >= maxCarriers) throw new IllegalStateException("Global carrier budget exceeded");
            Carrier created = Objects.requireNonNull(factory.create(connection, desired, boneName, target),
                    "Carrier factory returned null");
            if (!created.isOpen() || !target.nativeIdentifier().equals(created.actorIdentifier())) {
                try { created.close(); }
                catch (RuntimeException closeFailure) { /* original contract failure wins */ }
                throw new IllegalStateException("Carrier factory returned a closed or wrong-actor lease");
            }
            current.put(boneName, created);
            activeCount++;
            counts.created++;
        }
        for (String previous : new ArrayList<>(current.keySet())) {
            if (!bones.containsKey(previous)) closeOne(current, previous, counts);
        }
        if (current.isEmpty()) carriers.remove(lease);
    }

    private void closeViewer(ViewerLifecycle.Viewer viewer, Counts counts) {
        for (ViewerLifecycle.Lease lease : new ArrayList<>(carriers.keySet())) {
            if (lease.viewer() == viewer) closeLease(lease, counts);
        }
    }

    private void closeLease(ViewerLifecycle.Lease lease, Counts counts) {
        Map<String, Carrier> existing = carriers.remove(lease);
        if (existing == null) return;
        RuntimeException first = null;
        for (Carrier carrier : existing.values()) {
            try { carrier.close(); }
            catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
            finally { activeCount--; counts.closed++; }
        }
        if (first != null) throw first;
    }

    private void closeOne(Map<String, Carrier> current, String boneName, Counts counts) {
        Carrier carrier = current.remove(boneName);
        if (carrier == null) return;
        try { carrier.close(); }
        finally { activeCount--; counts.closed++; }
    }

    private int carrierCount() { return activeCount; }

    public synchronized int activeCarriers() { return carrierCount(); }
    public synchronized boolean ready() { return phase == Phase.READY; }
    public synchronized RuntimeException failure() { return failure; }

    private void requireReady() {
        if (phase != Phase.READY) throw new IllegalStateException("Snapshot transport is " + phase, failure);
    }

    private IllegalStateException fail(RuntimeException problem) {
        if (phase == Phase.READY) {
            phase = Phase.FAILED;
            failure = problem;
            for (Map<String, Carrier> byBone : new ArrayList<>(carriers.values())) {
                for (Carrier carrier : byBone.values()) {
                    try { carrier.close(); }
                    catch (RuntimeException cleanup) { failure.addSuppressed(cleanup); }
                }
            }
            carriers.clear(); viewers.clear(); activeCount = 0;
            try { lifecycle.close(); }
            catch (RuntimeException cleanup) { failure.addSuppressed(cleanup); }
        }
        return new IllegalStateException("Snapshot transport faulted; all carriers were retired", failure);
    }

    @Override public synchronized void close() {
        if (phase != Phase.READY) return;
        RuntimeException first = null;
        for (Map<String, Carrier> byBone : new ArrayList<>(carriers.values())) {
            for (Carrier carrier : byBone.values()) {
                try { carrier.close(); }
                catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
            }
        }
        carriers.clear(); viewers.clear(); activeCount = 0;
        try { lifecycle.close(); }
        catch (RuntimeException problem) { if (first == null) first = problem; else first.addSuppressed(problem); }
        if (first != null) { phase = Phase.FAILED; failure = first; }
        else phase = Phase.CLOSED;
    }
}
