package org.itemsadder.port.r406.geyser;

import com.ticxo.modelengine.api.ModelEngineAPI;
import com.ticxo.modelengine.api.events.AddModelEvent;
import com.ticxo.modelengine.api.events.RemoveModelEvent;
import com.ticxo.modelengine.api.model.ActiveModel;
import com.ticxo.modelengine.api.model.ModeledEntity;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.bukkit.Bukkit;
import org.bukkit.Server;
import org.bukkit.event.Cancellable;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.PluginManager;

/** Exercises the exact owner-supplied R4.0.6 event classes without starting Bukkit or ModelEngine. */
public final class R406ModelEngineEventsSelfTest {
    private static int cases;
    private static int checks;

    private record Notice(String operation, ModeledEntity target, ActiveModel model, boolean overrideHitbox) { }

    @FunctionalInterface private interface Action { void run(); }

    private static void check(boolean condition) {
        checks++;
        if (!condition) throw new AssertionError("check " + checks);
    }

    private static void rejects(Class<? extends Throwable> expected, Action action) {
        checks++;
        try { action.run(); }
        catch (Throwable failure) {
            if (expected.isInstance(failure)) return;
            throw new AssertionError("unexpected failure", failure);
        }
        throw new AssertionError("expected " + expected.getName());
    }

    private static void run(Action action) { action.run(); cases++; }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (object, method, args) -> {
            if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                case "equals" -> object == args[0];
                case "hashCode" -> System.identityHashCode(object);
                case "toString" -> "R406ModelEngineEventTestDouble";
                default -> throw new AssertionError(method);
            };
            return handler.invoke(object, method, args == null ? new Object[0] : args);
        });
    }

    private static EventHandler handler(String method, Class<?> eventType) {
        try { return R406ModelEngineEvents.class.getMethod(method, eventType).getAnnotation(EventHandler.class); }
        catch (NoSuchMethodException failure) { throw new AssertionError(failure); }
    }

    private static ModeledEntity target() {
        return proxy(ModeledEntity.class, (object, method, args) -> {
            throw new AssertionError("Unexpected ModeledEntity call: " + method);
        });
    }

    private static ActiveModel model() {
        return proxy(ActiveModel.class, (object, method, args) -> {
            throw new AssertionError("Unexpected ActiveModel call: " + method);
        });
    }

    private static final class Registration {
        Plugin plugin;
        Listener listener;
        final PluginManager manager = proxy(PluginManager.class, (object, method, args) -> {
            if (method.getName().equals("registerEvents")) {
                listener = (Listener) args[0];
                plugin = (Plugin) args[1];
                return null;
            }
            if (method.getName().equals("callEvent")) {
                if (!(listener instanceof R406ModelEngineEvents events)) throw new AssertionError("No registered R4.0.6 event listener");
                Event event = (Event) args[0];
                if (event instanceof AddModelEvent add) events.onAddModel(add);
                else if (event instanceof RemoveModelEvent remove) events.onRemoveModel(remove);
                else throw new AssertionError("Unexpected event type: " + event.getClass().getName());
                return null;
            }
            throw new AssertionError("Unexpected PluginManager call: " + method);
        });
        final Server server = proxy(Server.class, (object, method, args) -> switch (method.getName()) {
            case "getPluginManager" -> manager;
            case "getLogger" -> { Logger logger = Logger.getLogger("r406-event-self-test"); logger.setLevel(Level.OFF); yield logger; }
            case "getName", "getVersion", "getBukkitVersion" -> "test-only Bukkit proxy";
            case "isPrimaryThread" -> true; // Bukkit Event constructors require a designated test thread.
            default -> throw new AssertionError("Unexpected Server call: " + method);
        });
        final Plugin owner = proxy(Plugin.class, (object, method, args) -> {
            if (!method.getName().equals("getServer")) throw new AssertionError("Unexpected Plugin call: " + method);
            return server;
        });
    }

    public static void main(String[] args) throws Exception {
        Registration registration = new Registration();
        Bukkit.setServer(registration.server);
        List<Notice> notices = new ArrayList<>();
        ModeledEntity target = target();
        ActiveModel model = model();

        run(() -> {
            check(Cancellable.class.isAssignableFrom(AddModelEvent.class));
            check(Cancellable.class.isAssignableFrom(RemoveModelEvent.class));
            AddModelEvent add = new AddModelEvent(target, model);
            RemoveModelEvent remove = new RemoveModelEvent(target, model);
            check(add.getTarget() == target);
            check(add.getModel() == model);
            check(remove.getTarget() == target);
            check(remove.getModel() == model);
            check(!add.isCancelled());
            check(!remove.isCancelled());
            check(!add.isOverrideHitbox());
            add.setOverrideHitbox(true);
            check(add.isOverrideHitbox());
            add.setCancelled(true);
            remove.setCancelled(true);
            check(add.isCancelled());
            check(remove.isCancelled());
        });

        run(() -> {
            EventHandler add = handler("onAddModel", AddModelEvent.class);
            EventHandler remove = handler("onRemoveModel", RemoveModelEvent.class);
            check(add != null);
            check(add.priority() == EventPriority.MONITOR);
            check(add.ignoreCancelled());
            check(remove != null);
            check(remove.priority() == EventPriority.MONITOR);
            check(remove.ignoreCancelled());
            check(Listener.class.isAssignableFrom(R406ModelEngineEvents.class));
        });

        run(() -> {
            R406ModelEngineEvents events = new R406ModelEngineEvents(new R406ModelEngineEvents.Observer() {
                @Override public void onAddRequested(ModeledEntity actualTarget, ActiveModel actualModel, boolean overrideHitbox) {
                    notices.add(new Notice("add-request", actualTarget, actualModel, overrideHitbox));
                }
                @Override public void onRemoveRequested(ModeledEntity actualTarget, ActiveModel actualModel) {
                    notices.add(new Notice("remove-request", actualTarget, actualModel, false));
                }
            });
            AddModelEvent add = new AddModelEvent(target, model);
            add.setOverrideHitbox(true);
            events.onAddModel(add);
            check(notices.size() == 1);
            check(notices.get(0).operation().equals("add-request"));
            check(notices.get(0).target() == target);
            check(notices.get(0).model() == model);
            check(notices.get(0).overrideHitbox());
            events.onRemoveModel(new RemoveModelEvent(target, model));
            check(notices.size() == 2);
            check(notices.get(1).operation().equals("remove-request"));
            check(notices.get(1).target() == target);
            check(notices.get(1).model() == model);
            events.close();
        });

        run(() -> {
            int before = notices.size();
            R406ModelEngineEvents events = new R406ModelEngineEvents(new R406ModelEngineEvents.Observer() {
                @Override public void onAddRequested(ModeledEntity actualTarget, ActiveModel actualModel, boolean overrideHitbox) {
                    notices.add(new Notice("unexpected-add", actualTarget, actualModel, overrideHitbox));
                }
                @Override public void onRemoveRequested(ModeledEntity actualTarget, ActiveModel actualModel) {
                    notices.add(new Notice("unexpected-remove", actualTarget, actualModel, false));
                }
            });
            AddModelEvent add = new AddModelEvent(target, model);
            RemoveModelEvent remove = new RemoveModelEvent(target, model);
            add.setCancelled(true);
            remove.setCancelled(true);
            events.onAddModel(add);
            events.onRemoveModel(remove);
            check(notices.size() == before);
            check(add.isCancelled());
            check(remove.isCancelled());
            events.close();
        });

        run(() -> {
            AtomicInteger forwarded = new AtomicInteger();
            R406ModelEngineEvents events = new R406ModelEngineEvents(new R406ModelEngineEvents.Observer() {
                @Override public void onAddRequested(ModeledEntity actualTarget, ActiveModel actualModel, boolean overrideHitbox) { forwarded.incrementAndGet(); }
                @Override public void onRemoveRequested(ModeledEntity actualTarget, ActiveModel actualModel) { forwarded.incrementAndGet(); }
            });
            events.register(registration.owner);
            check(registration.listener == events);
            check(registration.plugin == registration.owner);
            check(events.isRegistered());
            check(!events.isClosed());
            AddModelEvent add = new AddModelEvent(target, model);
            RemoveModelEvent remove = new RemoveModelEvent(target, model);
            ModelEngineAPI.callEvent(add);
            ModelEngineAPI.callEvent(remove);
            check(forwarded.get() == 2);
            check(!add.isCancelled());
            check(!remove.isCancelled());
            rejects(IllegalStateException.class, () -> events.register(registration.owner));
            events.close();
            check(events.isClosed());
            check(!events.isRegistered());
            events.onAddModel(new AddModelEvent(target, model));
            rejects(IllegalStateException.class, () -> events.register(registration.owner));
        });

        run(() -> {
            AtomicInteger faults = new AtomicInteger();
            List<String> operations = new ArrayList<>();
            R406ModelEngineEvents events = new R406ModelEngineEvents(new R406ModelEngineEvents.Observer() {
                @Override public void onAddRequested(ModeledEntity actualTarget, ActiveModel actualModel, boolean overrideHitbox) {
                    throw new IllegalStateException("test add observer failure");
                }
                @Override public void onRemoveRequested(ModeledEntity actualTarget, ActiveModel actualModel) {
                    throw new IllegalArgumentException("test remove observer failure");
                }
            }, (operation, failure) -> {
                operations.add(operation);
                if (failure instanceof RuntimeException) faults.incrementAndGet();
            });
            events.onAddModel(new AddModelEvent(target, model));
            events.onRemoveModel(new RemoveModelEvent(target, model));
            check(faults.get() == 2);
            check(operations.equals(List.of("add-request", "remove-request")));
            events.close();
        });

        System.out.println("{\"result\":\"PINNED_R406_MODELENGINE_ADD_REMOVE_EVENT_ADAPTER_TESTS_PASSED_NOT_SERVER_FACTORY_OR_GEYSER_RUNTIME\","
                + "\"cases\":" + cases + ",\"checks\":" + checks + ",\"server_or_client_started\":false}");
    }
}
