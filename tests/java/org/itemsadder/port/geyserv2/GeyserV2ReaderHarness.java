package org.itemsadder.port.geyserv2;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.geysermc.api.Geyser;
import org.geysermc.geyser.api.GeyserApi;
import org.geysermc.geyser.api.item.custom.v2.CustomItemBedrockOptions;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinition;
import org.geysermc.geyser.api.item.custom.v2.CustomItemIcons;
import org.geysermc.geyser.api.item.custom.v2.component.ItemDataComponent;
import org.geysermc.geyser.api.item.custom.v2.component.ItemDataComponentMap;
import org.geysermc.geyser.api.item.custom.v2.component.java.JavaEquippable;
import org.geysermc.geyser.api.predicate.MinecraftPredicate;
import org.geysermc.geyser.api.predicate.PredicateStrategy;
import org.geysermc.geyser.api.predicate.context.item.ItemPredicateContext;
import org.geysermc.geyser.api.predicate.item.RangeDispatchPredicate;
import org.geysermc.geyser.api.predicate.item.TrimMaterialPredicate;
import org.geysermc.geyser.api.util.CreativeCategory;
import org.geysermc.geyser.api.util.Identifier;
import org.geysermc.geyser.item.custom.impl.JavaEquippableImpl;
import org.geysermc.geyser.registry.mappings.versions.item.ItemMappingsReader_v2;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;

/**
 * Invokes the pinned Java ItemMappingsReader_v2 and its real definition,
 * predicate, and equippable readers. API provider and host/logging boundaries
 * are test doubles; this is not a Geyser server or live registry bootstrap.
 */
public final class GeyserV2ReaderHarness {
    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().create();
    private static final int EXPECTED_CARRIERS = 30;
    private static final int EXPECTED_LEGACY = 2335;
    private static final int EXPECTED_DEFINITIONS = 12;
    private static final int EXPECTED_TOTAL = EXPECTED_LEGACY + EXPECTED_DEFINITIONS;

    private GeyserV2ReaderHarness() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("usage: GeyserV2ReaderHarness <mapping-json>");
        }
        Path mappingPath = Path.of(args[0]).toAbsolutePath().normalize();
        JsonObject root;
        try (var input = Files.newBufferedReader(mappingPath)) {
            root = JsonParser.parseReader(input).getAsJsonObject();
        }
        require(root.has("format_version") && root.get("format_version").getAsInt() == 2,
            "candidate format_version is not 2");
        require(root.has("items") && root.get("items").isJsonObject(), "candidate items object is missing");
        JsonObject items = root.getAsJsonObject("items");
        require(items.size() == EXPECTED_CARRIERS, "unexpected Java carrier count: " + items.size());

        Map<String, ExpectedDefinition> expectedByBedrockId = new LinkedHashMap<>();
        Map<String, Integer> inputTypes = new HashMap<>();
        Set<String> emptyCarriers = new LinkedHashSet<>();
        int inputRows = 0;
        for (Map.Entry<String, JsonElement> itemEntry : items.entrySet()) {
            if (!itemEntry.getValue().isJsonArray()) {
                throw new IllegalStateException("non-array v2 mapping for " + itemEntry.getKey());
            }
            JsonArray definitions = itemEntry.getValue().getAsJsonArray();
            if (definitions.isEmpty()) {
                emptyCarriers.add(itemEntry.getKey());
            }
            for (JsonElement value : definitions) {
                if (!value.isJsonObject()) {
                    throw new IllegalStateException("non-object definition for " + itemEntry.getKey());
                }
                JsonObject definition = value.getAsJsonObject();
                require(!definition.has("display_name"),
                    "candidate display_name path is outside the exercised parser seams");
                String type = definition.get("type").getAsString();
                String bedrockId = definition.get("bedrock_identifier").getAsString();
                if (expectedByBedrockId.putIfAbsent(bedrockId,
                    new ExpectedDefinition(itemEntry.getKey(), definition, type)) != null) {
                    throw new IllegalStateException("duplicate input Bedrock identifier " + bedrockId);
                }
                inputTypes.merge(type, 1, Integer::sum);
                inputRows++;
            }
        }
        require(inputRows == EXPECTED_TOTAL, "unexpected input mapping row count: " + inputRows);
        require(inputTypes.getOrDefault("legacy", 0) == EXPECTED_LEGACY,
            "unexpected legacy mapping row count: " + inputTypes);
        require(inputTypes.getOrDefault("definition", 0) == EXPECTED_DEFINITIONS,
            "unexpected definition mapping row count: " + inputTypes);
        require(emptyCarriers.equals(Set.of("minecraft:golden_apple")),
            "unexpected empty Java item arrays: " + emptyCarriers);

        // Geyser's public API builders/providers normally come from a running
        // GeyserImpl. The harness supplies only those construction boundaries.
        Geyser.set(apiProvider());
        Map<String, ParsedDefinition> parsedByBedrockId = new LinkedHashMap<>();
        Set<String> parsedCarriers = new HashSet<>();
        int[] callbackCount = {0};
        new ItemMappingsReader_v2().read(mappingPath, items, (javaItem, definition) -> {
            if (!(definition instanceof ParsedDefinition parsed)) {
                throw new IllegalStateException("test API provider returned an unexpected definition type");
            }
            callbackCount[0]++;
            String bedrockId = parsed.bedrockIdentifier().toString();
            if (parsedByBedrockId.putIfAbsent(bedrockId, parsed) != null) {
                throw new IllegalStateException("reader emitted duplicate Bedrock identifier " + bedrockId);
            }
            ExpectedDefinition expected = expectedByBedrockId.get(bedrockId);
            if (expected == null || !javaItem.toString().equals(expected.javaCarrier)) {
                throw new IllegalStateException("reader changed or invented Java item key for " + bedrockId);
            }
            parsedCarriers.add(javaItem.toString());
        });

        List<String> parserErrors = org.geysermc.geyser.GeyserImpl.errors();
        require(parserErrors.isEmpty(), "Geyser reader logged mapping errors: " + parserErrors);
        require(callbackCount[0] == EXPECTED_TOTAL,
            "reader emitted " + callbackCount[0] + " definitions; expected " + EXPECTED_TOTAL);
        require(parsedByBedrockId.keySet().equals(expectedByBedrockId.keySet()),
            "reader output identifier inventory differs from input (expected=" + expectedByBedrockId.size()
                + ", parsed=" + parsedByBedrockId.size() + ")");
        require(!parsedCarriers.contains("minecraft:golden_apple"),
            "empty golden-apple carrier unexpectedly emitted a definition");

        int parsedLegacy = 0;
        int parsedDefinition = 0;
        int parsedPredicateCount = 0;
        int rangePredicateCount = 0;
        int trimPredicateCount = 0;
        int parsedComponentCount = 0;
        Map<String, Integer> equipmentSlots = new LinkedHashMap<>();
        for (Map.Entry<String, ExpectedDefinition> entry : expectedByBedrockId.entrySet()) {
            ParsedDefinition parsed = parsedByBedrockId.get(entry.getKey());
            ExpectedDefinition expected = entry.getValue();
            verifyDefinition(expected, parsed);
            parsedPredicateCount += parsed.predicates.size();
            if ("legacy".equals(expected.type)) {
                parsedLegacy++;
                require(parsed.predicates.size() == 1,
                    "legacy row should produce exactly one range predicate: " + entry.getKey());
                require(parsed.predicates.get(0) instanceof RangeDispatchPredicate,
                    "legacy predicate was not a RangeDispatchPredicate: " + entry.getKey());
                rangePredicateCount++;
            } else {
                parsedDefinition++;
                require(parsed.predicates.size() == 2,
                    "definition row should produce range + trim predicates: " + entry.getKey());
                require(parsed.predicates.get(0) instanceof RangeDispatchPredicate,
                    "first definition predicate was not range_dispatch: " + entry.getKey());
                require(parsed.predicates.get(1) instanceof TrimMaterialPredicate,
                    "second definition predicate was not trim_material match: " + entry.getKey());
                rangePredicateCount++;
                trimPredicateCount++;
                require(parsed.predicateStrategy == PredicateStrategy.AND,
                    "trim definition did not parse predicate_strategy=and: " + entry.getKey());
            }
            if (expected.definition.has("components")) {
                require(parsed.components.size() == 1,
                    "expected exactly one parsed component for " + entry.getKey());
                Object value = parsed.components.values().iterator().next();
                require(value instanceof JavaEquippable,
                    "equippable component was not decoded to JavaEquippable: " + entry.getKey());
                JavaEquippable.EquipmentSlot slot = ((JavaEquippable) value).slot();
                equipmentSlots.merge(slot.name().toLowerCase(), 1, Integer::sum);
                parsedComponentCount++;
            } else {
                require(parsed.components.isEmpty(), "unexpected parsed component for " + entry.getKey());
            }
        }
        require(parsedLegacy == EXPECTED_LEGACY, "legacy parsed count differs: " + parsedLegacy);
        require(parsedDefinition == EXPECTED_DEFINITIONS, "definition parsed count differs: " + parsedDefinition);
        require(parsedComponentCount == 33, "equippable component count differs: " + parsedComponentCount);
        require(rangePredicateCount == EXPECTED_TOTAL,
            "range predicate count differs: " + rangePredicateCount);
        require(trimPredicateCount == EXPECTED_DEFINITIONS,
            "trim material predicate count differs: " + trimPredicateCount);
        require(parsedPredicateCount == EXPECTED_TOTAL + EXPECTED_DEFINITIONS,
            "total predicate count differs: " + parsedPredicateCount);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("result", "PINNED_GEYSER_V2_JAVA_ITEM_MAPPINGS_READER_EXECUTED_WITH_TEST_API_PROVIDERS_NOT_LIVE_GEYSER");
        result.put("parser_entrypoint", "org.geysermc.geyser.registry.mappings.versions.item.ItemMappingsReader_v2.read");
        result.put("source_revision", "dad26db885a0a5ef53f244a4e1b635b5f275d7a2");
        result.put("input_carriers", items.size());
        result.put("input_rows", inputRows);
        result.put("parsed_callbacks", callbackCount[0]);
        result.put("legacy_rows", parsedLegacy);
        result.put("definition_rows", parsedDefinition);
        result.put("empty_carriers", new ArrayList<>(emptyCarriers));
        result.put("parsed_predicates", parsedPredicateCount);
        result.put("range_dispatch_predicates", rangePredicateCount);
        result.put("trim_material_predicates", trimPredicateCount);
        result.put("equippable_components", parsedComponentCount);
        result.put("equipment_slots", equipmentSlots);
        result.put("reader_logged_errors", parserErrors.size());
        result.put("runtime_server_started", false);
        result.put("live_geyser_registry_used", false);
        result.put("paper_or_itemsadder_started", false);
        result.put("bedrock_client_started", false);
        result.put("scope_note", "This parser harness executes the pinned Java v2 item reader and actual legacy/single-definition/predicate/equippable reader code. API providers, GeyserImpl logging, display-name path, and component-dispatch registry are test seams. This reader execution alone does not test core bootstrap or registry conflicts; the separate top-level registry_conflict_execution probes selected pinned source methods without live registration.");
        System.out.println(GSON.toJson(result));
    }

    private static void verifyDefinition(ExpectedDefinition expected, ParsedDefinition parsed) {
        JsonObject input = expected.definition;
        require(parsed.bedrockIdentifier().toString().equals(input.get("bedrock_identifier").getAsString()),
            "parsed Bedrock identifier differs: " + input);
        String expectedModel = "legacy".equals(expected.type)
            ? expected.javaCarrier
            : input.get("model").getAsString();
        require(parsed.model().toString().equals(expectedModel),
            "parsed item model differs for " + input.get("bedrock_identifier"));
        JsonObject options = input.getAsJsonObject("bedrock_options");
        require(parsed.options != null, "bedrock_options builder did not build");
        require(parsed.options.icons().defaultIcon().equals(options.get("icon").getAsString()),
            "parsed icon differs for " + input.get("bedrock_identifier"));
        require(parsed.options.allowOffhand() == options.get("allow_offhand").getAsBoolean(),
            "parsed allow_offhand differs for " + input.get("bedrock_identifier"));
        require(parsed.options.displayHandheld() == options.get("display_handheld").getAsBoolean(),
            "parsed display_handheld differs for " + input.get("bedrock_identifier"));

        if ("legacy".equals(expected.type)) {
            int threshold = input.get("custom_model_data").getAsInt();
            require(parsed.predicates.size() == 1, "legacy predicate count differs");
            RangeDispatchPredicate range = (RangeDispatchPredicate) parsed.predicates.get(0);
            require(range.property() == RangeDispatchPredicate.Property.CUSTOM_MODEL_DATA,
                "legacy predicate property differs");
            require(range.threshold() == threshold, "legacy CMD threshold differs");
            require(range.index() == 0 && !range.normalized() && !range.negated(),
                "legacy CMD predicate flags differ");
        } else {
            JsonArray predicates = input.getAsJsonArray("predicate");
            JsonObject rangeInput = predicates.get(0).getAsJsonObject();
            RangeDispatchPredicate range = (RangeDispatchPredicate) parsed.predicates.get(0);
            double threshold = rangeInput.get("threshold").getAsDouble();
            double scale = rangeInput.has("scale") ? rangeInput.get("scale").getAsDouble() : 1.0;
            int index = rangeInput.has("index") ? rangeInput.get("index").getAsInt() : 0;
            double expectedThreshold = (double) (float) (threshold / scale);
            require(range.property() == RangeDispatchPredicate.Property.CUSTOM_MODEL_DATA,
                "definition range predicate property differs");
            require(range.threshold() == expectedThreshold, "definition CMD threshold differs");
            require(range.index() == index && !range.normalized() && !range.negated(),
                "definition CMD predicate flags differ");
            JsonObject matchInput = predicates.get(1).getAsJsonObject();
            TrimMaterialPredicate trim = (TrimMaterialPredicate) parsed.predicates.get(1);
            require(trim.trimMaterial().toString().equals(matchInput.get("value").getAsString()),
                "trim material predicate differs");
            require(!trim.negated(), "trim material predicate unexpectedly negated");
        }

        if (input.has("components")) {
            JsonObject componentObject = input.getAsJsonObject("components");
            require(componentObject.size() == 1 && componentObject.has("minecraft:equippable"),
                "candidate component inventory differs from tested equippable seam");
            String slot = componentObject.getAsJsonObject("minecraft:equippable").get("slot").getAsString();
            JavaEquippable actual = null;
            for (Map.Entry<ItemDataComponent<?>, Object> component : parsed.components.entrySet()) {
                if (component.getKey().identifier().toString().equals("minecraft:equippable")) {
                    actual = (JavaEquippable) component.getValue();
                }
            }
            require(actual != null && actual.slot().name().equals(slot.toUpperCase()),
                "equippable slot differs for " + input.get("bedrock_identifier"));
        }
    }

    private static GeyserApi apiProvider() {
        InvocationHandler handler = (proxy, method, args) -> {
            if (method.getName().equals("provider")) {
                Class<?> apiClass = (Class<?>) args[0];
                Object[] values = args.length > 1 && args[1] instanceof Object[] array ? array : new Object[0];
                return provide(apiClass, values);
            }
            return objectMethod(proxy, method, args);
        };
        return (GeyserApi) Proxy.newProxyInstance(GeyserApi.class.getClassLoader(),
            new Class<?>[]{GeyserApi.class}, handler);
    }

    private static Object provide(Class<?> apiClass, Object[] args) {
        if (apiClass == Identifier.class) {
            return new TestIdentifier((String) args[0], (String) args[1]);
        }
        if (apiClass == ItemDataComponent.class) {
            @SuppressWarnings("unchecked") Predicate<Object> validator = (Predicate<Object>) args[1];
            return new TestItemDataComponent((Identifier) args[0], validator, (Boolean) args[2]);
        }
        if (apiClass == CustomItemDefinition.Builder.class) {
            return proxy(CustomItemDefinition.Builder.class,
                new DefinitionBuilderHandler((Identifier) args[0], (Identifier) args[1]));
        }
        if (apiClass == CustomItemBedrockOptions.Builder.class) {
            return proxy(CustomItemBedrockOptions.Builder.class, new BedrockOptionsBuilderHandler());
        }
        if (apiClass == CustomItemIcons.Builder.class) {
            return proxy(CustomItemIcons.Builder.class, new IconsBuilderHandler());
        }
        if (apiClass == RangeDispatchPredicate.class) {
            RangeDispatchPredicate.Property property = (RangeDispatchPredicate.Property) args[0];
            double threshold = ((Number) args[1]).doubleValue();
            int index = args.length > 2 && args[2] instanceof Number number ? number.intValue() : 0;
            boolean normalized = args.length > 2 && args[2] instanceof Boolean value && value;
            return proxy(RangeDispatchPredicate.class,
                new RangePredicateHandler(property, threshold, index, normalized));
        }
        if (apiClass == TrimMaterialPredicate.class) {
            return proxy(TrimMaterialPredicate.class, new TrimPredicateHandler((Identifier) args[0]));
        }
        throw new IllegalArgumentException("unsupported Geyser API provider in parser harness: " + apiClass.getName());
    }

    private static Object proxy(Class<?> type, InvocationHandler handler) {
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler);
    }

    private static Object objectMethod(Object proxy, Method method, Object[] args) {
        return switch (method.getName()) {
            case "toString" -> proxy.getClass().getInterfaces()[0].getSimpleName() + "[test-provider]";
            case "hashCode" -> System.identityHashCode(proxy);
            case "equals" -> proxy == args[0];
            default -> throw new UnsupportedOperationException("unexpected test API method: " + method);
        };
    }

    private static Object defaultOrObjectMethod(Object proxy, Method method, Object[] args) throws Throwable {
        if (method.isDefault()) {
            return InvocationHandler.invokeDefault(proxy, method, args == null ? new Object[0] : args);
        }
        return objectMethod(proxy, method, args);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private record ExpectedDefinition(String javaCarrier, JsonObject definition, String type) {
    }

    private record TestIdentifier(String namespace, String path) implements Identifier {
        @Override
        public String toString() {
            return namespace + ":" + path;
        }
    }

    private record TestItemDataComponent<T>(Identifier identifier, Predicate<T> validator,
                                             boolean vanilla) implements ItemDataComponent<T> {
    }

    private record TestIcons(String defaultIcon, String dyedIcon) implements CustomItemIcons {
    }

    private record TestBedrockOptions(CustomItemIcons icons, boolean allowOffhand, boolean displayHandheld,
                                      int protectionValue, CreativeCategory creativeCategory, String creativeGroup,
                                      Set<Identifier> tags, Integer defaultDyeableColor) implements CustomItemBedrockOptions {
    }

    private static final class ParsedDefinition implements CustomItemDefinition {
        private final String javaCarrier;
        private final Identifier bedrockIdentifier;
        private final Identifier model;
        private final List<MinecraftPredicate<? super ItemPredicateContext>> predicates;
        private final PredicateStrategy predicateStrategy;
        private final int priority;
        private final TestBedrockOptions options;
        private final Map<ItemDataComponent<?>, Object> components;
        private final List<Identifier> removedComponents;

        private ParsedDefinition(DefinitionBuilderHandler builder) {
            this.javaCarrier = builder.javaCarrier;
            this.bedrockIdentifier = builder.bedrockIdentifier;
            this.model = builder.model;
            this.predicates = List.copyOf(builder.predicates);
            this.predicateStrategy = builder.predicateStrategy;
            this.priority = builder.priority;
            this.options = builder.options;
            this.components = Map.copyOf(builder.components);
            this.removedComponents = List.copyOf(builder.removedComponents);
        }

        @Override public Identifier bedrockIdentifier() { return bedrockIdentifier; }
        @Override public String displayName() { return bedrockIdentifier.toString(); }
        @Override public Identifier model() { return model; }
        @Override public String icon() {
            String icon = options == null || options.icons() == null ? null : options.icons().defaultIcon();
            return icon == null ? bedrockIdentifier.toString().replace(':', '.').replace('/', '_') : icon;
        }
        @Override public List<MinecraftPredicate<? super ItemPredicateContext>> predicates() { return predicates; }
        @Override public PredicateStrategy predicateStrategy() { return predicateStrategy; }
        @Override public int priority() { return priority; }
        @Override public CustomItemBedrockOptions bedrockOptions() { return options; }
        @Override public ItemDataComponentMap components() { return new TestComponentMap(components); }
        @Override public List<Identifier> removedComponents() { return removedComponents; }
    }

    private static final class TestComponentMap implements ItemDataComponentMap {
        private final Map<ItemDataComponent<?>, Object> values;
        private TestComponentMap(Map<ItemDataComponent<?>, Object> values) { this.values = values; }
        @Override @SuppressWarnings("unchecked") public <T> T get(ItemDataComponent<T> type) { return (T) values.get(type); }
        @Override public Set<ItemDataComponent<?>> keySet() { return values.keySet(); }
    }

    private static final class DefinitionBuilderHandler implements InvocationHandler {
        private final Identifier bedrockIdentifier;
        private final Identifier model;
        private final String javaCarrier;
        private final List<MinecraftPredicate<? super ItemPredicateContext>> predicates = new ArrayList<>();
        private final Map<ItemDataComponent<?>, Object> components = new LinkedHashMap<>();
        private final List<Identifier> removedComponents = new ArrayList<>();
        private PredicateStrategy predicateStrategy = PredicateStrategy.AND;
        private int priority;
        private TestBedrockOptions options;

        private DefinitionBuilderHandler(Identifier bedrockIdentifier, Identifier model) {
            this.bedrockIdentifier = bedrockIdentifier;
            this.model = model;
            this.javaCarrier = model.toString();
        }

        @Override public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            if (method.isDefault()) return InvocationHandler.invokeDefault(proxy, method, args == null ? new Object[0] : args);
            return switch (method.getName()) {
                case "displayName" -> proxy;
                case "priority" -> { priority = (Integer) args[0]; yield proxy; }
                case "bedrockOptions" -> {
                    CustomItemBedrockOptions.Builder builder = (CustomItemBedrockOptions.Builder) args[0];
                    options = (TestBedrockOptions) builder.build();
                    yield proxy;
                }
                case "predicate" -> { predicates.add((MinecraftPredicate<? super ItemPredicateContext>) args[0]); yield proxy; }
                case "predicateStrategy" -> { predicateStrategy = (PredicateStrategy) args[0]; yield proxy; }
                case "component" -> { components.put((ItemDataComponent<?>) args[0], args[1]); yield proxy; }
                case "removeComponent" -> { removedComponents.add((Identifier) args[0]); yield proxy; }
                case "build" -> new ParsedDefinition(this);
                default -> objectMethod(proxy, method, args);
            };
        }
    }

    private static final class BedrockOptionsBuilderHandler implements InvocationHandler {
        private CustomItemIcons icons;
        private boolean allowOffhand = true;
        private boolean displayHandheld;
        private int protectionValue;
        private CreativeCategory creativeCategory = CreativeCategory.NONE;
        private String creativeGroup;
        private Set<Identifier> tags = new HashSet<>();
        private Integer defaultDyeableColor;

        @Override public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            if (method.isDefault()) return InvocationHandler.invokeDefault(proxy, method, args == null ? new Object[0] : args);
            return switch (method.getName()) {
                case "icons" -> { icons = (CustomItemIcons) args[0]; yield proxy; }
                case "allowOffhand" -> { allowOffhand = (Boolean) args[0]; yield proxy; }
                case "displayHandheld" -> { displayHandheld = (Boolean) args[0]; yield proxy; }
                case "protectionValue" -> { protectionValue = (Integer) args[0]; yield proxy; }
                case "creativeCategory" -> { creativeCategory = (CreativeCategory) args[0]; yield proxy; }
                case "creativeGroup" -> { creativeGroup = (String) args[0]; yield proxy; }
                case "tag" -> { tags.add((Identifier) args[0]); yield proxy; }
                case "tags" -> { tags = args[0] == null ? new HashSet<>() : new HashSet<>((Set<Identifier>) args[0]); yield proxy; }
                case "dyeable" -> { defaultDyeableColor = (Integer) args[0]; yield proxy; }
                case "build" -> new TestBedrockOptions(icons == null ? CustomItemIcons.EMPTY : icons, allowOffhand,
                    displayHandheld, protectionValue, creativeCategory, creativeGroup, Set.copyOf(tags), defaultDyeableColor);
                default -> objectMethod(proxy, method, args);
            };
        }
    }

    private static final class IconsBuilderHandler implements InvocationHandler {
        private String defaultIcon;
        private String dyedIcon;
        @Override public Object invoke(Object proxy, Method method, Object[] args) {
            return switch (method.getName()) {
                case "defaultIcon" -> { defaultIcon = (String) args[0]; yield proxy; }
                case "dyedIcon" -> { dyedIcon = (String) args[0]; yield proxy; }
                case "build" -> new TestIcons(defaultIcon, dyedIcon);
                default -> objectMethod(proxy, method, args);
            };
        }
    }

    private static final class RangePredicateHandler implements InvocationHandler {
        private final RangeDispatchPredicate.Property property;
        private final double threshold;
        private final int index;
        private final boolean normalized;
        private RangePredicateHandler(RangeDispatchPredicate.Property property, double threshold, int index, boolean normalized) {
            this.property = property; this.threshold = threshold; this.index = index; this.normalized = normalized;
        }
        @Override public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            return switch (method.getName()) {
                case "property" -> property;
                case "threshold" -> threshold;
                case "index" -> index;
                case "normalized" -> normalized;
                case "negated" -> false;
                case "test" -> false;
                default -> defaultOrObjectMethod(proxy, method, args);
            };
        }
    }

    private static final class TrimPredicateHandler implements InvocationHandler {
        private final Identifier material;
        private TrimPredicateHandler(Identifier material) { this.material = material; }
        @Override public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            return switch (method.getName()) {
                case "trimMaterial" -> material;
                case "negated" -> false;
                case "test" -> false;
                default -> defaultOrObjectMethod(proxy, method, args);
            };
        }
    }
}
