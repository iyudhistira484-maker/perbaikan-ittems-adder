from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from prepare_bedrock_input import (  # noqa: E402
    PreparationError,
    materialize_vanilla_paletted_sprites,
    normalize_texture_hint_objects,
    overlay_referenced_vanilla_models,
    paletted_permutation,
    remove_degenerate_missing_faces,
    safe_extract_pack,
)


class PrepareBedrockInputTests(unittest.TestCase):
    def test_paletted_permutation_preserves_alpha_and_unknown_pixels(self):
        key = Image.new("RGBA", (2, 1))
        key.putdata([(0, 0, 0, 255), (32, 32, 32, 255)])
        palette = Image.new("RGBA", (2, 1))
        palette.putdata([(10, 20, 30, 255), (40, 50, 60, 255)])
        mask = Image.new("RGBA", (3, 1))
        mask.putdata([(0, 0, 0, 128), (32, 32, 32, 255), (99, 88, 77, 64)])

        result = list(paletted_permutation(mask, key, palette).get_flattened_data())

        self.assertEqual(result, [(10, 20, 30, 128), (40, 50, 60, 255), (99, 88, 77, 64)])

    def test_materializes_paletted_trim_sprite_from_pinned_layout(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vanilla = root / "vanilla" / "assets"
            pack = root / "pack"
            pack.mkdir()
            atlas = vanilla / "minecraft/atlases/items.json"
            atlas.parent.mkdir(parents=True)
            atlas.write_text(json.dumps({"sources": [{
                "type": "minecraft:paletted_permutations",
                "palette_key": "minecraft:trim_base",
                "textures": ["minecraft:trims/items/boots_trim"],
                "permutations": {"quartz": "minecraft:trim/quartz"},
            }]}), encoding="utf-8")
            mask_path = vanilla / "minecraft/textures/trims/items/boots_trim.png"
            key_path = vanilla / "minecraft/textures/palettes/trim_base.png"
            palette_path = vanilla / "minecraft/textures/palettes/trim/quartz.png"
            for path in (mask_path, key_path, palette_path):
                path.parent.mkdir(parents=True, exist_ok=True)
            mask = Image.new("RGBA", (2, 1))
            mask.putdata([(0, 0, 0, 0), (32, 32, 32, 255)])
            key = Image.new("RGBA", (2, 1))
            key.putdata([(0, 0, 0, 255), (32, 32, 32, 255)])
            palette = Image.new("RGBA", (2, 1))
            palette.putdata([(1, 2, 3, 255), (4, 5, 6, 255)])
            mask.save(mask_path)
            key.save(key_path)
            palette.save(palette_path)

            created = materialize_vanilla_paletted_sprites(pack, vanilla)
            generated = pack / "assets/minecraft/textures/trims/items/boots_trim_quartz.png"
            self.assertEqual(len(created), 1)
            self.assertTrue(generated.is_file())
            with Image.open(generated) as image:
                self.assertEqual(list(image.convert("RGBA").get_flattened_data()), [(1, 2, 3, 0), (4, 5, 6, 255)])

    def test_removes_only_unrenderable_missing_faces_and_records_visible_ones(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model_path = root / "assets/example/models/item/test.json"
            model_path.parent.mkdir(parents=True)
            document = {
                "textures": {},
                "elements": [
                    {
                        "from": [0, 0, 0], "to": [1, 1, 1],
                        "faces": {
                            "north": {"uv": [0, 0, 1, 1], "texture": "#missing"},
                            "east": {"uv": [0, 0, 0, 1], "texture": "#missing"},
                            "west": {"uv": [0, 0, 1, 1], "texture": "#valid"},
                        },
                    },
                    {
                        "from": [0, 0, 0], "to": [0, 1, 0],
                        "faces": {"north": {"uv": [0, 0, 1, 1], "texture": "#missing"}},
                    },
                ],
            }
            model_path.write_text(json.dumps(document), encoding="utf-8")

            report = remove_degenerate_missing_faces(root)
            result = json.loads(model_path.read_text(encoding="utf-8"))

            self.assertEqual(report["removed_count"], 2)
            self.assertEqual(len(report["remaining_non_degenerate_missing_faces"]), 1)
            self.assertEqual(len(result["elements"]), 1)
            self.assertEqual(set(result["elements"][0]["faces"]), {"north", "west"})
            self.assertEqual(result["elements"][0]["faces"]["north"]["texture"], "#missing")

    def test_resolves_missing_alias_before_removing_degenerate_face(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "assets/example/models/item/alias.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "textures": {"hidden": "#missing"},
                "elements": [{
                    "from": [0, 0, 0], "to": [1, 1, 0],
                    "faces": {"east": {"uv": [0, 0, 1, 1], "texture": "#hidden"}},
                }],
            }), encoding="utf-8")

            report = remove_degenerate_missing_faces(root)

            self.assertEqual(report["removed_count"], 1)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["elements"], [])

    def test_normalizes_hint_objects_but_reports_translucency_flag(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model_path = root / "assets/example/models/item/test.json"
            model_path.parent.mkdir(parents=True)
            model_path.write_text(json.dumps({
                "textures": {
                    "layer0": {"sprite": "example:transparent", "force_translucent": True},
                    "layer1": {"sprite": "example:opaque", "force_translucent": False},
                },
            }), encoding="utf-8")

            changes = normalize_texture_hint_objects(root)
            result = json.loads(model_path.read_text(encoding="utf-8"))

            self.assertEqual(result["textures"], {"layer0": "example:transparent", "layer1": "example:opaque"})
            self.assertEqual(len(changes), 2)
            self.assertEqual([item["texture_key"] for item in changes if item["force_translucent"]], ["layer0"])

    def test_overlays_only_referenced_vanilla_models_recursively(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack = root / "pack"
            vanilla_assets = root / "vanilla/assets"
            item_path = pack / "assets/minecraft/items/example.json"
            item_path.parent.mkdir(parents=True)
            item_path.write_text(json.dumps({"model": {"type": "minecraft:model", "model": "minecraft:item/example"}}), encoding="utf-8")
            vanilla_model = vanilla_assets / "minecraft/models/item/example.json"
            vanilla_model.parent.mkdir(parents=True)
            vanilla_model.write_text(json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "minecraft:item/paper"}}), encoding="utf-8")
            vanilla_parent = vanilla_assets / "minecraft/models/item/generated.json"
            vanilla_parent.write_text(json.dumps({"parent": "minecraft:builtin/generated"}), encoding="utf-8")

            copied = overlay_referenced_vanilla_models(pack, vanilla_assets)

            self.assertEqual(copied, [
                "assets/minecraft/models/item/example.json",
                "assets/minecraft/models/item/generated.json",
            ])
            self.assertTrue((pack / "assets/minecraft/models/item/example.json").is_file())

    def test_safe_extraction_rejects_path_traversal_and_removes_partial_tree(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "bad.zip"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("../outside.txt", "not allowed")
            destination = root / "extracted"

            with self.assertRaises(PreparationError):
                safe_extract_pack(source, destination)

            self.assertFalse(destination.exists())
            self.assertFalse((root.parent / "outside.txt").exists())


if __name__ == "__main__":
    unittest.main()
