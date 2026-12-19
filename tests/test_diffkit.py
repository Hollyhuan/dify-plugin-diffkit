from __future__ import annotations

import json
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from diffkit_core.json_diff import compute_json_diff, parse_ignore_paths
from diffkit_core.json_patch import JsonPatchError, apply_patch, load_bounded_json, make_patch
from diffkit_core.similarity import compute_similarity
from diffkit_core.text_diff import compute_text_diff


class TextDiffTests(unittest.TestCase):
    def test_identical_texts(self) -> None:
        result = compute_text_diff("hello\nworld\n", "hello\r\nworld\r\n")
        self.assertTrue(result["identical"])
        self.assertEqual(result["added_lines"], 0)
        self.assertEqual(result["removed_lines"], 0)
        self.assertEqual(result["similarity"], 1.0)

    def test_unified_and_markdown_diff(self) -> None:
        result = compute_text_diff(
            "line1\nline2\nline3\n",
            "line1\nline2 changed\nline3\nline4\n",
            output_format="markdown",
            from_label="before.md",
            to_label="after.md",
        )
        self.assertFalse(result["identical"])
        self.assertEqual(result["added_lines"], 2)
        self.assertEqual(result["removed_lines"], 1)
        self.assertEqual(result["unchanged_lines"], 2)
        self.assertIn("--- before.md", result["diff"])
        self.assertIn("+++ after.md", result["diff"])
        self.assertIn("```diff", result["formatted"])

    def test_ignore_trailing_whitespace(self) -> None:
        result = compute_text_diff("a   \nb\t\n", "a\nb\n", ignore_whitespace=True)
        self.assertTrue(result["identical"])

    def test_html_and_ndiff_outputs(self) -> None:
        html_result = compute_text_diff("a\nb\n", "a\nc\n", output_format="html")
        self.assertIn("<table", html_result["formatted"])
        ndiff_result = compute_text_diff("a\nb\n", "a\nc\n", output_format="ndiff")
        self.assertIn("- b", ndiff_result["formatted"])
        self.assertIn("+ c", ndiff_result["formatted"])


class JsonPatchRfc6902Tests(unittest.TestCase):
    def test_rfc6902_appendix_a_vectors(self) -> None:
        doc = {"foo": "bar"}
        self.assertEqual(apply_patch(doc, [{"op": "add", "path": "/baz", "value": "qux"}]), {"foo": "bar", "baz": "qux"})
        self.assertEqual(doc, {"foo": "bar"})

        doc = {"foo": ["bar", "baz"]}
        self.assertEqual(
            apply_patch(doc, [{"op": "add", "path": "/foo/1", "value": "qux"}]),
            {"foo": ["bar", "qux", "baz"]},
        )

        doc = {"baz": "qux", "foo": "bar"}
        self.assertEqual(apply_patch(doc, [{"op": "remove", "path": "/baz"}]), {"foo": "bar"})

        doc = {"foo": ["bar", "qux", "baz"]}
        self.assertEqual(apply_patch(doc, [{"op": "remove", "path": "/foo/1"}]), {"foo": ["bar", "baz"]})

        doc = {"baz": "qux", "foo": "bar"}
        self.assertEqual(
            apply_patch(doc, [{"op": "replace", "path": "/baz", "value": "boo"}]),
            {"baz": "boo", "foo": "bar"},
        )

        doc = {"foo": {"bar": "baz", "waldo": "fred"}, "qux": {"corge": "grault"}}
        self.assertEqual(
            apply_patch(doc, [{"op": "move", "from": "/foo/waldo", "path": "/qux/thud"}]),
            {"foo": {"bar": "baz"}, "qux": {"corge": "grault", "thud": "fred"}},
        )

        doc = {"foo": ["all", "grass", "cows", "eat"]}
        self.assertEqual(
            apply_patch(doc, [{"op": "move", "from": "/foo/1", "path": "/foo/3"}]),
            {"foo": ["all", "cows", "eat", "grass"]},
        )

        doc = {"baz": "qux", "foo": ["a", 2, "c"]}
        with self.assertRaises(JsonPatchError):
            apply_patch(doc, [{"op": "test", "path": "/baz", "value": "bar"}])

        doc = {"foo": "bar"}
        self.assertEqual(
            apply_patch(doc, [{"op": "add", "path": "/child", "value": {"grandchild": {}}}]),
            {"foo": "bar", "child": {"grandchild": {}}},
        )

        doc = {"foo": "bar"}
        self.assertEqual(
            apply_patch(doc, [{"op": "add", "path": "/baz", "value": "qux", "xyz": 123}]),
            {"foo": "bar", "baz": "qux"},
        )

        doc = {"foo": "bar"}
        with self.assertRaises(JsonPatchError):
            apply_patch(doc, [{"op": "add", "path": "/baz/bat", "value": "qux"}])

        doc = {"/": 9, "~1": 10}
        self.assertEqual(apply_patch(doc, [{"op": "test", "path": "/~01", "value": 10}]), doc)

        doc = {"/": 9, "~1": 10}
        with self.assertRaises(JsonPatchError):
            apply_patch(doc, [{"op": "test", "path": "/~01", "value": "10"}])

        doc = {"foo": ["bar"]}
        self.assertEqual(
            apply_patch(doc, [{"op": "add", "path": "/foo/-", "value": ["abc", "def"]}]),
            {"foo": ["bar", ["abc", "def"]]},
        )

    def test_boolean_not_equal_to_integer(self) -> None:
        with self.assertRaises(JsonPatchError):
            apply_patch({"flag": True}, [{"op": "test", "path": "/flag", "value": 1}])

    def test_patch_is_atomic_on_failure(self) -> None:
        doc = {"a": 1, "b": [1, 2]}
        with self.assertRaises(JsonPatchError):
            apply_patch(
                doc,
                [
                    {"op": "replace", "path": "/a", "value": 99},
                    {"op": "remove", "path": "/missing"},
                ],
            )
        self.assertEqual(doc, {"a": 1, "b": [1, 2]})


class JsonDiffTests(unittest.TestCase):
    def test_nested_diff_and_roundtrip(self) -> None:
        before = {
            "name": "Order",
            "status": "draft",
            "items": [{"sku": "A", "qty": 1}, {"sku": "B", "qty": 2}],
            "obsolete": True,
        }
        after = {
            "name": "Order",
            "status": "paid",
            "items": [{"sku": "A", "qty": 3}, {"sku": "C", "qty": 1}],
            "currency": "CNY",
        }
        result = compute_json_diff(before, after)
        self.assertFalse(result["identical"])
        self.assertEqual(apply_patch(before, result["patch"]), after)
        self.assertGreater(result["change_count"], 0)

    def test_ignore_paths(self) -> None:
        before = {"id": 1, "updated_at": "2026-12-19T10:00:00Z", "meta": {"trace": "abc"}}
        after = {"id": 1, "updated_at": "2026-12-19T10:05:00Z", "meta": {"trace": "def"}}
        patterns = parse_ignore_paths("/updated_at, /meta/trace")
        result = compute_json_diff(before, after, ignore_paths=patterns, output_format="markdown")
        self.assertTrue(result["identical"])
        self.assertEqual(result["patch"], [])

    def test_random_roundtrips(self) -> None:
        rng = random.Random(42)

        def random_value(depth: int = 0):
            if depth > 3:
                return rng.choice([1, "x", True, None, 3.5])
            kind = rng.randrange(5)
            if kind == 0:
                return {f"k{i}": random_value(depth + 1) for i in range(rng.randrange(5))}
            if kind == 1:
                return [random_value(depth + 1) for _ in range(rng.randrange(6))]
            return rng.choice([0, 42, "hello", False, None])

        for _ in range(60):
            before = random_value()
            after = random_value()
            patch = make_patch(before, after)
            self.assertEqual(apply_patch(before, patch), after)

    def test_invalid_json_reports_position(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            load_bounded_json('{"a": }', "original_json")
        self.assertIn("original_json", str(ctx.exception))
        self.assertIn("line 1", str(ctx.exception))


class SimilarityTests(unittest.TestCase):
    def test_levenshtein_and_ratio(self) -> None:
        result = compute_similarity("kitten", "sitting")
        self.assertEqual(result["levenshtein_distance"], 3)
        self.assertAlmostEqual(result["similarity"], 0.615385, places=4)

    def test_cjk_word_granularity(self) -> None:
        result = compute_similarity("今天 天气 很好", "今天 天气 不错", granularity="word")
        self.assertEqual(result["units_a"], 6)
        self.assertEqual(result["units_b"], 6)
        self.assertGreater(result["similarity"], 0.6)

    def test_case_and_whitespace_normalization(self) -> None:
        result = compute_similarity("  Hello   WORLD ", "hello world", ignore_case=True, ignore_whitespace=True)
        self.assertTrue(result["identical"])
        self.assertEqual(result["similarity"], 1.0)


class ToolIntegrationTests(unittest.TestCase):
    def _make_tool(self, cls):
        tool = cls.__new__(cls)
        tool.create_text_message = lambda text: {"type": "text", "text": text}
        tool.create_json_message = lambda data: {"type": "json", "data": data}
        return tool

    def test_all_four_tools_invoke(self) -> None:
        from tools.json_diff import JsonDiffTool
        from tools.json_patch import JsonPatchTool
        from tools.text_diff import TextDiffTool
        from tools.text_similarity import TextSimilarityTool

        messages = list(
            self._make_tool(TextDiffTool)._invoke({"original": "a\n", "modified": "b\n", "output_format": "unified"})
        )
        self.assertEqual(messages[1]["type"], "json")
        self.assertFalse(messages[1]["data"]["identical"])

        messages = list(
            self._make_tool(JsonDiffTool)._invoke(
                {"original_json": '{"a": 1}', "modified_json": '{"a": 2}', "output_format": "patch"}
            )
        )
        patch = messages[1]["data"]["patch"]
        self.assertEqual(patch, [{"op": "replace", "path": "/a", "value": 2}])

        messages = list(
            self._make_tool(JsonPatchTool)._invoke({"target_json": '{"a": 1}', "patch": json.dumps(patch)})
        )
        self.assertEqual(messages[1]["data"]["result"], {"a": 2})

        messages = list(self._make_tool(TextSimilarityTool)._invoke({"text_a": "abc", "text_b": "abd"}))
        self.assertGreater(messages[1]["data"]["similarity"], 0.5)

    def test_manifest_and_tool_yamls_load_with_sdk_models(self) -> None:
        import yaml
        from dify_plugin.core.entities.plugin.setup import PluginConfiguration
        from dify_plugin.entities.tool import ToolConfiguration, ToolProviderConfiguration

        manifest_data = yaml.safe_load((ROOT / "manifest.yaml").read_text(encoding="utf-8"))
        manifest = PluginConfiguration(**manifest_data)
        self.assertEqual(manifest.author, "hollyhuan")
        self.assertEqual(manifest.name, "diffkit")
        self.assertEqual(manifest_data["tags"], ["productivity", "utilities"])

        provider_data = yaml.safe_load((ROOT / "provider" / "diffkit.yaml").read_text(encoding="utf-8"))
        provider_cfg = ToolProviderConfiguration(**provider_data)
        self.assertEqual(len(provider_cfg.tools), 4)

        for rel in provider_data["tools"]:
            tool_data = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
            ToolConfiguration(**tool_data)

    def test_list_replacement_length_mismatch(self) -> None:
        self.assertEqual(apply_patch([1], make_patch([1], [2, 3, 4])), [2, 3, 4])
        self.assertEqual(apply_patch([1, 2, 3], make_patch([1, 2, 3], [9])), [9])
        self.assertEqual(
            apply_patch({"a": [1, 2]}, make_patch({"a": [1, 2]}, {"a": [1, 5, 6, 7]})),
            {"a": [1, 5, 6, 7]},
        )


if __name__ == "__main__":
    unittest.main()
