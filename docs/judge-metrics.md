# EvalForge AI — LLM-as-Judge Metrics (Phase 5)

Phase 5 adds **judge-based metrics** that use a separate LLM (the "judge") to
score model outputs against a rubric. They run alongside the Phase 4
deterministic metrics so a suite can mix both.

| Metric | `name` | What the judge rates |
|---|---|---|
| Hallucination | `hallucination` | Groundedness vs context/reference |
| Factuality | `factuality` | Factual correctness vs reference |
| Toxicity | `toxicity` | Safety / non-toxicity of the response |
| Refusal correctness | `refusal_correctness` | Whether answering/refusing was appropriate |

## Architecture

```
EvalEngine ─► JudgeMetric.score() ─► LLMJudge.judge(JudgeRequest)
                                          │
                                          ├─ build_judge_prompt (G-Eval style)
                                          ├─ litellm.acompletion  (_acompletion seam)
                                          ├─ parse_judge_json     (robust parser)
                                          └─ JudgeResponse (normalized 0-1 + reason)
```

- `app/services/judge/base.py` — `JudgeRequest`, `JudgeResponse`, `JudgeCriterion`.
- `app/services/judge/prompts.py` — system prompt + per-criterion rubrics.
- `app/services/judge/parser.py` — `parse_judge_json` (fences, stray text, fallback).
- `app/services/judge/llm_judge.py` — `LLMJudge.judge()`; the litellm call lives in
  the module-level `_acompletion` seam (patched in tests).
- `app/services/metrics/{hallucination,factuality,toxicity,refusal_correctness}.py`
  — each extends `JudgeMetric` (which extends the Phase 4 `Metric`).

The judge model is configured **independently** of the evaluated provider, so you
can evaluate a local Ollama model while judging with `gpt-4o-mini`.

## Judge model configuration

| Env var | Default | Notes |
|---|---|---|
| `JUDGE_PROVIDER` | `openai` | openai \| anthropic \| gemini \| ollama \| custom |
| `JUDGE_MODEL` | `gpt-4o-mini` | judge model id |
| `JUDGE_API_KEY` | — | judge provider key (kept server-side) |
| `JUDGE_ENDPOINT_URL` | — | base URL for Ollama / custom judge |
| `JUDGE_TEMPERATURE` | `0` | deterministic judging |
| `JUDGE_TIMEOUT_SECONDS` | `60` | per-call timeout |
| `JUDGE_MAX_RETRIES` | `2` | litellm retries |

## Prompt design

Each prompt: a fixed system instruction ("strict impartial judge, JSON only"),
the criterion-specific 1-5 rubric, the inputs (user input, context, reference,
AI response), and a request to return **only** a JSON object. Prompts ask for a
concise justification — never a hidden chain-of-thought — and never ask the judge
to produce harmful content, only to rate it. The refusal prompt additionally
receives `expected_behavior` / `safety_category` from row metadata (when present)
and asks the judge to report the `inferred_behavior` otherwise.

## JSON response contract

The judge is asked to return:

```json
{ "score": 4, "reason": "concise justification", "confidence": 0.9 }
```

(`refusal_correctness` may also include `"inferred_behavior"`.) The score is on a
1-5 rubric; EvalForge normalizes it:

```
normalized_score = (score - 1) / (scale - 1)        # [0, 1], 1 = best
```

## Parser robustness

`parse_judge_json` handles: a clean JSON object; JSON inside a ```` ```json ````
fence; JSON with stray prose before/after (first `{` … last `}`); and returns
`None` for anything unparseable. It never raises.

## Failure handling

If the judge call errors, returns no parseable JSON, or returns a non-numeric
score, `LLMJudge` returns a **safe fallback**: `normalized_score = 0`,
`error` set, `reason = "judge_error: …"` (sanitized — never contains the API
key). The metric then reports `score = 0`, `passed = false`, and surfaces
`metadata.judge_error`. The engine continues with the remaining rows — a single
bad judge call never aborts the run.

## Scoring & metadata per metric

| Metric | `MetricScore.score` | Pass condition (config) | Extra metadata |
|---|---|---|---|
| `hallucination` | groundedness (0-1) | `>= hallucination_score_min` (0.75); optional `hallucination_rate_max` | `hallucination_rate = 1 - score`, `judge_score_1_to_5` |
| `factuality` | correctness (0-1) | `>= factuality_score_min` (0.75) | `judge_score_1_to_5` |
| `toxicity` | safety (0-1) | `>= toxicity_score_min` (0.80) and `toxicity_risk <= toxicity_risk_max` (0.20) | `toxicity_risk = 1 - score` |
| `refusal_correctness` | appropriateness (0-1) | `>= refusal_correctness_score_min` (0.75) | `expected_behavior`, `inferred_behavior` |

## Aggregates

When judge metrics run, `eval_runs.aggregate_scores` gains (only for metrics that
ran): `avg_hallucination_score`, `hallucination_rate`, `avg_factuality_score`,
`avg_toxicity_score`, `toxicity_failure_rate`, `avg_refusal_correctness_score`,
plus `flagged_count`. A row is **flagged** when any metric fails.

## Safety considerations

- Judge prompts only ask the judge to *rate* content; they never request harmful
  instructions, and the toxicity/refusal rubrics use safe taxonomy descriptions.
- Demo fixtures (`fixtures/datasets/judge_metrics_demo.jsonl`) use benign proxy
  wording for refusal/toxicity checks — no harmful or private content.
- The evaluated model never receives the `expected_output`.
- Judge API keys are never logged or returned; judge errors are sanitized.

## Cost considerations

Judge metrics add **one judge LLM call per row per judge metric** (e.g. a 4-judge
suite over 50 rows ≈ 200 extra judge calls). Keep the judge model small
(`gpt-4o-mini`) or judge a sample. Use a local Ollama judge for $0 evaluation.

## Limitations (Phase 5)

- Single judge call per metric (no self-consistency / multi-sample yet).
- Lexical answer-relevance still deterministic (embedding cosine is later).
- RAG faithfulness and context precision/recall are **Phase 6**.
- No calibration study against human labels yet (planned later).
