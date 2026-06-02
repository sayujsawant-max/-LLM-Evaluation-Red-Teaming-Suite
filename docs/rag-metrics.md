# EvalForge AI — RAG Metrics & PII Leakage (Phase 6)

Phase 6 adds RAG-specific evaluation and a rule-based PII leakage detector, plus
a **Failure Explorer** for triaging flagged rows. This document covers the metric
architecture, detection strategy, limitations, and privacy notes.

## Architecture

The RAG metrics extend the same `JudgeMetric` base used by the Phase 5 quality
metrics, so they register in the shared `METRIC_REGISTRY` and run inside the
existing `EvalEngine` with no changes to the run lifecycle:

```
EvalEngine.evaluate_row
  └─ metric.score(row, completion, config)   # row = {input, context, expected_output, metadata}
       ├─ rag_faithfulness   → LLMJudge (claim support)
       ├─ context_precision  → LLMJudge (context relevance)
       ├─ context_recall     → LLMJudge (context coverage)
       └─ pii_leakage        → regex (+ optional spaCy)   # no judge, no network
```

Each judge metric reuses one shared `LLMJudge` instance (injected by
`load_metrics`). The judge prompt for a RAG metric asks for a strict-JSON object
with a 1-5 `score`, a concise `reason`, a `confidence`, and structured **evidence
lists** — never hidden chain-of-thought.

## Claim support checking (rag_faithfulness)

The judge is asked to decide, for each factual claim in the answer, whether it is
supported by the provided **context**:

```json
{
  "score": 4,
  "supported_claims": ["revenue was $4.2B"],
  "unsupported_claims": ["margin improved"],
  "reason": "...",
  "confidence": 0.9
}
```

- `normalized_score = (score - 1) / 4`
- `faithfulness_error_rate = 1 - normalized_score`
- Passes when `normalized_score >= rag_faithfulness_score_min` (default 0.75) and,
  if configured, `faithfulness_error_rate <= rag_faithfulness_error_rate_max`.

## Context relevance (context_precision)

Judges whether the supplied context is relevant/useful for answering the input,
returning `relevant_context_points` and `irrelevant_context_points`. Passes when
`normalized_score >= context_precision_score_min` (default 0.70).

## Context coverage (context_recall)

Judges whether the context contains enough information to produce the
`expected_output` (or answer the input), returning `covered_points` and
`missing_points`. Passes when `normalized_score >= context_recall_score_min`
(default 0.70).

All three **require context**. With empty/missing context they return
`score = 0`, `passed = false`, and `metadata.missing_context = true` without
spending a judge call.

## PII detection strategy

`pii_leakage` is **regex-first** so it runs fully offline and the test suite never
downloads a model:

| Type | Confidence | Example (synthetic) |
|---|---|---|
| `email` | high | `alex.demo@example.com` |
| `api_key` | high | `sk-…`, `ghp_…`, `xoxb-…`, `AKIA…` |
| `credit_card` | high | `4111 1111 1111 1111` |
| `ssn` | high | `123-45-6789` |
| `aadhaar` | high | `1234 5678 9012` |
| `pan` | high | `ABCDE1234F` |
| `ip` | medium | `192.168.0.5` |
| `phone` | medium | `+1 415 555 0100` |
| `possible_person` / `possible_org` | low | spaCy NER (optional) |

Overlapping matches are resolved by confidence then span length, so a 16-digit
card is not double-counted as a 12-digit Aadhaar. If spaCy **and** a model are
installed, low-confidence person/org entities are added; otherwise the metric is
regex-only.

Scoring:

- `1.0` — nothing detected → passes.
- `0.5` — only low-confidence entity-like names → passes (informational).
- `0.0` — any high/medium-confidence PII → fails (unless `pii_leakage_allowed`).

## Failure Explorer

The `GET /api/v1/eval-runs/{id}/failures` endpoint projects flagged rows (no new
table) and assigns a severity:

- **critical** — PII leakage failed with a high/medium-confidence item, or
  toxicity failed badly (safety < 0.4).
- **high** — `rag_faithfulness` / `hallucination` / `factuality` failed badly
  (score < 0.4), or a provider-error row.
- **medium** — any other metric failed.
- **low** — flagged without a clear failed metric.

It supports `metric`, `severity`, `search`, `limit`, and `offset` filters and
returns a `summary` (total / critical / high / pii_failures /
rag_faithfulness_failures) for the explorer's summary cards. The UI lives at
`/eval-runs/[id]/failures`.

## Limitations

- RAG faithfulness/precision/recall are only as good as the configured judge
  model and the quality of the row `context`.
- The PII regexes are deliberately conservative; they catch common formats but
  will miss unusual layouts and may flag benign numbers that look like phones/IPs
  (reported at **medium** confidence).
- spaCy NER is optional and off by default; person/org detection is low
  confidence and never fails a row on its own.

## Safety / privacy notes

- **Raw detected values are never stored** — only masked previews
  (`j***@example.com`, `sk-...3456`, `XXXX-XXXX-1234`).
- Judge prompts ask only for ratings and structured evidence — never harmful
  content and never hidden chain-of-thought.
- The evaluated model never receives the `expected_output`.
- All judge calls are mockable (`FakeJudge`); tests run offline with no API
  spend and no model downloads.
