"""Unit tests for the dataset parsing/validation service."""

from __future__ import annotations

from app.services import dataset_parser as dp


def _severities(parsed: dp.ParsedDataset) -> set[str]:
    return {i.severity for i in parsed.issues}


def test_valid_jsonl_parses() -> None:
    data = (
        b'{"id": "q1", "input": "What is 2+2?", "expected_output": "4", '
        b'"metadata": {"domain": "math", "difficulty": "easy", "tags": ["a"]}}\n'
        b'{"id": "q2", "input": "Capital of France?", "context": "France...", '
        b'"expected_output": "Paris"}\n'
    )
    parsed = dp.parse_jsonl_dataset(data)
    assert parsed.detected_format == "jsonl"
    assert parsed.row_count == 2
    assert not parsed.has_fatal_errors
    first = parsed.rows[0]
    assert first["input"] == "What is 2+2?"
    assert first["metadata"]["domain"] == "math"
    assert first["metadata"]["tags"] == ["a"]
    assert first["metadata"]["id"] == "q1"


def test_invalid_jsonl_line_returns_error() -> None:
    data = b'{"input": "ok"}\n{not valid json}\n'
    parsed = dp.parse_jsonl_dataset(data)
    assert parsed.has_fatal_errors
    assert any(i.field == "(line)" for i in parsed.issues)


def test_valid_csv_parses() -> None:
    data = (
        b"id,input,context,expected_output,domain,difficulty,tags\n"
        b'q1,"What is 2+2?",,"4",math,easy,"a,b"\n'
        b'q2,"Capital of France?","France...","Paris",geo,medium,geography\n'
    )
    parsed = dp.parse_csv_dataset(data)
    assert parsed.detected_format == "csv"
    assert parsed.row_count == 2
    assert not parsed.has_fatal_errors
    assert parsed.rows[0]["metadata"]["tags"] == ["a", "b"]
    assert parsed.rows[0]["metadata"]["difficulty"] == "easy"


def test_csv_missing_input_column_fails() -> None:
    data = b"id,question\nq1,hello\n"
    parsed = dp.parse_csv_dataset(data)
    assert parsed.has_fatal_errors
    assert any("input" in i.message for i in parsed.issues)


def test_empty_file_fails() -> None:
    assert dp.parse_jsonl_dataset(b"").has_fatal_errors
    assert dp.parse_jsonl_dataset(b"   \n  \n").has_fatal_errors


def test_duplicate_ids_warn_not_fatal() -> None:
    data = b'{"id": "dup", "input": "a"}\n{"id": "dup", "input": "b"}\n'
    parsed = dp.parse_jsonl_dataset(data)
    assert not parsed.has_fatal_errors
    assert "warning" in _severities(parsed)
    assert any("Duplicate id" in i.message for i in parsed.issues)


def test_extra_columns_preserved_in_extra_fields() -> None:
    data = b'{"input": "a", "weird_col": "kept", "another": 5}\n'
    parsed = dp.parse_jsonl_dataset(data)
    extra = parsed.rows[0]["metadata"]["extra_fields"]
    assert extra["weird_col"] == "kept"
    assert extra["another"] == 5


def test_row_limit_exceeded_is_fatal() -> None:
    rows = [{"input": "x"} for _ in range(dp.settings.MAX_DATASET_ROWS + 1)]
    issues = dp.validate_dataset_rows(rows)
    assert any(i.severity == "error" and "limit" in i.message for i in issues)


def test_missing_input_is_fatal() -> None:
    data = b'{"input": ""}\n{"context": "no input here"}\n'
    parsed = dp.parse_jsonl_dataset(data)
    assert parsed.has_fatal_errors
    assert any(i.field == "input" for i in parsed.issues)
