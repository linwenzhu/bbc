"""Tests for the read-only strategy JSON checker.

All payloads are original synthetic examples.  No real BBchannel file, game
account data, or target executable is read by this suite.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
S3_DIR = HERE.parent
SCRIPT = S3_DIR / "strategy_check.py"
FIXTURES = HERE / "fixtures"

sys.path.insert(0, str(S3_DIR))
import strategy_check  # noqa: E402


def make_card() -> dict:
    return {
        "type": "demo-type",
        "cards": [],
        "criticalStar": 0,
        "more_or_less": False,
    }


def make_strategy() -> dict:
    return {
        "card1": make_card(),
        "card2": make_card(),
        "card3": make_card(),
        "breakpoint": [],
        "colorFirst": "",
    }


def make_record(tag: str = "原创 标签") -> dict:
    return {"tag": tag, "strategy": make_strategy()}


def analyze_payload(payload, name: str = "sample.json") -> dict:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / name
        if isinstance(payload, bytes):
            path.write_bytes(payload)
        else:
            path.write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
        return strategy_check.analyze_file(str(path))


def run_cli(*arguments: str, cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def error_pairs(result: dict) -> set[tuple[str, str]]:
    return {(error["path"], error["code"]) for error in result["errors"]}


class StructureTests(unittest.TestCase):
    def test_valid_single_fixture_passes(self) -> None:
        result = strategy_check.analyze_file(str(FIXTURES / "valid_single.json"))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["records"][0]["tag"], "原创示例 甲")
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["unchanged"])
        self.assertEqual(result["sha256_before"], result["sha256_after"])
        fields = result["records"][0]["fields"]
        self.assertEqual(fields["card1"]["type"], "object")
        self.assertEqual(fields["card1"]["fields"]["cards"]["type"], "array")
        self.assertEqual(fields["card2"]["fields"]["more_or_less"]["type"], "string")
        self.assertEqual(fields["breakpoint"]["type"], "array")
        self.assertEqual(fields["colorFirst"]["type"], "string")

    def test_valid_multi_fixture_passes(self) -> None:
        result = strategy_check.analyze_file(str(FIXTURES / "valid_multi.json"))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 2)
        self.assertEqual([record["tag"] for record in result["records"]], ["原创示例 乙", ""])
        self.assertEqual(result["errors"], [])

    def test_empty_array_passes_as_zero_records(self) -> None:
        result = strategy_check.analyze_file(str(FIXTURES / "empty_list.json"))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 0)
        self.assertEqual(result["records"], [])
        self.assertEqual(result["errors"], [])

    def test_unconfirmed_values_are_present_and_keep_their_types(self) -> None:
        record = make_record(tag="")
        record["strategy"]["card1"] = {
            "type": 0,
            "cards": False,
            "criticalStar": [],
            "more_or_less": "",
        }
        record["strategy"]["card2"] = {
            "type": "",
            "cards": 0,
            "criticalStar": False,
            "more_or_less": [],
        }
        record["strategy"]["card3"] = {
            "type": [],
            "cards": "",
            "criticalStar": 0,
            "more_or_less": False,
        }
        record["strategy"]["breakpoint"] = 0
        record["strategy"]["colorFirst"] = False

        result = analyze_payload([record])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["records"][0]["tag"], "")
        fields = result["records"][0]["fields"]
        expected_types = [
            ("card1", "type", "number"),
            ("card1", "cards", "boolean"),
            ("card1", "criticalStar", "array"),
            ("card1", "more_or_less", "string"),
            ("card2", "type", "string"),
            ("card2", "cards", "number"),
            ("card2", "criticalStar", "boolean"),
            ("card2", "more_or_less", "array"),
            ("card3", "type", "array"),
            ("card3", "cards", "string"),
            ("card3", "criticalStar", "number"),
            ("card3", "more_or_less", "boolean"),
        ]
        for card, field, expected in expected_types:
            self.assertTrue(fields[card]["fields"][field]["present"])
            self.assertEqual(fields[card]["fields"][field]["type"], expected)
        self.assertEqual(fields["breakpoint"], {"present": True, "type": "number"})
        self.assertEqual(fields["colorFirst"], {"present": True, "type": "boolean"})

    def test_unknown_fields_are_allowed_everywhere(self) -> None:
        record = make_record()
        record["extraTop"] = {"anything": [1, "x", None]}
        record["strategy"]["extraStrategy"] = 12.5
        record["strategy"]["card1"]["extraCard"] = "keep"
        result = analyze_payload([record])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["errors"], [])

    def test_root_must_be_array(self) -> None:
        for payload in ("text", 5, 1.5, True, None, {"tag": "demo"}):
            with self.subTest(payload=payload):
                result = analyze_payload(payload)
                self.assertEqual(result["status"], "FAIL")
                self.assertIsNone(result["record_count"])
                self.assertEqual(result["records"], [])
                self.assertEqual(error_pairs(result), {("$", "INVALID_TYPE")})

    def test_array_members_must_be_objects(self) -> None:
        result = analyze_payload([1, "x", [], None])
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["record_count"], 4)
        self.assertEqual(
            error_pairs(result),
            {
                ("$[0]", "INVALID_TYPE"),
                ("$[1]", "INVALID_TYPE"),
                ("$[2]", "INVALID_TYPE"),
                ("$[3]", "INVALID_TYPE"),
            },
        )
        self.assertEqual([record["index"] for record in result["records"]], [0, 1, 2, 3])
        for record in result["records"]:
            self.assertIsNone(record["tag"])
            self.assertIsNone(record["fields"])

    def test_tag_missing_or_wrong_type(self) -> None:
        record = make_record()
        del record["tag"]
        result = analyze_payload([record])
        self.assertEqual(error_pairs(result), {("$[0].tag", "MISSING_FIELD")})

        for bad_tag in (0, True, [], {}, None, 1.5):
            with self.subTest(tag=bad_tag):
                record = make_record()
                record["tag"] = bad_tag
                result = analyze_payload([record])
                self.assertEqual(error_pairs(result), {("$[0].tag", "INVALID_TYPE")})
                self.assertIsNone(result["records"][0]["tag"])

        result = analyze_payload([make_record(tag="")])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["records"][0]["tag"], "")

    def test_strategy_missing_or_wrong_type_skips_children(self) -> None:
        record = make_record()
        del record["strategy"]
        result = analyze_payload([record])
        self.assertEqual(error_pairs(result), {("$[0].strategy", "MISSING_FIELD")})
        for card in ("card1", "card2", "card3"):
            self.assertIsNone(result["records"][0]["fields"][card]["present"])
            self.assertEqual(result["records"][0]["fields"][card]["type"], "not_checked")

        for bad_strategy in (0, "x", [], None, False):
            with self.subTest(strategy=bad_strategy):
                record = make_record()
                record["strategy"] = bad_strategy
                result = analyze_payload([record])
                self.assertEqual(error_pairs(result), {("$[0].strategy", "INVALID_TYPE")})

    def test_each_required_strategy_field_missing(self) -> None:
        for field in strategy_check.STRATEGY_FIELDS:
            with self.subTest(field=field):
                record = make_record()
                del record["strategy"][field]
                result = analyze_payload([record])
                self.assertEqual(
                    error_pairs(result), {(f"$[0].strategy.{field}", "MISSING_FIELD")}
                )
                if field in strategy_check.CARD_NAMES:
                    self.assertEqual(
                        result["records"][0]["fields"][field],
                        {"present": False, "type": "missing", "fields": None},
                    )

    def test_card_values_must_be_objects(self) -> None:
        for card in strategy_check.CARD_NAMES:
            for bad_card in (0, "x", [], None, False):
                with self.subTest(card=card, value=bad_card):
                    record = make_record()
                    record["strategy"][card] = bad_card
                    result = analyze_payload([record])
                    self.assertEqual(
                        error_pairs(result),
                        {(f"$[0].strategy.{card}", "INVALID_TYPE")},
                    )
                    self.assertIsNone(result["records"][0]["fields"][card]["fields"])

    def test_each_required_card_field_missing(self) -> None:
        for card in strategy_check.CARD_NAMES:
            for field in strategy_check.CARD_FIELDS:
                with self.subTest(card=card, field=field):
                    record = make_record()
                    del record["strategy"][card][field]
                    result = analyze_payload([record])
                    self.assertEqual(
                        error_pairs(result),
                        {(f"$[0].strategy.{card}.{field}", "MISSING_FIELD")},
                    )

    def test_multiple_independent_errors_in_one_record(self) -> None:
        record = make_record()
        record["tag"] = 123
        del record["strategy"]["breakpoint"]
        del record["strategy"]["card1"]["cards"]
        record["strategy"]["card3"] = []
        result = analyze_payload([record])
        self.assertEqual(
            error_pairs(result),
            {
                ("$[0].tag", "INVALID_TYPE"),
                ("$[0].strategy.breakpoint", "MISSING_FIELD"),
                ("$[0].strategy.card1.cards", "MISSING_FIELD"),
                ("$[0].strategy.card3", "INVALID_TYPE"),
            },
        )

    def test_errors_use_the_right_record_indices(self) -> None:
        records = [make_record("first"), make_record("second"), make_record("third")]
        del records[1]["strategy"]["breakpoint"]
        records[2]["strategy"]["card3"] = []
        result = analyze_payload(records)
        self.assertEqual(
            error_pairs(result),
            {
                ("$[1].strategy.breakpoint", "MISSING_FIELD"),
                ("$[2].strategy.card3", "INVALID_TYPE"),
            },
        )
        self.assertFalse(any(path.startswith("$[0]") for path, _ in error_pairs(result)))
        self.assertEqual(result["record_count"], 3)

    def test_multiple_errors_are_all_reported_across_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bad_one = root / "one.json"
            bad_two = root / "two.json"
            good = root / "good.json"
            first = make_record()
            del first["strategy"]["card1"]
            second = make_record()
            second["strategy"]["card2"] = "not-an-object"
            bad_one.write_text(json.dumps([first]), encoding="utf-8")
            bad_two.write_text(json.dumps([second]), encoding="utf-8")
            good.write_text(json.dumps([make_record()]), encoding="utf-8")
            process = run_cli("--json", str(bad_one), str(good), str(bad_two))
            self.assertEqual(process.returncode, 1)
            report = json.loads(process.stdout)
            self.assertEqual(
                report["summary"], {"files": 3, "passed": 1, "failed": 2}
            )
            self.assertEqual([item["status"] for item in report["files"]], ["FAIL", "PASS", "FAIL"])
            self.assertEqual(
                error_pairs(report["files"][0]),
                {("$[0].strategy.card1", "MISSING_FIELD")},
            )
            self.assertEqual(
                error_pairs(report["files"][2]),
                {("$[0].strategy.card2", "INVALID_TYPE")},
            )


class ParsingTests(unittest.TestCase):
    def test_invalid_json_reports_line_and_column(self) -> None:
        bad = '[\n  {"tag": "demo", "strategy": {\n    "card1":\n  }}\n]\n'
        result = analyze_payload(bad.encode("utf-8"))
        self.assertEqual(result["status"], "FAIL")
        self.assertIsNone(result["record_count"])
        self.assertEqual(len(result["errors"]), 1)
        error = result["errors"][0]
        self.assertEqual(error["code"], "JSON_ERROR")
        self.assertEqual(error["path"], "$")
        self.assertRegex(error["message"], r"line \d+ column \d+")
        self.assertTrue(result["unchanged"])

    def test_invalid_utf8_is_rejected(self) -> None:
        result = analyze_payload(b'[{"tag": "\xff"}]\n')
        self.assertEqual(result["status"], "FAIL")
        self.assertIsNone(result["record_count"])
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(result["errors"][0]["code"], "ENCODING_ERROR")
        self.assertEqual(result["errors"][0]["path"], "$")
        self.assertIn("byte", result["errors"][0]["message"])
        self.assertTrue(result["unchanged"])

    def test_utf8_bom_is_accepted(self) -> None:
        text = json.dumps([make_record()], ensure_ascii=False)
        result = analyze_payload(b"\xef\xbb\xbf" + text.encode("utf-8"))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["errors"], [])

    def test_nan_and_infinity_rejected_with_paths(self) -> None:
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                record = make_record()
                record["strategy"]["card1"]["type"] = value
                result = analyze_payload([record])
                self.assertEqual(result["status"], "FAIL")
                self.assertEqual(
                    error_pairs(result),
                    {("$[0].strategy.card1.type", "NONFINITE_NUMBER")},
                )
                self.assertIsNone(result["record_count"])
                self.assertEqual(result["records"], [])

    def test_overflowing_number_is_rejected(self) -> None:
        record = make_record()
        record["strategy"]["card1"]["criticalStar"] = 0
        text = json.dumps([record], ensure_ascii=False).replace(
            '"criticalStar": 0', '"criticalStar": 1e999', 1
        )
        result = analyze_payload(text.encode("utf-8"))
        self.assertEqual(
            error_pairs(result),
            {("$[0].strategy.card1.criticalStar", "NONFINITE_NUMBER")},
        )

    def test_duplicate_keys_rejected_with_paths(self) -> None:
        text = json.dumps([make_record("demo")], ensure_ascii=False)
        duplicate_tag = text.replace(
            '"tag": "demo"', '"tag": "one", "tag": "two"', 1
        )
        result = analyze_payload(duplicate_tag.encode("utf-8"))
        self.assertEqual(error_pairs(result), {("$[0].tag", "DUPLICATE_KEY")})
        self.assertIsNone(result["record_count"])

        duplicate_strategy = text.replace(
            '"breakpoint": []', '"breakpoint": [], "breakpoint": true', 1
        )
        result = analyze_payload(duplicate_strategy.encode("utf-8"))
        self.assertEqual(
            error_pairs(result), {("$[0].strategy.breakpoint", "DUPLICATE_KEY")}
        )

    def test_duplicate_and_nonfinite_are_both_reported(self) -> None:
        record = make_record("demo")
        record["strategy"]["card1"]["type"] = float("nan")
        text = json.dumps([record], ensure_ascii=False).replace(
            '"tag": "demo"', '"tag": "one", "tag": "two"', 1
        )
        result = analyze_payload(text.encode("utf-8"))
        self.assertEqual(
            error_pairs(result),
            {
                ("$[0].tag", "DUPLICATE_KEY"),
                ("$[0].strategy.card1.type", "NONFINITE_NUMBER"),
            },
        )


class UnicodeTests(unittest.TestCase):
    def _write_ascii_json(self, root: Path, name: str, record: dict) -> Path:
        path = root / name
        path.write_text(
            json.dumps([record], ensure_ascii=True) + "\n", encoding="ascii"
        )
        return path

    def test_isolated_surrogate_tag_is_rejected_in_text_and_json(self) -> None:
        for bad_character in ("\ud800", "\udc00"):
            for mode in ("text", "json"):
                with self.subTest(character=hex(ord(bad_character)), mode=mode):
                    with tempfile.TemporaryDirectory() as directory:
                        root = Path(directory)
                        path = self._write_ascii_json(
                            root, "bad-tag.json", make_record("bad" + bad_character + "tag")
                        )
                        before = {
                            item.name: item.read_bytes() for item in root.iterdir()
                        }
                        arguments = (["--json"] if mode == "json" else []) + [
                            str(path)
                        ]
                        process = run_cli(*arguments)
                        after = {
                            item.name: item.read_bytes() for item in root.iterdir()
                        }
                    self.assertEqual(process.returncode, 1)
                    self.assertTrue(process.stdout.strip())
                    self.assertNotIn("Traceback", process.stderr)
                    self.assertNotIn("Traceback", process.stdout)
                    self.assertFalse(
                        any(
                            0xD800 <= ord(character) <= 0xDFFF
                            for character in process.stdout
                        )
                    )
                    self.assertEqual(before.keys(), after.keys())
                    self.assertEqual(before, after)
                    if mode == "json":
                        report = json.loads(process.stdout)
                        item = report["files"][0]
                        self.assertEqual(item["status"], "FAIL")
                        self.assertIn(
                            ("$[0].tag", "INVALID_UNICODE"),
                            {
                                (error["path"], error["code"])
                                for error in item["errors"]
                            },
                        )
                        self.assertIs(item["unchanged"], True)
                        self.assertEqual(item["sha256_before"], item["sha256_after"])
                        self.assertEqual(report["summary"]["failed"], 1)
                    else:
                        self.assertIn("Status: FAIL", process.stdout)
                        self.assertIn("$[0].tag: INVALID_UNICODE", process.stdout)
                        self.assertIn("Hash unchanged: true", process.stdout)
                        self.assertIn(
                            "Summary: files=1, passed=0, failed=1", process.stdout
                        )

    def test_isolated_surrogate_in_nested_value_is_rejected(self) -> None:
        for bad_character in ("\ud800", "\udc00"):
            with self.subTest(character=hex(ord(bad_character))):
                record = make_record()
                record["strategy"]["card2"]["cards"] = bad_character
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    path = self._write_ascii_json(root, "nested-value.json", record)
                    process = run_cli("--json", str(path))
                self.assertEqual(process.returncode, 1)
                self.assertNotIn("Traceback", process.stderr)
                report = json.loads(process.stdout)
                item = report["files"][0]
                self.assertEqual(item["status"], "FAIL")
                self.assertIn(
                    ("$[0].strategy.card2.cards", "INVALID_UNICODE"),
                    {
                        (error["path"], error["code"])
                        for error in item["errors"]
                    },
                )
                self.assertIs(item["unchanged"], True)

    def test_isolated_surrogate_in_object_key_has_safe_path(self) -> None:
        for bad_character in ("\ud800", "\udc00"):
            bad_key = "bad" + bad_character + "key"
            escaped = "\\u" + format(ord(bad_character), "04x")
            expected_path = f'$[0].strategy.card1["bad{escaped}key"]'
            for mode in ("text", "json"):
                with self.subTest(
                    character=hex(ord(bad_character)), mode=mode
                ):
                    record = make_record()
                    record["strategy"]["card1"][bad_key] = "value"
                    with tempfile.TemporaryDirectory() as directory:
                        root = Path(directory)
                        path = self._write_ascii_json(root, "bad-key.json", record)
                        arguments = (["--json"] if mode == "json" else []) + [
                            str(path)
                        ]
                        process = run_cli(*arguments)
                    self.assertEqual(process.returncode, 1)
                    self.assertNotIn("Traceback", process.stderr)
                    self.assertFalse(
                        any(
                            0xD800 <= ord(character) <= 0xDFFF
                            for character in process.stdout
                        )
                    )
                    if mode == "json":
                        report = json.loads(process.stdout)
                        item = report["files"][0]
                        self.assertIn(
                            (expected_path, "INVALID_UNICODE"),
                            {
                                (error["path"], error["code"])
                                for error in item["errors"]
                            },
                        )
                    else:
                        self.assertIn(
                            f"{expected_path}: INVALID_UNICODE", process.stdout
                        )

    def test_valid_unicode_and_surrogate_pair_are_accepted(self) -> None:
        record = make_record("中文 😀")
        record["strategy"]["card1"]["type"] = "中文"
        record["strategy"]["card2"]["cards"] = ["😀", "中文"]
        text = json.dumps([record], ensure_ascii=True)
        self.assertIn("\\ud83d\\ude00", text)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "valid-unicode.json"
            path.write_text(text + "\n", encoding="ascii")
            process = run_cli("--json", str(path))
        self.assertEqual(process.returncode, 0)
        self.assertNotIn("Traceback", process.stderr)
        report = json.loads(process.stdout)
        self.assertEqual(report["summary"], {"files": 1, "passed": 1, "failed": 0})
        self.assertEqual(report["files"][0]["errors"], [])
        self.assertEqual(report["files"][0]["status"], "PASS")

    def test_invalid_unicode_still_rechecks_hash(self) -> None:
        record = make_record("bad\ud800tag")
        raw = (json.dumps([record], ensure_ascii=True) + "\n").encode("ascii")
        with mock.patch.object(
            strategy_check, "read_file_bytes", side_effect=[raw, raw + b"\n"]
        ) as mocked:
            result = strategy_check.analyze_file("virtual.json")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(
            error_pairs(result),
            {
                ("$[0].tag", "INVALID_UNICODE"),
                ("$", "INPUT_CHANGED"),
            },
        )
        self.assertIs(result["unchanged"], False)
        self.assertEqual(mocked.call_count, 2)

    def test_mixed_unicode_inputs_report_both_files_in_both_orders(self) -> None:
        for order in ("bad-first", "good-first"):
            for mode in ("text", "json"):
                with self.subTest(order=order, mode=mode):
                    with tempfile.TemporaryDirectory() as directory:
                        root = Path(directory)
                        bad = self._write_ascii_json(
                            root, "bad.json", make_record("bad\ud800tag")
                        )
                        good = root / "good.json"
                        good.write_bytes(
                            (FIXTURES / "valid_single.json").read_bytes()
                        )
                        paths = [bad, good] if order == "bad-first" else [good, bad]
                        arguments = (["--json"] if mode == "json" else []) + [
                            str(path) for path in paths
                        ]
                        process = run_cli(*arguments)
                    self.assertEqual(process.returncode, 1)
                    self.assertNotIn("Traceback", process.stderr)
                    self.assertTrue(process.stdout.strip())
                    self.assertFalse(
                        any(
                            0xD800 <= ord(character) <= 0xDFFF
                            for character in process.stdout
                        )
                    )
                    if mode == "json":
                        report = json.loads(process.stdout)
                        self.assertEqual(
                            report["summary"],
                            {"files": 2, "passed": 1, "failed": 1},
                        )
                        self.assertEqual(
                            [item["status"] for item in report["files"]],
                            ["FAIL", "PASS"]
                            if order == "bad-first"
                            else ["PASS", "FAIL"],
                        )
                        for item in report["files"]:
                            self.assertIs(item["unchanged"], True)
                    else:
                        self.assertEqual(process.stdout.count("File: "), 2)
                        self.assertIn(
                            "Summary: files=2, passed=1, failed=1", process.stdout
                        )
                        self.assertIn("Status: FAIL", process.stdout)
                        self.assertIn("Status: PASS", process.stdout)
                        self.assertIn("$[0].tag: INVALID_UNICODE", process.stdout)

    def test_text_and_json_escape_unexpected_surrogates(self) -> None:
        result = strategy_check._file_result("bad\ud800path.json")
        result["errors"].append(
            {
                "path": "$",
                "code": "READ_ERROR",
                "message": "failed\udc00path",
            }
        )
        report = strategy_check.build_report([result])
        text = strategy_check.format_text(report)
        self.assertFalse(
            any(0xD800 <= ord(character) <= 0xDFFF for character in text)
        )
        self.assertIn("\\ud800path.json", text)
        self.assertIn("\\udc00path", text)
        serialized = json.dumps(report, ensure_ascii=True)
        self.assertTrue(serialized.isascii())
        self.assertEqual(
            json.loads(serialized)["files"][0]["path"], "bad\ud800path.json"
        )


class ReadOnlyAndReadErrorTests(unittest.TestCase):
    def test_missing_file_is_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            result = strategy_check.analyze_file(str(missing))
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"][0]["code"], "READ_ERROR")
        self.assertEqual(result["errors"][0]["path"], "$")
        self.assertIsNone(result["sha256_before"])
        self.assertIsNone(result["sha256_after"])
        self.assertIsNone(result["unchanged"])
        self.assertEqual(result["hash_check"], "NOT_COMPUTED")

    def test_directory_input_is_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = strategy_check.analyze_file(directory)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"][0]["code"], "READ_ERROR")

    def test_permission_error_is_reported_without_traceback(self) -> None:
        with mock.patch.object(
            strategy_check, "read_file_bytes", side_effect=PermissionError("denied")
        ) as mocked:
            result = strategy_check.analyze_file("virtual.json")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"][0]["code"], "READ_ERROR")
        self.assertIn("PermissionError", result["errors"][0]["message"])
        self.assertEqual(mocked.call_count, 1)

    def test_second_read_change_is_reported(self) -> None:
        raw = json.dumps([make_record()], ensure_ascii=False).encode("utf-8")
        with mock.patch.object(
            strategy_check, "read_file_bytes", side_effect=[raw, raw + b"\n"]
        ) as mocked:
            result = strategy_check.analyze_file("virtual.json")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(error_pairs(result), {("$", "INPUT_CHANGED")})
        self.assertIs(result["unchanged"], False)
        self.assertEqual(result["hash_check"], "FAIL")
        self.assertNotEqual(result["sha256_before"], result["sha256_after"])
        self.assertEqual(mocked.call_count, 2)

    def test_second_read_failure_is_not_reported_as_unchanged(self) -> None:
        raw = json.dumps([make_record()], ensure_ascii=False).encode("utf-8")
        with mock.patch.object(
            strategy_check,
            "read_file_bytes",
            side_effect=[raw, PermissionError("gone")],
        ) as mocked:
            result = strategy_check.analyze_file("virtual.json")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(error_pairs(result), {("$", "RECHECK_ERROR")})
        self.assertIsNone(result["unchanged"])
        self.assertIsNone(result["sha256_after"])
        self.assertEqual(result["hash_check"], "FAIL")
        self.assertEqual(mocked.call_count, 2)

    def test_valid_and_invalid_files_are_not_modified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            valid = root / "valid.json"
            invalid = root / "invalid.json"
            valid.write_bytes((FIXTURES / "valid_single.json").read_bytes())
            invalid.write_bytes(
                (FIXTURES / "invalid_missing_card3.json").read_bytes()
            )
            before = {path.name: path.read_bytes() for path in root.iterdir()}
            process = run_cli("--json", str(valid), str(invalid))
            after = {path.name: path.read_bytes() for path in root.iterdir()}
            self.assertEqual(process.returncode, 1)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual(before, after)
        report = json.loads(process.stdout)
        for item in report["files"]:
            self.assertIs(item["unchanged"], True)

    def test_invalid_content_still_gets_hash_verification(self) -> None:
        result = analyze_payload(b"[{")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"][0]["code"], "JSON_ERROR")
        self.assertIs(result["unchanged"], True)
        self.assertEqual(result["hash_check"], "PASS")
        self.assertEqual(result["sha256_before"], result["sha256_after"])


class CommandLineTests(unittest.TestCase):
    def test_help_exits_zero(self) -> None:
        process = run_cli("--help")
        self.assertEqual(process.returncode, 0)
        self.assertIn("usage:", process.stdout)
        self.assertIn("--json", process.stdout)
        self.assertIn("Exit codes", process.stdout)

    def test_no_arguments_exits_2(self) -> None:
        process = run_cli()
        self.assertEqual(process.returncode, 2)
        self.assertIn("error", process.stderr.lower())
        self.assertNotIn("Traceback", process.stderr)

    def test_invalid_option_exits_2(self) -> None:
        process = run_cli("--not-an-option")
        self.assertEqual(process.returncode, 2)
        self.assertNotIn("Traceback", process.stderr)

    def test_default_text_contract_for_valid_and_invalid_files(self) -> None:
        process = run_cli(str(FIXTURES / "valid_single.json"))
        self.assertEqual(process.returncode, 0)
        output = process.stdout
        self.assertIn("File: ", output)
        self.assertIn("Status: PASS", output)
        self.assertIn("Records: 1", output)
        self.assertIn("card1: present=True, type=object", output)
        self.assertIn("breakpoint: present=True, type=array", output)
        self.assertIn("colorFirst: present=True, type=string", output)
        self.assertIn("SHA-256 before: ", output)
        self.assertIn("SHA-256 after: ", output)
        self.assertIn("Hash unchanged: true", output)
        self.assertIn("Summary: files=1, passed=1, failed=0", output)
        self.assertNotIn("\x1b[", output)

        invalid = run_cli(str(FIXTURES / "invalid_missing_card3.json"))
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("Status: FAIL", invalid.stdout)
        self.assertIn(
            "$[0].strategy.card3: MISSING_FIELD", invalid.stdout
        )
        self.assertNotIn("\x1b[", invalid.stdout)

    def test_json_contract_is_a_single_parseable_document(self) -> None:
        process = run_cli(
            "--json",
            str(FIXTURES / "valid_multi.json"),
            str(FIXTURES / "invalid_missing_card3.json"),
        )
        self.assertEqual(process.returncode, 1)
        self.assertNotIn("\x1b[", process.stdout)
        report = json.loads(process.stdout)
        self.assertEqual(report["summary"], {"files": 2, "passed": 1, "failed": 1})
        required_file_fields = {
            "path",
            "status",
            "record_count",
            "records",
            "errors",
            "sha256_before",
            "sha256_after",
            "unchanged",
        }
        for item in report["files"]:
            self.assertTrue(required_file_fields.issubset(item))
            for error in item["errors"]:
                self.assertTrue({"path", "code", "message"}.issubset(error))
            for record in item["records"]:
                self.assertTrue({"index", "tag", "fields"}.issubset(record))
        self.assertEqual(report["files"][0]["status"], "PASS")
        self.assertEqual(report["files"][1]["status"], "FAIL")

        process = run_cli("--json", str(FIXTURES / "valid_single.json"))
        self.assertEqual(process.returncode, 0)
        report = json.loads(process.stdout)
        self.assertEqual(report["summary"]["passed"], 1)
        self.assertEqual(report["files"][0]["unchanged"], True)

    def test_json_contract_on_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "does-not-exist.json"
            process = run_cli("--json", str(missing))
        self.assertEqual(process.returncode, 1)
        report = json.loads(process.stdout)
        self.assertEqual(report["summary"]["failed"], 1)
        self.assertEqual(report["files"][0]["errors"][0]["code"], "READ_ERROR")
        self.assertNotIn("Traceback", process.stderr)

    def test_mixed_inputs_continue_after_errors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            missing = root / "missing.json"
            valid = root / "valid.json"
            invalid = root / "invalid.json"
            valid.write_bytes((FIXTURES / "valid_single.json").read_bytes())
            invalid.write_bytes(
                (FIXTURES / "invalid_missing_card3.json").read_bytes()
            )
            process = run_cli(
                "--json", str(missing), str(valid), str(invalid)
            )
        self.assertEqual(process.returncode, 1)
        report = json.loads(process.stdout)
        self.assertEqual(
            [item["status"] for item in report["files"]], ["FAIL", "PASS", "FAIL"]
        )
        self.assertEqual(report["summary"], {"files": 3, "passed": 1, "failed": 2})

    def test_chinese_and_space_paths_work_from_another_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "策略 样本"
            folder.mkdir()
            path = folder / "原创 数据.json"
            path.write_bytes((FIXTURES / "valid_single.json").read_bytes())
            process = run_cli("--json", str(path), cwd=root)
            self.assertEqual(process.returncode, 0)
            report = json.loads(process.stdout)
            self.assertEqual(report["files"][0]["path"], str(path))
            self.assertEqual(report["files"][0]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
