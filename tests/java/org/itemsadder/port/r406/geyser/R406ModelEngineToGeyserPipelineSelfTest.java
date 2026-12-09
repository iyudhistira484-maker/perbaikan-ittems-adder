package org.itemsadder.port.r406.geyser;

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
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.entity.ItemDisplay.ItemDisplayTransform;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.LeatherArmorMeta;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.r406.GeneratedR406Catalog;
import org.itemsadder.port.r406.R406DisplayCatalog;
import org.itemsadder.port.r406.R406FrameQueue;
import org.itemsadder.port.r406.R406ModelEngineProducer;
import org.itemsadder.port.r406.R406SnapshotReader;
import org.itemsadder.port.r406.RenderSnapshot;
import org.itemsadder.port.r406.ViewerLifecycle;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * End-to-end fake-host check of the actual R4.0.6 parser observer -> producer
 * FIFO -> serialized Geyser snapshot projector -> per-viewer carrier contract.
 * Uses the owner ModelEngine API/data-holder classes, but starts no server,
 * Geyser runtime, Bedrock client, or Bukkit entity.
 */
public final class R406ModelEngineToGeyserPipelineSelfTest {
    private static int cases, checks;
    private static final UUID STREAM = new UUID(406, 8001);
    private static final UUID PLAYER_ID = new UUID(406, 8002);
    private static final UUID WORLD_ID = new UUID(406, 8003);
    private static final String ACTOR = "ia_port:me4_8afbbeee9a77f19a312ba7e02617c744";
    private static final R406SnapshotReader READER = new R406SnapshotReader(
            new R406SnapshotReader.Budget(16, 8, 4));

    @FunctionalInterface private interface Action { void run(); }
    private static void check(boolean condition, String message) {
        checks++;
        if (!condition) throw new AssertionError(message);
    }
    private static void run(Action action) { action.run(); cases++; }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> type, java.util.function.BiFunction<String, Object[], Object> handler) {
        return (T) Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (object, method, args) -> {
            if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                case "hashCode" -> System.identityHashCode(object);
                case "equals" -> object == args[0];
                case "toString" -> "pipeline-test-double:" + type.getName();
                default -> throw new AssertionError(method.getName());
            };
            return handler.apply(method.getName(), args);
        });
    }

    private static Player player(UUID id) {
        return proxy(Player.class, (name, args) -> name.equals("getUniqueId") ? id : unexpected(name));
    }

    private static Object unexpected(String name) { throw new AssertionError("Unexpected API call: " + name); }

    private static GeyserConnection connection() {
        return proxy(GeyserConnection.class, (name, args) -> {
            if (name.equals("javaUuid")) return PLAYER_ID;
            throw new AssertionError("Unexpected GeyserConnection call: " + name);
        });
    }

    private static final class TestItem extends ItemStack {
        TestItem() { super(Material.LEATHER_HORSE_ARMOR, 1); }
        @Override public ItemMeta getItemMeta() {
            return proxy(LeatherArmorMeta.class, (name, args) -> switch (name) {
                case "hasCustomModelData" -> true;
                case "getCustomModelData" -> 26;
                case "getColor" -> Color.fromRGB(0x556677);
                case "hasEnchants" -> false;
                default -> unexpected(name);
            });
        }
    }

    private static final class Renderer implements DisplayRenderer {
        final Map<String, Bone> rendered = new LinkedHashMap<>();
        final Map<String, Bone> spawning = new LinkedHashMap<>();
        final Map<String, Bone> destroying = new LinkedHashMap<>();
        final Map<Player, CullType> tracking = new LinkedHashMap<>();
        final Set<Player> starting = new java.util.HashSet<>();
        final Set<Player> stopping = new java.util.HashSet<>();
        final PivotImpl pivot = new PivotImpl(20);
        final BoneImpl bone = new BoneImpl(21);
        final World world = proxy(World.class, (name, args) -> name.equals("getUID") ? WORLD_ID : unexpected(name));
        float yaw = 37.5f;
        final IEntityData data = proxy(IEntityData.class, (name, args) -> switch (name) {
            case "isDataValid" -> true;
            case "getLocation" -> new Location(world, 0, 64, 0, yaw, 0);
            case "getTracking" -> tracking;
            case "getStartTracking" -> starting;
            case "getStopTracking" -> stopping;
            default -> unexpected(name);
        });
        final BaseEntity<?> base = proxy(BaseEntity.class, (name, args) -> switch (name) {
            case "getData" -> data;
            case "getEntityId" -> 10;
            case "getUUID" -> new UUID(406, 8010);
            default -> unexpected(name);
        });
        final ModeledEntity modeled = proxy(ModeledEntity.class,
                (name, args) -> name.equals("getBase") ? base : unexpected(name));
        final ActiveModel active = proxy(ActiveModel.class, (name, args) -> switch (name) {
            case "getModeledEntity" -> modeled;
            case "getBehaviorRenderers" -> Map.of();
            default -> unexpected(name);
        });
        int tick;
        int sends;
        int destroys;

        Renderer() {
            bone.getPosition().set(new Vector3f(1, 2, 3));
            bone.getLeftRotation().set(new Quaternionf(0, 0, 0, 1));
            bone.getScale().set(new Vector3f(1, 1, 1));
            bone.getRightRotation().set(new Quaternionf(0, 0, 0, 1));
            bone.getModel().set(new TestItem());
            bone.getDisplay().set(ItemDisplayTransform.NONE);
            bone.getRender().set(true);
            bone.getStep().set(false);
            bone.getVisibility().set(true);
            bone.getGlowing().set(false);
            bone.getGlowColor().set(0);
            bone.getBrightness().set(-1);
            pivot.getPosition().set(new Vector3f(10, 64, -4));
            pivot.getPassengers().add(bone.getId());
            rendered.put("body", bone);
            tracking.put(player(PLAYER_ID), CullType.NO_CULL);
        }

        @Override public void sendToClient(RenderParsers parsers) {
            sends++;
            ModelRendererParser<Renderer> parser = parsers.getModelParser(this);
            if (parser == null) throw new AssertionError("Original Java renderer parser is missing");
            parser.sendToClients(this);
        }
        @Override public void destroy(RenderParsers parsers) {
            destroys++;
            ModelRendererParser<Renderer> parser = parsers.getModelParser(this);
            if (parser == null) throw new AssertionError("Original Java renderer parser is missing at destroy");
            parser.destroy(this);
        }
        @Override public ActiveModel getActiveModel() { return active; }
        @Override public boolean isInitialized() { return true; }
        @Override public void initialize() { throw new AssertionError("Unexpected initialize"); }
        @Override public void readModelData() { throw new AssertionError("Unexpected readModelData"); }
        @Override public void createRealEntities() { throw new AssertionError("Unexpected createRealEntities"); }
        @Override public boolean pollFirstSpawn() { throw new AssertionError("Unexpected pollFirstSpawn"); }
        @Override public int getTick() { return tick++; }
        @Override public Pivot getPivot() { return pivot; }
        @Override public Hitbox getHitbox() { return null; }
        @Override public void pushFullUpdate(Player target) { throw new AssertionError("Unexpected pushFullUpdate"); }
        @Override public boolean pollFullUpdate(Player target) { throw new AssertionError("Unexpected pollFullUpdate"); }
        @Override public Map<String, Bone> getSpawnQueue() { return spawning; }
        @Override public Map<String, Bone> getRendered() { return rendered; }
        @Override public Map<String, Bone> getDestroyQueue() { return destroying; }
    }

    private static final class JavaParser implements ModelRendererParser<Renderer> {
        int sends;
        int destroys;
        @Override public void sendToClients(Renderer renderer) { sends++; }
        @Override public void destroy(Renderer renderer) { destroys++; }
    }

    private static final class FakeCarrier implements R406GeyserSnapshotTransport.Carrier {
        final String actor;
        RenderSnapshot.Frame frame;
        DisplayPose pose;
        int updates;
        int closes;
        boolean open = true;
        FakeCarrier(String actor, RenderSnapshot.Frame frame, DisplayPose pose) {
            this.actor = actor; this.frame = frame; this.pose = pose;
        }
        @Override public String actorIdentifier() { return actor; }
        @Override public boolean isOpen() { return open; }
        @Override public boolean offer(RenderSnapshot.Frame nextFrame, DisplayPose nextPose) {
            if (!open || nextPose.revision() <= pose.revision() || !frame.world().equals(nextFrame.world())) return false;
            frame = nextFrame; pose = nextPose; updates++; return true;
        }
        @Override public void close() { open = false; closes++; }
    }

    private static final class FakeFactory implements R406GeyserSnapshotTransport.CarrierFactory {
        final List<FakeCarrier> carriers = new ArrayList<>();
        @Override public R406GeyserSnapshotTransport.Carrier create(GeyserConnection connection,
                ViewerLifecycle.Desired desired, String boneName, R406DisplayCatalog.Target target) {
            if (!desired.current() || target.holds().size() != 0 || !target.nativeIdentifier().equals(ACTOR)
                    || !target.pose().visible()) {
                throw new AssertionError("Producer batch did not provide the expected current complete TEST5 target");
            }
            FakeCarrier carrier = new FakeCarrier(target.nativeIdentifier(), desired.frame(), target.pose());
            carriers.add(carrier);
            return carrier;
        }
        FakeCarrier onlyCarrier() {
            if (carriers.size() != 1) throw new AssertionError("Expected exactly one fake carrier, found " + carriers.size());
            return carriers.get(0);
        }
    }

    private static final class Harness implements AutoCloseable {
        final Renderer source = new Renderer();
        final JavaParser javaParser = new JavaParser();
        final RenderParsers javaParsers = new RenderParsers();
        final R406FrameQueue queue;
        final R406ModelEngineProducer producer;
        final ModelRenderer observed;
        final FakeFactory factory = new FakeFactory();
        final GeyserConnection connection = connection();
        final R406GeyserSnapshotTransport transport = new R406GeyserSnapshotTransport(
                GeneratedR406Catalog.create(), factory, 4, 16, 8, 8);

        Harness(int queueCapacity) {
            queue = new R406FrameQueue(queueCapacity, 4);
            producer = new R406ModelEngineProducer(READER, queue, () -> 1000,
                    () -> STREAM, failure -> { }, 4);
            observed = producer.rendererFactory(model -> source).apply(source.active);
            javaParsers.registerModelParser(renderer -> renderer == source, javaParser);
            transport.openViewer(PLAYER_ID, WORLD_ID, connection);
        }
        void render() { observed.sendToClient(javaParsers); }
        R406GeyserSnapshotTransport.Report drain() {
            List<R406GeyserSnapshotTransport.Report> reports = transport.acceptBatch(producer.drain());
            if (reports.size() != 1) throw new AssertionError("Expected one report per producer frame");
            return reports.get(0);
        }
        @Override public void close() {
            producer.close();
            transport.close();
        }
    }

    private static void actualProducerTargetAndDestroyReachCarrier() {
        run(() -> {
            Harness h = new Harness(8);
            h.render();
            var created = h.drain();
            FakeCarrier carrier = h.factory.onlyCarrier();
            check(created.created() == 1 && created.activeCarriers() == 1,
                    "actual producer snapshot creates one downstream viewer carrier");
            check(carrier.actor.equals(ACTOR) && carrier.pose.revision() == 0
                            && carrier.pose.positionPixels().x() == -16,
                    "complete pinned TEST5 target and initial pose cross every pipeline stage");
            check(h.source.sends == 1 && h.javaParser.sends == 1,
                    "the original ModelEngine-to-Java parser callback still runs once");

            h.source.bone.getPosition().set(new Vector3f(2, 2, 3));
            h.source.pivot.getPosition().set(new Vector3f(12, 64, -4));
            h.source.yaw = 42.5f;
            h.render();
            var updated = h.drain();
            check(updated.updated() == 1 && carrier.updates == 1 && carrier.pose.revision() == 1,
                    "next actual producer target updates the same carrier with monotonic revision");
            check(carrier.pose.positionPixels().x() == -32
                            && carrier.frame.pivot().worldPosition().value().x() == 12
                            && carrier.frame.baseYaw() == 42.5f,
                    "local bone pose, sampled world anchor and sampled yaw remain distinct and aligned");
            check(h.source.sends == 2 && h.javaParser.sends == 2,
                    "observation does not consume or replace the Java renderer path");

            h.observed.destroy(h.javaParsers);
            var endBatch = h.producer.drain();
            check(endBatch.events().size() == 1 && endBatch.events().get(0) instanceof RenderSnapshot.End
                            && endBatch.events().get(0).sequence() == 2,
                    "actual renderer destruction emits the ordered terminal frame");
            var ended = h.transport.acceptBatch(endBatch);
            check(ended.size() == 1 && ended.get(0).closed() == 1
                            && ended.get(0).activeCarriers() == 0 && !carrier.open,
                    "ordered terminal frame removes the exact downstream carrier lease");
            check(h.source.destroys == 1 && h.javaParser.destroys == 1,
                    "the original Java destroy callback still executes once");
            h.close();
        });
    }

    private static void producerOverflowClosesExistingCarrier() {
        run(() -> {
            Harness h = new Harness(1);
            h.render();
            h.drain();
            FakeCarrier carrier = h.factory.onlyCarrier();
            h.source.tick++;
            h.render(); // occupies the one FIFO slot
            h.source.tick++;
            h.render(); // overflow retires the producer stream and clears the batch
            R406FrameQueue.Batch faulted = h.producer.drain();
            check(faulted.fault() == R406FrameQueue.Fault.CAPACITY && faulted.events().isEmpty(),
                    "actual producer overflow returns a retired batch, never a partial frame");
            try {
                h.transport.acceptBatch(faulted);
                throw new AssertionError("retired producer batch did not fail closed");
            } catch (IllegalStateException expected) { checks++; }
            check(!h.transport.ready() && h.transport.activeCarriers() == 0 && !carrier.open,
                    "producer FIFO overflow faults the integrated transport and closes the existing carrier");
            check(h.producer.activeModels() == 0 && h.javaParser.sends == 3,
                    "overflow detaches observation but preserves all original Java parser sends");
            h.close();
        });
    }

    public static void main(String[] args) {
        actualProducerTargetAndDestroyReachCarrier();
        producerOverflowClosesExistingCarrier();
        System.out.println("{\"result\":\"R406_MODELENGINE_PRODUCER_QUEUE_TO_GEYSER_CARRIER_PIPELINE_TESTS_PASSED_NOT_LIVE_SERVER_OR_CLIENT\","
                + "\"cases\":" + cases + ",\"checks\":" + checks + ",\"server_or_client_started\":false}");
    }
}
