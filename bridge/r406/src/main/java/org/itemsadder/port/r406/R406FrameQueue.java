package org.itemsadder.port.r406;

import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Consumer;

/**
 * Bounded FIFO handoff from ModelEngine callbacks to ONE downstream owner.
 * Never coalesces animation targets or quietly drops a destroy. On overflow,
 * missing sequence or consumer invalidation, the consumer must retire EVERY
 * route belonging to this queue. A new connection/dimension needs a new queue
 * and an explicit resnapshot; reusing a retired queue cannot revive entities.
 * This is an in-process handoff, not a Geyser entity-spawn/packet transport.
 */
public final class R406FrameQueue implements Consumer<RenderSnapshot.Event>, AutoCloseable {
    public enum Result { ACCEPTED, DUPLICATE, RETIRED, FAULTED }
    public enum Fault { CAPACITY, STREAM_BUDGET, SEQUENCE_GAP, AFTER_END, CLOSED }
    public record Batch(List<RenderSnapshot.Event> events, Fault fault) {
        public Batch { events = List.copyOf(events); }
        public boolean retireAll() { return fault != null; }
    }
    private record Cursor(long last, boolean ended) { }

    private final int capacity;
    private final int maxStreams;
    private final Map<UUID, Cursor> cursors = new HashMap<>();
    private final ArrayDeque<RenderSnapshot.Event> pending = new ArrayDeque<>();
    private Fault fault;

    public R406FrameQueue(int capacity, int maxStreams) {
        if (capacity < 1 || capacity > 4096 || maxStreams < 1 || maxStreams > 65536) throw new IllegalArgumentException("Explicit queue budgets required");
        this.capacity = capacity; this.maxStreams = maxStreams;
    }

    public synchronized Result offer(RenderSnapshot.Event event) {
        Objects.requireNonNull(event);
        if (fault != null) return Result.RETIRED;
        Cursor cursor = cursors.get(event.stream());
        if (cursor == null) {
            if (cursors.size() == maxStreams) return fail(Fault.STREAM_BUDGET);
            if (event.sequence() != 0) return fail(Fault.SEQUENCE_GAP);
        } else {
            if (event.sequence() <= cursor.last()) {
                if (event instanceof RenderSnapshot.End && !cursor.ended()) return fail(Fault.SEQUENCE_GAP);
                return Result.DUPLICATE;
            }
            if (cursor.ended()) return fail(Fault.AFTER_END);
            if (cursor.last() == Long.MAX_VALUE || event.sequence() != cursor.last() + 1) return fail(Fault.SEQUENCE_GAP);
        }
        if (pending.size() == capacity) return fail(Fault.CAPACITY);
        pending.addLast(event);
        cursors.put(event.stream(), new Cursor(event.sequence(), event instanceof RenderSnapshot.End));
        return Result.ACCEPTED;
    }

    @Override public void accept(RenderSnapshot.Event event) {
        Result result = offer(event);
        if (result == Result.RETIRED || result == Result.FAULTED) throw new IllegalStateException("Snapshot handoff retired: " + fault());
    }

    private Result fail(Fault reason) {
        fault = reason; pending.clear(); cursors.clear(); return Result.FAULTED;
    }

    /** No external callbacks execute under the queue lock. */
    public synchronized Batch drain() {
        var result = new Batch(List.copyOf(pending), fault); pending.clear(); return result;
    }
    public synchronized int size() { return pending.size(); }
    public synchronized int streamCount() { return cursors.size(); }
    public synchronized Fault fault() { return fault; }
    @Override public synchronized void close() { if (fault == null) fail(Fault.CLOSED); }
}
