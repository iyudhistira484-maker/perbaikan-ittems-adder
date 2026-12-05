package org.itemsadder.port.runtime;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import org.geysermc.geyser.api.entity.property.BatchPropertyUpdater;
import org.geysermc.geyser.api.entity.property.type.GeyserBooleanEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserFloatEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserIntEntityProperty;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.util.Identifier;

/**
 * Exactly 13 properties per independently transformed/tinted actor. Do not
 * attach this layout to an entire multi-bone model and assume per-bone parity.
 * Native client entity/controller and authoritative actor routing are separate.
 */
public final class PoseProperties {
    public static final int COUNT = 13;
    public static final String NAMESPACE = "ia_port";
    public static final List<String> FLOAT_NAMES = List.of("px", "py", "pz", "rx", "ry", "rz", "sx", "sy", "sz");
    public static final List<String> COLOR_NAMES = List.of("red", "green", "blue");
    private final List<GeyserFloatEntityProperty> transforms;
    private final List<GeyserIntEntityProperty> colors;
    private final GeyserBooleanEntityProperty visible;
    private final Limits limits;

    /** Bounds reject unsupported data; they never clamp or quantize it. */
    public record Limits(float position, float rotation, float scale) {
        public Limits {
            for (float value : new float[]{position, rotation, scale}) {
                if (!Float.isFinite(value) || value < 1) {
                    throw new IllegalArgumentException("Finite transform limits of at least one required");
                }
            }
        }
        public void validate(PoseFrame pose) {
            Objects.requireNonNull(pose);
            check(pose.position(), position);
            check(pose.rotation(), rotation);
            check(pose.scale(), scale);
        }
        private static void check(PoseFrame.Vec3 value, float limit) {
            for (int axis = 0; axis < 3; axis++) {
                if (Math.abs(value.component(axis)) > limit) {
                    throw new IllegalArgumentException("Pose exceeds registered property bounds; no clamping");
                }
            }
        }
    }

    private PoseProperties(List<GeyserFloatEntityProperty> transforms,
                           List<GeyserIntEntityProperty> colors,
                           GeyserBooleanEntityProperty visible, Limits limits) {
        this.transforms = List.copyOf(transforms);
        this.colors = List.copyOf(colors);
        this.visible = visible;
        this.limits = limits;
    }

    public static void preflight(GeyserDefineEntityPropertiesEvent event, Identifier type) {
        if (type.vanilla()) throw new IllegalArgumentException("Refuse properties on a vanilla actor type");
        var existing = event.properties(type);
        if (existing.size() + COUNT > 32) throw new IllegalStateException("Entity property budget exceeded");
        Set<String> names = new HashSet<>();
        FLOAT_NAMES.forEach(name -> names.add(NAMESPACE + ":" + name));
        COLOR_NAMES.forEach(name -> names.add(NAMESPACE + ":" + name));
        names.add(NAMESPACE + ":visible");
        for (var property : existing) {
            if (names.contains(key(property.identifier()))) {
                throw new IllegalStateException("Pose property identifier already registered");
            }
        }
    }

    public static PoseProperties register(GeyserDefineEntityPropertiesEvent event,
                                           Identifier type, Limits limits) {
        Objects.requireNonNull(limits);
        preflight(event, type);
        List<GeyserFloatEntityProperty> floats = new ArrayList<>();
        for (int i = 0; i < FLOAT_NAMES.size(); i++) {
            float max = i < 3 ? limits.position() : i < 6 ? limits.rotation() : limits.scale();
            float initial = i < 6 ? 0 : 1;
            floats.add(event.registerFloatProperty(type, Identifier.of(NAMESPACE, FLOAT_NAMES.get(i)), -max, max, initial));
        }
        List<GeyserIntEntityProperty> ints = new ArrayList<>();
        for (String name : COLOR_NAMES) {
            ints.add(event.registerIntegerProperty(type, Identifier.of(NAMESPACE, name), 0, 255, 255));
        }
        // No white/unstyled flash before the first authoritative complete pose.
        var visibility = event.registerBooleanProperty(type, Identifier.of(NAMESPACE, "visible"), false);
        return new PoseProperties(floats, ints, visibility, limits);
    }

    public void validate(PoseFrame frame) { limits.validate(frame); }

    public void apply(BatchPropertyUpdater updater, PoseFrame pose) {
        validate(pose); // validate the WHOLE pose before touching any property
        PoseFrame.Vec3[] vectors = {pose.position(), pose.rotation(), pose.scale()};
        for (int channel = 0; channel < 3; channel++) {
            for (int axis = 0; axis < 3; axis++) {
                updater.update(transforms.get(channel * 3 + axis), vectors[channel].component(axis));
            }
        }
        updater.update(colors.get(0), pose.red());
        updater.update(colors.get(1), pose.green());
        updater.update(colors.get(2), pose.blue());
        updater.update(visible, pose.visible());
    }

    public static String key(Identifier identifier) { return identifier.namespace() + ":" + identifier.path(); }
}
