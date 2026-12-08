#!/usr/bin/env python3
"""Run the pinned Geyser v2 reader and registry-conflict source probes on TEST5.

This is isolated source execution, not a Geyser core build or live registry.
The Java reader's API-construction, logging, display-name and component-dispatch
boundaries use fixtures. The real ItemMappingsReader_v2, definition/predicate
readers, DataComponentReader, EquippableReader and predicate implementations are
compiled from the SHA-pinned Geyser source archive. Selected registry validation,
ordering, and the complete custom-item translator method are extracted from that pin
and probed separately with narrow test types/services.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bedrock_runtime_bridge as runtime  # noqa: E402
from bedrock_target import digest, encode  # noqa: E402
from registry_conflict_method_extractor import extract_declaration, extract_method  # noqa: E402

GEYSER_REVISION = "dad26db885a0a5ef53f244a4e1b635b5f275d7a2"
GEYSER_SOURCE_ARCHIVE = ROOT / "build/geyser-pinned-source/source.tar.gz"
GEYSER_SOURCE_ARCHIVE_SHA256 = "b3ed8697b8ea01f42ddd80f57635b0336674146bd193d7631b03da8d42e29290"
MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json"
MAPPING_SHA256 = "1f052831715402914ec4c71e4a41a49540a639c8d04de58234e00876e604d5a3"
DEFAULT_REPORT = ROOT / "reports/bedrock-test5-geyser-v2-java-reader.json"
FIXTURE_ROOT = ROOT / "tests/fixtures/geyser-v2-java-reader/java"
HARNESS = ROOT / "tests/java/org/itemsadder/port/geyserv2/GeyserV2ReaderHarness.java"
SOURCE_EXTRACTOR = ROOT / "tools/registry_conflict_method_extractor.py"
REGISTRY_HARNESS = ROOT / "tests/java/org/itemsadder/port/geyserv2/GeyserV2RegistryConflictHarness.java"

# Only these source files are copied from the pinned Geyser core archive and
# compiled into the isolated harness. The rest of the Geyser runtime is not built.
CORE_SOURCE_SHA256 = {
    "org/geysermc/geyser/Constants.java": "962a6d03cb9fc35784bfe4553e99ae2e7666ae845adb6d8920d697f0929fdd4f",
    "org/geysermc/geyser/impl/GeyserCoreProvided.java": "06ebbe1b32cc381738b6d4fb4f2828697753343aeff26bdf8f10cea3ea0d148a",
    "org/geysermc/geyser/item/custom/impl/predicates/GeyserRangeDispatchPredicate.java": "9a5aa8408e14c7415d52226370a14f155f0da3d89706d70aa27e71b25991e6c1",
    "org/geysermc/geyser/item/custom/impl/predicates/GeyserTrimMaterialPredicate.java": "ee5ef54184cb4fbe07ff8cf0724a56aaa0cbcc050e79a7b7094a199ded79c10d",
    "org/geysermc/geyser/registry/populator/CustomItemRegistryPopulator.java": "743abac2fbc15a094c2c51be6c175163429c5f1f6e644ea897bd04e99e844cad",
    "org/geysermc/geyser/registry/populator/ItemRegistryPopulator.java": "d5c7b6e44a823427946bb53634cb3e6fc82de3db21f779594c1fc73bb7cd3368",
    "org/geysermc/geyser/translator/item/CustomItemTranslator.java": "1ce33f377d58d04a7d7dd07813e1d92e872ccc1b48b03504e1961b549835ae4a",
    "org/geysermc/geyser/item/exception/InvalidCustomMappingsFileException.java": "15730328959c1e74b87f398d78a39e043402166abbad7ff79644ec2d013a3f27",
    "org/geysermc/geyser/registry/mappings/MappingsReader.java": "fc83f1e9bbb63d2ed7af3e3a29b899f6f5ddcc013f5d02eaea2927dd8397a4d6",
    "org/geysermc/geyser/registry/mappings/versions/item/ItemMappingsReader_v2.java": "21ba1d1548377f1e069390240760be4fa4931745d7fd43eb151d60e0a63b785f",
    "org/geysermc/geyser/registry/mappings/definition/ItemDefinitionReaders.java": "0e20a1194684ccae123b6e361353aa99d52b76998f0569273a1d516f36cc39d3",
    "org/geysermc/geyser/registry/mappings/definition/ItemDefinitionReader.java": "dfe10fbb3c9570e24951efc4563289d0cd7d3ab8d05f7f96cbf0ebcc3622ae72",
    "org/geysermc/geyser/registry/mappings/definition/LegacyDefinitionReader.java": "c3b437b161ed9608ba6a789463a62b5c1a4fbcd40ccb99a29cba819e4723860d",
    "org/geysermc/geyser/registry/mappings/definition/GroupDefinitionReader.java": "2dcce0a5c4453d58c7500ed9ea7739b3344ba7f3db60be9f4e014c5d1a3aa7c7",
    "org/geysermc/geyser/registry/mappings/definition/SingleDefinitionReader.java": "6d8df7c5def35280e609370b86f81cf2472558b257a8a6aeb5b6820c81522d53",
    "org/geysermc/geyser/registry/mappings/util/MappingsUtil.java": "a8d0f6ede48af87b9c0c61a99284c1cc56221487622b7fed35ee96cf7e6178d4",
    "org/geysermc/geyser/registry/mappings/util/NodeReader.java": "c064aa2ea5372e95773095b4e02689d1210a33b88c24c9c4d759bc8f24117375",
    "org/geysermc/geyser/registry/mappings/predicate/PredicateCreator.java": "2ffa61c4b63b7aacda221f4acbec4355bf4f5f481e4eadfdb8679c8b1e676557",
    "org/geysermc/geyser/registry/mappings/predicate/PredicateReader.java": "14202114b9e1005ac2be25b22839af7f8b66deb6d358d0cb496ad130a955f5c7",
    "org/geysermc/geyser/registry/mappings/predicate/ItemConditionProperty.java": "cc3eaaf29566153116b699a7d6f911b877e13ba2a6f65370658f672eab773e7f",
    "org/geysermc/geyser/registry/mappings/predicate/ItemMatchProperty.java": "635d21a7b3319b67488619919cc5ceb3cb1aa7abc16fb0cb542d01bfcf09ab82",
    "org/geysermc/geyser/registry/mappings/predicate/ItemRangeDispatchProperty.java": "2a075640376641f0ee06c996b8322e0251c88ce9c33e2a7d1099753dae6d022c",
    "org/geysermc/geyser/registry/mappings/components/DataComponentReader.java": "6d65eab2807c3bb669fe483f128278d3233b19bc502b29b93b438de43fd0ea47",
    "org/geysermc/geyser/registry/mappings/components/readers/EquippableReader.java": "45d8ba672c8058dbbaad3117ad4f516c3da9cf59b58b87a59eaae034e1df32d4",
    "org/geysermc/geyser/item/custom/impl/JavaEquippableImpl.java": "6189d46442836673ee21ddac183a50a17dc6402e94ee455aefa8d2521df3b558",
}


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


REGISTRY_SOURCE = "org/geysermc/geyser/registry/populator/CustomItemRegistryPopulator.java"
ITEM_REGISTRY_SOURCE = "org/geysermc/geyser/registry/populator/ItemRegistryPopulator.java"
CUSTOM_ITEM_TRANSLATOR_SOURCE = "org/geysermc/geyser/translator/item/CustomItemTranslator.java"
SOURCE_ONLY_CORE_SOURCES = {REGISTRY_SOURCE, ITEM_REGISTRY_SOURCE, CUSTOM_ITEM_TRANSLATOR_SOURCE}
COMPILE_CORE_SOURCES = set(CORE_SOURCE_SHA256) - SOURCE_ONLY_CORE_SOURCES


def copy_pinned_geyser_sources(destination: Path) -> tuple[dict[str, str], dict[str, str]]:
    require(GEYSER_SOURCE_ARCHIVE.is_file(), "pinned Geyser source archive is missing")
    require(sha256_file(GEYSER_SOURCE_ARCHIVE) == GEYSER_SOURCE_ARCHIVE_SHA256,
            "pinned Geyser source archive hash differs")
    archive_prefix = f"Geyser-{GEYSER_REVISION}/core/src/main/java/"
    expected_members = {archive_prefix + rel: (rel, expected)
                        for rel, expected in CORE_SOURCE_SHA256.items()}
    seen: set[str] = set()
    source_hashes: dict[str, str] = {}
    source_texts: dict[str, str] = {}
    with tarfile.open(GEYSER_SOURCE_ARCHIVE, "r:gz") as archive:
        for member in archive:
            row = expected_members.get(member.name)
            if row is None:
                continue
            rel, expected_hash = row
            require(member.isfile() and not member.issym() and not member.islnk(),
                    f"pinned parser source is not a regular file: {member.name}")
            require(member.name not in seen, f"duplicate parser source path: {member.name}")
            source = archive.extractfile(member)
            require(source is not None, f"cannot read parser source: {member.name}")
            body = source.read(member.size + 1)
            require(len(body) == member.size and hashlib.sha256(body).hexdigest() == expected_hash,
                    f"pinned parser source hash differs: {rel}")
            source_texts[rel] = body.decode("utf-8")
            if rel in COMPILE_CORE_SOURCES:
                target = destination / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
            seen.add(member.name)
            source_hashes[rel] = expected_hash
    missing = set(expected_members) - seen
    require(not missing, f"pinned source archive is missing parser files: {sorted(missing)}")
    return source_hashes, source_texts


def build_registry_conflict_probe(populator_source: str,
                                  item_registry_source: str) -> tuple[str, dict]:
    extracted = {}
    for name in ("validateVanillaOverride", "checkPredicate"):
        method, line = extract_method(populator_source, name)
        if not method.startswith("private static void"):
            raise ValueError(f"unexpected upstream method declaration: {name}")
        extracted[name] = {
            "source": method,
            "line": line,
            "sha256": hashlib.sha256(method.encode()).hexdigest(),
        }
    methods = [extracted[name]["source"].replace("private static void", "public static void", 1)
               for name in ("validateVanillaOverride", "checkPredicate")]

    comparator_source, comparator_line = extract_declaration(
        item_registry_source,
        r"\bprivate\s+static\s+class\s+CustomItemDefinitionComparator\s+implements\s+Comparator\s*<\s*GeyserCustomMappingData\s*>",
        "CustomItemDefinitionComparator",
    )
    comparator = comparator_source.replace("private static class", "public static class", 1)
    comparator = comparator.replace("GeyserCustomMappingData", "TestMappingData")

    header = """package org.geysermc.geyser.registry.populator;

import com.google.common.collect.Multimap;
import org.geysermc.geyser.GeyserImpl;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinition;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinitionRegisterException;
import org.geysermc.geyser.api.predicate.MinecraftPredicate;
import org.geysermc.geyser.api.predicate.context.item.ItemPredicateContext;
import org.geysermc.geyser.api.util.Identifier;
import org.geysermc.geyser.item.custom.impl.predicates.GeyserRangeDispatchPredicate;
import org.geysermc.geyser.registry.mappings.BuiltInMappings;
import org.geysermc.geyser.registry.type.GeyserMappingItem;

import java.util.Comparator;
import java.util.Map;
import java.util.Optional;

/** Selected validation and ordering source logic from the hash-pinned Geyser core. */
public final class CustomItemRegistryPopulatorConflictProbe {
    private CustomItemRegistryPopulatorConflictProbe() { }

    /** Narrow test wrapper: the upstream comparator reads definition() and itemDefinition(). */
    public record TestMappingData(CustomItemDefinition definition, Object itemDefinition, int integerId) { }

"""
    probe_source = header + "\n\n".join(methods) + "\n\n" + comparator + "\n}\n"
    source_receipt = {
        name: {"line": row["line"], "sha256": row["sha256"]}
        for name, row in extracted.items()
    }
    source_receipt["CustomItemDefinitionComparator"] = {
        "line": comparator_line,
        "source_sha256": hashlib.sha256(comparator_source.encode()).hexdigest(),
        "compiled_adapted_sha256": hashlib.sha256(comparator.encode()).hexdigest(),
    }
    return probe_source, source_receipt


def build_custom_item_translator_probe(source: str) -> tuple[str, dict]:
    method_source, line = extract_declaration(
        source,
        r"\bpublic\s+static\s+ItemDefinition\s+getCustomItem\s*\(",
        "CustomItemTranslator.getCustomItem",
    )
    method = re.sub(
        r"\bpublic\s+static\s+ItemDefinition\s+getCustomItem\s*\(\s*GeyserSession\s+session\s*,\s*"
        r"int\s+stackSize\s*,\s*DataComponents\s+components\s*,\s*ItemMapping\s+mapping\s*\)",
        "public static Object getCustomItem(ProbeSession session, int stackSize, "
        "ProbeComponents components, ProbeItemMapping mapping)",
        method_source,
        count=1,
    )
    require(method != method_source, "could not adapt pinned CustomItemTranslator.getCustomItem signature")
    fastutil_declaration = (
        "Object2BooleanMap<MinecraftPredicate<? super ItemPredicateContext>> calculatedPredicates "
        "= new Object2BooleanOpenHashMap<>();"
    )
    method = method.replace(
        fastutil_declaration,
        "Map<MinecraftPredicate<? super ItemPredicateContext>, Boolean> calculatedPredicates = new HashMap<>();",
        1,
    )
    method = method.replace("GeyserCustomMappingData", "TestMappingData")
    method = method.replace(
        "GeyserItemPredicateContext.create(session, stackSize, components)",
        "session.itemPredicateContext(stackSize, components)",
        1,
    )
    forbidden_patterns = (
        r"\bGeyserSession\b", r"\bDataComponents\b", r"\bItemMapping\b",
        r"\bItemDefinition\b", r"\bGeyserCustomMappingData\b",
        r"\bGeyserItemPredicateContext\b", r"Object2Boolean",
    )
    for pattern in forbidden_patterns:
        if re.search(pattern, method):
            raise ValueError(f"unadapted CustomItemTranslator type/call remains: {pattern}")

    header = """package org.geysermc.geyser.translator.item;

import com.google.common.collect.Multimap;
import org.geysermc.geyser.api.predicate.MinecraftPredicate;
import org.geysermc.geyser.api.predicate.PredicateStrategy;
import org.geysermc.geyser.api.predicate.context.item.ItemPredicateContext;
import org.geysermc.geyser.registry.populator.CustomItemRegistryPopulatorConflictProbe.TestMappingData;

import java.util.Collection;
import java.util.HashMap;
import java.util.Map;

/** Complete getCustomItem method body extracted from the pinned Geyser translator. */
public final class CustomItemTranslatorSourceProbe {
    private CustomItemTranslatorSourceProbe() { }

    public record Key(String value) { }
    public enum DataComponentTypes { ITEM_MODEL }

    public static final class ProbeComponents {
        private final Key itemModel;
        public ProbeComponents(Key itemModel) { this.itemModel = itemModel; }
        public Key get(DataComponentTypes type) {
            if (type != DataComponentTypes.ITEM_MODEL) throw new IllegalArgumentException("unexpected component type");
            return itemModel;
        }
    }

    public static final class ProbeJavaItem {
        private final Key itemModel;
        public ProbeJavaItem(Key itemModel) { this.itemModel = itemModel; }
        public Key getComponent(Object componentCache, DataComponentTypes type) {
            if (type != DataComponentTypes.ITEM_MODEL) throw new IllegalArgumentException("unexpected component type");
            return itemModel;
        }
    }

    public static final class ProbeItemMapping {
        private final Multimap<Key, TestMappingData> customItemDefinitions;
        private final boolean containsV1Mappings;
        private final ProbeJavaItem javaItem;
        public ProbeItemMapping(Multimap<Key, TestMappingData> customItemDefinitions,
                                boolean containsV1Mappings, ProbeJavaItem javaItem) {
            this.customItemDefinitions = customItemDefinitions;
            this.containsV1Mappings = containsV1Mappings;
            this.javaItem = javaItem;
        }
        public Multimap<Key, TestMappingData> getCustomItemDefinitions() { return customItemDefinitions; }
        public boolean isContainsV1Mappings() { return containsV1Mappings; }
        public ProbeJavaItem getJavaItem() { return javaItem; }
    }

    public static final class ProbeSession {
        private final ItemPredicateContext context;
        public ProbeSession(ItemPredicateContext context) { this.context = context; }
        public Object getComponentCache() { return this; }
        public ItemPredicateContext itemPredicateContext(int stackSize, ProbeComponents components) { return context; }
    }

"""
    probe_source = header + method + "\n}\n"
    receipt = {
        "line": line,
        "source_sha256": hashlib.sha256(method_source.encode()).hexdigest(),
        "compiled_adapted_sha256": hashlib.sha256(method.encode()).hexdigest(),
        "test_adaptation": [
            "GeyserSession, DataComponents, ItemMapping and ItemDefinition use narrow probe types; definition data uses the comparator test wrapper.",
            "GeyserItemPredicateContext.create is replaced with a caller-supplied ItemPredicateContext on ProbeSession.",
            "FastUtil Object2BooleanMap uses java.util.Map with the same predicate equals/hashCode cache behavior.",
            "The complete getCustomItem method body and control flow are source-extracted; registry construction and session/component services are not bootstrapped.",
        ],
    }
    return probe_source, receipt


def run(command: list[str | Path], *, timeout: int = 600) -> bytes:
    completed = subprocess.run(list(map(str, command)), capture_output=True, timeout=timeout, check=False)
    output = completed.stdout + completed.stderr
    if completed.returncode != 0:
        raise ValueError("pinned Geyser Java reader compile/run failed:\n" + output.decode(errors="replace")[-20000:])
    return output


def build_and_run(mapping: Path = MAPPING, report_output: Path = DEFAULT_REPORT) -> dict:
    mapping = Path(mapping).resolve()
    report_output = Path(report_output).resolve()
    require(mapping == MAPPING.resolve(), "this harness only accepts the pinned native-fallback candidate")
    require(mapping.is_file() and not mapping.is_symlink(), "candidate mapping is missing or not a regular file")
    require(sha256_file(mapping) == MAPPING_SHA256, "native-fallback candidate mapping hash differs")
    require(not report_output.exists() and not report_output.is_symlink(),
            f"report output already exists; refusing overwrite: {report_output}")
    require(HARNESS.is_file() and not HARNESS.is_symlink(), "Java reader harness source is missing")
    require(REGISTRY_HARNESS.is_file() and not REGISTRY_HARNESS.is_symlink(),
            "Java registry conflict harness source is missing")
    require(SOURCE_EXTRACTOR.is_file() and not SOURCE_EXTRACTOR.is_symlink(),
            "pinned-source method extractor is missing")
    require(FIXTURE_ROOT.is_dir() and not FIXTURE_ROOT.is_symlink(), "parser harness fixtures are missing")

    refs = runtime.references()
    repositories = {row["repository"]: row for row in runtime.sources()["repositories"]}
    geyser_source = repositories.get("GeyserMC/Geyser")
    require(geyser_source is not None and geyser_source["commit"] == GEYSER_REVISION,
            "pinned API source bundle and Geyser core source revision differ")
    toolchain = runtime.verify_toolchain()
    fixture_sources = sorted(FIXTURE_ROOT.rglob("*.java"))
    require(len(fixture_sources) == 11, f"unexpected parser test-fixture inventory: {len(fixture_sources)}")

    with tempfile.TemporaryDirectory(prefix="geyser-v2-java-reader-") as temp_name:
        temp = Path(temp_name)
        dependencies = runtime.unpack_sources(temp / "api-sources")
        generated = temp / "generated"
        runtime.generate_templates(dependencies, generated)
        roots = runtime.source_roots(dependencies, generated)
        require(all(path.is_dir() for path in roots), "pinned Geyser API source roots are incomplete")
        api_sources = (sorted(roots[0].rglob("*.java"))
                       + sorted(generated.rglob("*.java"))
                       + sorted((dependencies / "CloudburstMC/Math/immutable/src/main/java").rglob("*.java")))
        require(len(api_sources) > 200, "incomplete pinned Geyser public API source inventory")

        api_classes = temp / "api-classes"
        parser_classes = temp / "reader-classes"
        api_classes.mkdir()
        parser_classes.mkdir()
        compiler = [toolchain["java"], "-Xmx768m", "-jar", toolchain["compiler"],
                    "-source", "21", "-target", "21", "-encoding", "UTF-8", "-proc:none", "-nowarn"]
        api_sourcepath = os.pathsep.join(map(str, roots))
        api_compile_log = run(compiler + ["-d", api_classes, "-classpath", toolchain["annotation"],
                                         "-sourcepath", api_sourcepath] + api_sources)

        core_sources = temp / "pinned-core"
        core_source_hashes, core_source_texts = copy_pinned_geyser_sources(core_sources)
        registry_probe_source, registry_probe_receipt = build_registry_conflict_probe(
            core_source_texts[REGISTRY_SOURCE], core_source_texts[ITEM_REGISTRY_SOURCE])
        registry_probe_path = core_sources / "org/geysermc/geyser/registry/populator/CustomItemRegistryPopulatorConflictProbe.java"
        registry_probe_path.parent.mkdir(parents=True, exist_ok=True)
        registry_probe_path.write_text(registry_probe_source, encoding="utf-8")
        translator_probe_source, translator_probe_receipt = build_custom_item_translator_probe(
            core_source_texts[CUSTOM_ITEM_TRANSLATOR_SOURCE])
        translator_probe_path = core_sources / "org/geysermc/geyser/translator/item/CustomItemTranslatorSourceProbe.java"
        translator_probe_path.parent.mkdir(parents=True, exist_ok=True)
        translator_probe_path.write_text(translator_probe_source, encoding="utf-8")
        harness_relative = Path("org/itemsadder/port/geyserv2/GeyserV2ReaderHarness.java")
        harness_copy = core_sources / harness_relative
        harness_copy.parent.mkdir(parents=True, exist_ok=True)
        harness_copy.write_bytes(HARNESS.read_bytes())
        registry_harness_relative = Path("org/itemsadder/port/geyserv2/GeyserV2RegistryConflictHarness.java")
        registry_harness_copy = core_sources / registry_harness_relative
        registry_harness_copy.parent.mkdir(parents=True, exist_ok=True)
        registry_harness_copy.write_bytes(REGISTRY_HARNESS.read_bytes())
        fixture_hashes: dict[str, str] = {}
        for source in fixture_sources:
            relative = source.relative_to(FIXTURE_ROOT)
            target = core_sources / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            body = source.read_bytes()
            target.write_bytes(body)
            fixture_hashes[relative.as_posix()] = digest(body)
        parser_sources = sorted(core_sources.rglob("*.java"))
        parser_sourcepath = os.pathsep.join(map(str, [core_sources, *roots, generated]))
        parser_classpath = os.pathsep.join(map(str, [api_classes, toolchain["annotation"]]))
        parser_compile_log = run(compiler + ["-d", parser_classes, "-classpath", parser_classpath,
                                            "-sourcepath", parser_sourcepath] + parser_sources)
        java_output = run([toolchain["java"], "-Xmx512m", "-cp",
                           os.pathsep.join(map(str, [parser_classes, api_classes, toolchain["annotation"]])),
                           "org.itemsadder.port.geyserv2.GeyserV2ReaderHarness", mapping], timeout=180)
        java_result = json.loads(java_output.decode("utf-8"))
        require(java_result.get("result") ==
                "PINNED_GEYSER_V2_JAVA_ITEM_MAPPINGS_READER_EXECUTED_WITH_TEST_API_PROVIDERS_NOT_LIVE_GEYSER",
                "unexpected Java parser harness result")
        require(java_result.get("parsed_callbacks") == 2347 and java_result.get("reader_logged_errors") == 0,
                "Java v2 reader did not parse every pinned candidate definition cleanly")
        require(java_result.get("empty_carriers") == ["minecraft:golden_apple"],
                "Java v2 reader empty-carrier behavior differs")
        require(java_result.get("equippable_components") == 33,
                "Java v2 reader equippable component count differs")

        registry_output = run([toolchain["java"], "-Xmx512m", "-cp",
                              os.pathsep.join(map(str, [parser_classes, api_classes, toolchain["annotation"]])),
                              "org.itemsadder.port.geyserv2.GeyserV2RegistryConflictHarness", mapping], timeout=180)
        registry_result = json.loads(registry_output.decode("utf-8"))
        require(registry_result.get("result") ==
                "PINNED_GEYSER_CUSTOM_ITEM_CONFLICT_AND_DISPATCH_SOURCE_PROBES_PASSED_NOT_LIVE_REGISTRY",
                "unexpected Java registry conflict harness result")
        require(registry_result.get("candidate_definition_registry_acceptances") == 12,
                "not all candidate definition rows passed pinned registry validation")
        conflicts = registry_result.get("conflict_cases", {})
        require(all(conflicts.get(key) is True for key in (
            "duplicate_identical_predicate_pair_rejected",
            "duplicate_bedrock_identifier_rejected",
            "two_unpredicated_definitions_rejected",
            "different_carrier_keys_are_independent",
            "distinct_overlapping_candidate_thresholds_accepted",
        )), "pinned registry conflict test matrix did not pass")
        dispatch = registry_result.get("dispatch_cases", {})
        require(dispatch.get("selection_cases") == 28 and dispatch.get("non_quartz_no_match_cases") == 4,
                "pinned comparator/translator selection cases differ")
        require(dispatch.get("v1_vanilla_model_fallback_cases") == 4
                and dispatch.get("translator_early_exit_cases") == 4
                and dispatch.get("complete_source_extracted_translator_method_calls") == 40,
                "complete CustomItemTranslator.getCustomItem source-probe cases differ")
        require(all([row.rsplit("_", 1)[-1] for row in identifiers] == ["10001", "10000", "2008"]
                    for identifiers in dispatch.get("sort_order_bedrock_identifiers_by_carrier", {}).values()),
                "candidate threshold definitions were not sorted highest-first")

        report = {
            "schema": 1,
            "result": java_result["result"],
            "candidate": {
                "path": mapping.relative_to(ROOT).as_posix(),
                "bytes": mapping.stat().st_size,
                "sha256": sha256_file(mapping),
                "format_version": 2,
            },
            "geyser_source": {
                "repository": "GeyserMC/Geyser",
                "revision": GEYSER_REVISION,
                "source_archive": GEYSER_SOURCE_ARCHIVE.relative_to(ROOT).as_posix(),
                "source_archive_bytes": GEYSER_SOURCE_ARCHIVE.stat().st_size,
                "source_archive_sha256": GEYSER_SOURCE_ARCHIVE_SHA256,
                "runtime_api_source_bundle_sha256": refs["source_bundle"]["sha256"],
                "compiled_pinned_api_source_commit": geyser_source["commit"],
            },
            "java_reader_execution": java_result,
            "registry_conflict_execution": registry_result,
            "compilation": {
                "java_runtime": run([toolchain["java"], "-version"]).decode(errors="replace").strip(),
                "eclipse_compiler_sha256": digest(toolchain["compiler"].read_bytes()),
                "api_source_files_compiled": len(api_sources),
                "api_compiler_log_sha256": digest(api_compile_log),
                "reader_registry_and_probe_java_files_compiled": len(parser_sources),
                "reader_compiler_log_sha256": digest(parser_compile_log),
                "source_hashes": core_source_hashes,
                "fixture_sha256": fixture_hashes,
                "reader_harness_sha256": digest(HARNESS.read_bytes()),
                "registry_harness_sha256": digest(REGISTRY_HARNESS.read_bytes()),
                "python_runner_sha256": digest(Path(__file__).read_bytes()),
                "registry_method_extractor_sha256": digest(SOURCE_EXTRACTOR.read_bytes()),
                "registry_probe_generated_sha256": digest(registry_probe_source.encode("utf-8")),
                "registry_probe_source_extraction": registry_probe_receipt,
                "translator_probe_generated_sha256": digest(translator_probe_source.encode("utf-8")),
                "translator_source_extraction": translator_probe_receipt,
                "annotation_processors_enabled": False,
                "network_used": False,
            },
            "test_seams_and_exclusions": [
                "The Java reader harness uses dynamic GeyserApi test providers; no GeyserImpl provider registry is bootstrapped.",
                "The reader's DataComponentReaders dispatch fixture is fail-closed and limited to minecraft:equippable; the pinned DataComponentReader base and EquippableReader are executed.",
                "The conflict probe compiles the pinned validateVanillaOverride/checkPredicate bodies, comparator, and complete CustomItemTranslator.getCustomItem body; logger, Multimap, BuiltInMappings lifecycle, GeyserMappingItem, API definition views, mapping data, session, components and predicate-context creation are narrow test doubles.",
                "The complete translator method body is executed with those type/service seams, but CustomItemRegistryPopulator.populate, ItemRegistryPopulator.populate, live registry construction, and Geyser core bootstrap are not run.",
                "GeyserImpl logging and the display-name dependencies are test fixtures; the pinned candidate has no display_name fields.",
                "No installed Geyser binary, Paper/ItemsAdder host, resource-pack negotiation, or Bedrock client is executed.",
            ],
            "runtime_acceptance": {
                "geyser_core_bootstrap": False,
                "installed_geyser_binary": False,
                "custom_item_registry_population_live": False,
                "mapping_live_loaded": False,
                "paper_or_itemsadder_started": False,
                "bedrock_client_started": False,
                "visual_acceptance": False,
                "full_conversion_complete": False,
            },
        }
        report_output.parent.mkdir(parents=True, exist_ok=True)
        runtime.write_new(report_output, encode(report))
        return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, default=MAPPING)
    parser.add_argument("--report-output", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args(argv)
    try:
        report = build_and_run(args.mapping, args.report_output)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError,
            subprocess.SubprocessError, json.JSONDecodeError) as error:
        print("Pinned Geyser v2 Java reader test failed: " + str(error), file=sys.stderr)
        return 1
    print(json.dumps({
        "result": report["result"],
        "candidate": report["candidate"],
        "java_reader_execution": report["java_reader_execution"],
        "registry_conflict_execution": report["registry_conflict_execution"],
        "report": (Path(args.report_output).resolve().relative_to(ROOT).as_posix()
                   if Path(args.report_output).resolve().is_relative_to(ROOT)
                   else str(Path(args.report_output).resolve())),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
