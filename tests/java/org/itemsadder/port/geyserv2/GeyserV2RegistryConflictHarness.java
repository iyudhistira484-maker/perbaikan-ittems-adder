package org.itemsadder.port.geyserv2;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.common.collect.Multimap;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinition;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinitionRegisterException;
import org.geysermc.geyser.api.predicate.MinecraftPredicate;
import org.geysermc.geyser.api.predicate.PredicateStrategy;
import org.geysermc.geyser.api.predicate.context.item.ItemPredicateContext;
import org.geysermc.geyser.api.util.Identifier;
import org.geysermc.geyser.item.custom.impl.predicates.GeyserRangeDispatchPredicate;
import org.geysermc.geyser.item.custom.impl.predicates.GeyserTrimMaterialPredicate;
import org.geysermc.geyser.registry.populator.CustomItemRegistryPopulatorConflictProbe;
import org.geysermc.geyser.registry.type.GeyserMappingItem;
import org.geysermc.geyser.translator.item.CustomItemTranslatorSourceProbe;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * Exercises hash-pinned Geyser registry-conflict methods, comparator, and the
 * complete CustomItemTranslator.getCustomItem method against test-backed data.
 */
public final class GeyserV2RegistryConflictHarness {
    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().create();
    private static final String QUARTZ = "minecraft:quartz";
    private static final List<Double> CMD_CASES = List.of(2007.99, 2008.0, 9999.99, 10000.0,
        10000.5, 10001.0, 11000.0);

    private GeyserV2RegistryConflictHarness() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("usage: GeyserV2RegistryConflictHarness <mapping-json>");
        }
        Path mappingPath = Path.of(args[0]).toAbsolutePath().normalize();
        JsonObject root;
        try (var input = Files.newBufferedReader(mappingPath)) {
            root = JsonParser.parseReader(input).getAsJsonObject();
        }
        require(root.get("format_version").getAsInt() == 2, "candidate format is not v2");
        JsonObject items = root.getAsJsonObject("items");
        require(items != null, "candidate items are missing");

        Map<String, List<Candidate>> byCarrier = new LinkedHashMap<>();
        int candidateDefinitions = 0;
        for (Map.Entry<String, JsonElement> itemEntry : items.entrySet()) {
            for (JsonElement value : itemEntry.getValue().getAsJsonArray()) {
                JsonObject definition = value.getAsJsonObject();
                if (!"definition".equals(definition.get("type").getAsString())) {
                    continue;
                }
                Candidate candidate = parseCandidate(itemEntry.getKey(), definition);
                byCarrier.computeIfAbsent(itemEntry.getKey(), ignored -> new ArrayList<>()).add(candidate);
                candidateDefinitions++;
            }
        }
        require(candidateDefinitions == 12, "expected the 12 TEST5 definition rows, found " + candidateDefinitions);
        require(byCarrier.size() == 4, "expected four leather armor carriers, found " + byCarrier.size());

        int validations = validateCandidateRegistry(byCarrier);
        ConflictCases conflictCases = verifyConflictCases(byCarrier);
        DispatchCases dispatchCases = verifyDispatchOrderAndSelection(byCarrier);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("result", "PINNED_GEYSER_CUSTOM_ITEM_CONFLICT_AND_DISPATCH_SOURCE_PROBES_PASSED_NOT_LIVE_REGISTRY");
        result.put("source_revision", "dad26db885a0a5ef53f244a4e1b635b5f275d7a2");
        result.put("candidate_carriers", byCarrier.size());
        result.put("candidate_definition_rows", candidateDefinitions);
        result.put("candidate_definition_registry_acceptances", validations);
        result.put("conflict_cases", conflictCases.asMap());
        result.put("dispatch_cases", dispatchCases.asMap());
        result.put("priority_defaults", "all 12 candidate definitions omit priority; Geyser API default is 0");
        result.put("predicate_strategy", "all 12 candidate definitions use AND");
        result.put("overlap_note", "CMD predicates are inclusive lower bounds: values at or above 10001 satisfy all three candidate thresholds. The pinned comparator sorts matching range predicates by descending threshold; the complete source-extracted getCustomItem method returns the first definition whose predicates match.");
        result.put("runtime_server_started", false);
        result.put("geyser_core_bootstrapped", false);
        result.put("live_registry_population", false);
        result.put("paper_or_itemsadder_started", false);
        result.put("bedrock_client_started", false);
        result.put("scope_note", "The actual pinned validateVanillaOverride/checkPredicate method bodies, CustomItemDefinitionComparator class, complete getCustomItem method body, GeyserRangeDispatchPredicate, and GeyserTrimMaterialPredicate were source-extracted/compiled or executed. Multimap, logger, BuiltInMappings lifecycle, GeyserMappingItem, API CustomItemDefinition views, mapping data, session, components, and predicate-context creation are narrow test seams; no core bootstrap or live registration occurs.");
        System.out.println(GSON.toJson(result));
    }

    private static Candidate parseCandidate(String carrier, JsonObject input) {
        require("and".equals(input.get("predicate_strategy").getAsString()),
            "unexpected predicate strategy for " + input.get("bedrock_identifier"));
        JsonArray predicates = input.getAsJsonArray("predicate");
        require(predicates != null && predicates.size() == 2, "expected range + trim predicates");
        JsonObject range = predicates.get(0).getAsJsonObject();
        JsonObject trim = predicates.get(1).getAsJsonObject();
        require("range_dispatch".equals(range.get("type").getAsString()), "candidate range predicate type differs");
        require("custom_model_data".equals(range.get("property").getAsString()), "candidate range property differs");
        require("match".equals(trim.get("type").getAsString()), "candidate trim predicate type differs");
        require("trim_material".equals(trim.get("property").getAsString()), "candidate trim property differs");
        require(QUARTZ.equals(trim.get("value").getAsString()), "candidate trim material differs");

        String bedrockId = input.get("bedrock_identifier").getAsString();
        Identifier model = identifier(input.get("model").getAsString());
        double threshold = range.get("threshold").getAsDouble();
        int index = range.has("index") ? range.get("index").getAsInt() : 0;
        List<MinecraftPredicate<? super ItemPredicateContext>> parsedPredicates = List.of(
            new GeyserRangeDispatchPredicate(
                GeyserRangeDispatchPredicate.GeyserRangeDispatchProperty.CUSTOM_MODEL_DATA,
                threshold, index, false, false),
            new GeyserTrimMaterialPredicate(identifier(trim.get("value").getAsString()), false));
        int priority = input.has("priority") ? input.get("priority").getAsInt() : 0;
        CustomItemDefinition definition = definition(bedrockId, model, parsedPredicates, priority);
        require(model.toString().equals(carrier), "candidate model/carrier differs for " + bedrockId);
        return new Candidate(carrier, bedrockId, threshold, definition);
    }

    private static int validateCandidateRegistry(Map<String, List<Candidate>> byCarrier) throws Exception {
        int accepted = 0;
        Map<String, GeyserMappingItem> mappings = new HashMap<>();
        for (String carrier : byCarrier.keySet()) {
            mappings.put(carrier, new GeyserMappingItem());
        }
        for (Map.Entry<String, List<Candidate>> group : byCarrier.entrySet()) {
            Identifier carrier = identifier(group.getKey());
            TestMultimap registered = new TestMultimap();
            for (Candidate candidate : group.getValue()) {
                CustomItemRegistryPopulatorConflictProbe.validateVanillaOverride(
                    carrier, candidate.definition, registered, mappings);
                registered.add(carrier, candidate.definition);
                accepted++;
            }
            require(group.getValue().size() == 3, "candidate carrier must have three thresholds: " + group.getKey());
        }
        require(org.geysermc.geyser.GeyserImpl.warnings().isEmpty(),
            "predicate-bearing candidate definitions unexpectedly logged warnings");
        return accepted;
    }

    private static ConflictCases verifyConflictCases(Map<String, List<Candidate>> byCarrier) throws Exception {
        Candidate original = byCarrier.values().iterator().next().get(0);
        Identifier carrier = identifier(original.carrier);
        Map<String, GeyserMappingItem> mappings = Map.of(original.carrier, new GeyserMappingItem());

        TestMultimap duplicatePredicatesRegistry = new TestMultimap();
        duplicatePredicatesRegistry.add(carrier, original.definition);
        CustomItemDefinition duplicatePredicates = definition(
            "itemsadder:conflict_duplicate_predicates", original.definition.model(),
            original.definition.predicates(), original.definition.priority());
        String samePredicateMessage = expectConflict(carrier, duplicatePredicates,
            duplicatePredicatesRegistry, mappings);
        require(samePredicateMessage.contains("both entries have the same predicates"),
            "identical predicate conflict produced unexpected message: " + samePredicateMessage);

        TestMultimap duplicateIdRegistry = new TestMultimap();
        duplicateIdRegistry.add(carrier, original.definition);
        CustomItemDefinition duplicateId = definition(original.bedrockId, original.definition.model(),
            List.of(new GeyserRangeDispatchPredicate(
                    GeyserRangeDispatchPredicate.GeyserRangeDispatchProperty.CUSTOM_MODEL_DATA,
                    original.threshold + 1, 0, false, false),
                new GeyserTrimMaterialPredicate(identifier(QUARTZ), false)), 0);
        String duplicateIdMessage = expectConflict(carrier, duplicateId, duplicateIdRegistry, mappings);
        require(duplicateIdMessage.contains("same bedrock identifier"),
            "duplicate Bedrock identifier conflict produced unexpected message: " + duplicateIdMessage);

        CustomItemDefinition noPredicateExisting = definition(
            "itemsadder:conflict_no_predicate_existing", carrier, List.of(), 0);
        CustomItemDefinition noPredicateNew = definition(
            "itemsadder:conflict_no_predicate_new", carrier, List.of(), 0);
        TestMultimap noPredicateRegistry = new TestMultimap();
        noPredicateRegistry.add(carrier, noPredicateExisting);
        String noPredicateMessage = expectConflict(carrier, noPredicateNew, noPredicateRegistry, mappings);
        require(noPredicateMessage.contains("both entries don't have predicates"),
            "missing-predicate conflict produced unexpected message: " + noPredicateMessage);

        // Different Java carrier keys must not conflict with one another.
        Identifier otherCarrier = identifier("minecraft:leather_chestplate");
        TestMultimap otherCarrierRegistry = new TestMultimap();
        otherCarrierRegistry.add(carrier, noPredicateExisting);
        CustomItemDefinition otherCarrierDefinition = definition(
            "itemsadder:other_carrier", otherCarrier,
            List.of(new GeyserRangeDispatchPredicate(
                GeyserRangeDispatchPredicate.GeyserRangeDispatchProperty.CUSTOM_MODEL_DATA,
                2008.0, 0, false, false)), 0);
        CustomItemRegistryPopulatorConflictProbe.validateVanillaOverride(
            otherCarrier, otherCarrierDefinition, otherCarrierRegistry,
            Map.of(otherCarrier.toString(), new GeyserMappingItem()));
        int warningCount = org.geysermc.geyser.GeyserImpl.warnings().size();
        require(warningCount == 1,
            "unexpected warning count while probing unpredicated override: " + warningCount);

        return new ConflictCases(true, true, true, true, warningCount);
    }

    private static String expectConflict(Identifier carrier, CustomItemDefinition definition,
                                         TestMultimap registered,
                                         Map<String, GeyserMappingItem> mappings) throws Exception {
        try {
            CustomItemRegistryPopulatorConflictProbe.validateVanillaOverride(
                carrier, definition, registered, mappings);
        } catch (CustomItemDefinitionRegisterException expected) {
            return expected.getMessage();
        }
        throw new IllegalStateException("expected registry conflict was accepted for " + definition.bedrockIdentifier());
    }

    private static DispatchCases verifyDispatchOrderAndSelection(Map<String, List<Candidate>> byCarrier) {
        Comparator<CustomItemRegistryPopulatorConflictProbe.TestMappingData> comparator =
            new CustomItemRegistryPopulatorConflictProbe.CustomItemDefinitionComparator();
        Map<String, List<String>> sortedIdentifiers = new LinkedHashMap<>();
        int selectionCases = 0;
        int noTrimCases = 0;
        for (Map.Entry<String, List<Candidate>> group : byCarrier.entrySet()) {
            List<CustomItemRegistryPopulatorConflictProbe.TestMappingData> sorted = new ArrayList<>();
            for (Candidate candidate : group.getValue()) {
                sorted.add(new CustomItemRegistryPopulatorConflictProbe.TestMappingData(
                    candidate.definition, candidate.bedrockId, (int) candidate.threshold));
            }
            sorted.sort(comparator);
            List<String> identifiers = sorted.stream()
                .map(row -> row.definition().bedrockIdentifier().toString()).toList();
            List<Double> thresholds = sorted.stream()
                .map(row -> ((GeyserRangeDispatchPredicate) row.definition().predicates().get(0)).threshold())
                .toList();
            require(thresholds.equals(List.of(10001.0, 10000.0, 2008.0)),
                "pinned comparator did not sort descending thresholds for " + group.getKey() + ": " + thresholds);
            sortedIdentifiers.put(group.getKey(), identifiers);

            CustomItemTranslatorSourceProbe.Key modelKey = new CustomItemTranslatorSourceProbe.Key(group.getKey());
            for (double cmd : CMD_CASES) {
                String expected = expectedBedrockId(group.getValue(), cmd, QUARTZ);
                Object selected = translate(sorted, modelKey, modelKey, modelKey, false,
                    context(cmd, identifier(QUARTZ)));
                require(Objects.equals(selected, expected),
                    "source-extracted getCustomItem result differs for carrier=" + group.getKey() + ", CMD=" + cmd
                        + ", selected=" + selected + ", expected=" + expected);
                selectionCases++;
            }
            Object wrongTrim = translate(sorted, modelKey, modelKey, modelKey, false,
                context(11000.0, identifier("minecraft:iron")));
            require(wrongTrim == null, "non-quartz trim unexpectedly selected a candidate mapping");
            noTrimCases++;

            // Exercise CustomItemTranslator's v1 vanilla-model fallback branch with the same ordered definitions.
            Object v1Fallback = translate(sorted, modelKey,
                new CustomItemTranslatorSourceProbe.Key("itemsadder:unmatched_model"), modelKey, true,
                context(10001.0, identifier(QUARTZ)));
            require(Objects.equals(v1Fallback, expectedBedrockId(group.getValue(), 10001.0, QUARTZ)),
                "source-extracted getCustomItem v1 model fallback failed for " + group.getKey());
        }
        CustomItemTranslatorSourceProbe.Key modelKey =
            new CustomItemTranslatorSourceProbe.Key("minecraft:leather_boots");
        CustomItemTranslatorSourceProbe.ProbeSession session =
            new CustomItemTranslatorSourceProbe.ProbeSession(context(10001.0, identifier(QUARTZ)));
        CustomItemTranslatorSourceProbe.ProbeComponents components =
            new CustomItemTranslatorSourceProbe.ProbeComponents(modelKey);
        CustomItemTranslatorSourceProbe.ProbeJavaItem javaItem =
            new CustomItemTranslatorSourceProbe.ProbeJavaItem(modelKey);
        require(CustomItemTranslatorSourceProbe.getCustomItem(session, 1, null,
            new CustomItemTranslatorSourceProbe.ProbeItemMapping(new TestTranslatorMultimap(), false, javaItem)) == null,
            "null component input did not take the pinned translator early return");
        require(CustomItemTranslatorSourceProbe.getCustomItem(session, 1, components,
            new CustomItemTranslatorSourceProbe.ProbeItemMapping(null, false, javaItem)) == null,
            "null custom mapping registry did not take the pinned translator early return");
        require(CustomItemTranslatorSourceProbe.getCustomItem(session, 1,
            new CustomItemTranslatorSourceProbe.ProbeComponents(null),
            new CustomItemTranslatorSourceProbe.ProbeItemMapping(new TestTranslatorMultimap(), false, javaItem)) == null,
            "null item model did not take the pinned translator early return");
        require(CustomItemTranslatorSourceProbe.getCustomItem(session, 1, components,
            new CustomItemTranslatorSourceProbe.ProbeItemMapping(new TestTranslatorMultimap(), false, javaItem)) == null,
            "empty model mapping did not return no custom item");
        int v1FallbackCases = byCarrier.size();
        int earlyExitCases = 4;
        int translatorCalls = selectionCases + noTrimCases + v1FallbackCases + earlyExitCases;
        return new DispatchCases(sortedIdentifiers, selectionCases, noTrimCases, v1FallbackCases,
            earlyExitCases, translatorCalls, CMD_CASES.stream().mapToDouble(Double::doubleValue).boxed().toList());
    }

    private static Object translate(
        List<CustomItemRegistryPopulatorConflictProbe.TestMappingData> definitions,
        CustomItemTranslatorSourceProbe.Key registeredModel,
        CustomItemTranslatorSourceProbe.Key componentModel,
        CustomItemTranslatorSourceProbe.Key javaModel,
        boolean containsV1Mappings,
        ItemPredicateContext context
    ) {
        TestTranslatorMultimap allCustomItems = new TestTranslatorMultimap();
        for (CustomItemRegistryPopulatorConflictProbe.TestMappingData definition : definitions) {
            allCustomItems.add(registeredModel, definition);
        }
        CustomItemTranslatorSourceProbe.ProbeItemMapping mapping =
            new CustomItemTranslatorSourceProbe.ProbeItemMapping(
                allCustomItems, containsV1Mappings,
                new CustomItemTranslatorSourceProbe.ProbeJavaItem(javaModel));
        return CustomItemTranslatorSourceProbe.getCustomItem(
            new CustomItemTranslatorSourceProbe.ProbeSession(context), 1,
            new CustomItemTranslatorSourceProbe.ProbeComponents(componentModel), mapping);
    }

    private static String expectedBedrockId(List<Candidate> candidates, double cmd, String trim) {
        if (!QUARTZ.equals(trim) || cmd < 2008.0) {
            return null;
        }
        double selectedThreshold = cmd >= 10001.0 ? 10001.0 : cmd >= 10000.0 ? 10000.0 : 2008.0;
        return candidates.stream().filter(candidate -> candidate.threshold == selectedThreshold)
            .findFirst().orElseThrow().bedrockId;
    }

    private static CustomItemDefinition definition(String bedrockId, Identifier model,
                                                  List<MinecraftPredicate<? super ItemPredicateContext>> predicates,
                                                  int priority) {
        Identifier bedrockIdentifier = identifier(bedrockId);
        InvocationHandler handler = (proxy, method, args) -> switch (method.getName()) {
            case "bedrockIdentifier" -> bedrockIdentifier;
            case "model" -> model;
            case "predicates" -> predicates;
            case "predicateStrategy" -> PredicateStrategy.AND;
            case "priority" -> priority;
            case "displayName" -> bedrockIdentifier.toString();
            case "icon" -> bedrockIdentifier.toString().replace(':', '.');
            case "equals" -> proxy == (args == null ? null : args[0]);
            case "hashCode" -> System.identityHashCode(proxy);
            case "toString" -> "TestCustomItemDefinition[" + bedrockIdentifier + "]";
            default -> throw new UnsupportedOperationException("unexpected CustomItemDefinition method: " + method);
        };
        return (CustomItemDefinition) Proxy.newProxyInstance(CustomItemDefinition.class.getClassLoader(),
            new Class<?>[]{CustomItemDefinition.class}, handler);
    }

    private static ItemPredicateContext context(double cmd, Identifier trim) {
        return (ItemPredicateContext) Proxy.newProxyInstance(ItemPredicateContext.class.getClassLoader(),
            new Class<?>[]{ItemPredicateContext.class}, (proxy, method, args) -> switch (method.getName()) {
                case "customModelDataFloat" -> (float) cmd;
                case "trimMaterial" -> trim;
                case "count" -> 1;
                case "maxStackSize" -> 64;
                case "damage", "maxDamage", "bundleFullness" -> 0;
                case "hasFishingRodCast", "unbreakable", "customModelDataFlag" -> false;
                case "customModelDataString" -> null;
                case "chargedProjectiles", "components" -> List.of();
                case "toString" -> "TestItemPredicateContext[cmd=" + cmd + ", trim=" + trim + "]";
                case "hashCode" -> System.identityHashCode(proxy);
                case "equals" -> proxy == (args == null ? null : args[0]);
                default -> throw new UnsupportedOperationException("unexpected ItemPredicateContext method: " + method);
            });
    }

    private static Identifier identifier(String value) {
        String[] split = value.split(":", 2);
        if (split.length != 2) {
            throw new IllegalArgumentException("expected namespace:path identifier: " + value);
        }
        return new TestIdentifier(split[0], split[1]);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private record Candidate(String carrier, String bedrockId, double threshold,
                             CustomItemDefinition definition) {
    }

    private record TestIdentifier(String namespace, String path) implements Identifier {
        @Override
        public String toString() {
            return namespace + ":" + path;
        }
    }

    private static final class TestMultimap implements Multimap<Identifier, CustomItemDefinition> {
        private final List<Map.Entry<Identifier, CustomItemDefinition>> values = new ArrayList<>();

        void add(Identifier key, CustomItemDefinition value) {
            values.add(Map.entry(key, value));
        }

        @Override
        public Collection<Map.Entry<Identifier, CustomItemDefinition>> entries() {
            return List.copyOf(values);
        }

        @Override
        public Collection<CustomItemDefinition> get(Identifier key) {
            return values.stream().filter(entry -> entry.getKey().equals(key))
                .map(Map.Entry::getValue).toList();
        }
    }

    private static final class TestTranslatorMultimap implements Multimap<CustomItemTranslatorSourceProbe.Key,
        CustomItemRegistryPopulatorConflictProbe.TestMappingData> {
        private final List<Map.Entry<CustomItemTranslatorSourceProbe.Key,
            CustomItemRegistryPopulatorConflictProbe.TestMappingData>> values = new ArrayList<>();

        void add(CustomItemTranslatorSourceProbe.Key key,
                 CustomItemRegistryPopulatorConflictProbe.TestMappingData value) {
            values.add(Map.entry(key, value));
        }

        @Override
        public Collection<Map.Entry<CustomItemTranslatorSourceProbe.Key,
            CustomItemRegistryPopulatorConflictProbe.TestMappingData>> entries() {
            return List.copyOf(values);
        }

        @Override
        public Collection<CustomItemRegistryPopulatorConflictProbe.TestMappingData> get(
            CustomItemTranslatorSourceProbe.Key key) {
            return values.stream().filter(entry -> entry.getKey().equals(key))
                .map(Map.Entry::getValue).toList();
        }
    }

    private record ConflictCases(boolean duplicatePredicatesRejected,
                                 boolean duplicateBedrockIdentifierRejected,
                                 boolean twoNoPredicateDefinitionsRejected,
                                 boolean differentCarrierKeysIndependent,
                                 int expectedNoPredicateWarnings) {
        Map<String, Object> asMap() {
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("duplicate_identical_predicate_pair_rejected", duplicatePredicatesRejected);
            result.put("duplicate_bedrock_identifier_rejected", duplicateBedrockIdentifierRejected);
            result.put("two_unpredicated_definitions_rejected", twoNoPredicateDefinitionsRejected);
            result.put("different_carrier_keys_are_independent", differentCarrierKeysIndependent);
            result.put("warnings_captured_for_unpredicated_override_test", expectedNoPredicateWarnings);
            result.put("distinct_overlapping_candidate_thresholds_accepted", true);
            return result;
        }
    }

    private record DispatchCases(Map<String, List<String>> sortedIdentifiers,
                                 int selectionCases, int nonQuartzNoMatchCases,
                                 int v1FallbackCases, int earlyExitCases, int translatorMethodCalls,
                                 List<Double> cmdSamples) {
        Map<String, Object> asMap() {
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("sort_order_bedrock_identifiers_by_carrier", sortedIdentifiers);
            result.put("selection_cases", selectionCases);
            result.put("non_quartz_no_match_cases", nonQuartzNoMatchCases);
            result.put("v1_vanilla_model_fallback_cases", v1FallbackCases);
            result.put("v1_fallback_case_note", "synthetic coverage: test flag forced true with a non-matching item model; this does not mean the v2 candidate has V1 mappings");
            result.put("translator_early_exit_cases", earlyExitCases);
            result.put("complete_source_extracted_translator_method_calls", translatorMethodCalls);
            result.put("selection_method", "complete source-extracted CustomItemTranslator.getCustomItem body with API/session/component fixtures");
            result.put("cmd_samples", cmdSamples);
            result.put("expected_ranges", List.of(
                "2008 <= CMD < 10000 selects threshold 2008",
                "10000 <= CMD < 10001 selects threshold 10000",
                "CMD >= 10001 selects threshold 10001",
                "CMD < 2008 or a non-quartz trim selects no candidate mapping"));
            return result;
        }
    }
}
