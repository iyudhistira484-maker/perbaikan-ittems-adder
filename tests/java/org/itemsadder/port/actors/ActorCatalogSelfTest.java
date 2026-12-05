package org.itemsadder.port.actors;

import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.geysermc.geyser.api.entity.definition.GeyserEntityDefinition;
import org.geysermc.geyser.api.entity.definition.JavaEntityType;
import org.geysermc.geyser.api.util.Identifier;
import org.itemsadder.port.runtime.PoseFrame;
import org.itemsadder.port.runtime.PoseProperties;

/** Real compiled catalog/pose code with public API doubles, never a live server test. */
public final class ActorCatalogSelfTest {
    private static int cases, checks, vectors;
    private static final String CARRIER = "minecraft:leather_horse_armor";
    private static final String FALLBACK = "minecraft:item/leather_horse_armor";
    private static final int DEFAULT_RGB = 0xA06540;
    private static final PoseFrame.Vec3 ZERO = new PoseFrame.Vec3(0, 0, 0);
    private static final PoseFrame.Vec3 ONE = new PoseFrame.Vec3(1, 1, 1);
    private interface Test { void run() throws Exception; }
    private static void test(Test test) throws Exception { test.run(); cases++; }
    private static void check(boolean value) { checks++; if (!value) throw new AssertionError("Check " + checks); }
    private static void rejects(Class<? extends Throwable> expected, Test code) throws Exception {
        checks++;
        try { code.run(); } catch (Throwable error) { if (expected.isInstance(error)) return; throw new AssertionError(error); }
        throw new AssertionError("Expected " + expected.getName());
    }
    private record Id(String namespace, String path) implements Identifier { }
    private static Identifier id(String value) { String[] p = value.split(":", 2); return new Id(p[0], p[1]); }
    private static JavaEntityType javaType(String name, boolean supported, boolean registered) {
        GeyserEntityDefinition definition = supported ? (GeyserEntityDefinition) Proxy.newProxyInstance(
            GeyserEntityDefinition.class.getClassLoader(), new Class<?>[]{GeyserEntityDefinition.class}, (p, m, a) -> switch (m.getName()) {
                case "registered" -> registered;
                case "identifier" -> id(name);
                default -> throw new AssertionError(m.getName());
            }) : null;
        return (JavaEntityType) Proxy.newProxyInstance(JavaEntityType.class.getClassLoader(), new Class<?>[]{JavaEntityType.class},
            (p, m, a) -> switch (m.getName()) {
                case "defaultBedrockDefinition" -> definition;
                case "identifier" -> id(name);
                default -> throw new AssertionError(m.getName());
            });
    }
    private static ActorCatalog.Selection select(ActorCatalog catalog, float cmd, Integer rgb) {
        return catalog.select(CARRIER, CARRIER, new float[]{cmd}, rgb);
    }
    private static ActorCatalog make(List<ActorCatalog.Entry> entries, PoseProperties.Limits limits) {
        return new ActorCatalog(CARRIER, CARRIER, FALLBACK, DEFAULT_RGB, entries, limits);
    }

    public static void main(String[] args) throws Exception {
        ActorCatalog catalog = GeneratedActorCatalog.create();
        var nativeEntry = catalog.entries().stream().filter(e -> e.piece() != null && e.piece().hasNativeData()).findFirst().orElseThrow();
        var heldEntry = catalog.entries().stream().filter(e -> e.piece() != null && !e.piece().hasNativeData()).findFirst().orElseThrow();
        var selected = select(catalog, nativeEntry.threshold(), null);
        var held = select(catalog, heldEntry.threshold(), null);
        test(() -> {
            check(catalog.entries().size() == 1135); check(catalog.pieces().size() == 1124);
            check(catalog.pieces().values().stream().filter(ActorCatalog.Piece::hasNativeData).count() > 1000);
            for (var entry : catalog.entries()) {
                check(entry.defaultRgb() == DEFAULT_RGB);
                if (entry.piece() != null) {
                    check(entry.sourceModel().equals(entry.piece().sourceModel()));
                    check(entry.piece().sourceSha256().length() == 64);
                    if (entry.piece().hasNativeData()) check(entry.piece().nativeIdentifier().equals("ia_port:me_" + entry.piece().contextId()));
                    else check(!entry.piece().heldReason().isBlank());
                }
            }
        });
        test(() -> {
            for (String line : Files.readAllLines(Path.of(args[0]))) {
                String[] fields = line.split("\t"); check(fields.length == 4);
                float value = Float.intBitsToFloat((int) Long.parseUnsignedLong(fields[0], 16));
                var actual = select(catalog, value, null);
                check(actual.sourceModel().equals(fields[1])); check(actual.rgb() == Integer.parseInt(fields[3]));
                String nativeId = actual.piece() == null ? null : actual.piece().nativeIdentifier();
                check(fields[2].equals(nativeId == null ? "-" : nativeId)); vectors++;
            }
            check(vectors >= 6800);
        });
        test(() -> {
            for (float[] data : new float[][]{null, new float[0], new float[]{0}, new float[]{-0f}, new float[]{Float.NaN}, new float[]{Float.NEGATIVE_INFINITY}}) {
                var result = catalog.select(CARRIER, CARRIER, data, null);
                check(result.sourceModel().equals(FALLBACK)); check(result.piece() == null); check(result.rgb() == DEFAULT_RGB);
            }
            check(select(catalog, Float.POSITIVE_INFINITY, null).sourceModel().equals(FALLBACK));
            check(catalog.select(CARRIER, CARRIER, new float[]{nativeEntry.threshold(), Float.NaN, Float.POSITIVE_INFINITY}, null).equals(selected));
        });
        test(() -> {
            check(catalog.select("minecraft:diamond_sword", CARRIER, new float[]{1}, null) == null);
            check(catalog.select(CARRIER, "other:leather_horse_armor", new float[]{1}, null) == null);
            check(catalog.select(CARRIER, nativeEntry.sourceModel(), new float[]{1}, null) == null);
            check(catalog.select(null, CARRIER, null, null) == null);
            check(catalog.select(CARRIER, null, null, null) == null);
        });
        test(() -> {
            for (int red = 0; red < 256; red++) for (int green = 0; green < 256; green++) {
                int blue = red ^ green, rgb = (red << 16) | (green << 8) | blue;
                var current = select(catalog, nativeEntry.threshold(), 0xA5000000 | rgb);
                var pose = catalog.pose(current, red * 256L + green, ZERO, ZERO, ONE, true);
                check(pose.red() == red && pose.green() == green && pose.blue() == blue);
                check(current.rgb() == rgb); check(pose.visible());
            }
            var original = catalog.pose(selected, 0, ZERO, ZERO, ONE, true);
            check(original.red() == 160 && original.green() == 101 && original.blue() == 64);
        });
        test(() -> {
            var limits = catalog.limits();
            var p = new PoseFrame.Vec3(-limits.position(), limits.position(), 0);
            var r = new PoseFrame.Vec3(limits.rotation(), -limits.rotation(), 11.25f);
            var s = new PoseFrame.Vec3(-limits.scale(), .125f, limits.scale());
            var pose = catalog.pose(selected, Long.MAX_VALUE, p, r, s, false);
            check(pose.position().equals(p) && pose.rotation().equals(r) && pose.scale().equals(s));
            check(!pose.visible()); check(pose.revision() == Long.MAX_VALUE);
            check(catalog.pose(selected, 1, ZERO, ZERO, ZERO, true).scale().equals(ZERO));
        });
        test(() -> {
            var limits = catalog.limits();
            rejects(IllegalArgumentException.class, () -> catalog.pose(selected, 0, new PoseFrame.Vec3(Math.nextUp(limits.position()), 0, 0), ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.pose(selected, 0, ZERO, new PoseFrame.Vec3(0, Math.nextUp(limits.rotation()), 0), ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.pose(selected, 0, ZERO, ZERO, new PoseFrame.Vec3(1, 1, -Math.nextUp(limits.scale())), true));
            rejects(IllegalArgumentException.class, () -> catalog.pose(selected, -1, ZERO, ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> new PoseFrame.Vec3(Float.NaN, 0, 0));
        });
        test(() -> {
            check(held.piece() != null && !held.piece().hasNativeData());
            rejects(IllegalArgumentException.class, () -> catalog.pose(held, 0, ZERO, ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.pose(select(catalog, 0, null), 0, ZERO, ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.pose(null, 0, ZERO, ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.actorType(held, javaType("minecraft:armor_stand", true, true)));
        });
        test(() -> {
            var type = catalog.actorType(selected, javaType("minecraft:armor_stand", true, true));
            check(type.bedrockIdentifier().equals(selected.piece().nativeIdentifier()));
            check(type.javaIdentifier().equals("minecraft:armor_stand")); check(type.limits().equals(catalog.limits()));
            for (String unsupported : List.of("minecraft:item_display", "minecraft:block_display", "minecraft:marker")) {
                rejects(IllegalArgumentException.class, () -> catalog.actorType(selected, javaType(unsupported, false, false)));
            }
            rejects(IllegalArgumentException.class, () -> catalog.actorType(selected, javaType("minecraft:armor_stand", true, false)));
            rejects(NullPointerException.class, () -> catalog.actorType(selected, null));
        });
        test(() -> {
            var piece = selected.piece();
            var changed = new ActorCatalog.Piece(piece.sourceModel(), piece.contextId(), "0".repeat(64), piece.nativeIdentifier(), "");
            var forged = new ActorCatalog.Selection(piece.sourceModel(), changed, 0);
            rejects(IllegalArgumentException.class, () -> catalog.pose(forged, 0, ZERO, ZERO, ONE, true));
            rejects(IllegalArgumentException.class, () -> catalog.actorType(forged, javaType("minecraft:armor_stand", true, true)));
        });
        test(() -> {
            var limits = catalog.limits();
            rejects(IllegalArgumentException.class, () -> make(List.of(), limits));
            rejects(IllegalArgumentException.class, () -> make(List.of(nativeEntry, nativeEntry), limits));
            rejects(IllegalArgumentException.class, () -> make(List.of(catalog.entries().get(1), catalog.entries().get(0)), limits));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Entry(Float.NaN, FALLBACK, DEFAULT_RGB, null));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Entry(1, FALLBACK, -1, null));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Entry(1, nativeEntry.sourceModel(), 0, null));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Entry(1, FALLBACK, 0, nativeEntry.piece()));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Piece(nativeEntry.sourceModel(), "0", "0".repeat(64), null, "held"));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Piece(nativeEntry.sourceModel(), nativeEntry.piece().contextId(), "0".repeat(64), "minecraft:pig", ""));
            rejects(IllegalArgumentException.class, () -> new ActorCatalog.Piece(nativeEntry.sourceModel(), nativeEntry.piece().contextId(), "0".repeat(64), nativeEntry.piece().nativeIdentifier(), "held"));
        });
        test(() -> {
            var piece = nativeEntry.piece();
            var other = new ActorCatalog.Piece("modelengine:other/bone", piece.contextId(), piece.sourceSha256(), piece.nativeIdentifier(), "");
            rejects(IllegalArgumentException.class, () -> make(List.of(nativeEntry, new ActorCatalog.Entry(nativeEntry.threshold() + 1, other.sourceModel(), 0, other)), catalog.limits()));
            var changed = new ActorCatalog.Piece(piece.sourceModel(), piece.contextId(), "0".repeat(64), piece.nativeIdentifier(), "");
            rejects(IllegalArgumentException.class, () -> make(List.of(nativeEntry, new ActorCatalog.Entry(nativeEntry.threshold() + 1, piece.sourceModel(), 0, changed)), catalog.limits()));
        });
        test(() -> {
            rejects(UnsupportedOperationException.class, () -> catalog.entries().clear());
            rejects(UnsupportedOperationException.class, () -> catalog.pieces().clear());
            var input = new ArrayList<>(catalog.entries()); var copied = make(input, catalog.limits()); input.clear();
            check(copied.entries().size() == 1135); check(select(copied, nativeEntry.threshold(), null).equals(selected));
        });
        System.out.println("{\"result\":\"ACTOR_CATALOG_AND_POSE_DATA_TESTS_PASSED_NOT_NATIVE_OR_LIVE\",\"cases\":" + cases + ",\"checks\":" + checks + ",\"boundary_vectors\":" + vectors + "}");
    }
}
