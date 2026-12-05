package org.itemsadder.port.r406;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.itemsadder.port.display.DisplayPose;

/**
 * Complete TEST5 CMD graph -> the separate dual-quaternion, 16-property actor
 * ABI. No server definition names inferred from filenames/model hashes.
 * Resolves captured TARGET values only: this is not a client-time evaluator,
 * a native entity registration, or proof of rendered modifier support.
 */
public final class R406DisplayCatalog {
    public record Piece(String sourceModel, String contextId, String sourceSha256, String nativeIdentifier, List<String> holds) {
        public Piece {
            RenderSnapshot.identifier(sourceModel);
            if (!sourceModel.startsWith("modelengine:") || !hex(contextId, 32) || !hex(sourceSha256, 64)) throw new IllegalArgumentException("Pinned whole-piece identity required");
            holds = List.copyOf(holds); holds.forEach(RenderSnapshot::text);
            if (holds.isEmpty()) {
                if (!("ia_port:me4_" + contextId).equals(nativeIdentifier)) throw new IllegalArgumentException("Wrong actor/property ABI");
            } else if (nativeIdentifier != null) throw new IllegalArgumentException("Held actor cannot be activated");
        }
    }
    public record Entry(float threshold, String sourceModel, int defaultRgb, Piece piece) {
        public Entry {
            if (!Float.isFinite(threshold)) throw new IllegalArgumentException("Nonfinite graph threshold");
            RenderSnapshot.identifier(sourceModel); rgb(defaultRgb);
            if (sourceModel.startsWith("modelengine:") != (piece != null) || piece != null && !piece.sourceModel().equals(sourceModel)) {
                throw new IllegalArgumentException("Incomplete whole-piece graph binding");
            }
        }
    }
    public record Selection(String sourceModel, Piece piece, int rgb) {
        public Selection { RenderSnapshot.identifier(sourceModel); R406DisplayCatalog.rgb(rgb); }
    }
    public record Target(Selection selection, String nativeIdentifier, DisplayPose pose, List<String> holds) {
        public Target {
            holds = List.copyOf(holds);
            if (holds.isEmpty()) {
                Objects.requireNonNull(selection); Objects.requireNonNull(nativeIdentifier); Objects.requireNonNull(pose);
            } else if (nativeIdentifier != null || pose != null) throw new IllegalArgumentException("No partial native target on a hold");
        }
    }

    private final String carrier;
    private final String itemDefinition;
    private final String fallback;
    private final int fallbackRgb;
    private final List<Entry> entries;
    private final DisplayPose.Limits limits;

    public R406DisplayCatalog(String carrier, String itemDefinition, String fallback, int fallbackRgb,
                               List<Entry> entries, DisplayPose.Limits limits) {
        RenderSnapshot.identifier(carrier); RenderSnapshot.identifier(itemDefinition); RenderSnapshot.identifier(fallback); rgb(fallbackRgb);
        if (fallback.startsWith("modelengine:") || entries.isEmpty() || entries.size() > 8192) throw new IllegalArgumentException("Complete bounded graph with vanilla fallback required");
        this.carrier = carrier; this.itemDefinition = itemDefinition; this.fallback = fallback; this.fallbackRgb = fallbackRgb;
        this.entries = List.copyOf(entries); this.limits = Objects.requireNonNull(limits);
        float previous = Float.NEGATIVE_INFINITY;
        Map<String, Piece> models = new HashMap<>(); Map<String, String> contexts = new HashMap<>();
        for (Entry entry : entries) {
            if (entry.threshold() <= previous) throw new IllegalArgumentException("Graph not strictly increasing in float32");
            previous = entry.threshold();
            if (entry.piece() != null) {
                Piece old = models.putIfAbsent(entry.sourceModel(), entry.piece());
                if (old != null && !old.equals(entry.piece())) throw new IllegalArgumentException("Conflicting piece identity");
                String owner = contexts.putIfAbsent(entry.piece().contextId(), entry.sourceModel());
                if (owner != null && !owner.equals(entry.sourceModel())) throw new IllegalArgumentException("Context collision");
            }
        }
    }
    public List<Entry> entries() { return entries; }

    /** NaN -> graph fallback; greatest threshold <= input, never nearest match. */
    public Selection select(String material, String effectiveItemDefinition, float cmd, Integer dyedRgb) {
        if (!carrier.equals(material) || !itemDefinition.equals(effectiveItemDefinition)) return null;
        if (dyedRgb != null) rgb(dyedRgb);
        int selected = -1;
        if (!Float.isNaN(cmd)) {
            int lo = 0, hi = entries.size();
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (entries.get(mid).threshold() <= cmd) lo = mid + 1; else hi = mid;
            }
            selected = lo - 1;
        }
        if (selected < 0) return new Selection(fallback, null, dyedRgb == null ? fallbackRgb : dyedRgb);
        Entry e = entries.get(selected);
        return new Selection(e.sourceModel(), e.piece(), dyedRgb == null ? e.defaultRgb() : dyedRgb);
    }

    /** Only the legacy backend has material == effective default item definition. */
    public Selection selectLegacy(RenderSnapshot.Item item) {
        if (item.empty()) return null;
        return select(item.material(), item.material(), item.customModelData() == null ? 0 : item.customModelData().floatValue(), item.dyedRgb());
    }

    /** Explicit v1_20_R1 packet target, not a raw tracker transform or other backend. */
    public Target targetV1_20_R1(RenderSnapshot.Bone bone, long sequence) {
        Objects.requireNonNull(bone);
        Selection selection = selectLegacy(bone.item().value());
        var holds = new ArrayList<String>();
        if (selection == null) holds.add("empty_or_foreign_legacy_item");
        else if (selection.piece() == null) holds.add("non_modelengine_graph_leaf");
        else holds.addAll(selection.piece().holds());
        if (!List.of("NONE", "FIXED").contains(bone.display().value())) holds.add("unreviewed_item_display_context:" + bone.display().value());
        if (bone.glowing().value()) holds.add("native_glowing_outline_unbound");
        if (bone.brightness().value() != -1) holds.add("native_brightness_override_unbound");
        if (bone.item().value().enchanted()) holds.add("native_actor_enchantment_glint_unbound");
        if (!holds.isEmpty()) return new Target(selection, null, null, holds);
        try {
            DisplayPose pose = DisplayPose.adapt(sequence, R406Java1201Targets.transform(bone), selection.rgb(),
                    bone.render().value() && bone.visible().value(), limits);
            return new Target(selection, selection.piece().nativeIdentifier(), pose, List.of());
        } catch (IllegalArgumentException outsideEnvelope) {
            return new Target(selection, null, null, List.of("transform_not_representable_in_reviewed_envelope"));
        }
    }

    private static boolean hex(String value, int length) { return value != null && value.length() == length && value.matches("[0-9a-f]+"); }
    private static void rgb(int value) { if (value < 0 || value > 0xFFFFFF) throw new IllegalArgumentException("Invalid 24-bit RGB"); }
}
