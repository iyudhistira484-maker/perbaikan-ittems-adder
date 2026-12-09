package org.itemsadder.port.r406;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.itemsadder.port.display.DisplayPose;

/**
 * Immutable, API-object-free messages copied at the R4.0.6 parser boundary.
 * These are authoritative TARGETS, not sampled Java-client interpolation.
 * In particular step is a Boolean flag, NOT an interpolation duration.
 */
public final class RenderSnapshot {
    private RenderSnapshot() { }

    public sealed interface Event permits Frame, End {
        UUID stream();
        long sequence();
    }

    public enum EndReason { DESTROYED, DETACHED, CAPTURE_FAILED, JAVA_PARSER_FAILED, SINK_FAILED, OVERLAPPING_CALLBACK }
    public enum Cull { NO_CULL, MOVEMENT_ONLY, CULLED }

    /** stream is a producer incarnation, never a reused Java entity ID. */
    public record End(UUID stream, long sequence, EndReason reason) implements Event {
        public End { key(stream, sequence); Objects.requireNonNull(reason); }
    }

    public record EntityKey(int javaId, UUID uuid) {
        public EntityKey {
            if (javaId < 0) throw new IllegalArgumentException("Negative source entity ID");
            Objects.requireNonNull(uuid);
        }
    }

    /** Values needed by the legacy 1.20.1 item selector, not all item metadata. */
    public record Item(String material, int amount, Integer customModelData, Integer dyedRgb, boolean enchanted) {
        public Item {
            identifier(material);
            if (dyedRgb != null && (dyedRgb < 0 || dyedRgb > 0xFFFFFF)) throw new IllegalArgumentException("Invalid full RGB");
        }
        public boolean empty() { return amount <= 0 || material.equals("minecraft:air") || material.equals("minecraft:cave_air") || material.equals("minecraft:void_air"); }
    }

    /** Preserve dirty information without calling ifDirty(), poll*() or clearDirty(). */
    public record Tracked<T>(T value, boolean dirty) {
        public Tracked { Objects.requireNonNull(value); }
    }

    public record Bone(String name, EntityKey entity,
                       Tracked<DisplayPose.Vec3> position, Tracked<DisplayPose.Quaternion> left,
                       Tracked<DisplayPose.Vec3> scale, Tracked<DisplayPose.Quaternion> right,
                       Tracked<Item> item, Tracked<String> display,
                       Tracked<Boolean> render, Tracked<Boolean> step, Tracked<Boolean> visible,
                       Tracked<Boolean> glowing, Tracked<Integer> glowColor, Tracked<Integer> brightness) {
        public Bone {
            text(name); Objects.requireNonNull(entity);
            Objects.requireNonNull(position); Objects.requireNonNull(left); Objects.requireNonNull(scale); Objects.requireNonNull(right);
            Objects.requireNonNull(item); Objects.requireNonNull(display); text(display.value());
            Objects.requireNonNull(render); Objects.requireNonNull(step); Objects.requireNonNull(visible);
            Objects.requireNonNull(glowing); Objects.requireNonNull(glowColor); Objects.requireNonNull(brightness);
        }
        /** Raw renderer trackers, BEFORE version-specific packet parser adjustments. */
        public DisplayPose.Sample rawTransform() { return new DisplayPose.Sample(position.value(), left.value(), scale.value(), right.value()); }
    }

    /** The world-space pivot is already eye-height adjusted by the renderer. */
    public record Pivot(EntityKey entity, Tracked<DisplayPose.Vec3> worldPosition, List<Integer> passengers, boolean passengersDirty) {
        public Pivot {
            Objects.requireNonNull(entity); Objects.requireNonNull(worldPosition);
            passengers = List.copyOf(passengers);
            if (passengers.stream().anyMatch(id -> id < 0) || new HashSet<>(passengers).size() != passengers.size()) {
                throw new IllegalArgumentException("Invalid or duplicate pivot passengers");
            }
        }
    }

    /** Separate raw sets: starting/stopping must not be guessed from tracking alone. */
    public record Audience(Map<UUID, Cull> tracking, Set<UUID> starting, Set<UUID> stopping) {
        public Audience {
            tracking = Map.copyOf(tracking); starting = Set.copyOf(starting); stopping = Set.copyOf(stopping);
        }
    }

    public record Frame(UUID stream, long sequence, int sourceTick, long capturedNanos,
                        UUID world, EntityKey base, float baseYaw, Pivot pivot,
                        Map<String, Bone> rendered, Map<String, Bone> spawning,
                        Map<String, EntityKey> destroying, Audience audience,
                        Set<String> behaviorRenderers) implements Event {
        public Frame {
            key(stream, sequence); Objects.requireNonNull(world); Objects.requireNonNull(base); Objects.requireNonNull(pivot);
            if (!Float.isFinite(baseYaw)) throw new IllegalArgumentException("Nonfinite source body yaw");
            rendered = Map.copyOf(rendered); spawning = Map.copyOf(spawning); destroying = Map.copyOf(destroying);
            Objects.requireNonNull(audience); behaviorRenderers = Set.copyOf(behaviorRenderers);
            var ids = new HashSet<Integer>(); var uuids = new HashSet<UUID>();
            for (Map<String, Bone> bones : List.of(rendered, spawning)) for (var entry : bones.entrySet()) {
                Bone bone = entry.getValue();
                if (!entry.getKey().equals(bone.name())) throw new IllegalArgumentException("Bone key/name differs");
                if (!ids.add(bone.entity().javaId()) || !uuids.add(bone.entity().uuid())) throw new IllegalArgumentException("Duplicate live bone identity");
            }
            if (!java.util.Collections.disjoint(rendered.keySet(), spawning.keySet())) throw new IllegalArgumentException("Ambiguous live/spawn bone name");
            // A same-name replacement in destroying+spawning is valid, but the
            // old entity identity must not also be live in this exact boundary.
            for (var entry : destroying.entrySet()) {
                text(entry.getKey()); EntityKey dead = entry.getValue();
                if (ids.contains(dead.javaId()) || uuids.contains(dead.uuid())) throw new IllegalArgumentException("Destroyed bone still live");
            }
            for (String name : behaviorRenderers) text(name);
        }

        /** Test/legacy constructor for synthetic frames without a sampled body yaw. */
        public Frame(UUID stream, long sequence, int sourceTick, long capturedNanos,
                     UUID world, EntityKey base, Pivot pivot,
                     Map<String, Bone> rendered, Map<String, Bone> spawning,
                     Map<String, EntityKey> destroying, Audience audience,
                     Set<String> behaviorRenderers) {
            this(stream, sequence, sourceTick, capturedNanos, world, base, 0.0f, pivot,
                    rendered, spawning, destroying, audience, behaviorRenderers);
        }
    }

    static void key(UUID stream, long sequence) {
        Objects.requireNonNull(stream);
        if (sequence < 0) throw new IllegalArgumentException("Negative stream sequence");
    }
    static void text(String value) {
        if (value == null || value.isEmpty() || value.length() > 1024 || value.chars().anyMatch(c -> c < 32)) throw new IllegalArgumentException("Invalid bounded text");
    }
    static void identifier(String value) {
        text(value);
        if (!value.matches("[a-z0-9_.-]+:[a-z0-9_./-]+")) throw new IllegalArgumentException("Invalid resource identifier");
    }
}
