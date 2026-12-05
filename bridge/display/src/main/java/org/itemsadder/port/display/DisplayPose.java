package org.itemsadder.port.display;

import java.util.Objects;

/**
 * Sample-level adapter for T * leftQuaternion * signedScale * rightQuaternion.
 * Not a ModelEngine listener, an animation evaluator, or a packet producer.
 *
 * The native geometry has separate single-axis rotation ancestors on EACH side
 * of the scale bone. Combining the quaternions would lose nonuniform-scale
 * shear. The item-display's additional Java Y=180 degrees is a static child of
 * the right-rotation chain, not a rotation premultiplied onto the entire model.
 *
 * Input translation is Java display-local blocks; the output is reflected-X
 * native pixels. Outer entity/camera orientation, world position, interpolation
 * timing and item display context are deliberately NOT guessed here. Callers
 * must supply an already-evaluated sample; interpolating these Euler outputs
 * instead of the source quaternions does not preserve Java display animation.
 */
public record DisplayPose(long revision, Vec3 positionPixels, Vec3 leftDegrees,
                          Vec3 signedScale, Vec3 rightDegrees, int rgb, boolean visible) {
    public DisplayPose {
        if (revision < 0 || rgb < 0 || rgb > 0xFFFFFF) throw new IllegalArgumentException("Invalid revision or full 24-bit RGB");
        Objects.requireNonNull(positionPixels); Objects.requireNonNull(leftDegrees);
        Objects.requireNonNull(signedScale); Objects.requireNonNull(rightDegrees);
        for (Vec3 rotation : new Vec3[]{leftDegrees, rightDegrees}) {
            for (int axis = 0; axis < 3; axis++) {
                if (Math.abs(rotation.component(axis)) > 180) throw new IllegalArgumentException("Canonical sample Euler angle outside [-180,180]");
            }
        }
    }

    public record Vec3(float x, float y, float z) {
        public Vec3 { finite(x); finite(y); finite(z); }
        public float component(int axis) {
            return switch (axis) { case 0 -> x; case 1 -> y; case 2 -> z; default -> throw new IndexOutOfBoundsException(axis); };
        }
    }

    /** xyzw, immutable, without silently normalizing the input. */
    public record Quaternion(float x, float y, float z, float w) {
        public Quaternion { finite(x); finite(y); finite(z); finite(w); }
        public double normSquared() { return (double)x*x + (double)y*y + (double)z*z + (double)w*w; }
    }

    public record Sample(Vec3 positionBlocks, Quaternion left, Vec3 signedScale, Quaternion right) {
        public Sample {
            Objects.requireNonNull(positionBlocks); Objects.requireNonNull(left);
            Objects.requireNonNull(signedScale); Objects.requireNonNull(right);
        }
    }

    /** This is an explicit build envelope, not an inferred ModelEngine limit. */
    public record Limits(float positionPixels, float effectiveScale) {
        public Limits {
            finite(positionPixels); finite(effectiveScale);
            if (positionPixels < 1 || effectiveScale < 1) throw new IllegalArgumentException("Positive reviewed envelope required");
        }
        public void validate(DisplayPose pose) {
            Objects.requireNonNull(pose);
            for (int axis = 0; axis < 3; axis++) {
                if (Math.abs(pose.positionPixels.component(axis)) > positionPixels || Math.abs(pose.signedScale.component(axis)) > effectiveScale) {
                    throw new IllegalArgumentException("Sample exceeds the culling/property envelope; no clamping");
                }
            }
        }
    }

    /**
     * JOML's reviewed Matrix4f.rotate(Quaternionfc) path uses quadratic
     * quaternion coefficients, including the norm. Normalization alone would
     * remove a uniform factor from nonunit inputs (even float rounding drift).
     * Carry BOTH squared norms into all scale axes instead. This is NOT the
     * alternative translationRotateScale shortcut, whose nonunit formula differs.
     * Zero quaternions yield a collapsed matrix, not an identity pose.
     */
    public static DisplayPose adapt(long revision, Sample sample, int rgb, boolean visible, Limits limits) {
        Objects.requireNonNull(sample); Objects.requireNonNull(limits);
        double nl = sample.left.normSquared(), nr = sample.right.normSquared();
        // The source float arithmetic must remain finite. Reject malformed
        // overflowing inputs even if their product with a zero scale could hide it.
        if (nl > Float.MAX_VALUE / 8.0 || nr > Float.MAX_VALUE / 8.0) throw new IllegalArgumentException("Source quaternion arithmetic overflows float32");
        double factor = nl * nr;
        Vec3 scale = new Vec3(asFloat(sample.signedScale.x * factor), asFloat(sample.signedScale.y * factor), asFloat(sample.signedScale.z * factor));
        Vec3 position = new Vec3(asFloat(-16.0 * sample.positionBlocks.x), asFloat(16.0 * sample.positionBlocks.y), asFloat(16.0 * sample.positionBlocks.z));
        DisplayPose result = new DisplayPose(revision, position, euler(sample.left, nl), scale, euler(sample.right, nr), rgb, visible);
        limits.validate(result);
        return result;
    }

    /** XYZ matrix product, split across single-axis bones; no Bedrock multi-axis order guess. */
    private static Vec3 euler(Quaternion q, double norm) {
        if (norm == 0) return new Vec3(0, 0, 0); // effective scale above is zero
        double x = q.x, y = q.y, z = q.z, w = q.w;
        double r00 = (w*w + x*x - y*y - z*z) / norm;
        double r01 = 2 * (x*y - z*w) / norm;
        double r02 = 2 * (x*z + y*w) / norm;
        double r10 = 2 * (x*y + z*w) / norm;
        double r11 = (w*w - x*x + y*y - z*z) / norm;
        double r12 = 2 * (y*z - x*w) / norm;
        double r22 = (w*w - x*x - y*y + z*z) / norm;
        double cy = Math.hypot(r00, r01);
        double ay = Math.atan2(r02, cy);
        double ax, az;
        if (cy > 1e-12) {
            ax = Math.atan2(-r12, r22);
            az = Math.atan2(-r01, r00);
        } else {
            // At either exact gimbal pole choose z=0 and preserve the coupled
            // x/z orientation. Never use an asin clamp that loses the pole.
            ax = Math.atan2(Math.copySign(1.0, r02) * r10, r11);
            az = 0;
        }
        // Native declared bone angles use (-JavaX,-JavaY,+JavaZ), matching
        // the existing reviewed reflected-X cube/display coordinate convention.
        return new Vec3(asFloat(-Math.toDegrees(ax)), asFloat(-Math.toDegrees(ay)), asFloat(Math.toDegrees(az)));
    }

    private static float asFloat(double value) {
        float result = (float)value;
        finite(result);
        if (value != 0 && result == 0) throw new IllegalArgumentException("Nonzero transform underflows float32; no silent collapse");
        return result;
    }
    private static void finite(float value) {
        if (!Float.isFinite(value)) throw new IllegalArgumentException("Nonfinite transform component");
    }
}
