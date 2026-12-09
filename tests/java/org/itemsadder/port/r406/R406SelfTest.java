package org.itemsadder.port.r406;

import com.ticxo.modelengine.api.entity.BaseEntity;
import com.ticxo.modelengine.api.entity.CullType;
import com.ticxo.modelengine.api.entity.data.IEntityData;
import com.ticxo.modelengine.api.model.ActiveModel;
import com.ticxo.modelengine.api.model.ModeledEntity;
import com.ticxo.modelengine.api.model.render.DisplayRenderer;
import com.ticxo.modelengine.api.model.render.ModelRenderer;
import com.ticxo.modelengine.api.model.render.ModelRendererParser;
import com.ticxo.modelengine.api.nms.RenderParsers;
import com.ticxo.modelengine.core.model.render.DisplayRendererImpl.BoneImpl;
import com.ticxo.modelengine.core.model.render.DisplayRendererImpl.PivotImpl;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.entity.ItemDisplay.ItemDisplayTransform;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.LeatherArmorMeta;
import org.itemsadder.port.display.DisplayPose;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * Actual owner-JAR interfaces AND actual BoneImpl/PivotImpl/DataTracker data
 * holders, with explicitly synthetic renderer/viewer/item-meta test doubles.
 * Never boots ModelEngine/Bukkit/Geyser or an NMS parser. No API stubs defined.
 */
public final class R406SelfTest {
    private static int checks;
    private static int cases;
    private static final UUID STREAM = new UUID(1, 2), WORLD = new UUID(3, 4), VIEWER = new UUID(5, 6);
    private static final R406SnapshotReader READER = new R406SnapshotReader(new R406SnapshotReader.Budget(128, 16, 16));

    private static void check(boolean yes, String message) { checks++; if (!yes) throw new AssertionError(message); }
    private static <T extends Throwable> T fails(Class<T> type, Runnable action) {
        checks++;
        try { action.run(); } catch (Throwable failure) {
            if (type.isInstance(failure)) return type.cast(failure);
            throw new AssertionError("Wrong exception", failure);
        }
        throw new AssertionError("Expected " + type.getName());
    }
    private static void test(Runnable action) { action.run(); cases++; }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> type, java.util.function.BiFunction<String, Object[], Object> handler) {
        return (T) Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (object, method, args) -> {
            if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                case "hashCode" -> System.identityHashCode(object);
                case "equals" -> object == args[0];
                case "toString" -> "explicit-test-double:" + type.getName();
                default -> throw new AssertionError(method.getName());
            };
            return handler.apply(method.getName(), args);
        });
    }
    private static Object unexpected(String name) { throw new AssertionError("Unexpected API call: " + name); }
    private static Player player(UUID id) { return proxy(Player.class, (n, a) -> n.equals("getUniqueId") ? id : unexpected(n)); }

    private static final class TestItem extends ItemStack {
        Integer cmd = 1;
        int color = 0x123456;
        boolean enchants;
        boolean hasMeta = true;
        TestItem() { super(Material.LEATHER_HORSE_ARMOR, 1); }
        @Override public ItemMeta getItemMeta() {
            if (!hasMeta) return null;
            return proxy(LeatherArmorMeta.class, (n, a) -> switch (n) {
                case "hasCustomModelData" -> cmd != null;
                case "getCustomModelData" -> cmd;
                case "getColor" -> Color.fromRGB(color);
                case "hasEnchants" -> enchants;
                default -> unexpected(n);
            });
        }
    }

    private static final class Renderer implements DisplayRenderer {
        final Map<String, Bone> live = new LinkedHashMap<>(), spawning = new LinkedHashMap<>(), dead = new LinkedHashMap<>();
        final Map<Player, CullType> tracking = new LinkedHashMap<>();
        final Set<Player> starting = new HashSet<>(), stopping = new HashSet<>();
        final PivotImpl pivot = new PivotImpl(10);
        final BoneImpl bone = new BoneImpl(11);
        final TestItem item = new TestItem();
        final World world = proxy(World.class, (n, a) -> n.equals("getUID") ? WORLD : unexpected(n));
        final IEntityData data = proxy(IEntityData.class, (n, a) -> switch (n) {
            case "isDataValid" -> this.valid;
            case "getLocation" -> new Location(world, 1, 2, 3, 37.5f, 0.0f);
            case "getTracking" -> tracking;
            case "getStartTracking" -> starting;
            case "getStopTracking" -> stopping;
            default -> unexpected(n);
        });
        final BaseEntity<?> base = proxy(BaseEntity.class, (n, a) -> switch (n) {
            case "getData" -> data;
            case "getEntityId" -> 1;
            case "getUUID" -> new UUID(7, 8);
            default -> unexpected(n);
        });
        final ModeledEntity modeled = proxy(ModeledEntity.class, (n, a) -> n.equals("getBase") ? base : unexpected(n));
        final ActiveModel active = proxy(ActiveModel.class, (n, a) -> switch (n) {
            case "getModeledEntity" -> modeled;
            case "getBehaviorRenderers" -> Map.of();
            default -> unexpected(n);
        });
        boolean initialized = true, valid = true, twice;
        RenderParsers received;
        int sends, destroys, initializedCalls, reads, realEntities, firstPolls, fullPolls, fullPushes;
        int tick = 71;
        Renderer() {
            bone.getPosition().set(new Vector3f(1, 2, 3));
            bone.getLeftRotation().set(new Quaternionf(.1f, .2f, .3f, .9f));
            bone.getScale().set(new Vector3f(-2, 3, .5f));
            bone.getRightRotation().set(new Quaternionf(.2f, -.3f, .1f, .8f));
            bone.getModel().set(item);
            bone.getDisplay().set(ItemDisplayTransform.NONE);
            pivot.getPosition().set(new Vector3f(100, 62, -200));
            pivot.getPassengers().add(bone.getId());
            live.put("body", bone); tracking.put(player(VIEWER), CullType.NO_CULL);
        }
        @Override public void sendToClient(RenderParsers parsers) {
            sends++; received = parsers;
            if (initialized) {
                ModelRendererParser<Renderer> parser = parsers.getModelParser(this);
                parser.sendToClients(this);
                if (twice) parser.sendToClients(this);
            }
        }
        @Override public void destroy(RenderParsers parsers) { destroys++; if (initialized) parsers.getModelParser(this).destroy(this); }
        @Override public ActiveModel getActiveModel() { return active; }
        @Override public boolean isInitialized() { return initialized; }
        @Override public void initialize() { initializedCalls++; }
        @Override public void readModelData() { reads++; }
        @Override public void createRealEntities() { realEntities++; }
        @Override public boolean pollFirstSpawn() { firstPolls++; return true; }
        @Override public int getTick() { return tick; }
        @Override public Pivot getPivot() { return pivot; }
        @Override public Hitbox getHitbox() { return null; }
        @Override public void pushFullUpdate(Player player) { fullPushes++; }
        @Override public boolean pollFullUpdate(Player player) { fullPolls++; return false; }
        @Override public Map<String, Bone> getSpawnQueue() { return spawning; }
        @Override public Map<String, Bone> getRendered() { return live; }
        @Override public Map<String, Bone> getDestroyQueue() { return dead; }
    }

    private static final class JavaParser implements ModelRendererParser<DisplayRenderer> {
        int sends, destroys;
        Runnable during = () -> { };
        RuntimeException fail;
        @Override public void sendToClients(DisplayRenderer renderer) { sends++; during.run(); if (fail != null) throw fail; }
        @Override public void destroy(DisplayRenderer renderer) { destroys++; if (fail != null) throw fail; }
    }
    private static RenderParsers parsers(JavaParser parser) {
        RenderParsers original = new RenderParsers();
        original.registerModelParser(renderer -> renderer instanceof DisplayRenderer, parser);
        return original;
    }
    private static R406ObservedRenderer observed(Renderer r, java.util.function.Consumer<RenderSnapshot.Event> sink) {
        return new R406ObservedRenderer(r, READER, STREAM, () -> 123, sink, f -> { });
    }
    private static RenderSnapshot.Frame frame(Renderer r, long sequence) { return READER.capture(r, STREAM, sequence, 123); }

    private static void snapshots() {
        test(() -> {
            Renderer r = new Renderer(); var f = frame(r, 0); var b = f.rendered().get("body");
            check(f.sourceTick() == 71 && f.capturedNanos() == 123, "raw tick/nanos");
            check(f.baseYaw() == 37.5f, "sampled base yaw accompanies the same frame and pivot anchor");
            check(f.pivot().worldPosition().value().equals(new DisplayPose.Vec3(100, 62, -200)), "world pivot is not eye-adjusted twice");
            check(b.position().value().equals(new DisplayPose.Vec3(1, 2, 3)), "full translation");
            check(b.scale().value().equals(new DisplayPose.Vec3(-2, 3, .5f)), "signed nonuniform scale");
            check(b.left().value().w() == .9f && b.right().value().y() == -.3f, "both nonunit quaternions");
            check(b.item().value().dyedRgb() == 0x123456 && b.item().value().customModelData() == 1, "full RGB and integer CMD");
            check(f.audience().tracking().get(VIEWER) == RenderSnapshot.Cull.NO_CULL, "UUID audience copy");
            check(b.position().dirty() && r.bone.getPosition().isDirty(), "dirty state not consumed");
            check(r.firstPolls == 0 && r.fullPolls == 0 && r.fullPushes == 0, "no queue poll");
            r.bone.getPosition().get().x = 900;
            r.bone.getRightRotation().get().w = 7;
            r.item.color = 0xFFFFFF; r.item.cmd = 10011;
            r.tracking.clear(); r.pivot.getPassengers().clear(); r.live.clear();
            check(b.position().value().x() == 1 && b.right().value().w() == .8f, "no mutable JOML aliases");
            check(b.item().value().dyedRgb() == 0x123456 && b.item().value().customModelData() == 1, "no item/meta aliases");
            check(f.audience().tracking().containsKey(VIEWER) && f.pivot().passengers().equals(List.of(11)), "no collection aliases");
            fails(UnsupportedOperationException.class, () -> f.rendered().clear());
            fails(UnsupportedOperationException.class, () -> f.audience().tracking().clear());
            fails(UnsupportedOperationException.class, () -> f.pivot().passengers().clear());
        });
        test(() -> {
            Renderer r = new Renderer(); r.bone.getStep().set(true); r.bone.getVisibility().set(false);
            r.bone.getGlowing().set(true); r.bone.getGlowColor().set(0x0A17F2); r.bone.getBrightness().set(0xF000F0);
            r.bone.getDisplay().set(ItemDisplayTransform.GUI);
            var b = frame(r, 0).rendered().get("body");
            check(b.step().value() && !b.visible().value(), "step remains boolean");
            check(b.glowing().value() && b.glowColor().value() == 0x0A17F2 && b.brightness().value() == 0xF000F0, "modifiers retained, not white/fullbright defaults");
            check(b.display().value().equals("GUI"), "unaccepted contexts captured rather than dropped");
        });
        test(() -> {
            Renderer r = new Renderer(); r.live.clear(); r.spawning.put("body", r.bone);
            BoneImpl old = new BoneImpl(12); r.dead.put("body", old);
            UUID second = new UUID(5, 7), third = new UUID(5, 8);
            r.tracking.put(player(second), CullType.MOVEMENT_ONLY); r.tracking.put(player(third), CullType.CULLED);
            r.starting.add(player(second)); r.stopping.add(player(third));
            var f = frame(r, 0);
            check(f.spawning().get("body").entity().javaId() == 11 && f.destroying().get("body").javaId() == 12, "same-name replacement keeps both identities");
            check(f.audience().tracking().size() == 3 && f.audience().starting().equals(Set.of(second)) && f.audience().stopping().equals(Set.of(third)), "all cull/start/stop states retained separately");
            check(r.spawning.size() == 1 && r.dead.size() == 1 && r.starting.size() == 1, "no queue mutation");
        });
        test(() -> {
            Renderer r = new Renderer(); r.spawning.put("other", r.bone);
            fails(IllegalArgumentException.class, () -> frame(r, 0));
            r.spawning.clear(); r.dead.put("other", r.bone);
            fails(IllegalArgumentException.class, () -> frame(r, 0));
        });
        test(() -> {
            Renderer r = new Renderer(); r.bone.getPosition().get().x = Float.NaN;
            fails(IllegalArgumentException.class, () -> frame(r, 0));
            r.bone.getPosition().get().x = 1; r.bone.getScale().get().y = Float.POSITIVE_INFINITY;
            fails(IllegalArgumentException.class, () -> frame(r, 0));
            r.valid = false; fails(IllegalStateException.class, () -> frame(r, 0));
            r.valid = true; r.initialized = false; fails(IllegalStateException.class, () -> frame(r, 0));
        });
        test(() -> {
            Renderer r = new Renderer();
            var reader = new R406SnapshotReader(new R406SnapshotReader.Budget(1, 1, 1));
            r.dead.put("old", new BoneImpl(12));
            fails(IllegalArgumentException.class, () -> reader.capture(r, STREAM, 0, 0));
            r.dead.clear(); r.tracking.put(player(new UUID(9, 10)), CullType.NO_CULL);
            fails(IllegalArgumentException.class, () -> reader.capture(r, STREAM, 0, 0));
            fails(IllegalArgumentException.class, () -> new R406SnapshotReader.Budget(0, 1, 1));
        });
        test(() -> {
            Renderer r = new Renderer(); r.tracking.put(player(VIEWER), CullType.NO_CULL);
            fails(IllegalArgumentException.class, () -> frame(r, 0));
            r.tracking.clear(); r.starting.add(player(VIEWER)); r.starting.add(player(VIEWER));
            fails(IllegalArgumentException.class, () -> frame(r, 0));
        });
        test(() -> {
            TestItem item = new TestItem(); item.hasMeta = false;
            var absent = R406SnapshotReader.legacyItem(item);
            check(absent.customModelData() == null && absent.dyedRgb() == null, "no metadata is not white");
            item.setAmount(0); check(R406SnapshotReader.legacyItem(item).empty(), "zero-count item");
            check(R406SnapshotReader.legacyItem(null).empty(), "null item is empty");
            check(R406SnapshotReader.legacyItem(new ItemStack(Material.AIR)).empty(), "real Bukkit air item");
            item.setAmount(1); item.hasMeta = true; item.cmd = null;
            check(R406SnapshotReader.legacyItem(item).customModelData() == null, "missing CMD retained");
        });
    }

    private static void observers() {
        test(() -> {
            Renderer r = new Renderer(); var events = new ArrayList<RenderSnapshot.Event>(); JavaParser original = new JavaParser();
            var wrapper = observed(r, events::add); var parsers = parsers(original);
            original.during = () -> { check(events.size() == original.sends, "snapshot before parser consumes state"); r.bone.clearDirty(); };
            wrapper.sendToClient(parsers); wrapper.sendToClient(parsers);
            check(original.sends == 2 && r.sends == 2, "exactly one original call each");
            var a = (RenderSnapshot.Frame)events.get(0); var b = (RenderSnapshot.Frame)events.get(1);
            check(a.sequence() == 0 && b.sequence() == 1, "monotonic per-incarnation sequence");
            check(a.rendered().get("body").position().dirty() && !b.rendered().get("body").position().dirty(), "capture precedes clearDirty");
            check(parsers.getModelParser((DisplayRenderer)r) == original, "original registry untouched");
            wrapper.destroy(parsers); wrapper.destroy(parsers);
            check(original.destroys == 2 && events.size() == 3, "delegate cleanup preserved, terminal only once");
            check(((RenderSnapshot.End)events.get(2)).reason() == RenderSnapshot.EndReason.DESTROYED, "destroy event");
        });
        test(() -> {
            Renderer r = new Renderer(); r.bone.getScale().get().x = Float.NaN;
            var events = new ArrayList<RenderSnapshot.Event>(); var wrapper = observed(r, events::add); var original = new JavaParser();
            wrapper.sendToClient(parsers(original));
            check(original.sends == 1 && events.size() == 1 && events.get(0) instanceof RenderSnapshot.End, "bad capture never suppresses Java or publishes partial");
            check(wrapper.failure().terminal().reason() == RenderSnapshot.EndReason.CAPTURE_FAILED, "diagnostic queryable");
            wrapper.sendToClient(parsers(original)); check(original.sends == 2 && events.size() == 1, "quarantined capture stays detached");
        });
        test(() -> {
            Renderer r = new Renderer(); var original = new JavaParser(); AtomicInteger attempted = new AtomicInteger(), diagnostic = new AtomicInteger();
            var wrapper = new R406ObservedRenderer(r, READER, STREAM, () -> 1, e -> { attempted.incrementAndGet(); throw new IllegalStateException("sink"); }, f -> { diagnostic.incrementAndGet(); throw new IllegalStateException("diagnostic"); });
            wrapper.sendToClient(parsers(original));
            check(original.sends == 1 && attempted.get() == 2 && diagnostic.get() == 1, "sink+terminal failures isolated from Java");
            check(wrapper.failure().terminal().reason() == RenderSnapshot.EndReason.SINK_FAILED, "sink failure retained");
        });
        test(() -> {
            Renderer r = new Renderer(); var original = new JavaParser(); var events = new ArrayList<RenderSnapshot.Event>(); var wrapper = observed(r, events::add);
            RuntimeException exact = new IllegalArgumentException("original parser failure"); original.fail = exact;
            check(fails(IllegalArgumentException.class, () -> wrapper.sendToClient(parsers(original))) == exact, "same original exception");
            check(events.size() == 2 && ((RenderSnapshot.End)events.get(1)).reason() == RenderSnapshot.EndReason.JAVA_PARSER_FAILED, "failed Java callback retires previous target");
            check(wrapper.failure().cause() == exact, "original error identity");
        });
        test(() -> {
            Renderer r = new Renderer(); var original = new JavaParser(); var events = new ArrayList<RenderSnapshot.Event>(); var wrapper = observed(r, events::add);
            wrapper.close(); wrapper.close(); wrapper.sendToClient(parsers(original));
            check(r.destroys == 0 && original.sends == 1 && events.size() == 1, "disable does not destroy or stop Java model");
            check(((RenderSnapshot.End)events.get(0)).reason() == RenderSnapshot.EndReason.DETACHED, "detach terminal");
            fails(IllegalArgumentException.class, () -> new R406ObservedRenderer(wrapper, READER, STREAM, () -> 0, e -> { }, f -> { }));
        });
        test(() -> {
            Renderer r = new Renderer(); var events = new ArrayList<RenderSnapshot.Event>(); var original = new JavaParser(); var wrapper = observed(r, events::add);
            r.initialized = false; wrapper.sendToClient(parsers(original));
            check(events.isEmpty() && original.sends == 0, "no artificial capture before initialization");
            r.initialized = true; r.twice = true; wrapper.sendToClient(parsers(original));
            check(original.sends == 2 && events.size() == 2 && events.get(1) instanceof RenderSnapshot.End, "unexpected repeated parser callback retires observation, not Java");
        });
        test(() -> {
            Renderer r = new Renderer(); var wrapper = observed(r, e -> { });
            check(wrapper.getActiveModel() == r.active && wrapper.getPivot() == r.pivot && wrapper.getHitbox() == null, "delegate identity");
            check(wrapper.getRendered() == r.live && wrapper.getSpawnQueue() == r.spawning && wrapper.getDestroyQueue() == r.dead, "forward API queue views without own mutation");
            wrapper.initialize(); wrapper.readModelData(); wrapper.createRealEntities(); wrapper.pollFirstSpawn(); wrapper.pollFullUpdate(null); wrapper.pushFullUpdate(null);
            check(r.initializedCalls == 1 && r.reads == 1 && r.realEntities == 1 && r.firstPolls == 1 && r.fullPolls == 1 && r.fullPushes == 1, "explicit original caller polls forwarded once");
        });
        test(() -> {
            Renderer r = new Renderer(); var events = new ArrayList<RenderSnapshot.Event>(); var original = new JavaParser(); var wrapper = observed(r, events::add);
            CountDownLatch inJava = new CountDownLatch(1), finish = new CountDownLatch(1);
            original.during = () -> { inJava.countDown(); await(finish); };
            Thread thread = new Thread(() -> wrapper.sendToClient(parsers(original)), "synthetic-me-worker"); thread.start(); await(inJava);
            wrapper.close(); finish.countDown(); join(thread);
            check(events.size() == 2 && !wrapper.observing(), "detach during Java work leaves ordered terminal");
            check(original.sends == 1 && r.destroys == 0, "no cross-thread Java teardown");
        });
    }

    private static void forwardingAndThreads() {
        test(() -> {
            Renderer r = new Renderer(); var parser = new JavaParser(); var original = parsers(parser);
            observed(r, e -> { }).sendToClient(original);
            ModelRenderer foreign = proxy(ModelRenderer.class, (n, a) -> unexpected(n));
            ModelRendererParser<ModelRenderer> other = new ModelRendererParser<>() {
                @Override public void sendToClients(ModelRenderer renderer) { }
                @Override public void destroy(ModelRenderer renderer) { }
            };
            r.received.registerModelParser(value -> value == foreign, other);
            check(original.getModelParser(foreign) == other && r.received.getModelParser(foreign) == other, "foreign model parser registration and lookup pass through");
            var behavior = proxy(com.ticxo.modelengine.api.model.bone.render.BehaviorRenderer.class, (n, a) -> unexpected(n));
            var behaviorParser = new com.ticxo.modelengine.api.model.bone.render.BehaviorRendererParser<com.ticxo.modelengine.api.model.bone.render.BehaviorRenderer>() {
                @Override public void sendToClients(com.ticxo.modelengine.api.model.bone.render.BehaviorRenderer renderer) { }
                @Override public void destroy(com.ticxo.modelengine.api.model.bone.render.BehaviorRenderer renderer) { }
            };
            r.received.registerBehaviorParser(value -> value == behavior, behaviorParser);
            check(original.getBehaviorParser(behavior) == behaviorParser && r.received.getBehaviorParser(behavior) == behaviorParser, "behavior parser untouched by display tap");
        });
        test(() -> {
            Renderer r = new Renderer(); var parser = new JavaParser(); var events = new ArrayList<RenderSnapshot.Event>();
            var captureThread = new java.util.concurrent.atomic.AtomicReference<Thread>();
            var wrapper = observed(r, e -> { if (e instanceof RenderSnapshot.Frame) captureThread.set(Thread.currentThread()); events.add(e); });
            CountDownLatch inJava = new CountDownLatch(1), release = new CountDownLatch(1); AtomicInteger calls = new AtomicInteger();
            parser.during = () -> { if (calls.incrementAndGet() == 1) { inJava.countDown(); await(release); } };
            Thread owner = new Thread(() -> wrapper.sendToClient(parsers(parser)), "explicit-updater-fixture"); owner.start(); await(inJava);
            wrapper.sendToClient(parsers(parser)); release.countDown(); join(owner);
            check(captureThread.get() == owner, "capture runs on callback owner, never an unrelated scheduler");
            check(calls.get() == 2 && events.size() == 2 && events.get(1) instanceof RenderSnapshot.End, "overlap quarantined but original callbacks both preserved");
            check(wrapper.failure().terminal().reason() == RenderSnapshot.EndReason.OVERLAPPING_CALLBACK, "overlap diagnostic");
        });
        test(() -> {
            Renderer r = new Renderer(); var parser = new JavaParser(); var events = new ArrayList<RenderSnapshot.Event>(); var wrapper = observed(r, events::add);
            RuntimeException exact = new IllegalStateException("destroy failure"); parser.fail = exact;
            check(fails(IllegalStateException.class, () -> wrapper.destroy(parsers(parser))) == exact, "original destroy exception preserved");
            check(parser.destroys == 1 && events.size() == 1 && !wrapper.observing(), "terminal even if original destroy fails");
        });
        test(() -> {
            Renderer r = new Renderer(); var queue = new R406FrameQueue(3, 2); queue.accept(frame(r, 0));
            check(queue.offer(new RenderSnapshot.End(STREAM, 0, RenderSnapshot.EndReason.DESTROYED)) == R406FrameQueue.Result.FAULTED, "conflicting terminal sequence cannot disappear as duplicate");
        });
    }

    private static void queues() {
        test(() -> {
            Renderer r = new Renderer(); var queue = new R406FrameQueue(4, 1);
            for (int i = 0; i < 3; i++) check(queue.offer(frame(r, i)) == R406FrameQueue.Result.ACCEPTED, "FIFO accepted");
            queue.accept(new RenderSnapshot.End(STREAM, 3, RenderSnapshot.EndReason.DESTROYED));
            var batch = queue.drain(); check(!batch.retireAll() && batch.events().size() == 4, "targets not coalesced");
            for (int i = 0; i < 4; i++) check(batch.events().get(i).sequence() == i, "exact order");
            check(queue.size() == 0 && queue.streamCount() == 1, "bounded tombstone kept after drain");
            check(queue.offer(frame(r, 2)) == R406FrameQueue.Result.DUPLICATE, "late stale event does not resurrect");
            check(queue.offer(frame(r, 4)) == R406FrameQueue.Result.FAULTED && queue.drain().fault() == R406FrameQueue.Fault.AFTER_END, "incarnation cannot revive");
        });
        test(() -> {
            Renderer r = new Renderer(); var queue = new R406FrameQueue(1, 1);
            queue.accept(frame(r, 0)); fails(IllegalStateException.class, () -> queue.accept(frame(r, 1)));
            var batch = queue.drain(); check(batch.retireAll() && batch.events().isEmpty() && batch.fault() == R406FrameQueue.Fault.CAPACITY, "overflow explicitly invalidates EVERY downstream route");
            check(queue.offer(frame(r, 2)) == R406FrameQueue.Result.RETIRED, "overflow cannot silently resume");
        });
        test(() -> {
            Renderer r = new Renderer(); var queue = new R406FrameQueue(4, 1);
            check(queue.offer(frame(r, 1)) == R406FrameQueue.Result.FAULTED && queue.fault() == R406FrameQueue.Fault.SEQUENCE_GAP, "missing initial snapshot");
            queue = new R406FrameQueue(4, 1); queue.accept(frame(r, 0));
            check(queue.offer(frame(r, 2)) == R406FrameQueue.Result.FAULTED, "lost intermediate target is not hidden");
            queue = new R406FrameQueue(4, 1); queue.accept(frame(r, 0)); queue.drain();
            check(queue.offer(new RenderSnapshot.End(new UUID(80, 90), 0, RenderSnapshot.EndReason.DETACHED)) == R406FrameQueue.Result.FAULTED && queue.fault() == R406FrameQueue.Fault.STREAM_BUDGET, "stream ledger is bounded");
        });
        test(() -> {
            var queue = new R406FrameQueue(10, 10); queue.close(); queue.close();
            check(queue.drain().retireAll() && queue.fault() == R406FrameQueue.Fault.CLOSED, "connection teardown invalidates queue");
            check(queue.offer(new RenderSnapshot.End(STREAM, 0, RenderSnapshot.EndReason.DETACHED)) == R406FrameQueue.Result.RETIRED, "old connection cannot enqueue after reconnect");
            fails(IllegalArgumentException.class, () -> new R406FrameQueue(0, 1));
        });
        test(() -> {
            var queue = new R406FrameQueue(100, 100); var threads = new ArrayList<Thread>();
            for (int i = 0; i < 20; i++) {
                int id = i;
                Thread t = new Thread(() -> queue.accept(new RenderSnapshot.End(new UUID(99, id), 0, RenderSnapshot.EndReason.DETACHED)));
                threads.add(t); t.start();
            }
            threads.forEach(R406SelfTest::join);
            var batch = queue.drain(); check(batch.events().size() == 20 && !batch.retireAll(), "concurrent immutable producers");
            check(batch.events().stream().map(RenderSnapshot.Event::stream).distinct().count() == 20, "no cross-stream overwrite");
        });
    }

    private static RenderSnapshot.Frame copy(RenderSnapshot.Frame f, UUID stream, long sequence, UUID world, RenderSnapshot.Audience audience) {
        return new RenderSnapshot.Frame(stream, sequence, f.sourceTick(), f.capturedNanos(), world, f.base(), f.pivot(), f.rendered(), f.spawning(), f.destroying(), audience, f.behaviorRenderers());
    }

    private static void viewers() {
        test(() -> {
            var ledger = new ViewerLifecycle(2, 2, 4); Object connection = new Object();
            var viewer = ledger.open(VIEWER, WORLD, connection);
            ledger.open(new UUID(6, 7), new UUID(8, 9), new Object());
            Renderer r = new Renderer();
            var initial = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            check(initial.initial() && initial.current() && initial.lease().viewer() == viewer, "initial authoritative viewer snapshot");
            check(initial.lease().viewer().connection() == connection && ledger.routeCount() == 1, "exact connection identity, no other-world viewer");
            var next = (ViewerLifecycle.Desired)ledger.accept(frame(r, 1)).get(0);
            check(!next.initial() && next.lease() == initial.lease(), "stable per-connection route");
            check(ledger.accept(frame(r, 0)).isEmpty(), "stale target cannot overwrite new lifecycle");
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 1, 4); ledger.open(VIEWER, WORLD, new Object()); Renderer r = new Renderer();
            var first = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            r.stopping.add(player(VIEWER));
            var removal = (ViewerLifecycle.Removed)ledger.accept(frame(r, 1)).get(0);
            check(removal.reason() == ViewerLifecycle.Removal.STOP_TRACKING && !first.current() && removal.connectionCurrent(), "stop overrides tracking; old queued pose invalidated");
            r.stopping.clear(); var again = (ViewerLifecycle.Desired)ledger.accept(frame(r, 2)).get(0);
            check(again.initial() && again.lease() != first.lease() && removal.lease() != again.lease(), "reentry never reuses old lifetime key");
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 2, 4); Renderer r = new Renderer(); Object oldConnection = new Object(), newConnection = new Object();
            var old = ledger.open(VIEWER, WORLD, oldConnection);
            var first = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            var newer = ledger.open(VIEWER, WORLD, newConnection);
            check(!old.current() && !first.current() && ledger.routeCount() == 0, "reconnect invalidates outstanding old callbacks");
            check(!ledger.disconnect(old) && newer.current(), "delayed disconnect cannot kill new session");
            var next = (ViewerLifecycle.Desired)ledger.accept(frame(r, 1)).get(0);
            check(next.lease().viewer() == newer && next.lease().viewer().connection() == newConnection && next.initial(), "new connection requires full snapshot");
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 2, 4); Renderer r = new Renderer(); Object connection = new Object();
            var old = ledger.open(VIEWER, WORLD, connection);
            var previous = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            UUID otherWorld = new UUID(20, 30); var newer = ledger.open(VIEWER, otherWorld, connection);
            check(!old.current() && !previous.current(), "dimension epoch changes even on same connection");
            check(ledger.accept(frame(r, 1)).isEmpty(), "old-world model not sent into new dimension");
            var f = frame(r, 2); var next = (ViewerLifecycle.Desired)ledger.accept(copy(f, f.stream(), 2, otherWorld, f.audience())).get(0);
            check(next.initial() && next.lease().viewer() == newer, "new-world initial binding");
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 2, 4); ledger.open(VIEWER, WORLD, new Object()); Renderer r = new Renderer();
            var old = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            var end = new RenderSnapshot.End(STREAM, 1, RenderSnapshot.EndReason.DESTROYED);
            check(((ViewerLifecycle.Removed)ledger.accept(end).get(0)).reason() == ViewerLifecycle.Removal.RENDERER_ENDED && !old.current(), "destroy removes old route");
            var f = frame(r, 0); UUID incarnation = new UUID(100, 200);
            var replacement = (ViewerLifecycle.Desired)ledger.accept(copy(f, incarnation, 0, f.world(), f.audience())).get(0);
            check(replacement.initial() && replacement.lease() != old.lease(), "source Java ID/UUID reuse cannot reuse producer incarnation");
            check(ledger.accept(end).isEmpty() && replacement.current(), "duplicate old destroy cannot delete replacement");
            fails(IllegalStateException.class, () -> ledger.accept(frame(r, 2)));
        });
        test(() -> {
            var ledger = new ViewerLifecycle(2, 1, 4); ledger.open(VIEWER, WORLD, new Object());
            UUID second = new UUID(90, 91); var other = ledger.open(second, WORLD, new Object());
            Renderer r = new Renderer(); r.tracking.put(player(second), CullType.NO_CULL);
            fails(IllegalStateException.class, () -> ledger.accept(frame(r, 0)));
            check(ledger.routeCount() == 0, "whole-viewer plan preflight, no partial registration");
            ledger.disconnect(other);
            check(((ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0)).initial(), "failed preflight did not consume sequence");
            ledger.close(); check(ledger.routeCount() == 0 && ledger.viewerCount() == 0, "all routes invalidated on upstream queue fault");
            fails(IllegalStateException.class, () -> ledger.accept(frame(r, 1)));
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 2, 4); ledger.open(VIEWER, WORLD, new Object()); Renderer r = new Renderer();
            r.tracking.clear(); r.tracking.put(player(VIEWER), CullType.MOVEMENT_ONLY);
            var movement = (ViewerLifecycle.Desired)ledger.accept(frame(r, 0)).get(0);
            check(movement.cull() == RenderSnapshot.Cull.MOVEMENT_ONLY && movement.frame().rendered().get("body").scale().value().x() == -2, "raw cull preserved without averaging or guessed freeze");
            r.tracking.clear(); r.starting.add(player(VIEWER));
            var start = (ViewerLifecycle.Desired)ledger.accept(frame(r, 1)).get(0);
            check(start.cull() == null && start.starting(), "starting-only viewer is not assigned guessed cull state");
            r.starting.clear();
            check(((ViewerLifecycle.Removed)ledger.accept(frame(r, 2)).get(0)).reason() == ViewerLifecycle.Removal.NOT_TRACKED, "complete audience snapshot removes departed viewer");
        });
        test(() -> {
            var ledger = new ViewerLifecycle(1, 2, 4); ledger.open(VIEWER, WORLD, new Object()); Renderer r = new Renderer();
            var changes = ledger.accept(frame(r, 0)); fails(UnsupportedOperationException.class, changes::clear);
            fails(IllegalStateException.class, () -> ledger.accept(frame(r, 2)));
            fails(IllegalStateException.class, () -> ledger.accept(new RenderSnapshot.End(STREAM, 0, RenderSnapshot.EndReason.DESTROYED)));
            check(((ViewerLifecycle.Desired)changes.get(0)).current(), "invalid input has not partially mutated ledger");
            ledger.close(); check(!((ViewerLifecycle.Desired)changes.get(0)).current(), "explicit failure invalidation revokes deferred delivery");
        });
    }

    private static void producerFactory() {
        test(() -> {
            Renderer source = new Renderer(); JavaParser parser = new JavaParser();
            R406FrameQueue queue = new R406FrameQueue(8, 4); AtomicInteger streams = new AtomicInteger();
            R406ModelEngineProducer producer = new R406ModelEngineProducer(READER, queue, () -> 123,
                    () -> new UUID(90, streams.incrementAndGet()), failure -> { }, 4);
            ModelRenderer wrapped = producer.rendererFactory(model -> source).apply(source.active);
            check(wrapped instanceof R406ObservedRenderer && producer.observing(source.active), "public factory creates a tracked observed renderer");
            check(producer.activeModels() == 1, "one bounded renderer incarnation registered");
            wrapped.sendToClient(parsers(parser));
            check(source.sends == 1 && parser.sends == 1, "producer leaves original Java renderer/parser path intact");
            R406FrameQueue.Batch captured = producer.drain();
            check(!captured.retireAll() && captured.events().size() == 1 && captured.events().get(0) instanceof RenderSnapshot.Frame,
                    "immutable frame reaches the bounded FIFO");
            RenderSnapshot.Frame first = (RenderSnapshot.Frame) captured.events().get(0);
            check(first.sequence() == 0 && first.stream().equals(new UUID(90, 1)), "new factory incarnation starts at sequence zero");
            wrapped.destroy(parsers(parser));
            R406FrameQueue.Batch ended = producer.drain();
            check(ended.events().size() == 1 && ended.events().get(0) instanceof RenderSnapshot.End
                    && ended.events().get(0).sequence() == 1, "real renderer destroy emits one terminal event");
            check(source.destroys == 1 && parser.destroys == 1 && producer.activeModels() == 0,
                    "terminal cleanup preserves Java destroy and releases producer identity");
            producer.close();
            check(producer.drain().fault() == R406FrameQueue.Fault.CLOSED, "producer shutdown retires downstream queue for route cleanup");
        });
        test(() -> {
            R406FrameQueue queue = new R406FrameQueue(1, 2); AtomicInteger streams = new AtomicInteger();
            R406ModelEngineProducer producer = new R406ModelEngineProducer(READER, queue, () -> 123,
                    () -> new UUID(91, streams.incrementAndGet()), failure -> { }, 2);
            Renderer source = new Renderer(); ModelRenderer wrapped = producer.rendererFactory(model -> source).apply(source.active);
            JavaParser parser = new JavaParser(); wrapped.sendToClient(parsers(parser)); wrapped.sendToClient(parsers(parser));
            R406FrameQueue.Batch faulted = producer.drain();
            check(faulted.fault() == R406FrameQueue.Fault.CAPACITY && faulted.events().isEmpty(), "overflow never leaks a partial snapshot batch");
            check(!((R406ObservedRenderer) wrapped).observing() && producer.activeModels() == 0,
                    "producer quarantines the stream and releases it after overflow");
            producer.close();
        });
        test(() -> {
            R406FrameQueue queue = new R406FrameQueue(8, 2); AtomicInteger streams = new AtomicInteger();
            R406ModelEngineProducer producer = new R406ModelEngineProducer(READER, queue, () -> 123,
                    () -> new UUID(92, streams.incrementAndGet()), failure -> { }, 1);
            Renderer first = new Renderer(); Renderer second = new Renderer();
            var factory = producer.rendererFactory(model -> first);
            factory.apply(first.active);
            fails(IllegalStateException.class, () -> producer.rendererFactory(model -> second).apply(first.active));
            check(producer.activeModels() == 1, "duplicate ActiveModel identity is rejected without replacing the first wrapper");
            fails(IllegalStateException.class, () -> factory.apply(second.active));
            check(producer.activeModels() == 1, "model budget is checked before publishing a second wrapper");
            producer.close(); check(queue.drain().fault() == R406FrameQueue.Fault.CLOSED, "close faults the queue for downstream retirement");
        });
        test(() -> {
            R406FrameQueue queue = new R406FrameQueue(8, 2); AtomicInteger streams = new AtomicInteger();
            R406ModelEngineProducer producer = new R406ModelEngineProducer(READER, queue, () -> 123,
                    () -> new UUID(93, streams.incrementAndGet()), failure -> { }, 2);
            ModelRenderer foreign = proxy(ModelRenderer.class, (name, args) -> unexpected(name));
            ModelRenderer result = producer.rendererFactory(model -> foreign).apply(proxy(ActiveModel.class, (name, args) -> unexpected(name)));
            check(result == foreign && producer.activeModels() == 0, "non-DisplayRenderer factory result passes through unchanged");
            producer.close();
        });
    }

    private static void packetTargets() {
        test(() -> {
            Renderer r = new Renderer(); var bone = frame(r, 0).rendered().get("body");
            var packet = R406Java1201Targets.transform(bone);
            check(!packet.left().equals(bone.rawTransform().left()), "raw tracker left is NOT Java packet left");
            check(packet.right().equals(bone.right().value()) && packet.signedScale().equals(bone.scale().value()), "Y-pi adjustment is on left side of scale only");
            check(r.bone.getLeftRotation().get().x == .1f && bone.left().value().x() == .1f, "no live or immutable tracker mutation");
            check(R406Java1201Targets.interpolationDurationTicks(bone) == 1, "non-step duration metadata target");
            r.bone.getStep().set(true);
            check(R406Java1201Targets.interpolationDurationTicks(frame(r, 1).rendered().get("body")) == 0, "step is flag mapped to zero duration, not value true as integer one");
        });
        test(() -> {
            java.util.Random random = new java.util.Random(4061201);
            Renderer r = new Renderer();
            for (int i = 0; i < 1000; i++) {
                Vector3f t = new Vector3f(random.nextFloat()*4-2, random.nextFloat()*4-2, random.nextFloat()*4-2);
                Vector3f s = new Vector3f(random.nextFloat()*3-1.5f, random.nextFloat()*3-1.5f, random.nextFloat()*3-1.5f);
                Quaternionf l = new Quaternionf(random.nextFloat()-.5f, random.nextFloat()-.5f, random.nextFloat()-.5f, random.nextFloat()-.5f);
                Quaternionf q = new Quaternionf(random.nextFloat()-.5f, random.nextFloat()-.5f, random.nextFloat()-.5f, random.nextFloat()-.5f);
                r.bone.getPosition().set(t); r.bone.getScale().set(s); r.bone.getLeftRotation().set(l); r.bone.getRightRotation().set(q);
                var bone = frame(r, i).rendered().get("body");
                var pose = DisplayPose.adapt(i, R406Java1201Targets.transform(bone), 0x123456, true, new DisplayPose.Limits(128, 16));
                // Independent full source matrix: rendererL * parserYpi,
                // then scale/right, then the DISTINCT item-renderer Ypi.
                var source = new org.joml.Matrix4f().translate(t).rotate(new Quaternionf(l).rotateY((float)Math.PI)).scale(s).rotate(q).rotateY((float)Math.PI);
                float radians = (float)(Math.PI/180);
                var nativeInverse = new org.joml.Matrix4f().translate(-pose.positionPixels().x()/16, pose.positionPixels().y()/16, pose.positionPixels().z()/16)
                        .rotateXYZ(-pose.leftDegrees().x()*radians, -pose.leftDegrees().y()*radians, pose.leftDegrees().z()*radians)
                        .scale(pose.signedScale().x(), pose.signedScale().y(), pose.signedScale().z())
                        .rotateXYZ(-pose.rightDegrees().x()*radians, -pose.rightDegrees().y()*radians, pose.rightDegrees().z()*radians).rotateY((float)Math.PI);
                for (int p = 0; p < 8; p++) {
                    Vector3f point = new Vector3f((p&1)==0 ? -1 : 1, (p&2)==0 ? -.5f : .5f, (p&4)==0 ? -2 : 2);
                    Vector3f expected = source.transformPosition(point, new Vector3f());
                    Vector3f actual = nativeInverse.transformPosition(point, new Vector3f());
                    check(expected.distance(actual) < .00002f, "packet-adjusted affine point equivalence, not GPU acceptance");
                }
            }
        });
    }

    private static void catalog(Path vectors) throws Exception {
        var catalog = GeneratedR406Catalog.create();
        test(() -> {
            check(catalog.entries().size() == 1135, "complete threshold graph");
            check(catalog.entries().stream().filter(e -> e.piece() != null).map(e -> e.piece().contextId()).distinct().count() == 1124, "all pieces");
            check(catalog.entries().stream().filter(e -> e.piece() != null && !e.piece().holds().isEmpty()).map(e -> e.piece().contextId()).distinct().count() == 49, "all holds preserved");
            check(catalog.entries().stream().filter(e -> e.piece() != null && e.piece().holds().isEmpty()).map(e -> e.piece().contextId()).distinct().count() == 1075, "all native target bindings");
        });
        List<String> rows = Files.readAllLines(vectors);
        test(() -> {
            check(rows.size() == 6823, "independent boundary vectors");
            for (String line : rows) {
                String[] c = line.split("\t"); float cmd = Float.intBitsToFloat((int)Long.parseLong(c[0], 16));
                var selected = catalog.select("minecraft:leather_horse_armor", "minecraft:leather_horse_armor", cmd, null);
                String nativeId = selected.piece() == null ? null : selected.piece().nativeIdentifier();
                check(selected.sourceModel().equals(c[1]), "source graph range");
                check((nativeId == null ? "-" : nativeId).equals(c[2]), "separate me4 binding and holds");
                check(selected.rgb() == Integer.parseInt(c[3]), "source tint default");
            }
        });
        test(() -> {
            Renderer r = new Renderer(); var b = frame(r, 0).rendered().get("body"); var target = catalog.targetV1_20_R1(b, 0);
            check(target.holds().isEmpty() && target.nativeIdentifier().startsWith("ia_port:me4_"), "actual copied CMD links to 16-property target");
            var adjusted = new Quaternionf(.1f, .2f, .3f, .9f).rotateY((float)Math.PI);
            var packetSample = new DisplayPose.Sample(b.position().value(), new DisplayPose.Quaternion(adjusted.x, adjusted.y, adjusted.z, adjusted.w), b.scale().value(), b.right().value());
            var expected = DisplayPose.adapt(0, packetSample, 0x123456, true, new DisplayPose.Limits(128, 16));
            check(target.pose().equals(expected), "dual quaternion/norm/signed-scale adapter actually used");
            r.bone.getRender().set(false); r.bone.getVisibility().set(true);
            check(!catalog.targetV1_20_R1(frame(r, 1).rendered().get("body"), 1).pose().visible(), "render gate not discarded");
            r.bone.getRender().set(true); r.bone.getVisibility().set(false);
            check(!catalog.targetV1_20_R1(frame(r, 2).rendered().get("body"), 2).pose().visible(), "visibility gate not discarded");
        });
        test(() -> {
            Renderer r = new Renderer(); r.item.hasMeta = false;
            check(catalog.targetV1_20_R1(frame(r, 0).rendered().get("body"), 0).holds().contains("non_modelengine_graph_leaf"), "missing CMD not wildcard");
            r.item.hasMeta = true; r.item.cmd = 10011;
            check(catalog.selectLegacy(R406SnapshotReader.legacyItem(r.item)).piece() == null, "terminal 10011 stays fallback");
            check(catalog.select("minecraft:paper", "minecraft:leather_horse_armor", 1, null) == null, "foreign carrier");
            check(catalog.select("minecraft:leather_horse_armor", "custom:other", 1, null) == null, "foreign effective definition");
            check(catalog.select("minecraft:leather_horse_armor", "minecraft:leather_horse_armor", 1, null).rgb() == 0xA06540, "absent dye is exact graph default");
            check(catalog.select("minecraft:leather_horse_armor", "minecraft:leather_horse_armor", 1, 0x0102FE).rgb() == 0x0102FE, "no six-bit tint quantization");
        });
        test(() -> {
            Renderer r = new Renderer(); r.bone.getGlowing().set(true); r.bone.getBrightness().set(200); r.item.enchants = true; r.bone.getDisplay().set(ItemDisplayTransform.GUI);
            var target = catalog.targetV1_20_R1(frame(r, 0).rendered().get("body"), 0);
            check(target.holds().size() == 4 && target.nativeIdentifier() == null && target.pose() == null, "unbound modifiers not silently omitted");
            r = new Renderer(); r.bone.getPosition().get().x = 1000;
            target = catalog.targetV1_20_R1(frame(r, 0).rendered().get("body"), 0);
            check(target.holds().equals(List.of("transform_not_representable_in_reviewed_envelope")), "no transform clamping");
        });
        test(() -> {
            String model = "modelengine:example", cid = "a".repeat(32), sha = "b".repeat(64);
            fails(IllegalArgumentException.class, () -> new R406DisplayCatalog.Piece(model, cid, sha, "ia_port:me_" + cid, List.of()));
            fails(IllegalArgumentException.class, () -> new R406DisplayCatalog.Piece(model, cid, sha, "ia_port:me4_" + cid, List.of("hold")));
            fails(IllegalArgumentException.class, () -> catalog.select("minecraft:leather_horse_armor", "minecraft:leather_horse_armor", 1, -1));
            fails(IllegalArgumentException.class, () -> new R406DisplayCatalog.Entry(Float.NaN, "minecraft:item/paper", 0, null));
            var one = new R406DisplayCatalog.Entry(1, "minecraft:item/paper", 0, null);
            fails(IllegalArgumentException.class, () -> new R406DisplayCatalog("minecraft:paper", "minecraft:paper", "minecraft:item/paper", 0, List.of(one, one), new DisplayPose.Limits(128, 16)));
        });
    }

    private static void await(CountDownLatch latch) {
        try { if (!latch.await(10, TimeUnit.SECONDS)) throw new AssertionError("Thread test timeout"); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new AssertionError(e); }
    }
    private static void join(Thread thread) {
        try { thread.join(10000); if (thread.isAlive()) throw new AssertionError("Thread did not finish"); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new AssertionError(e); }
    }
    public static void main(String[] args) throws Exception {
        snapshots(); observers(); forwardingAndThreads(); queues(); viewers(); producerFactory(); packetTargets(); catalog(Path.of(args[0]));
        System.out.println("{\"cases\":" + cases + ",\"checks\":" + checks + ",\"boundary_vectors\":6823,\"actual_r406_data_holders\":true,\"server_or_client_started\":false}");
    }
}
