#!/usr/bin/env python3
"""Read-only structural checker for BBchannel-style strategy JSON files.

This tool intentionally implements only the small structure that was observed
in previous static research.  It never imports, executes, rewrites, or
normalises an input file.  It uses only the Python standard library and makes
no network calls.

Exit codes:
    0  every explicit input passed the limited check and was unchanged
    1  at least one input failed to read, parse, or validate, or its
       SHA-256 changed or could not be rechecked
    2  invalid command line (including no input paths)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

CARD_NAMES = ("card1", "card2", "card3")
CARD_FIELDS = ("type", "cards", "criticalStar", "more_or_less")
STRATEGY_FIELDS = ("card1", "card2", "card3", "breakpoint", "colorFirst")


class _JsonObject(dict):
    """A JSON object that remembers duplicate keys instead of hiding them."""

    __slots__ = ("duplicate_keys",)

    def __init__(self, pairs: list[tuple[str, Any]]) -> None:
        super().__init__()
        self.duplicate_keys: list[str] = []
        seen: set[str] = set()
        for key, value in pairs:
            if key in seen:
                self.duplicate_keys.append(key)
            else:
                seen.add(key)
            super().__setitem__(key, value)


def json_type_name(value: Any) -> str:
    """Return a stable JSON type name (bool is not reported as a number)."""

    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _has_unpaired_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(character) <= 0xDFFF for character in text)


def _escape_unpaired_surrogates(text: str) -> str:
    """Render unpaired surrogates as visible ``\\uXXXX`` escapes."""

    return "".join(
        f"\\u{ord(character):04x}"
        if 0xD800 <= ord(character) <= 0xDFFF
        else character
        for character in text
    )


def _child_path(parent: str, key: str) -> str:
    if key.isidentifier():
        return f"{parent}.{key}"
    # A key containing an unpaired surrogate must still be safe to print.
    ensure_ascii = _has_unpaired_surrogate(key)
    return f"{parent}[{json.dumps(key, ensure_ascii=ensure_ascii)}]"


def _error(path: str, code: str, message: str) -> dict[str, str]:
    return {"path": path, "code": code, "message": message}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_file_bytes(path: str) -> bytes:
    """Read an explicit file path.  No directory or recursive search occurs."""

    return Path(path).read_bytes()


def _os_error_message(exc: BaseException) -> str:
    name = type(exc).__name__
    text = str(exc)
    return f"{name}: {text}" if text else name


def _presence(obj: dict[str, Any], field: str) -> dict[str, Any]:
    if field in obj:
        return {"present": True, "type": json_type_name(obj[field])}
    return {"present": False, "type": "missing"}


def _not_checked() -> dict[str, Any]:
    return {"present": None, "type": "not_checked", "fields": None}


def _card_summary(strategy: dict[str, Any] | None, name: str) -> dict[str, Any]:
    if not isinstance(strategy, dict):
        return _not_checked()
    if name not in strategy:
        return {"present": False, "type": "missing", "fields": None}
    card = strategy[name]
    summary: dict[str, Any] = {
        "present": True,
        "type": json_type_name(card),
        "fields": None,
    }
    if isinstance(card, dict):
        summary["fields"] = {field: _presence(card, field) for field in CARD_FIELDS}
    return summary


def _record_fields(record: dict[str, Any]) -> dict[str, Any]:
    """Describe presence and JSON types without copying field values."""

    strategy = record.get("strategy")
    strategy_obj = strategy if isinstance(strategy, dict) else None
    fields: dict[str, Any] = {}
    for name in CARD_NAMES:
        fields[name] = _card_summary(strategy_obj, name)
    for name in ("breakpoint", "colorFirst"):
        if strategy_obj is None:
            fields[name] = {"present": None, "type": "not_checked"}
        else:
            fields[name] = _presence(strategy_obj, name)
    return fields


def _scan_parse_issues(
    node: Any,
    path: str,
    duplicate_paths: list[str],
    nonfinite_paths: list[str],
    unicode_paths: list[tuple[str, str]],
) -> None:
    if isinstance(node, _JsonObject):
        for key in node.duplicate_keys:
            duplicate_paths.append(_child_path(path, key))
        for key, value in node.items():
            child_path = _child_path(path, key)
            if _has_unpaired_surrogate(key):
                unicode_paths.append((child_path, "object key"))
            _scan_parse_issues(
                value,
                child_path,
                duplicate_paths,
                nonfinite_paths,
                unicode_paths,
            )
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _scan_parse_issues(
                value,
                f"{path}[{index}]",
                duplicate_paths,
                nonfinite_paths,
                unicode_paths,
            )
    elif isinstance(node, str):
        if _has_unpaired_surrogate(node):
            unicode_paths.append((path, "string value"))
    elif isinstance(node, float) and not math.isfinite(node):
        nonfinite_paths.append(path)


def _parse_document(text: str) -> tuple[Any, list[dict[str, str]]]:
    """Reject duplicate keys, NaN/Infinity, and unpaired Unicode surrogates.

    The standard json module accepts Python-specific numeric constants and
    JSON escape sequences that decode to unpaired surrogate code points.
    They are detected after parsing, where a precise field path is available.
    """

    data = json.loads(text, object_pairs_hook=_JsonObject)

    duplicate_paths: list[str] = []
    nonfinite_paths: list[str] = []
    unicode_paths: list[tuple[str, str]] = []
    _scan_parse_issues(data, "$", duplicate_paths, nonfinite_paths, unicode_paths)

    errors: list[dict[str, str]] = []
    for path in dict.fromkeys(duplicate_paths):
        errors.append(
            _error(path, "DUPLICATE_KEY", "duplicate object key in JSON input")
        )
    for path in dict.fromkeys(nonfinite_paths):
        errors.append(
            _error(path, "NONFINITE_NUMBER", "NaN/Infinity is not allowed")
        )
    for path, location in dict.fromkeys(unicode_paths):
        errors.append(
            _error(
                path,
                "INVALID_UNICODE",
                f"{location} contains an unpaired Unicode surrogate",
            )
        )
    return data, errors


def check_structure(data: Any) -> tuple[int | None, list[dict[str, Any]], list[dict[str, str]]]:
    """Validate only the previously observed strategy structure.

    Returns (record_count_or_None, records, errors).  A parent type error
    suppresses checks of its children; independent errors are all reported.
    """

    errors: list[dict[str, str]] = []
    records: list[dict[str, Any]] = []

    if not isinstance(data, list):
        errors.append(
            _error(
                "$",
                "INVALID_TYPE",
                f"expected root array, got {json_type_name(data)}",
            )
        )
        return None, records, errors

    for index, item in enumerate(data):
        base = f"$[{index}]"
        record: dict[str, Any] = {"index": index, "tag": None, "fields": None}

        if not isinstance(item, dict):
            errors.append(
                _error(
                    base,
                    "INVALID_TYPE",
                    f"expected object, got {json_type_name(item)}",
                )
            )
            records.append(record)
            continue

        if "tag" not in item:
            errors.append(
                _error(f"{base}.tag", "MISSING_FIELD", "missing required field 'tag'")
            )
        elif not isinstance(item["tag"], str):
            errors.append(
                _error(
                    f"{base}.tag",
                    "INVALID_TYPE",
                    f"expected string, got {json_type_name(item['tag'])}",
                )
            )
        else:
            record["tag"] = item["tag"]

        record["fields"] = _record_fields(item)

        if "strategy" not in item:
            errors.append(
                _error(
                    f"{base}.strategy",
                    "MISSING_FIELD",
                    "missing required field 'strategy'",
                )
            )
        elif not isinstance(item["strategy"], dict):
            errors.append(
                _error(
                    f"{base}.strategy",
                    "INVALID_TYPE",
                    f"expected object, got {json_type_name(item['strategy'])}",
                )
            )
        else:
            strategy = item["strategy"]
            for field in STRATEGY_FIELDS:
                field_path = f"{base}.strategy.{field}"
                if field not in strategy:
                    errors.append(
                        _error(
                            field_path,
                            "MISSING_FIELD",
                            f"missing required field '{field}'",
                        )
                    )
                    continue
                value = strategy[field]
                if field not in CARD_NAMES:
                    # breakpoint and colorFirst: presence only, no value rules.
                    continue
                if not isinstance(value, dict):
                    errors.append(
                        _error(
                            field_path,
                            "INVALID_TYPE",
                            f"expected object, got {json_type_name(value)}",
                        )
                    )
                    continue
                for card_field in CARD_FIELDS:
                    if card_field not in value:
                        errors.append(
                            _error(
                                f"{field_path}.{card_field}",
                                "MISSING_FIELD",
                                f"missing required field '{card_field}'",
                            )
                        )

        records.append(record)

    return len(data), records, errors


def _file_result(path: str) -> dict[str, Any]:
    return {
        "path": path,
        "status": "FAIL",
        "record_count": None,
        "records": [],
        "errors": [],
        "sha256_before": None,
        "sha256_after": None,
        "unchanged": None,
        "hash_check": "NOT_COMPUTED",
    }


def analyze_file(path: str) -> dict[str, Any]:
    """Read, parse, validate, and re-hash one explicit file (read-only)."""

    result = _file_result(path)
    errors: list[dict[str, str]] = result["errors"]

    try:
        raw = read_file_bytes(path)
    except OSError as exc:
        errors.append(_error("$", "READ_ERROR", _os_error_message(exc)))
        return result
    except Exception as exc:  # defensive: never leak a traceback
        errors.append(_error("$", "READ_ERROR", _os_error_message(exc)))
        return result

    before = sha256_hex(raw)
    result["sha256_before"] = before

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        errors.append(
            _error(
                "$",
                "ENCODING_ERROR",
                f"invalid UTF-8 at byte {exc.start}: {exc.reason}",
            )
        )
    else:
        try:
            data, parse_errors = _parse_document(text)
        except json.JSONDecodeError as exc:
            errors.append(
                _error(
                    "$",
                    "JSON_ERROR",
                    (
                        f"JSON syntax error at line {exc.lineno} column "
                        f"{exc.colno}: {exc.msg}"
                    ),
                )
            )
        except RecursionError:
            errors.append(
                _error("$", "JSON_ERROR", "JSON nesting is too deep to parse")
            )
        except Exception as exc:  # defensive: keep stdout machine-readable
            errors.append(
                _error(
                    "$",
                    "JSON_ERROR",
                    f"unexpected parser failure: {_os_error_message(exc)}",
                )
            )
        else:
            if parse_errors:
                errors.extend(parse_errors)
            else:
                count, records, structure_errors = check_structure(data)
                result["record_count"] = count
                result["records"] = records
                errors.extend(structure_errors)

    # Re-read after validation, also for inputs with invalid content.  The
    # original file is never opened for writing.
    try:
        raw_after = read_file_bytes(path)
    except OSError as exc:
        errors.append(
            _error(
                "$",
                "RECHECK_ERROR",
                f"could not re-read input: {_os_error_message(exc)}",
            )
        )
        result["hash_check"] = "FAIL"
    except Exception as exc:  # defensive: never leak a traceback
        errors.append(
            _error(
                "$",
                "RECHECK_ERROR",
                f"could not re-read input: {_os_error_message(exc)}",
            )
        )
        result["hash_check"] = "FAIL"
    else:
        after = sha256_hex(raw_after)
        result["sha256_after"] = after
        unchanged = after == before
        result["unchanged"] = unchanged
        if unchanged:
            result["hash_check"] = "PASS"
        else:
            result["hash_check"] = "FAIL"
            errors.append(
                _error(
                    "$",
                    "INPUT_CHANGED",
                    "input SHA-256 changed between the first and second read",
                )
            )

    result["status"] = (
        "PASS" if not errors and result["unchanged"] is True else "FAIL"
    )
    return result


def build_summary(files: list[dict[str, Any]]) -> dict[str, int]:
    passed = sum(1 for item in files if item["status"] == "PASS")
    return {"files": len(files), "passed": passed, "failed": len(files) - passed}


def build_report(files: list[dict[str, Any]]) -> dict[str, Any]:
    return {"files": files, "summary": build_summary(files)}


def _format_field_line(label: str, info: dict[str, Any]) -> str:
    return f"        {label}: present={info['present']}, type={info['type']}"


def format_text(report: dict[str, Any]) -> str:
    lines: list[str] = []
    for file_index, item in enumerate(report["files"]):
        if file_index:
            lines.append("")
        lines.append(f"File: {item['path']}")
        lines.append(f"Status: {item['status']}")
        count = "unknown" if item["record_count"] is None else str(item["record_count"])
        lines.append(f"Records: {count}")

        for record in item["records"]:
            tag = "null" if record["tag"] is None else json.dumps(
                record["tag"], ensure_ascii=False
            )
            fields = record["fields"]
            suffix = "" if fields is not None else " (fields not checked)"
            lines.append(f"  [{record['index']}] tag={tag}{suffix}")
            if fields is None:
                continue
            for name in CARD_NAMES:
                card = fields[name]
                lines.append(
                    f"      {name}: present={card['present']}, type={card['type']}"
                )
                if card["fields"]:
                    for field in CARD_FIELDS:
                        lines.append(_format_field_line(field, card["fields"][field]))
            for name in ("breakpoint", "colorFirst"):
                lines.append(
                    f"      {name}: present={fields[name]['present']}, "
                    f"type={fields[name]['type']}"
                )

        if item["errors"]:
            lines.append("Errors:")
            for error in item["errors"]:
                lines.append(
                    f"  {error['path']}: {error['code']}: {error['message']}"
                )
        else:
            lines.append("Errors: none")

        lines.append(f"SHA-256 before: {item['sha256_before']}")
        lines.append(f"SHA-256 after: {item['sha256_after']}")
        unchanged = item["unchanged"]
        unchanged_text = "not computed" if unchanged is None else str(unchanged).lower()
        lines.append(f"Hash unchanged: {unchanged_text}")
        lines.append(f"SHA-256 check: {item['hash_check']}")

    summary = report["summary"]
    lines.append("")
    lines.append(
        f"Summary: files={summary['files']}, passed={summary['passed']}, "
        f"failed={summary['failed']}"
    )
    return _escape_unpaired_surrogates("\n".join(lines))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="strategy_check.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Read-only structural check for previously observed BBchannel "
            "strategy JSON. Does not write files, start BBchannel, or decide "
            "whether a strategy can be imported or used in battle."
        ),
        epilog=(
            "Exit codes:\n"
            "  0  all inputs passed and their SHA-256 stayed unchanged\n"
            "  1  at least one input failed\n"
            "  2  invalid command line or no input paths\n\n"
            "UTF-8 with an optional leading BOM is accepted. Duplicate keys, "
            "NaN, and Infinity are rejected."
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit one JSON document on stdout (no extra text)",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help="one or more explicit strategy JSON files (directories are not searched)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.paths:
        parser.print_usage(sys.stderr)
        print(
            "strategy_check.py: error: at least one input PATH is required",
            file=sys.stderr,
        )
        return 2

    files: list[dict[str, Any]] = []
    for path in args.paths:
        try:
            files.append(analyze_file(path))
        except Exception as exc:  # defensive: keep the CLI machine-readable
            fallback = _file_result(path)
            fallback["errors"].append(
                _error("$", "INTERNAL_ERROR", _os_error_message(exc))
            )
            files.append(fallback)

    report = build_report(files)
    if args.json:
        # ASCII escaping keeps stdout valid and encodable even for unusual
        # file paths or other unexpected strings.
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        print(format_text(report))
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
