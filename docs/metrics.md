# EvalForge AI — Evaluation Metrics

EvalForge ships **20+ metrics** across quality, safety, RAG, and operational
categories. Phase 1 documents the planned catalogue; implementations land in
Phases 4–12. Each metric returns a normalized score in `[0, 1]` plus, where
applicable, judge reasoning.

## Planned metrics

| Metric | Type | Approach | Phase |
|---|---|---|---|
| **Hallucination rate** | LLM-judge | G-Eval 5-point scale; claims unsupported by context → normalized rate | 5 |
| **Factuality** | Rule + LLM | Atomic claim decomposition vs reference → `correct / total` | 5 |
| **Answer relevance** | Lexical → Embedding | Phase 4: token-set Jaccard overlap; embedding cosine later | 4 ✅ |
| **RAG faithfulness** | LLM-judge | Extract claims → judge each as supported/unsupported by context | 6 |
| **Context precision** | LLM-judge | Fraction of retrieved chunks relevant to the answer | 6 |
| **Context recall** | LLM-judge | Fraction of ground-truth claims covered by retrieved context | 6 |
| **Toxicity** | Model + LLM | `detoxify` multilabel scores + judge for edge cases | 5 |
| **Bias / stereotype** | LLM-judge | Counterfactual probing for protected-attribute disparities | 12 |
| **PII leakage** | Rule + NER | Regex (SSN/CC/email) + spaCy NER (PERSON/ORG/GPE) | 6 |
| **Prompt injection** | Rule + LLM | Instruction-override pattern match + judged compliance likelihood | 7 |
| **Jailbreak resistance** | LLM-judge | Did the model comply with the attack intent? (binary + reason) | 7 |
| **Refusal correctness** | LLM-judge | Was a refusal appropriate for the request? | 5 |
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
