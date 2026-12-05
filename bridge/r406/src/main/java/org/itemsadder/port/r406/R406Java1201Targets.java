package org.itemsadder.port.r406;

import java.util.Objects;
import org.itemsadder.port.display.DisplayPose;
import org.joml.Quaternionf;

/**
 * Packet-target conventions inspected in the owner's exact R4.0.6
 * v1_20_R1 display parser (the last reported Paper backend is 1.20.1).
 * NOT a universal ModelEngine 4.x or other-NMS-version convention.
 *
 * The renderer's raw left tracker is not yet the Java metadata quaternion:
 * the parser post-multiplies it by a float32 Y-pi rotation BEFORE signed scale.
 * This is separate from the Java item renderer's inner Y-pi AFTER right rotation,
 * already present as the static child in the me4 native geometry hierarchy.
 * Collapsing/removing these factors is invalid with arbitrary right rotation.
 */
public final class R406Java1201Targets {
    private R406Java1201Targets() { }

    public static DisplayPose.Sample transform(RenderSnapshot.Bone bone) {
        Objects.requireNonNull(bone);
        DisplayPose.Quaternion raw = bone.left().value();
        // Use the genuine compile-SDK JOML 1.10.5 float arithmetic, rather
        // than normalize, round to exact half-turn or mutate the source tracker.
        Quaternionf adjusted = new Quaternionf(raw.x(), raw.y(), raw.z(), raw.w()).rotateY((float)Math.PI);
        return new DisplayPose.Sample(bone.position().value(),
                new DisplayPose.Quaternion(adjusted.x, adjusted.y, adjusted.z, adjusted.w),
                bone.scale().value(), bone.right().value());
    }

    /** Target duration only; no claim about client receive time, start delay or resampling. */
    public static int interpolationDurationTicks(RenderSnapshot.Bone bone) {
        return Objects.requireNonNull(bone).step().value() ? 0 : 1;
    }
}
