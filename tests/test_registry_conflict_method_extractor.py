from __future__ import annotations

import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from registry_conflict_method_extractor import extract_declaration, extract_method  # noqa: E402


class RegistryConflictMethodExtractorTests(unittest.TestCase):
    def test_method_extraction_ignores_comments_and_string_braces(self):
        source = '''class Example {\n    private static void check() {\n        String braces = "{ not a block }";\n        /* } comment */\n        if (true) {\n            // { comment\n            braces.length();\n        }\n    }\n}\n'''
        extracted, line = extract_method(source, "check")
        self.assertEqual(line, 2)
        self.assertTrue(extracted.startswith("private static void check()"))
        self.assertTrue(extracted.endswith("}"))
        self.assertIn('String braces = "{ not a block }";', extracted)
        self.assertNotIn("class Example", extracted)

    def test_declaration_extraction_balances_nested_methods(self):
        source = '''class Example {\n    private static class Nested {\n        void method() {\n            if (true) { run(); }\n        }\n    }\n}\n'''
        extracted, line = extract_declaration(
            source, r"\bprivate\s+static\s+class\s+Nested", "Nested")
        self.assertEqual(line, 2)
        self.assertTrue(extracted.startswith("private static class Nested"))
        self.assertTrue(extracted.endswith("}"))
        self.assertIn("if (true) { run(); }", extracted)

    def test_missing_or_unbalanced_declarations_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            extract_method("class Example {}", "absent")
        with self.assertRaisesRegex(ValueError, "did not balance"):
            extract_declaration("private static class Broken {", r"Broken", "Broken")


if __name__ == "__main__":
    unittest.main()
