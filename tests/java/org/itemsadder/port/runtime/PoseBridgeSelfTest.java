package org.itemsadder.port.runtime;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import org.geysermc.api.Geyser;
import org.geysermc.geyser.api.GeyserApi;
import org.geysermc.geyser.api.connection.GeyserConnection;
import org.geysermc.geyser.api.entity.custom.CustomEntityDefinition;
import org.geysermc.geyser.api.entity.definition.GeyserEntityDefinition;
import org.geysermc.geyser.api.entity.definition.JavaEntityType;
import org.geysermc.geyser.api.entity.property.BatchPropertyUpdater;
import org.geysermc.geyser.api.entity.property.GeyserEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserBooleanEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserFloatEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserIntEntityProperty;
import org.geysermc.geyser.api.entity.type.GeyserEntity;
import org.geysermc.geyser.api.event.java.ServerSpawnEntityEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntitiesEvent;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.util.Identifier;

/** Test doubles implement actual pinned API interfaces, NOT a Geyser/client emulator. */
public final class PoseBridgeSelfTest {
    private static int checks;
    private static int cases;
    private static final Map<String, Definition> definitions = new LinkedHashMap<>();
    private static final PoseProperties.Limits LIMITS = new PoseProperties.Limits(10000, 10000, 10000);
    private static final String ID = "ia_port:test_actor";
    private static final String JAVA_ID = "minecraft:item_display";

    @FunctionalInterface interface Action { void run() throws Exception; }
    private static synchronized void check(boolean value) { checks++; if (!value) throw new AssertionError("check " + checks); }
    private static void rejects(Class<? extends Throwable> type, Action action) {
        checks++;
        try { action.run(); } catch (Throwable failure) {
            if (type.isInstance(failure)) return;
            throw new AssertionError("Unexpected exception", failure);
        }
        throw new AssertionError("Expected " + type);
    }
    private static void run(Action action) throws Exception { action.run(); cases++; }

    @SuppressWarnings("unchecked") private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (object, method, args) -> {
            if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                case "equals" -> object == args[0];
                case "hashCode" -> System.identityHashCode(object);
                case "toString" -> "TestDouble:" + type.getName();
                default -> throw new AssertionError(method);
            };
            return handler.invoke(object, method, args == null ? new Object[0] : args);
        });
    }
    private static Identifier identifier(String text) {
        String[] parts = text.split(":", 2);
        return proxy(Identifier.class, (o,m,a) -> switch (m.getName()) {
            case "namespace" -> parts[0]; case "path" -> parts[1]; case "vanilla" -> parts[0].equals("minecraft");
            default -> throw new AssertionError(m);
        });
    }
    private static String key(Identifier id) { return PoseProperties.key(id); }
    private static GeyserConnection viewer() {
        return proxy(GeyserConnection.class, (o,m,a) -> { throw new AssertionError("No connection lookup/IO allowed: " + m); });
    }

    private static final class Definition {
        boolean registered;
        final List<GeyserEntityProperty<?>> properties = new ArrayList<>();
        final CustomEntityDefinition api;
        Definition(String name) {
            api = proxy(CustomEntityDefinition.class, (o,m,a) -> switch (m.getName()) {
                case "identifier" -> identifier(name); case "properties" -> Collections.unmodifiableList(properties);
                case "registered" -> registered; case "vanilla" -> name.startsWith("minecraft:");
                default -> throw new AssertionError(m);
            });
        }
    }
    private static Definition definition(String name) { return definitions.computeIfAbsent(name, Definition::new); }
    private static final GeyserDefineEntitiesEvent ENTITIES = proxy(GeyserDefineEntitiesEvent.class, (o,m,a) -> switch (m.getName()) {
        case "entities", "customEntities" -> definitions.values().stream().filter(d -> d.registered).map(d -> d.api).toList();
        case "register" -> {
            Definition d = definition(key(((CustomEntityDefinition)a[0]).identifier()));
            check(!d.registered); d.registered = true; yield null;
        }
        default -> throw new AssertionError(m);
    });

    private static final GeyserDefineEntityPropertiesEvent PROPERTIES = proxy(GeyserDefineEntityPropertiesEvent.class, (o,m,a) -> {
        Definition d = definition(key((Identifier)a[0]));
        if (m.getName().equals("properties")) return List.copyOf(d.properties);
        Class<?> type = switch (m.getName()) {
            case "registerFloatProperty" -> GeyserFloatEntityProperty.class;
            case "registerIntegerProperty" -> GeyserIntEntityProperty.class;
            case "registerBooleanProperty" -> GeyserBooleanEntityProperty.class;
            default -> throw new AssertionError(m);
        };
        Identifier id = (Identifier)a[1];Object initial = a[a.length-1];
        if (type == GeyserIntEntityProperty.class) { check((int)a[2] == 0); check((int)a[3] == 255); }
        if (type == GeyserFloatEntityProperty.class) { check((float)a[2] == -10000); check((float)a[3] == 10000); }
        GeyserEntityProperty<?> property = (GeyserEntityProperty<?>)proxy(type, (p,pm,pa) -> switch (pm.getName()) {
            case "identifier" -> id; case "defaultValue" -> initial;
            default -> throw new AssertionError(pm);
        });
        d.properties.add(property);return property;
    });

    private static PoseFrame pose(long revision, int color) {
        return new PoseFrame(revision, new PoseFrame.Vec3(-0.0f, Float.MIN_VALUE, -1.2345678f),
            new PoseFrame.Vec3(-270.125f, 1234.5677f, 1e-8f), new PoseFrame.Vec3(-2.5f, .625f, 4.1234565f), color, 255-color, color, true);
    }
    private static PoseBridge ready(int budget) {
        definitions.clear();PoseBridge b = new PoseBridge(List.of(new PoseBridge.ActorType(ID, JAVA_ID, LIMITS)), budget);
        b.defineEntities(ENTITIES);b.defineProperties(PROPERTIES);return b;
    }

    private static final class Spawn extends ServerSpawnEntityEvent {
        final int id;final UUID uuid;final JavaEntityType javaType;
        GeyserEntityDefinition definition;boolean cancelled;
        final List<Consumer<GeyserEntity>> consumers = new ArrayList<>();
        Spawn(GeyserConnection viewer, int id, UUID uuid, String javaIdentifier) {
            super(viewer);this.id=id;this.uuid=uuid;
            Definition original = PoseBridgeSelfTest.definition("minecraft:armor_stand");original.registered = true;this.definition=original.api;
            javaType=proxy(JavaEntityType.class,(o,m,a) -> switch(m.getName()) {
                case "identifier" -> identifier(javaIdentifier);case "defaultBedrockDefinition" -> original.api;
                case "vanilla" -> true;default -> throw new AssertionError(m);
            });
        }
        @Override public int entityId() { return id; }
        @Override public UUID uuid() { return uuid; }
        @Override public JavaEntityType entityType() { return javaType; }
        @Override public GeyserEntityDefinition definition() { return definition; }
        @Override public void definition(GeyserEntityDefinition d) { definition=d; }
        @Override public void preSpawnConsumer(Consumer<GeyserEntity> c) { consumers.add(c); }
        @Override public boolean isCancelled() { return cancelled; }
        @Override public void setCancelled(boolean value) { cancelled=value; }
        Entity spawn(boolean deferred) { Entity e=new Entity(id,uuid,definition,deferred);consumers.forEach(c -> c.accept(e.api));return e; }
    }

    private static final class Entity {
        final GeyserEntity api;
        final List<Consumer<BatchPropertyUpdater>> callbacks = Collections.synchronizedList(new ArrayList<>());
        final List<Map<String,Object>> updates = new ArrayList<>();
        Entity(int id, UUID uuid, GeyserEntityDefinition definition, boolean deferred) {
            api=proxy(GeyserEntity.class,(o,m,a) -> switch(m.getName()) {
                case "javaId" -> id;case "uuid" -> uuid;case "definition" -> definition;
                case "updatePropertiesBatched" -> {
                    check(a.length==2 && Boolean.FALSE.equals(a[1]));
                    @SuppressWarnings("unchecked") Consumer<BatchPropertyUpdater> callback=(Consumer<BatchPropertyUpdater>)a[0];
                    if (deferred) callbacks.add(callback);else apply(callback);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
        }
        void apply(Consumer<BatchPropertyUpdater> callback) {
            Map<String,Object> batch=new LinkedHashMap<>();
            callback.accept(new BatchPropertyUpdater() {
                @Override public <T> void update(GeyserEntityProperty<T> property, T value) {
                    check(!batch.containsKey(key(property.identifier())));batch.put(key(property.identifier()),value);
                }
            });
            if (!batch.isEmpty()) updates.add(batch);
        }
        void flush() { List<Consumer<BatchPropertyUpdater>> copy=List.copyOf(callbacks);callbacks.clear();copy.forEach(this::apply); }
    }

    private static void verify(Map<String,Object> data, PoseFrame frame) {
        check(data.size()==13);
        PoseFrame.Vec3[] vectors={frame.position(),frame.rotation(),frame.scale()};
        for (int ch=0;ch<3;ch++)for (int axis=0;axis<3;axis++) {
            Float value=(Float)data.get("ia_port:"+PoseProperties.FLOAT_NAMES.get(ch*3+axis));
            check(Float.floatToRawIntBits(value)==Float.floatToRawIntBits(vectors[ch].component(axis)));
        }
        check(data.get("ia_port:red").equals(frame.red()));check(data.get("ia_port:green").equals(frame.green()));
        check(data.get("ia_port:blue").equals(frame.blue()));check(data.get("ia_port:visible").equals(frame.visible()));
    }

    public static void main(String[] args) throws Exception {
        Geyser.set(proxy(GeyserApi.class,(o,m,a) -> {
            if (!m.getName().equals("provider")) throw new AssertionError(m);
            Class<?> type=(Class<?>)a[0];Object[] params=(Object[])a[1];
            if (type==Identifier.class) return identifier(params[0]+":"+params[1]);
            if (type==CustomEntityDefinition.class) return definition(key((Identifier)params[0])).api;
            throw new AssertionError(type);
        }));
        run(() -> {
            rejects(IllegalArgumentException.class,()->new PoseFrame.Vec3(Float.NaN,0,0));
            rejects(IllegalArgumentException.class,()->new PoseFrame.Vec3(0,Float.POSITIVE_INFINITY,0));
            rejects(IllegalArgumentException.class,()->pose(-1,0));
            rejects(IllegalArgumentException.class,()->pose(0,-1));rejects(IllegalArgumentException.class,()->pose(0,256));
            rejects(IllegalArgumentException.class,()->new PoseProperties.Limits(0,1,1));
        });
        run(() -> {
            rejects(IllegalArgumentException.class,()->new PoseBridge(List.of(),1));
            rejects(IllegalArgumentException.class,()->new PoseBridge.ActorType("minecraft:thing",JAVA_ID,LIMITS));
            rejects(IllegalArgumentException.class,()->new PoseBridge.ActorType("../thing",JAVA_ID,LIMITS));
            var t=new PoseBridge.ActorType(ID,JAVA_ID,LIMITS);
            rejects(IllegalArgumentException.class,()->new PoseBridge(List.of(t,t),1));
        });
        run(() -> {
            PoseBridge b=new PoseBridge(List.of(new PoseBridge.ActorType(ID,JAVA_ID,LIMITS)),2);
            rejects(IllegalStateException.class,()->b.defineProperties(PROPERTIES));
            rejects(IllegalStateException.class,()->b.declare(viewer(),1,UUID.randomUUID(),ID,pose(0,0)));b.close();
            rejects(IllegalStateException.class,()->b.defineEntities(ENTITIES));
        });
        run(() -> {
            PoseBridge b=ready(2);Definition d=definition(ID);check(d.properties.size()==13);
            var vis=d.properties.stream().filter(p->key(p.identifier()).endsWith(":visible")).findFirst().orElseThrow();
            check(Boolean.FALSE.equals(vis.defaultValue()));b.close();
        });
        run(() -> {
            definitions.clear();definition(ID).registered=true;
            PoseBridge b=new PoseBridge(List.of(new PoseBridge.ActorType(ID,JAVA_ID,LIMITS)),1);
            rejects(IllegalStateException.class,()->b.defineEntities(ENTITIES));check(definition(ID).properties.isEmpty());b.close();
        });
        run(() -> {
            definitions.clear();PoseBridge b=new PoseBridge(List.of(new PoseBridge.ActorType(ID,JAVA_ID,LIMITS)),1);b.defineEntities(ENTITIES);
            Definition d=definition(ID);
            for(int i=0;i<20;i++){final int n=i;d.properties.add(proxy(GeyserBooleanEntityProperty.class,(o,m,a)->identifier("other:p"+n)));}
            rejects(IllegalStateException.class,()->b.defineProperties(PROPERTIES));check(d.properties.size()==20);b.close();
        });
        run(() -> {
            PoseBridge b=ready(1);int count=definition(ID).properties.size();
            rejects(IllegalStateException.class,()->PoseProperties.register(PROPERTIES,identifier(ID),LIMITS));check(definition(ID).properties.size()==count);b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection viewer=viewer();UUID uuid=UUID.randomUUID();
            var route=b.declare(viewer,7,uuid,ID,pose(0,1));Spawn spawn=new Spawn(viewer,7,uuid,JAVA_ID);
            check(b.onSpawn(spawn));check(key(spawn.definition.identifier()).equals(ID));Entity e=spawn.spawn(false);
            check(route.isBound());check(e.updates.size()==1);verify(e.updates.get(0),pose(0,1));
            for(int color=0;color<256;color++){PoseFrame f=pose(color+1,color);check(route.offer(f));verify(e.updates.get(e.updates.size()-1),f);}
            check(!route.offer(pose(1,3)));check(!route.offer(pose(256,9)));b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection viewer=viewer();UUID uuid=UUID.randomUUID();var route=b.declare(viewer,1,uuid,ID,pose(0,0));
            check(route.offer(pose(7,17)));Spawn spawn=new Spawn(viewer,1,uuid,JAVA_ID);check(b.onSpawn(spawn));Entity e=spawn.spawn(false);
            verify(e.updates.get(0),pose(7,17));b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();var route=b.declare(v,1,uuid,ID,pose(0,3));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);check(b.onSpawn(s));Entity e=s.spawn(true);
            check(route.offer(pose(10,10)));check(route.offer(pose(20,20)));check(!route.offer(pose(11,11)));
            e.flush();check(e.updates.size()==1);verify(e.updates.get(0),pose(20,20));b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();var r=b.declare(v,1,uuid,ID,pose(0,0));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);check(b.onSpawn(s));Entity e=s.spawn(true);r.offer(pose(1,2));r.close();e.flush();
            check(e.updates.isEmpty());check(!r.offer(pose(2,3)));check(b.routeCount()==0);
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();b.declare(v,1,uuid,ID,pose(0,0));
            check(!b.onSpawn(new Spawn(viewer(),1,uuid,JAVA_ID)));
            check(!b.onSpawn(new Spawn(v,1,UUID.randomUUID(),JAVA_ID)));
            check(!b.onSpawn(new Spawn(v,2,uuid,JAVA_ID)));
            check(!b.onSpawn(new Spawn(v,1,uuid,"minecraft:pig")));b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();b.declare(v,1,uuid,ID,pose(0,0));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);s.cancelled=true;check(!b.onSpawn(s));check(s.consumers.isEmpty());
            s.cancelled=false;s.definition=definition("other:actor").api;check(!b.onSpawn(s));check(key(s.definition.identifier()).equals("other:actor"));
            s.definition=null;check(!b.onSpawn(s));b.close();
        });
        run(() -> {
            PoseBridge b=ready(1);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();b.declare(v,1,uuid,ID,pose(0,0));
            rejects(IllegalStateException.class,()->b.declare(v,1,uuid,ID,pose(0,1)));
            rejects(IllegalStateException.class,()->b.declare(v,2,UUID.randomUUID(),ID,pose(0,1)));
            rejects(IllegalArgumentException.class,()->b.declare(v,2,UUID.randomUUID(),"ia_port:missing",pose(0,1)));check(b.routeCount()==1);b.close();
        });
        run(() -> {
            PoseBridge b=ready(2);GeyserConnection a=viewer(),c=viewer();UUID uuid=UUID.randomUUID();
            var first=b.declare(a,1,uuid,ID,pose(0,0));var second=b.declare(c,1,uuid,ID,pose(0,1));
            b.closeViewer(a);check(b.routeCount()==1);check(!first.offer(pose(1,3)));check(second.offer(pose(1,3)));b.close();check(b.routeCount()==0);
        });
        run(() -> {
            PoseBridge b=ready(1);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();b.declare(v,1,uuid,ID,pose(0,0));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);check(b.onSpawn(s));check(!b.onSpawn(new Spawn(v,1,uuid,JAVA_ID)));b.close();
        });
        run(() -> {
            PoseBridge b=ready(1);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();var r=b.declare(v,1,uuid,ID,pose(0,0));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);check(b.onSpawn(s));Entity e=s.spawn(false);
            PoseFrame bad=new PoseFrame(9,new PoseFrame.Vec3(10001,0,0),pose(0,0).rotation(),pose(0,0).scale(),1,2,3,true);
            rejects(IllegalArgumentException.class,()->r.offer(bad));check(e.updates.size()==1);check(r.offer(pose(1,4)));verify(e.updates.get(1),pose(1,4));b.close();
        });
        run(() -> {
            PoseBridge b=ready(1);GeyserConnection v=viewer();UUID uuid=UUID.randomUUID();var r=b.declare(v,1,uuid,ID,pose(0,0));
            Spawn s=new Spawn(v,1,uuid,JAVA_ID);check(b.onSpawn(s));Entity e=s.spawn(true);List<Thread> threads=new ArrayList<>();
            for(int i=1;i<=100;i++){final int n=i;Thread t=new Thread(()->r.offer(pose(n,n)));threads.add(t);t.start();}
            for(Thread t:threads)t.join();e.flush();check(e.updates.size()==1);verify(e.updates.get(0),pose(100,100));b.close();
        });
        // Loading/verifying the unchanged generated item class is compilation
        // evidence only; this test does not claim Geyser registered those items.
        run(() -> check(Class.forName("org.itemsadder.port.GeneratedItems").getDeclaredMethods().length==2));
        System.out.println("{\"cases\":"+cases+",\"checks\":"+checks+",\"result\":\"PUBLIC_API_MOCK_POSE_TESTS_PASSED_NOT_NATIVE_OR_LIVE\"}");
    }
}
