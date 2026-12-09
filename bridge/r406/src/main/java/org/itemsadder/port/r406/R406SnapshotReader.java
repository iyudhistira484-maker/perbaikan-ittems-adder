package org.itemsadder.port.r406;

import com.ticxo.modelengine.api.model.render.DisplayRenderer;
import com.ticxo.modelengine.api.utils.data.tracker.DataTracker;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.LeatherArmorMeta;
import org.itemsadder.port.display.DisplayPose;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * Read only, synchronous with the original parser callback. No scheduler,
 * renderer polling, queue mutation, Bukkit world/inventory writes or NMS.
 * A caller must NOT run this from an unrelated Bukkit/Geyser worker thread.
 * Bounded collection copies are not locks against arbitrary external plugins.
 */
public final class R406SnapshotReader {
    public record Budget(int bones, int viewers, int behaviors) {
        public Budget {
            if (bones < 1 || bones > 16384 || viewers < 1 || viewers > 4096 || behaviors < 1 || behaviors > 1024) {
                throw new IllegalArgumentException("Explicit bounded capture budgets required");
            }
        }
    }

    private final Budget budget;
    public R406SnapshotReader(Budget budget) { this.budget = Objects.requireNonNull(budget); }

    public RenderSnapshot.Frame capture(DisplayRenderer renderer, UUID stream, long sequence, long nanos) {
        Objects.requireNonNull(renderer);
        if (!renderer.isInitialized()) throw new IllegalStateException("Uninitialized renderer at parser boundary");
        var model = Objects.requireNonNull(renderer.getActiveModel());
        var base = Objects.requireNonNull(model.getModeledEntity()).getBase();
        var data = Objects.requireNonNull(base.getData());
        if (!data.isDataValid()) throw new IllegalStateException("Invalid source entity data");
        var location = Objects.requireNonNull(data.getLocation());
        UUID world = Objects.requireNonNull(location.getWorld(), "Source world unavailable").getUID();
        var pivot = Objects.requireNonNull(renderer.getPivot());
        var passengers = Objects.requireNonNull(pivot.getPassengers());
        bounded(passengers.size(), budget.bones());
        var passengerCopy = new java.util.ArrayList<Integer>();
        for (Integer id : passengers) { bounded(passengerCopy.size() + 1, budget.bones()); passengerCopy.add(Objects.requireNonNull(id)); }

        Map<String, RenderSnapshot.Bone> live = bones(renderer.getRendered());
        Map<String, RenderSnapshot.Bone> spawn = bones(renderer.getSpawnQueue());
        Map<String, RenderSnapshot.EntityKey> dead = new HashMap<>();
        bounded(renderer.getDestroyQueue().size(), budget.bones());
        for (var entry : renderer.getDestroyQueue().entrySet()) {
            bounded(dead.size() + 1, budget.bones()); RenderSnapshot.text(entry.getKey());
            var bone = Objects.requireNonNull(entry.getValue());
            dead.put(entry.getKey(), new RenderSnapshot.EntityKey(bone.getId(), bone.getUuid()));
        }
        bounded(live.size() + spawn.size() + dead.size(), budget.bones());

        var tracking = new HashMap<UUID, RenderSnapshot.Cull>();
        bounded(data.getTracking().size(), budget.viewers());
        for (var entry : data.getTracking().entrySet()) {
            bounded(tracking.size() + 1, budget.viewers());
            var previous = tracking.put(Objects.requireNonNull(entry.getKey().getUniqueId()),
                    RenderSnapshot.Cull.valueOf(Objects.requireNonNull(entry.getValue()).name()));
            if (previous != null) throw new IllegalArgumentException("Duplicate viewer UUID at parser boundary");
        }
        Set<UUID> starting = viewers(data.getStartTracking()), stopping = viewers(data.getStopTracking());
        var allViewers = new HashSet<>(tracking.keySet()); allViewers.addAll(starting); allViewers.addAll(stopping);
        bounded(allViewers.size(), budget.viewers());
        var behaviors = new HashSet<String>();
        bounded(model.getBehaviorRenderers().size(), budget.behaviors());
        for (var type : model.getBehaviorRenderers().keySet()) {
            String name = Objects.requireNonNull(type).getId();
            bounded(behaviors.size() + 1, budget.behaviors()); RenderSnapshot.text(name);
            if (!behaviors.add(name)) throw new IllegalArgumentException("Ambiguous behavior renderer ID");
        }
        return new RenderSnapshot.Frame(stream, sequence, renderer.getTick(), nanos, world,
                new RenderSnapshot.EntityKey(base.getEntityId(), base.getUUID()), location.getYaw(),
                new RenderSnapshot.Pivot(new RenderSnapshot.EntityKey(pivot.getId(), pivot.getUuid()),
                        tracked(pivot.getPosition(), R406SnapshotReader::vector), passengerCopy, passengers.isDirty()),
                live, spawn, dead, new RenderSnapshot.Audience(tracking, starting, stopping), behaviors);
    }

    private Map<String, RenderSnapshot.Bone> bones(Map<String, DisplayRenderer.Bone> source) {
        bounded(source.size(), budget.bones());
        var result = new HashMap<String, RenderSnapshot.Bone>();
        for (var entry : source.entrySet()) {
            bounded(result.size() + 1, budget.bones()); RenderSnapshot.text(entry.getKey());
            var b = Objects.requireNonNull(entry.getValue());
            var row = new RenderSnapshot.Bone(entry.getKey(), new RenderSnapshot.EntityKey(b.getId(), b.getUuid()),
                    tracked(b.getPosition(), R406SnapshotReader::vector), tracked(b.getLeftRotation(), R406SnapshotReader::quaternion),
                    tracked(b.getScale(), R406SnapshotReader::vector), tracked(b.getRightRotation(), R406SnapshotReader::quaternion),
                    tracked(b.getModel(), R406SnapshotReader::legacyItem), tracked(b.getDisplay(), Enum::name),
                    tracked(b.getRender(), Function.identity()), tracked(b.getStep(), Function.identity()),
                    tracked(b.getVisibility(), Function.identity()), tracked(b.getGlowing(), Function.identity()),
                    tracked(b.getGlowColor(), Function.identity()), tracked(b.getBrightness(), Function.identity()));
            result.put(entry.getKey(), row);
        }
        return result;
    }

    private Set<UUID> viewers(Set<Player> source) {
        bounded(source.size(), budget.viewers()); var result = new HashSet<UUID>();
        int read = 0;
        for (Player player : source) {
            bounded(++read, budget.viewers());
            if (!result.add(Objects.requireNonNull(player.getUniqueId()))) throw new IllegalArgumentException("Duplicate start/stop viewer UUID");
        }
        return result;
    }

    /**
     * Explicitly for Bukkit 1.20.1's legacy integer CMD and leather color API.
     * A modern item_model / CMD-component backend needs another reader, not a
     * guessed conversion of a model hash into CMD. Foreign items stay foreign.
     */
    public static RenderSnapshot.Item legacyItem(ItemStack item) {
        if (item == null) return new RenderSnapshot.Item("minecraft:air", 0, null, null, false);
        String material = item.getType().getKey().toString();
        int amount = item.getAmount();
        if (item.getType().isAir() || amount <= 0) return new RenderSnapshot.Item(material, amount, null, null, false);
        var meta = item.getItemMeta();
        Integer cmd = meta != null && meta.hasCustomModelData() ? meta.getCustomModelData() : null;
        Integer color = meta instanceof LeatherArmorMeta leather ? leather.getColor().asRGB() : null;
        return new RenderSnapshot.Item(material, amount, cmd, color, meta != null && meta.hasEnchants());
    }

    private static <A, B> RenderSnapshot.Tracked<B> tracked(DataTracker<A> source, Function<A, B> copy) {
        Objects.requireNonNull(source);
        return new RenderSnapshot.Tracked<>(copy.apply(source.get()), source.isDirty());
    }
    private static DisplayPose.Vec3 vector(Vector3f v) { Objects.requireNonNull(v); return new DisplayPose.Vec3(v.x, v.y, v.z); }
    private static DisplayPose.Quaternion quaternion(Quaternionf q) { Objects.requireNonNull(q); return new DisplayPose.Quaternion(q.x, q.y, q.z, q.w); }
    private static void bounded(int count, int maximum) {
        if (count < 0 || count > maximum) throw new IllegalArgumentException("Capture budget exceeded; no partial snapshot");
    }
}
