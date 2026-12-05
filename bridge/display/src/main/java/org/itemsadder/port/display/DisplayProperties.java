package org.itemsadder.port.display;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import org.geysermc.geyser.api.entity.property.BatchPropertyUpdater;
import org.geysermc.geyser.api.entity.property.type.GeyserBooleanEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserFloatEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserIntEntityProperty;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.util.Identifier;

/**
 * Separate 16-property sample ABI for the dual-rotation hierarchy. This does
 * not change the historical 13-property PoseBridge ABI or its existing actors.
 * Must be called on Geyser's property event / updater in a verified lifecycle;
 * this class does not provide a missing Java item-display translator or timing.
 */
public final class DisplayProperties {
    public static final int COUNT = 16;
    public static final List<String> FLOAT_NAMES = List.of("dp_px", "dp_py", "dp_pz", "dp_lx", "dp_ly", "dp_lz",
            "dp_sx", "dp_sy", "dp_sz", "dp_rx", "dp_ry", "dp_rz");
    public static final List<String> COLOR_NAMES = List.of("red", "green", "blue");
    private final List<GeyserFloatEntityProperty> transforms;
    private final List<GeyserIntEntityProperty> colors;
    private final GeyserBooleanEntityProperty visible;
    private final DisplayPose.Limits limits;

    private DisplayProperties(List<GeyserFloatEntityProperty> transforms, List<GeyserIntEntityProperty> colors,
                              GeyserBooleanEntityProperty visible, DisplayPose.Limits limits) {
        this.transforms = List.copyOf(transforms); this.colors = List.copyOf(colors);
        this.visible = visible; this.limits = limits;
    }

    public static void preflight(GeyserDefineEntityPropertiesEvent event, Identifier type) {
        if (!key(type).matches("ia_port:me4_[0-9a-f]{32}")) throw new IllegalArgumentException("Separate reviewed dual-rotation actor identifier required");
        var existing = event.properties(type);
        if (existing.size() + COUNT > 32) throw new IllegalStateException("Entity property budget exceeded");
        var names = new HashSet<String>();
        FLOAT_NAMES.forEach(n -> names.add("ia_port:" + n));
        COLOR_NAMES.forEach(n -> names.add("ia_port:" + n));
        names.add("ia_port:visible");
        for (var p : existing) if (names.contains(key(p.identifier()))) throw new IllegalStateException("Property identifier already registered");
    }

    public static DisplayProperties register(GeyserDefineEntityPropertiesEvent event, Identifier type, DisplayPose.Limits limits) {
        Objects.requireNonNull(limits); preflight(event, type);
        var transforms = new ArrayList<GeyserFloatEntityProperty>();
        for (int i = 0; i < FLOAT_NAMES.size(); i++) {
            float max = i < 3 ? limits.positionPixels() : i >= 6 && i < 9 ? limits.effectiveScale() : 180;
            float initial = i >= 6 && i < 9 ? 1 : 0;
            transforms.add(event.registerFloatProperty(type, Identifier.of("ia_port", FLOAT_NAMES.get(i)), -max, max, initial));
        }
        var colors = new ArrayList<GeyserIntEntityProperty>();
        for (String name : COLOR_NAMES) colors.add(event.registerIntegerProperty(type, Identifier.of("ia_port", name), 0, 255, 255));
        var visible = event.registerBooleanProperty(type, Identifier.of("ia_port", "visible"), false);
        return new DisplayProperties(transforms, colors, visible, limits);
    }

    public void apply(BatchPropertyUpdater updater, DisplayPose pose) {
        limits.validate(pose); // whole sample checked before any property update
        DisplayPose.Vec3[] values = {pose.positionPixels(), pose.leftDegrees(), pose.signedScale(), pose.rightDegrees()};
        for (int channel = 0; channel < 4; channel++) for (int axis = 0; axis < 3; axis++) {
            updater.update(transforms.get(3 * channel + axis), values[channel].component(axis));
        }
        updater.update(colors.get(0), (pose.rgb() >>> 16) & 255);
        updater.update(colors.get(1), (pose.rgb() >>> 8) & 255);
        updater.update(colors.get(2), pose.rgb() & 255);
        updater.update(visible, pose.visible());
    }

    public static String key(Identifier identifier) { return identifier.namespace() + ":" + identifier.path(); }
}
