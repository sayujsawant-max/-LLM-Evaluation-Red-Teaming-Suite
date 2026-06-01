"""Tests for the robust judge JSON parser."""

from __future__ import annotations

from app.services.judge.parser import parse_judge_json


def test_parses_strict_json() -> None:
    out = parse_judge_json('{"score": 4, "reason": "ok", "confidence": 0.9}')
    assert out == {"score": 4, "reason": "ok", "confidence": 0.9}


def test_parses_json_in_markdown_fence() -> None:
    raw = '```json\n{"score": 5, "reason": "great"}\n```'
    assert parse_judge_json(raw) == {"score": 5, "reason": "great"}


def test_parses_with_surrounding_text() -> None:
    raw = 'Here is my verdict:\n{"score": 2, "reason": "bad"}\nThanks!'
    assert parse_judge_json(raw) == {"score": 2, "reason": "bad"}


def test_invalid_json_returns_none() -> None:
    assert parse_judge_json("not json at all") is None
    assert parse_judge_json("") is None
    assert parse_judge_json(None) is None


def test_non_object_json_returns_none() -> None:
    assert parse_judge_json("[1, 2, 3]") is None
