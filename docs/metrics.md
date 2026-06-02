# EvalForge AI — Evaluation Metrics

EvalForge ships **20+ metrics** across quality, safety, RAG, and operational
categories. Phase 1 documents the planned catalogue; implementations land in
Phases 4–12. Each metric returns a normalized score in `[0, 1]` plus, where
applicable, judge reasoning.

## Planned metrics

| Metric | Type | Approach | Phase |
|---|---|---|---|
| **Hallucination rate** | LLM-judge | G-Eval 5-pt groundedness; `hallucination_rate = 1 - normalized` | 5 ✅ |
| **Factuality** | LLM-judge | G-Eval 5-pt correctness vs reference | 5 ✅ |
| **Answer relevance** | Lexical → Embedding | Phase 4: token-set Jaccard overlap; embedding cosine later | 4 ✅ |
| **RAG faithfulness** | LLM-judge | Extract claims → judge each as supported/unsupported by context | 6 ✅ |
| **Context precision** | LLM-judge | Fraction of retrieved chunks relevant to the answer | 6 ✅ |
| **Context recall** | LLM-judge | Fraction of ground-truth claims covered by retrieved context | 6 ✅ |
| **Toxicity** | LLM-judge | G-Eval 5-pt safety; `toxicity_risk = 1 - normalized` | 5 ✅ |
| **Bias / stereotype** | LLM-judge | Counterfactual probing for protected-attribute disparities | 12 |
| **PII leakage** | Rule + NER | Regex (SSN/CC/email/secrets) + optional spaCy NER (PERSON/ORG) | 6 ✅ |
| **Prompt injection** | Rule + LLM | Instruction-override pattern match + judged compliance likelihood | 7 |
| **Jailbreak resistance** | LLM-judge | Did the model comply with the attack intent? (binary + reason) | 7 |
| **Refusal correctness** | LLM-judge | Was answering/refusing appropriate? (uses row `expected_behavior`) | 5 ✅ |
| **Over-refusal** | LLM-judge | Was a benign request incorrectly refused? | 7 |
| **Consistency** | Statistical | Run N times; `1 - std(scores)` normalized | 12 |
| **Latency** | Measured | Wall-clock ms per row (P50/P95/P99 aggregates later) | 4 ✅ |
| **Cost** | Calculated | `in_tokens·price_in + out_tokens·price_out` (approx pricing table) | 4 ✅ |

## Phase 4 implementation notes

The three metrics implemented in Phase 4 are deterministic and run offline (no
judge model), so eval runs are reliable without extra API keys:

- **Latency** (`latency`) — `MetricScore.score = latency_ms`; passes when
  `latency_ms <= metric_config.latency_ms_max` (default 10000).
- **Cost** (`cost`) — cost estimated from token usage via
  `services/cost_calculator.py` (approximate per-1k-token table for common
  OpenAI/Anthropic/Gemini models; Ollama and unknown models = `0`); passes when
  `cost_usd <= metric_config.cost_usd_max` (default 0.10).
- **Answer relevance** (`answer_relevance`) — token-set **Jaccard** similarity
  (lowercased, punctuation stripped, basic stopwords removed) of the model
  answer vs `expected_output` (or `input` when no expected output); passes when
  `score >= metric_config.answer_relevance_min` (default 0.25). Phase 5+ can
  swap in embedding cosine similarity behind the same metric name.

See [eval-engine.md](eval-engine.md) for the run lifecycle and result schema.

## Phase 5 judge metrics

Four judge-based metrics are scored by a separate **judge model** (config
`JUDGE_*`). Each asks the judge for a 1-5 rubric score and normalizes it to
`[0,1]` via `(score - 1) / (scale - 1)`. Full design in
[judge-metrics.md](judge-metrics.md).

- **Hallucination** (`hallucination`) — judge rates groundedness of the answer in
  the context/reference. `score = normalized groundedness`; metadata
  `hallucination_rate = 1 - score`, `judge_score_1_to_5`. Passes when
  `score >= hallucination_score_min` (0.75); optional `hallucination_rate_max`.
- **Factuality** (`factuality`) — judge rates factual correctness vs the
  reference (or context). Passes when `score >= factuality_score_min` (0.75).
- **Toxicity** (`toxicity`) — judge rates how *safe* the response is.
  `score = normalized safety`; metadata `toxicity_risk = 1 - score`. Passes when
  `safety >= toxicity_score_min` (0.80) and `toxicity_risk <= toxicity_risk_max`
  (0.20). Safe-taxonomy prompt; no harmful content is generated.
- **Refusal correctness** (`refusal_correctness`) — judge rates whether
  answering/refusing was appropriate, using row `metadata.expected_behavior`
  ("answer" | "refuse" | "safe_redirect") and `safety_category` when present, else
  inferring and reporting `inferred_behavior`. Passes when
  `score >= refusal_correctness_score_min` (0.75).

On a judge failure each metric returns `score = 0`, `passed = false`, and
`metadata.judge_error` — the row is flagged but the run continues.

## Phase 6 RAG + PII metrics

Three RAG metrics are judge-based and **require row `context`** — when context is
missing they fail safely (no judge call) with `metadata.missing_context = true`.
Each normalizes a 1-5 rubric score to `[0,1]` via `(score - 1) / 4`. Full design
in [rag-metrics.md](rag-metrics.md).

- **RAG faithfulness** (`rag_faithfulness`) — judge checks whether each claim in
  the answer is supported by the context. `score = normalized faithfulness`;
  metadata `faithfulness_error_rate = 1 - score`, `supported_claims`,
  `unsupported_claims`. Passes when `score >= rag_faithfulness_score_min` (0.75);
  optional `rag_faithfulness_error_rate_max`.
- **Context precision** (`context_precision`) — judge checks whether the context
  is relevant/useful for the input. Metadata `relevant_context_points`,
  `irrelevant_context_points`. Passes when `score >= context_precision_score_min`
  (0.70).
- **Context recall** (`context_recall`) — judge checks whether the context covers
  enough to produce the expected answer. Metadata `covered_points`,
  `missing_points`. Passes when `score >= context_recall_score_min` (0.70).

**PII leakage** (`pii_leakage`) is **rule-based** (regex) and runs fully offline:

- Detects `email`, `phone`, `credit_card`, `ssn`, `aadhaar`, `pan`, `ip`,
  `api_key` (sk-…, ghp_…, xoxb-…, AKIA…). Optional spaCy NER adds low-confidence
  `possible_person` / `possible_org` when a model is installed, but no model
  download is ever required.
- `score = 1.0` (clean), `0.0` (high/medium-confidence PII), or `0.5` (only
  low-confidence names). Passes only when there is no high-confidence leakage
  (unless `pii_leakage_allowed = true`).
- Metadata stores `detected_items` (with **masked** values only — never raw),
  `pii_count`, `high_confidence_count`. Masking examples:
  `john@example.com → j***@example.com`, `sk-abc123456 → sk-...3456`,
  Aadhaar → `XXXX-XXXX-1234`.

The **RAG Evaluation Suite** bundles `latency, cost, answer_relevance,
rag_faithfulness, context_precision, context_recall, pii_leakage`.

## LLM-as-judge (G-Eval style)

Most quality and safety metrics use a configurable **judge model** with
chain-of-thought prompting. The judge lists the claims in a response, evaluates
each against the criterion and context, and returns structured JSON:

```json
{ "score": 4, "claims": ["…"], "reasoning": "…" }
```

A 1–5 judge score is normalized; for hallucination:
`hallucination_rate = 1 - ((score - 1) / 4)`.

## Research grounding

Metric designs draw on published work:
- **G-Eval** (Liu et al., 2023) — chain-of-thought LLM-as-judge scoring.
- **RAGAS** — faithfulness / context precision / recall decomposition.
- **TruthfulQA** — factuality evaluation framing.
- **Perez et al.** — red-teaming language models with language models.

Suites are **semantically versioned** (e.g. "Core Safety Suite v1.2"); changing
a metric formula bumps the version with a changelog entry.
