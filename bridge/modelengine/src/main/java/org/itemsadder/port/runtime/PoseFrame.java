package org.itemsadder.port.runtime;

/**
 * Immutable, already-evaluated native actor-local pose. The producer must
 * supply a verified TEST5/model mapping and coordinate conversion. This value
 * object does not evaluate ModelEngine animations, select a model, average
 * scale, convert quaternions, resolve an orphan bone, or run effect scripts.
 */
public record PoseFrame(long revision, Vec3 position, Vec3 rotation, Vec3 scale,
                        int red, int green, int blue, boolean visible) {
    public PoseFrame {
        if (revision < 0) throw new IllegalArgumentException("Negative pose revision");
        if (position == null || rotation == null || scale == null) {
            throw new IllegalArgumentException("All three transform channels are required");
        }
        color(red); color(green); color(blue);
    }

    private static void color(int component) {
        if (component < 0 || component > 255) {
            throw new IllegalArgumentException("RGB components must retain the full unsigned byte");
        }
    }

    public record Vec3(float x, float y, float z) {
        public Vec3 {
            if (!Float.isFinite(x) || !Float.isFinite(y) || !Float.isFinite(z)) {
                throw new IllegalArgumentException("Nonfinite pose component");
            }
        }

        public float component(int index) {
            return switch (index) {
                case 0 -> x;
                case 1 -> y;
                case 2 -> z;
                default -> throw new IndexOutOfBoundsException(index);
            };
        }
    }
}
