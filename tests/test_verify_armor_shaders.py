import gzip
import io
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import repair_client_armor as armor
import verify_armor_shaders as shader
from recover_client_1_21_11 import load


class ArmorShaderVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = armor.load_review()
        cls.refs = {v: armor.load_reference(v) for v in armor.VERSIONS}
        cls.rows = {v: shader.pipeline_variants(cls.refs[v], v) for v in armor.VERSIONS}
        cls.receipt = load(gzip.decompress((armor.ROOT / "reports/client-armor-glsl-verification.json.gz").read_bytes()))

    def test_target_pipeline_counts_and_armor_glint_inheritance(self):
        self.assertEqual(len(self.rows["1.21.11"]), 17)
        self.assertEqual(len(self.rows["26.3"]), 78)
        for version in armor.VERSIONS:
            base = next(r for r in self.rows[version] if r["pipeline"] == "ARMOR_CUTOUT_NO_CULL")
            self.assertEqual(base["defines"], {"ALPHA_CUTOUT": "0.1", "NO_OVERLAY": "1", "PER_FACE_LIGHTING": "1"})
        enchanted = next(r for r in self.rows["26.3"] if r["pipeline"] == "ARMOR_CUTOUT_NO_CULL_GLINT")
        self.assertIn("GLINT", enchanted["defines"])
        self.assertTrue(shader.bridge_enabled(enchanted["defines"]))

    def test_oit_all_three_phases_and_both_depth_conventions(self):
        rows = [r for r in self.rows["26.3"] if r["pipeline"].startswith("OIT_ENTITY/")]
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row["defines"]["OIT_COEFF_COUNT"], "8")
            self.assertEqual(row["defines"]["OIT_COEFF_ATTACHMENT_COUNT"], "2")
            self.assertFalse(shader.bridge_enabled(row["defines"]))
            self.assertEqual("RENDERPEARL_DEPTH_IS_ZERO_TO_ONE" in row["defines"], row["pipeline"].endswith("ZERO_TO_ONE_DEPTH"))

    def test_unknown_define_expression_is_not_guessed(self):
        with self.assertRaisesRegex(ValueError, "Unreviewed shader define"):
            shader.operations('.withShaderDefine("X", SOME_UNKNOWN_CONSTANT)', {})

    def test_changed_oit_constants_are_refused(self):
        ref = dict(self.refs["26.3"])
        key = "net/minecraft/client/renderer/LevelRenderer.java"
        ref[key] = ref[key].replace(b"Math.powExact((int)2, (int)3)", b"Math.powExact((int)2, (int)4)")
        with self.assertRaisesRegex(ValueError, "OIT coefficient"):
            shader.pipeline_variants(ref, "26.3")

    def test_changed_oit_phase_inheritance_is_refused(self):
        ref = dict(self.refs["26.3"])
        key = "net/minecraft/client/renderer/oit/OitPipelineSet.java"
        ref[key] = ref[key].replace(b"RenderPipelines.OIT_DEPTH_BOUNDS_SNIPPET", b"RenderPipelines.OTHER")
        with self.assertRaisesRegex(ValueError, "OIT pipeline"):
            shader.pipeline_variants(ref, "26.3")

    def test_bridge_guard_blocks_nonarmor_feature_combinations(self):
        required = {"PER_FACE_LIGHTING": "1", "NO_OVERLAY": "1", "ALPHA_CUTOUT": "0.1"}
        self.assertTrue(shader.bridge_enabled(required))
        for key in required:
            self.assertFalse(shader.bridge_enabled({k: v for k, v in required.items() if k != key}))
        for key in ("OIT", "EMISSIVE", "DISSOLVE", "NO_CARDINAL_LIGHTING", "APPLY_TEXTURE_MATRIX"):
            self.assertFalse(shader.bridge_enabled({**required, key: "1"}))
        self.assertTrue(shader.bridge_enabled({**required, "GLINT": "1"}))

    def test_imports_expand_without_network_for_both_versions(self):
        with patch.object(socket, "socket", side_effect=AssertionError("Network not permitted")):
            for version in armor.VERSIONS:
                resources = {**self.refs[version], **armor.shader_additions(version, self.refs[version], self.review)}
                for name in ("entity.vsh", "entity.fsh", "rendertype_outline.fsh"):
                    source = shader.shader_source(resources[armor.CORE + name], resources, {})
                    self.assertEqual(source.count("#version 330"), 1)
                    self.assertNotIn("#include", source)
                    self.assertNotIn("#moj_import", source)

    def test_legacy_import_versions_consolidated_not_naively_duplicated(self):
        ref = self.refs["1.21.11"]
        source = shader.shader_source(ref[armor.CORE + "entity.vsh"], ref, {"NO_OVERLAY": "1"})
        self.assertEqual(source.count("#version"), 1)
        self.assertIn("#define NO_OVERLAY 1", source)
        self.assertIn("uniform Projection", source)
        self.assertIn("uniform Lighting", source)

    def test_unknown_import_version_is_refused(self):
        resources = {"assets/test/shaders/include/x.glsl": b"#version 450\nfloat x;"}
        with self.assertRaisesRegex(ValueError, "GLSL version"):
            shader.expand_includes("#include <test:x.glsl>", resources)

    def test_missing_include_cycle_traversal_and_unreviewed_syntax_refused(self):
        for source in ("#include <test:missing.glsl>", "#include <test:../private.glsl>", '#include "unsupported.glsl"'):
            with self.assertRaises(ValueError):
                shader.expand_includes(source, {})
        resources = {"assets/test/shaders/include/cycle.glsl": b"#include <test:cycle.glsl>"}
        with self.assertRaisesRegex(ValueError, "cycle"):
            shader.expand_includes("#include <test:cycle.glsl>", resources)

    def test_wrong_root_glsl_version_refused(self):
        with self.assertRaisesRegex(ValueError, "GLSL 330"):
            shader.shader_source(b"#version 150\nvoid main() {}", {}, {})

    def test_compiler_nonzero_exit_is_failure_not_pass_receipt(self):
        result = subprocess.CompletedProcess(["compiler"], 2, "bad shader", "link failed")
        with patch.object(subprocess, "run", return_value=result):
            with self.assertRaisesRegex(ValueError, "bad shader"):
                shader.run(Path("compiler"), ["-l", "a.vert", "a.frag"])

    def test_compiler_timeout_is_not_hidden(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("compiler", 30)):
            with self.assertRaises(subprocess.TimeoutExpired):
                shader.run(Path("compiler"), ["-l"])

    def test_uniform_interface_comparison_includes_blocks_and_samplers(self):
        output = "Uniform reflection:\nSampler0: type 8b5e\nColorModulator: type 8b52\n\nUniform block reflection:\nDynamicTransforms: size 160\n\nPipeline input reflection:\nPosition: type 8b51\n"
        self.assertEqual(shader.reflection_interface(output), {"Uniform reflection": ["ColorModulator", "Sampler0"], "Uniform block reflection": ["DynamicTransforms"]})

    def test_token_comparison_ignores_only_comments_spacing_and_line_numbers(self):
        self.assertEqual(shader.tokens("#line 5\nvec4 a = b; // comment\n"), shader.tokens("vec4 a=b;"))
        self.assertNotEqual(shader.tokens("color *= light;"), shader.tokens("color = light;"))
        self.assertNotEqual(shader.tokens("color.a < 0.1"), shader.tokens("color.a < 0.5"))

    def test_actual_compiler_receipt_matches_reviewed_sources_and_no_gpu_claim(self):
        for version in armor.VERSIONS:
            report = self.receipt["versions"][version]
            self.assertEqual(report["result"], "GLSL_COMPILE_AND_LINK_PASS_NOT_GPU_EXECUTION")
            expected = armor.shader_additions(version, self.refs[version], self.review)
            self.assertEqual(report["shader_resources_sha256"], {p: armor.port.digest(b) for p, b in expected.items()})
            self.assertFalse(report["minecraft_executed"])
            self.assertFalse(report["gpu_executed"])
            self.assertTrue(all(r["passed"] for r in report["rows"]))
            self.assertTrue(all(r["uniform_interface_identical"] for r in report["rows"] if "same_shader_variant_as" not in r))
        self.assertEqual(self.receipt["versions"]["1.21.11"]["compiled_linked_pairs_including_vanilla_controls"], 20)
        self.assertEqual(self.receipt["versions"]["26.3"]["compiled_linked_pairs_including_vanilla_controls"], 112)
        self.assertEqual(sum(self.receipt["versions"][v]["non_armor_token_identical_pairs"] for v in armor.VERSIONS), 58)

    def test_receipt_expanded_source_hashes_match_current_pipeline_variants(self):
        for version in armor.VERSIONS:
            resources = {**self.refs[version], **armor.shader_additions(version, self.refs[version], self.review)}
            variants = {r["pipeline"]: r for r in self.rows[version]}
            for row in self.receipt["versions"][version]["rows"]:
                if "same_shader_variant_as" in row:
                    continue
                variant = variants[row["pipeline"]]
                self.assertEqual(row["defines"], variant["defines"])
                for kind, effective in (("patched", resources), ("vanilla", self.refs[version])):
                    for stage, suffix in (("vertex", "vsh"), ("fragment", "fsh")):
                        key = "assets/minecraft/shaders/" + variant[stage] + "." + suffix
                        expanded = shader.shader_source(effective[key], effective, variant["defines"])
                        self.assertEqual(armor.port.digest(expanded.encode()), row["expanded_source_sha256"][kind][stage])

    def test_compile_tool_rejects_modified_shader_before_running_compiler(self):
        for version in armor.VERSIONS:
            resources = armor.shader_additions(version, self.refs[version], self.review)
            resources[armor.CORE + "entity.fsh"] += b"\n"
            with patch.object(subprocess, "run", side_effect=AssertionError("Compiler must not run")):
                with self.assertRaisesRegex(ValueError, "exact reviewed"):
                    shader.compile_pack(resources, version, Path("absent"))

    def test_receipt_path_exclusivity(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "existing.json"
            out.write_text("keep")
            with patch.object(sys, "stderr", new=io.StringIO()):
                code = shader.main(["absent.zip", "--version", "26.3", "--compiler", "absent", "--report", str(out)])
            self.assertEqual(code, 1)
            self.assertEqual(out.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
