package org.itemsadder.port.display;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import org.geysermc.api.Geyser;
import org.geysermc.geyser.api.GeyserApi;
import org.geysermc.geyser.api.entity.property.BatchPropertyUpdater;
import org.geysermc.geyser.api.entity.property.GeyserEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserBooleanEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserFloatEntityProperty;
import org.geysermc.geyser.api.entity.property.type.GeyserIntEntityProperty;
import org.geysermc.geyser.api.event.lifecycle.GeyserDefineEntityPropertiesEvent;
import org.geysermc.geyser.api.util.Identifier;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** Genuine original JOML arithmetic oracle; Geyser PUBLIC API doubles, no core/client/ModelEngine emulator. */
public final class DisplayPoseSelfTest {
    private static int cases, checks, samples, points;
    private static double maxPixelError, maxLinearCoefficientError;
    private static final DisplayPose.Limits LIMITS = new DisplayPose.Limits(128, 16);
    private static final DisplayPose.Quaternion ID = new DisplayPose.Quaternion(0, 0, 0, 1);
    private static final String TYPE = "ia_port:me4_0123456789abcdef0123456789abcdef";
    private static final double[][] POINTS = {{0,0,0},{1,0,0},{0,1,0},{0,0,1},{-64,32,128},{128,-64,8},{32,64,-128},{-.125,1.5,-16.25}};
    @FunctionalInterface interface Action { void run(); }
    private static void check(boolean ok) { checks++; if (!ok) throw new AssertionError("check "+checks); }
    private static void rejects(Class<? extends Throwable> type, Action action) {
        checks++;
        try { action.run(); } catch (Throwable failure) {
            if (type.isInstance(failure)) return;
            throw new AssertionError("Wrong failure", failure);
        }
        throw new AssertionError("Expected "+type);
    }
    private static void run(Action action) { action.run(); cases++; }
    private static DisplayPose.Vec3 v(float x, float y, float z) { return new DisplayPose.Vec3(x,y,z); }
    private static DisplayPose.Quaternion q(Quaternionf q) { return new DisplayPose.Quaternion(q.x,q.y,q.z,q.w); }
    private static Quaternionf jq(DisplayPose.Quaternion q) { return new Quaternionf(q.x(),q.y(),q.z(),q.w()); }
    private static DisplayPose.Sample sample(DisplayPose.Quaternion left, DisplayPose.Vec3 scale, DisplayPose.Quaternion right) {
        return new DisplayPose.Sample(v(1.25f,-2.5f,.125f),left,scale,right);
    }
    private static Matrix4f javaMatrix(DisplayPose.Sample s) {
        // Exactly the reviewed Transformation.compose chain, NOT the different
        // nonunit translationRotateScale shortcut. ItemDisplayRenderer's extra
        // Y=PI rotation is applied AFTER the right quaternion.
        return new Matrix4f().translation(s.positionBlocks().x(),s.positionBlocks().y(),s.positionBlocks().z())
            .rotate(jq(s.left())).scale(s.signedScale().x(),s.signedScale().y(),s.signedScale().z()).rotate(jq(s.right())).rotateY((float)Math.PI);
    }
    private static double[] rotate(double[] p, int axis, double degrees) {
        int a=(axis+1)%3,b=(axis+2)%3;
        double sin=Math.sin(Math.toRadians(degrees)),cos=Math.cos(Math.toRadians(degrees));
        double[] r=p.clone();r[a]=p[a]*cos-p[b]*sin;r[b]=p[a]*sin+p[b]*cos;return r;
    }
    private static double[] nativePoint(DisplayPose pose, double[] centeredJavaPixels) {
        double[] p={-centeredJavaPixels[0],centeredJavaPixels[1],centeredJavaPixels[2]};
        p=rotate(p,1,-180); // static child on the INNER side of R
        p=rotate(p,2,-pose.rightDegrees().z());p=rotate(p,1,pose.rightDegrees().y());p=rotate(p,0,-pose.rightDegrees().x());
        for(int i=0;i<3;i++)p[i]*=pose.signedScale().component(i);
        p=rotate(p,2,-pose.leftDegrees().z());p=rotate(p,1,pose.leftDegrees().y());p=rotate(p,0,-pose.leftDegrees().x());
        for(int i=0;i<3;i++)p[i]+=pose.positionPixels().component(i);return p;
    }
    private static void verify(DisplayPose.Sample s) {
        DisplayPose p=DisplayPose.adapt(samples,s,0x0381FE,true,LIMITS);Matrix4f matrix=javaMatrix(s);
        for(int n=0;n<POINTS.length;n++) {
            double[] point=POINTS[n];Vector3f java=new Vector3f((float)(point[0]/16),(float)(point[1]/16),(float)(point[2]/16)).mulPosition(matrix).mul(16);
            double[] actual=nativePoint(p,point),expected={-java.x,java.y,java.z};
            for(int axis=0;axis<3;axis++) {
                double error=Math.abs(actual[axis]-expected[axis]);maxPixelError=Math.max(maxPixelError,error);
                if(error>.003)throw new AssertionError("Sample error "+error+" at "+samples+" "+s);
                check(Double.isFinite(actual[axis]));
            }
            points++;
        }
        // Matrix coefficient witnesses independent of the point multiplication
        // float rounding above: centered unit basis minus the translation.
        double[] origin=nativePoint(p,POINTS[0]);
        for(int col=0;col<3;col++) {
            double[] actual=nativePoint(p,POINTS[col+1]);
            for(int row=0;row<3;row++) {
                double expected=matrix.get(col,row)*(row==0?-1:1);
                double error=Math.abs(actual[row]-origin[row]-expected);
                maxLinearCoefficientError=Math.max(maxLinearCoefficientError,error);check(error<.00002);
            }
        }
        samples++;
    }

    @SuppressWarnings("unchecked") private static <T> T proxy(Class<T> type,InvocationHandler handler) {
        return (T)Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{type},(o,m,a)-> {
            if(m.getDeclaringClass()==Object.class)return switch(m.getName()) {
                case "equals"->o==a[0];case "hashCode"->System.identityHashCode(o);case "toString"->"PublicApiTestDouble";default->throw new AssertionError(m);};
            return handler.invoke(o,m,a==null?new Object[0]:a);
        });
    }
    private static Identifier identifier(String text) {
        String[] parts=text.split(":",2);
        return proxy(Identifier.class,(o,m,a)->switch(m.getName()) {case "namespace"->parts[0];case "path"->parts[1];case "vanilla"->parts[0].equals("minecraft");default->throw new AssertionError(m);});
    }
    private static final class Properties {
        final List<GeyserEntityProperty<?>> all=new ArrayList<>();
        final Map<String,Object> defaults=new LinkedHashMap<>();
        final GeyserDefineEntityPropertiesEvent event=proxy(GeyserDefineEntityPropertiesEvent.class,(o,m,a)-> {
            if(m.getName().equals("properties"))return List.copyOf(all);
            Class<?> type=switch(m.getName()) {
                case "registerFloatProperty"->GeyserFloatEntityProperty.class;
                case "registerIntegerProperty"->GeyserIntEntityProperty.class;
                case "registerBooleanProperty"->GeyserBooleanEntityProperty.class;
                default->throw new AssertionError(m);
            };
            Identifier id=(Identifier)a[1];String name=DisplayProperties.key(id);Object initial=a[a.length-1];
            if(type==GeyserFloatEntityProperty.class) {
                float max=name.startsWith("ia_port:dp_p")?128:name.startsWith("ia_port:dp_s")?16:180;
                check((float)a[2]==-max&&(float)a[3]==max);
            }
            if(type==GeyserIntEntityProperty.class)check((int)a[2]==0&&(int)a[3]==255);
            GeyserEntityProperty<?> property=(GeyserEntityProperty<?>)proxy(type,(x,pm,pa)->switch(pm.getName()) {case "identifier"->id;case "defaultValue"->initial;default->throw new AssertionError(pm);});
            all.add(property);defaults.put(name,initial);return property;
        });
        void existing(String name) { all.add(proxy(GeyserFloatEntityProperty.class,(o,m,a)->switch(m.getName()) {case "identifier"->identifier(name);default->throw new AssertionError(m);})); }
    }
    private static final class Updates implements BatchPropertyUpdater {
        final Map<String,Object> values=new LinkedHashMap<>();
        @Override public <T> void update(GeyserEntityProperty<T> property,T value) {
            check(values.putIfAbsent(DisplayProperties.key(property.identifier()),value)==null);
        }
    }

    public static void main(String[] args) {
        Geyser.set(proxy(GeyserApi.class,(o,m,a)-> {
            if(!m.getName().equals("provider")||a[0]!=Identifier.class)throw new AssertionError(m);
            Object[] p=(Object[])a[1];return identifier(p[0]+":"+p[1]);
        }));
        run(()-> {
            verify(sample(ID,v(1,1,1),ID));
            var p=DisplayPose.adapt(0,sample(ID,v(1,1,1),ID),0x000102,false,LIMITS);
            check(p.positionPixels().equals(v(-20,-40,2)));check(!p.visible());check(p.rgb()==0x000102);
            double[] point=nativePoint(p,new double[]{16,0,16});check(Math.abs(point[0]+4)<1e-10);check(Math.abs(point[2]+14)<1e-10);
        });
        run(()-> {
            var left=q(new Quaternionf().rotationXYZ(.36f,-.72f,.91f));
            var right=q(new Quaternionf().rotationXYZ(-.8f,.42f,-1.2f));
            var source=sample(left,v(3,.25f,-2),right);verify(source);
            Matrix4f faithful=javaMatrix(source);
            var collapsed=sample(q(jq(left).mul(jq(right))),source.signedScale(),ID);
            Matrix4f wrong=javaMatrix(collapsed);double error=0;
            for(int i=0;i<3;i++)for(int j=0;j<3;j++)error=Math.max(error,Math.abs(faithful.get(i,j)-wrong.get(i,j)));
            check(error>1); // catches the tempting but lossy quaternion-collapse shortcut
        });
        run(()-> {
            var q=q(new Quaternionf().rotationXYZ(.6f,.8f,-1.2f));
            // Bounds are on effective scale AFTER carrying quaternion norms.
            // A float-rounded quaternion can put raw scale 16 just above 16.
            for(var s:List.of(v(-2,3,.125f),v(0,-3,1),v(-1,0,0),v(0,0,0),v(-15.9f,15.9f,0)))verify(sample(q,s,q));
            verify(sample(ID,v(-16,16,0),ID));
        });
        run(()-> {
            var l=new DisplayPose.Quaternion(.25f,.5f,-.125f,1.25f);var r=new DisplayPose.Quaternion(.5f,-.25f,.25f,.625f);
            var s=sample(l,v(1.5f,-.25f,.5f),r);verify(s);
            var p=DisplayPose.adapt(1,s,0xFFFFFF,true,LIMITS);
            check(Math.abs(p.signedScale().x()-1.5*l.normSquared()*r.normSquared())<1e-6);
            check(Math.abs(p.signedScale().x()-1.5)>.1);
            verify(sample(new DisplayPose.Quaternion(0,0,0,0),v(-2,3,4),r));
            verify(sample(l,v(2,-3,4),new DisplayPose.Quaternion(0,0,0,0)));
        });
        run(()-> {
            for(int sign:new int[]{-1,1}) {
                verify(sample(new DisplayPose.Quaternion(0,sign*.5f,0,.5f),v(3,-2,.5f),ID));
                for(float y:new float[]{sign*(float)(Math.PI/2),sign*(float)(Math.PI/2-1e-6),sign*(float)(Math.PI/2+1e-6)})
                    for(float x:new float[]{-2.8f,-1,.123f,2.9f})verify(sample(q(new Quaternionf().rotationXYZ(x,y,.73f)),v(1,2,-3),q(new Quaternionf().rotationXYZ(.42f,y,x))));
            }
        });
        run(()-> {
            for(float angle:new float[]{0,1e-9f,(float)Math.PI,-(float)Math.PI,(float)Math.PI*2}) {
                var q=q(new Quaternionf().rotationXYZ(angle,-angle*.31f,angle*.67f));
                verify(sample(q,v(2,-3,.5f),new DisplayPose.Quaternion(-q.x(),-q.y(),-q.z(),-q.w())));
            }
        });
        run(()-> {
            Random random=new Random(0x1A4D15L);
            for(int i=0;i<20000;i++) {
                Quaternionf l=new Quaternionf().rotationXYZ(random.nextFloat()*6-3,random.nextFloat()*6-3,random.nextFloat()*6-3);
                Quaternionf r=new Quaternionf().rotationXYZ(random.nextFloat()*6-3,random.nextFloat()*6-3,random.nextFloat()*6-3);
                if((i&1)==1) { float a=.5f+random.nextFloat(),b=.5f+random.nextFloat();l.set(l.x*a,l.y*a,l.z*a,l.w*a);r.set(r.x*b,r.y*b,r.z*b,r.w*b); }
                verify(new DisplayPose.Sample(v(random.nextFloat()*16-8,random.nextFloat()*16-8,random.nextFloat()*16-8),q(l),
                    v(random.nextFloat()*4-2,random.nextFloat()*4-2,random.nextFloat()*4-2),q(r)));
            }
        });
        run(()-> {
            rejects(IllegalArgumentException.class,()->v(Float.NaN,0,0));
            rejects(IllegalArgumentException.class,()->new DisplayPose.Quaternion(0,0,0,Float.POSITIVE_INFINITY));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(-1,sample(ID,v(1,1,1),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,sample(ID,v(1,1,1),ID),0x1000000,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,sample(ID,v(17,1,1),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,sample(new DisplayPose.Quaternion(0,0,0,2),v(5,1,1),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,new DisplayPose.Sample(v(8.00001f,0,0),ID,v(1,1,1),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,sample(new DisplayPose.Quaternion(Float.MAX_VALUE,0,0,0),v(0,0,0),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->DisplayPose.adapt(0,sample(new DisplayPose.Quaternion(Float.MIN_VALUE,0,0,0),v(1,1,1),ID),0,true,LIMITS));
            rejects(IllegalArgumentException.class,()->new DisplayPose.Limits(Float.POSITIVE_INFINITY,16));
            rejects(IllegalArgumentException.class,()->new DisplayPose(0,v(0,0,0),v(181,0,0),v(1,1,1),v(0,0,0),0,true));
        });
        run(()-> {
            Properties props=new Properties();DisplayProperties.register(props.event,identifier(TYPE),LIMITS);
            check(props.all.size()==16);check(props.defaults.get("ia_port:visible").equals(false));
            for(String name:DisplayProperties.FLOAT_NAMES)check(props.defaults.get("ia_port:"+name).equals(name.startsWith("dp_s")?1.0f:0.0f));
            for(String name:DisplayProperties.COLOR_NAMES)check(props.defaults.get("ia_port:"+name).equals(255));
            rejects(IllegalStateException.class,()->DisplayProperties.register(props.event,identifier(TYPE),LIMITS));check(props.all.size()==16);
        });
        run(()-> {
            for(String name:List.of("minecraft:armor_stand","ia_port:me_0123456789abcdef0123456789abcdef","ia_port:me4_short")) {
                Properties p=new Properties();rejects(IllegalArgumentException.class,()->DisplayProperties.register(p.event,identifier(name),LIMITS));check(p.all.isEmpty());
            }
            Properties p=new Properties();for(int i=0;i<17;i++)p.existing("other:prop"+i);
            rejects(IllegalStateException.class,()->DisplayProperties.register(p.event,identifier(TYPE),LIMITS));check(p.all.size()==17);
            for(String conflict:List.of("dp_rx","dp_sx","red","visible")) {
                Properties a=new Properties();a.existing("ia_port:"+conflict);rejects(IllegalStateException.class,()->DisplayProperties.register(a.event,identifier(TYPE),LIMITS));check(a.all.size()==1);
            }
        });
        run(()-> {
            Properties props=new Properties();DisplayProperties binding=DisplayProperties.register(props.event,identifier(TYPE),LIMITS);
            DisplayPose pose=DisplayPose.adapt(10,sample(q(new Quaternionf().rotationXYZ(.31f,.72f,-.91f)),v(-2,.5f,3),q(new Quaternionf().rotationXYZ(-.54f,.32f,.85f))),0x0381FE,true,LIMITS);
            Updates u=new Updates();binding.apply(u,pose);check(u.values.size()==16);
            DisplayPose.Vec3[] values={pose.positionPixels(),pose.leftDegrees(),pose.signedScale(),pose.rightDegrees()};
            for(int ch=0;ch<4;ch++)for(int axis=0;axis<3;axis++)check(Float.floatToRawIntBits((float)u.values.get("ia_port:"+DisplayProperties.FLOAT_NAMES.get(ch*3+axis)))==Float.floatToRawIntBits(values[ch].component(axis)));
            check(u.values.get("ia_port:red").equals(3));check(u.values.get("ia_port:green").equals(129));check(u.values.get("ia_port:blue").equals(254));check(u.values.get("ia_port:visible").equals(true));
            Updates untouched=new Updates();DisplayPose bad=new DisplayPose(11,v(129,0,0),v(0,0,0),v(1,1,1),v(0,0,0),0,true);
            rejects(IllegalArgumentException.class,()->binding.apply(untouched,bad));check(untouched.values.isEmpty());
        });
        System.out.println("{\"result\":\"DUAL_ROTATION_SAMPLE_AND_PUBLIC_API_TESTS_PASSED_NOT_NATIVE_OR_LIVE\",\"cases\":"+cases+",\"checks\":"+checks+",\"samples\":"+samples+",\"points\":"+points
            +",\"maximum_pixel_error_on_test_points\":"+maxPixelError+",\"maximum_linear_coefficient_error\":"+maxLinearCoefficientError
            +",\"source_arithmetic\":\"original JOML 1.10.8 rotate/scale chain, compile-only test reference\",\"bedrock_evaluator\":\"CPU single-axis convention only, not native\"}");
    }
}
