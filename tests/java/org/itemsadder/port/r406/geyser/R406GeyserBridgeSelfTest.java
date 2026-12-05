package org.itemsadder.port.r406.geyser;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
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
import org.itemsadder.port.display.DisplayPose;
import org.itemsadder.port.display.DisplayProperties;
import org.itemsadder.port.r406.GeneratedR406Catalog;
import org.itemsadder.port.r406.R406DisplayCatalog;

/** Exact pinned public API types with test-only event/entity doubles; no Geyser core/server/client is started. */
public final class R406GeyserBridgeSelfTest {
    private static int cases, checks;
    private static final DisplayPose.Limits LIMITS = new DisplayPose.Limits(128,16);
    private static final String ACTOR_A = "ia_port:me4_0123456789abcdef0123456789abcdef";
    private static final String ACTOR_B = "ia_port:me4_fedcba9876543210fedcba9876543210";
    private static final UUID UUID_A = UUID.fromString("00000000-0000-0000-0000-000000000001");
    private static final UUID PLAYER = UUID.fromString("00000000-0000-0000-0000-0000000000aa");
    private static final Map<CustomEntityDefinition,Definition> DEFINITIONS=new IdentityHashMap<>();

    @FunctionalInterface interface Action { void run(); }
    private static void check(boolean value) { checks++; if (!value) throw new AssertionError("check "+checks); }
    private static void rejects(Class<? extends Throwable> kind, Action action) {
        checks++;
        try { action.run(); }
        catch (Throwable failure) { if (kind.isInstance(failure)) return; throw new AssertionError("wrong failure",failure); }
        throw new AssertionError("expected "+kind);
    }
    private static void run(Action action) { action.run(); cases++; }

    @SuppressWarnings("unchecked") private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return (T)Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{type},(object,method,args)-> {
            if (method.getDeclaringClass()==Object.class) return switch(method.getName()) {
                case "equals" -> object==args[0]; case "hashCode" -> System.identityHashCode(object);
                case "toString" -> "PinnedGeyserPublicApiTestDouble"; default -> throw new AssertionError(method); };
            return handler.invoke(object,method,args==null?new Object[0]:args);
        });
    }

    private static Identifier id(String text) {
        String[] parts=text.split(":",2);
        return proxy(Identifier.class,(o,m,a)->switch(m.getName()) {
            case "namespace" -> parts[0]; case "path" -> parts[1]; case "vanilla" -> parts[0].equals("minecraft");
            default -> throw new AssertionError(m); });
    }
    private static String key(Identifier identifier) { return identifier.namespace()+":"+identifier.path(); }

    private static final class Definition implements InvocationHandler {
        final Identifier identifier; final AtomicBoolean registered=new AtomicBoolean();
        Definition(Identifier identifier) { this.identifier=identifier; }
        CustomEntityDefinition custom() {
            CustomEntityDefinition value=proxy(CustomEntityDefinition.class,this);DEFINITIONS.put(value,this);return value;
        }
        GeyserEntityDefinition any() { return proxy(GeyserEntityDefinition.class,this); }
        @Override public Object invoke(Object o,java.lang.reflect.Method m,Object[] a) {
            return switch(m.getName()) {
                case "identifier" -> identifier; case "vanilla" -> false; case "registered" -> registered.get();
                case "properties" -> List.of(); default -> throw new AssertionError(m); };
        }
    }

    private static final class EntityEvents {
        final List<GeyserEntityDefinition> definitions=new ArrayList<>();
        final GeyserDefineEntitiesEvent event=proxy(GeyserDefineEntitiesEvent.class,(o,m,a)->switch(m.getName()) {
            case "entities" -> List.copyOf(definitions);
            case "customEntities" -> definitions.stream().filter(CustomEntityDefinition.class::isInstance).map(CustomEntityDefinition.class::cast).toList();
            case "register" -> { CustomEntityDefinition definition=(CustomEntityDefinition)a[0];
                String name=key(definition.identifier());
                if(definitions.stream().anyMatch(row->key(row.identifier()).equals(name)))throw new IllegalStateException("duplicate test definition");
                definitions.add(definition); Definition state=DEFINITIONS.get(definition);if(state==null)throw new AssertionError("unknown test custom definition");state.registered.set(true);yield null; }
            default -> throw new AssertionError(m); });
    }

    private static GeyserEntityProperty<?> property(Class<?> type,Identifier identifier,Object initial,float min,float max,int intMin,int intMax) {
        return (GeyserEntityProperty<?>)proxy(type,(o,m,a)->switch(m.getName()) {
            case "identifier" -> identifier; case "defaultValue" -> initial;
            case "min" -> type==GeyserIntEntityProperty.class ? intMin : min;
            case "max" -> type==GeyserIntEntityProperty.class ? intMax : max;
            default -> throw new AssertionError(m); });
    }

    private static final class PropertyEvents {
        final Map<String,List<GeyserEntityProperty<?>>> byType=new HashMap<>();
        final GeyserDefineEntityPropertiesEvent event=proxy(GeyserDefineEntityPropertiesEvent.class,(o,m,a)-> {
            String type=key((Identifier)a[0]); List<GeyserEntityProperty<?>> properties=byType.computeIfAbsent(type,k->new ArrayList<>());
            if(m.getName().equals("properties"))return List.copyOf(properties);
            Class<?> propertyType=switch(m.getName()) {
                case "registerFloatProperty" -> GeyserFloatEntityProperty.class;
                case "registerIntegerProperty" -> GeyserIntEntityProperty.class;
                case "registerBooleanProperty" -> GeyserBooleanEntityProperty.class;
                default -> throw new AssertionError(m); };
            Identifier propertyId=(Identifier)a[1]; String name=key(propertyId);
            float min=propertyType==GeyserFloatEntityProperty.class?(float)a[2]:0;
            float max=propertyType==GeyserFloatEntityProperty.class?(float)a[3]:0;
            int intMin=propertyType==GeyserIntEntityProperty.class?(int)a[2]:0;
            int intMax=propertyType==GeyserIntEntityProperty.class?(int)a[3]:0;
            Object initial=a[a.length-1];
            if(properties.stream().anyMatch(p->key(p.identifier()).equals(name)))throw new IllegalStateException("duplicate test property");
            if(propertyType==GeyserFloatEntityProperty.class) {
                check(Float.isFinite(min)&&Float.isFinite(max)&&min<max);
                check(((Float)initial)>=min&&((Float)initial)<=max);
            }
            if(propertyType==GeyserIntEntityProperty.class)check(intMin==0&&intMax==255&&(Integer)initial==255);
            GeyserEntityProperty<?> property=property(propertyType,propertyId,initial,min,max,intMin,intMax);
            properties.add(property); return property;
        });
    }

    private static CustomEntityDefinition custom(String name) { return new Definition(id(name)).custom(); }
    private static GeyserEntityDefinition vanilla(String name) { return new Definition(id(name)).any(); }
    private static R406GeyserBridge.DefinitionFactory factory() { return identifier->custom(key(identifier)); }
    private static List<R406GeyserBridge.ActorSpec> specs() {
        return List.of(new R406GeyserBridge.ActorSpec(ACTOR_A,ACTOR_A.substring("ia_port:me4_".length()),
                            "modelengine:test/a","aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                new R406GeyserBridge.ActorSpec(ACTOR_B,ACTOR_B.substring("ia_port:me4_".length()),
                            "modelengine:test/b","bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"));
    }
    private static DisplayPose pose(long revision,boolean visible,int rgb,float px) {
        return new DisplayPose(revision,new DisplayPose.Vec3(px,-2,3),new DisplayPose.Vec3(10,-20,30),
                new DisplayPose.Vec3(-2,1.5f,0),new DisplayPose.Vec3(-40,50,60),rgb,visible);
    }
    private static GeyserConnection connection(boolean equalEverything) {
        return (GeyserConnection)Proxy.newProxyInstance(GeyserConnection.class.getClassLoader(),new Class<?>[]{GeyserConnection.class},(o,m,a)-> {
            if(m.getDeclaringClass()==Object.class)return switch(m.getName()) {
                case "equals" -> equalEverything && a[0] instanceof GeyserConnection;
                case "hashCode" -> equalEverything?17:System.identityHashCode(o);
                case "toString" -> "ConnectionIdentityTestDouble";
                default -> throw new AssertionError(m); };
            throw new AssertionError(m);
        });
    }

    private static final class Spawn extends ServerSpawnEntityEvent {
        final int javaId; final UUID uuid; final JavaEntityType type; final GeyserEntityDefinition original;
        final List<Consumer<GeyserEntity>> consumers=new ArrayList<>(); boolean cancelled;
        GeyserEntityDefinition definition;
        Spawn(GeyserConnection connection,int javaId,UUID uuid,String javaType,GeyserEntityDefinition original) {
            super(connection);this.javaId=javaId;this.uuid=uuid;this.original=original;this.definition=original;
            this.type=proxy(JavaEntityType.class,(o,m,a)->switch(m.getName()) {
                case "identifier" -> id(javaType); case "vanilla" -> javaType.startsWith("minecraft:");
                case "defaultBedrockDefinition" -> original; case "width","height" -> 0.5f;
                default -> throw new AssertionError(m); });
        }
        @Override public int entityId(){return javaId;}
        @Override public UUID uuid(){return uuid;}
        @Override public JavaEntityType entityType(){return type;}
        @Override public GeyserEntityDefinition definition(){return definition;}
        @Override public void definition(GeyserEntityDefinition value){definition=value;}
        @Override public void preSpawnConsumer(Consumer<GeyserEntity> consumer){consumers.add(consumer);}
        @Override public boolean isCancelled(){return cancelled;}
        @Override public void setCancelled(boolean value){cancelled=value;}
    }

    private static final class Bound {
        final Map<String,Object> latest=new LinkedHashMap<>(); final List<Boolean> immediates=new ArrayList<>();
        final GeyserEntity entity;
        Bound(int javaId,UUID uuid,GeyserEntityDefinition definition) {
            this.entity=proxy(GeyserEntity.class,(o,m,a)->switch(m.getName()) {
                case "javaId" -> javaId; case "uuid" -> uuid; case "definition" -> definition;
                case "geyserId" -> 100L;
                case "updatePropertiesBatched" -> { @SuppressWarnings("unchecked") Consumer<BatchPropertyUpdater> consumer=(Consumer<BatchPropertyUpdater>)a[0];
                    immediates.add((boolean)a[1]); consumer.accept(new BatchPropertyUpdater() {
                        @Override public <T> void update(GeyserEntityProperty<T> property,T value) { latest.put(key(property.identifier()),value); }
                    }); yield null; }
                default -> throw new AssertionError(m); });
        }
    }

    public static void main(String[] args) {
        Geyser.set(proxy(GeyserApi.class,(o,m,a)-> {
            if(!m.getName().equals("provider")||a[0]!=Identifier.class)throw new AssertionError(m);
            Object[] arguments=(Object[])a[1]; return id(arguments[0]+":"+arguments[1]);
        }));

        run(()-> {
            R406DisplayCatalog catalog=GeneratedR406Catalog.create();
            List<R406GeyserBridge.ActorSpec> actors=R406GeyserBridge.actorsFromCatalog(catalog);
            check(actors.size()==1075);check(new HashSet<>(actors.stream().map(R406GeyserBridge.ActorSpec::identifier).toList()).size()==1075);
            check(catalog.entries().size()==1135);
        });

        run(()-> {
            R406GeyserBridge bridge=new R406GeyserBridge(specs(),LIMITS,12);
            EntityEvents entities=new EntityEvents();entities.definitions.add(vanilla("minecraft:pig"));
            bridge.defineEntities(entities.event,factory());check(entities.definitions.size()==3);
            check(!bridge.ready()&&bridge.actorCount()==2);
            PropertyEvents properties=new PropertyEvents();bridge.defineProperties(properties.event);
            check(bridge.ready());check(properties.byType.get(ACTOR_A).size()==16&&properties.byType.get(ACTOR_B).size()==16);
            check(DisplayProperties.key(properties.byType.get(ACTOR_A).get(0).identifier()).equals("ia_port:dp_px"));
            check(DisplayProperties.key(properties.byType.get(ACTOR_A).get(15).identifier()).equals("ia_port:visible"));
            bridge.close();check(!bridge.ready());
        });

        run(()-> {
            R406GeyserBridge bridge=new R406GeyserBridge(specs(),LIMITS,12);
            EntityEvents entities=new EntityEvents();entities.definitions.add(vanilla(ACTOR_A));
            rejects(IllegalStateException.class,()->bridge.defineEntities(entities.event,factory()));
            check(entities.definitions.size()==1); // Whole-catalog collision preflight; no partial mutation.
            rejects(IllegalStateException.class,()->bridge.defineEntities(new EntityEvents().event,factory())); // failed lifecycle cannot resume
        });

        run(()-> {
            R406GeyserBridge bridge=readyBridge();GeyserConnection connection=connection(false);
            UUID uuid=UUID_A;R406GeyserBridge.Route route=bridge.declare(connection,42,uuid,"minecraft:armor_stand",ACTOR_A,pose(1,true,0x0381FE,2));
            Spawn wrongConnection=new Spawn(connection(false),42,uuid,"minecraft:armor_stand",vanilla("minecraft:armor_stand"));
            check(!bridge.onSpawn(wrongConnection));
            Spawn wrongType=new Spawn(connection,42,uuid,"minecraft:item_frame",vanilla("minecraft:item_frame"));check(!bridge.onSpawn(wrongType));
            Spawn cancelled=new Spawn(connection,42,uuid,"minecraft:armor_stand",vanilla("minecraft:armor_stand"));cancelled.cancelled=true;check(!bridge.onSpawn(cancelled));
            Spawn conflicting=new Spawn(connection,42,uuid,"minecraft:armor_stand",vanilla("minecraft:armor_stand"));conflicting.definition(vanilla("ia_port:someone_else"));check(!bridge.onSpawn(conflicting));
            Spawn good=new Spawn(connection,42,uuid,"minecraft:armor_stand",vanilla("minecraft:armor_stand"));
            check(bridge.onSpawn(good));check(key(good.definition.identifier()).equals(ACTOR_A));check(!bridge.onSpawn(good));
            Bound entity=new Bound(42,uuid,good.definition);check(good.consumers.size()==1);good.consumers.get(0).accept(entity.entity);
            check(route.isBound()&&entity.latest.size()==16&&entity.immediates.equals(List.of(true)));
            check(entity.latest.get("ia_port:dp_px").equals(2.0f));check(entity.latest.get("ia_port:red").equals(3));
            check(entity.latest.get("ia_port:green").equals(129));check(entity.latest.get("ia_port:blue").equals(254));
            check(entity.latest.get("ia_port:visible").equals(true));
            check(route.offer(pose(2,false,0xFFFFFF,-12)));check(entity.immediates.equals(List.of(true,false)));
            check(entity.latest.get("ia_port:dp_px").equals(-12.0f));check(entity.latest.get("ia_port:visible").equals(false));
            check(!route.offer(pose(2,true,0,0)));check(!route.offer(pose(1,true,0,0)));
            rejects(IllegalArgumentException.class,()->route.offer(new DisplayPose(3,new DisplayPose.Vec3(129,0,0),new DisplayPose.Vec3(0,0,0),new DisplayPose.Vec3(1,1,1),new DisplayPose.Vec3(0,0,0),0,true)));
            check(route.offer(pose(3,true,0xABCDEF,4)));check(entity.latest.get("ia_port:blue").equals(239));
            check(bridge.closeCarrier(connection,42,uuid));check(!route.isOpen()&&bridge.routeCount()==0);check(!route.offer(pose(4,true,0,0)));
            bridge.close();
        });

        run(()-> {
            R406GeyserBridge bridge=readyBridge();GeyserConnection left=connection(true),right=connection(true);
            UUID uuid=UUID_A;
            var a=bridge.declare(left,7,uuid,"minecraft:armor_stand",ACTOR_A,pose(1,false,0,0));
            var b=bridge.declare(right,7,uuid,"minecraft:armor_stand",ACTOR_B,pose(1,false,0,0));
            check(bridge.routeCount()==2);
            check(bridge.onSpawn(new Spawn(right,7,uuid,"minecraft:armor_stand",vanilla("minecraft:armor_stand"))));
            bridge.closeViewer(left);check(!a.isOpen()&&b.isOpen()&&bridge.routeCount()==1);
            bridge.closeViewer(right);check(!b.isOpen()&&bridge.routeCount()==0);bridge.close();
        });

        run(()-> {
            R406GeyserBridge bridge=readyBridge();GeyserConnection connection=connection(false);
            rejects(IllegalArgumentException.class,()->bridge.declare(connection,8,UUID_A,"minecraft:item_display",ACTOR_A,pose(1,false,0,0)));
            rejects(IllegalArgumentException.class,()->bridge.declare(connection,8,UUID_A,"minecraft:block_display",ACTOR_A,pose(1,false,0,0)));
            rejects(IllegalArgumentException.class,()->bridge.declare(connection,8,UUID_A,"minecraft:marker",ACTOR_A,pose(1,false,0,0)));
            rejects(IllegalArgumentException.class,()->bridge.declare(connection,8,UUID_A,"minecraft:armor_stand","ia_port:me_0123456789abcdef0123456789abcdef",pose(1,false,0,0)));
            bridge.close();
        });

        run(()-> {
            R406GeyserBridge bridge=new R406GeyserBridge(specs(),LIMITS,1);
            rejects(IllegalArgumentException.class,()->new R406GeyserBridge(List.of(specs().get(0),specs().get(0)),LIMITS,1));
            EntityEvents entities=new EntityEvents();bridge.defineEntities(entities.event,factory());bridge.defineProperties(new PropertyEvents().event);
            GeyserConnection conn=connection(false);bridge.declare(conn,1,UUID_A,"minecraft:armor_stand",ACTOR_A,pose(0,false,0,0));
            rejects(IllegalStateException.class,()->bridge.declare(conn,2,UUID.randomUUID(),"minecraft:armor_stand",ACTOR_A,pose(0,false,0,0)));
            rejects(IllegalStateException.class,()->bridge.declare(conn,1,UUID_A,"minecraft:armor_stand",ACTOR_A,pose(0,false,0,0)));
            bridge.close();check(bridge.routeCount()==0);
        });

        System.out.println("{\"result\":\"PINNED_GEYSER_PUBLIC_API_16_PROPERTY_TRANSPORT_TESTS_PASSED_NOT_CORE_BINARY_SERVER_OR_CLIENT\",\"cases\":"+cases+",\"checks\":"+checks+",\"native_actor_registrations\":1075,\"server_or_client_started\":false}");
    }

    private static R406GeyserBridge readyBridge() {
        R406GeyserBridge bridge=new R406GeyserBridge(specs(),LIMITS,12);
        bridge.defineEntities(new EntityEvents().event,factory());bridge.defineProperties(new PropertyEvents().event);return bridge;
    }
}
