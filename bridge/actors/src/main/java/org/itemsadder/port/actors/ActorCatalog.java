package org.itemsadder.port.actors;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.geysermc.geyser.api.entity.definition.JavaEntityType;
import org.itemsadder.port.runtime.PoseBridge;
import org.itemsadder.port.runtime.PoseFrame;
import org.itemsadder.port.runtime.PoseProperties;

/**
 * Exact TEST5 graph selection and native actor-data catalog. This does not
 * discover server entities, evaluate ModelEngine animations, register items,
 * install a Java entity translator or activate any listeners. The backend
 * must supply the actual effective item definition and final native local TRS.
 * In particular, one TRS must not be used to discard display right rotation
 * or parent-induced shear. All native/GPU/producer acceptance is separate.
 */
public final class ActorCatalog {
    public record Piece(String sourceModel, String contextId, String sourceSha256,
                        String nativeIdentifier, String heldReason) {
        public Piece {
            identifier(sourceModel);
            if (!sourceModel.startsWith("modelengine:") || !hex(contextId, 32) || !hex(sourceSha256, 64)) {
                throw new IllegalArgumentException("Exact source model/context/hash required");
            }
            Objects.requireNonNull(heldReason);
            if (heldReason.isEmpty()) {
                identifier(nativeIdentifier);
                if (!nativeIdentifier.equals("ia_port:me_" + contextId)) {
                    throw new IllegalArgumentException("Native identifier does not match the context");
                }
            } else if (nativeIdentifier != null) {
                throw new IllegalArgumentException("Held whole actor must not advertise an activatable native definition");
            }
        }
        public boolean hasNativeData() { return nativeIdentifier != null; }
    }

    public record Entry(float threshold, String sourceModel, int defaultRgb, Piece piece) {
        public Entry {
            if (!Float.isFinite(threshold)) throw new IllegalArgumentException("Finite threshold required");
            identifier(sourceModel);
            if (defaultRgb < 0 || defaultRgb > 0xFFFFFF) throw new IllegalArgumentException("RGB must have 24 bits");
            if (sourceModel.startsWith("modelengine:") != (piece != null)
                    || (piece != null && !piece.sourceModel().equals(sourceModel))) {
                throw new IllegalArgumentException("Source model and whole-piece binding differ");
            }
        }
    }

    /** A non-ModelEngine leaf (including vanilla fallback) has piece == null. */
    public record Selection(String sourceModel, Piece piece, int rgb) {
        public Selection {
            identifier(sourceModel);
            if (rgb < 0 || rgb > 0xFFFFFF) throw new IllegalArgumentException("Invalid RGB");
            if (piece != null && !piece.sourceModel().equals(sourceModel)) throw new IllegalArgumentException("Wrong piece");
        }
    }

    private final String carrier;
    private final String itemDefinition;
    private final String fallbackModel;
    private final int fallbackRgb;
    private final List<Entry> entries;
    private final Map<String, Piece> pieces;
    private final PoseProperties.Limits limits;

    public ActorCatalog(String carrier, String itemDefinition, String fallbackModel, int fallbackRgb,
                        List<Entry> entries, PoseProperties.Limits limits) {
        identifier(carrier); identifier(itemDefinition); identifier(fallbackModel);
        if (fallbackModel.startsWith("modelengine:") || fallbackRgb < 0 || fallbackRgb > 0xFFFFFF) {
            throw new IllegalArgumentException("Reviewed non-ModelEngine fallback required");
        }
        if (entries == null || entries.isEmpty() || entries.size() > 8192) {
            throw new IllegalArgumentException("Bounded complete graph required, including non-ModelEngine leaves");
        }
        this.carrier = carrier;
        this.itemDefinition = itemDefinition;
        this.fallbackModel = fallbackModel;
        this.fallbackRgb = fallbackRgb;
        this.entries = List.copyOf(entries);
        this.limits = Objects.requireNonNull(limits);
        Map<String, Piece> unique = new HashMap<>();
        Map<String, String> identifiers = new HashMap<>();
        float previous = Float.NEGATIVE_INFINITY;
        for (Entry entry : this.entries) {
            if (entry.threshold() <= previous) throw new IllegalArgumentException("Thresholds must be strictly increasing float32");
            previous = entry.threshold();
            if (entry.piece() != null) {
                Piece prior = unique.putIfAbsent(entry.sourceModel(), entry.piece());
                if (prior != null && !prior.equals(entry.piece())) throw new IllegalArgumentException("Conflicting source piece");
                if (entry.piece().hasNativeData()) {
                    String owner = identifiers.putIfAbsent(entry.piece().nativeIdentifier(), entry.sourceModel());
                    if (owner != null && !owner.equals(entry.sourceModel())) throw new IllegalArgumentException("Native identifier collision");
                }
            }
        }
        pieces = Map.copyOf(unique);
    }

    public List<Entry> entries() { return entries; }
    public Map<String, Piece> pieces() { return pieces; }
    public PoseProperties.Limits limits() { return limits; }

    /**
     * null means a foreign carrier/effective item definition, left untouched.
     * Missing custom model data or float index zero is Java's 0.0f, not a
     * wildcard. Extra float/string/flag/color indices do not select this graph.
     * Every threshold is preserved, including the fallback/other-plugin gaps.
     * NaN chooses the original graph fallback; infinities follow Java ordering.
     * dyedRgb is the actual optional DYED_COLOR component, not a chosen white.
     */
    public Selection select(String actualCarrier, String effectiveItemDefinition,
                            float[] customModelDataFloats, Integer dyedRgb) {
        if (!carrier.equals(actualCarrier) || !itemDefinition.equals(effectiveItemDefinition)) return null;
        float value = customModelDataFloats == null || customModelDataFloats.length == 0 ? 0 : customModelDataFloats[0];
        int selected = -1;
        if (!Float.isNaN(value)) {
            int lo = 0, hi = entries.size();
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (entries.get(mid).threshold() <= value) lo = mid + 1;
                else hi = mid;
            }
            selected = lo - 1;
        }
        if (selected < 0) return new Selection(fallbackModel, null, rgb(dyedRgb, fallbackRgb));
        Entry entry = entries.get(selected);
        return new Selection(entry.sourceModel(), entry.piece(), rgb(dyedRgb, entry.defaultRgb()));
    }

    /** Explicit Java carrier contract required; never infer it from a bone name. */
    public PoseBridge.ActorType actorType(Selection selection, JavaEntityType javaType) {
        Piece piece = nativePiece(selection);
        Objects.requireNonNull(javaType);
        var definition = javaType.defaultBedrockDefinition();
        if (definition == null || !definition.registered()) {
            throw new IllegalArgumentException("Java actor has no registered translator/default definition; public spawn event cannot bind it");
        }
        return new PoseBridge.ActorType(piece.nativeIdentifier(), PoseProperties.key(javaType.identifier()), limits);
    }

    /** Supplies the selected source dye to the existing 13-property sink without quantization. */
    public PoseFrame pose(Selection selection, long revision, PoseFrame.Vec3 nativePosition,
                          PoseFrame.Vec3 nativeRotation, PoseFrame.Vec3 nativeScale, boolean visible) {
        nativePiece(selection);
        int rgb = selection.rgb();
        PoseFrame frame = new PoseFrame(revision, nativePosition, nativeRotation, nativeScale,
                (rgb >>> 16) & 255, (rgb >>> 8) & 255, rgb & 255, visible);
        limits.validate(frame); // Same finite envelope used by the generated native culling bounds.
        return frame;
    }

    private Piece nativePiece(Selection selection) {
        if (selection == null || selection.piece() == null || !selection.piece().hasNativeData()
                || !selection.piece().equals(pieces.get(selection.sourceModel()))) {
            throw new IllegalArgumentException("Foreign, fallback or whole-held source piece has no native actor binding");
        }
        return selection.piece();
    }

    private static int rgb(Integer supplied, int fallback) { return supplied == null ? fallback : supplied & 0xFFFFFF; }
    private static boolean hex(String value, int length) { return value != null && value.length() == length && value.matches("[0-9a-f]+"); }
    private static void identifier(String value) {
        if (value == null || !value.matches("[a-z0-9_.-]+:[a-z0-9_./-]+")) throw new IllegalArgumentException("Invalid resource identifier");
    }
}
