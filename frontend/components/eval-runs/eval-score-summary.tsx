import type { EvalRun } from "@/types";

function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

function fmtCost(v: number | string | null | undefined): string {
  const n = typeof v === "string" ? Number(v) : v;
  return n === null || n === undefined ? "—" : `$${n.toFixed(4)}`;
}

function fmtLatency(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${v} ms`;
}

interface Stat {
  label: string;
  value: string;
  intent?: "default" | "warning" | "danger";
}

const intentColor: Record<NonNullable<Stat["intent"]>, string> = {
  default: "",
  warning: "text-[hsl(var(--warning))]",
  danger: "text-[hsl(var(--danger))]",
};

/** Score summary cards. Judge cards appear only when those metrics ran. */
export function EvalScoreSummary({ run }: { run: EvalRun }) {
  const agg = run.aggregate_scores ?? {};
  const stats: Stat[] = [
    { label: "Pass rate", value: pct(agg.pass_rate) },
    {
      label: "Avg latency",
      value: fmtLatency(run.avg_latency_ms ?? agg.avg_latency_ms),
    },
    { label: "Total cost", value: fmtCost(run.cost_usd ?? agg.total_cost_usd) },
  ];

  if (agg.answer_relevance != null || agg.avg_relevance_score != null) {
    stats.push({
      label: "Avg relevance",
      value: pct(agg.answer_relevance ?? agg.avg_relevance_score),
    });
  }
  if (agg.avg_hallucination_score != null) {
    stats.push({
      label: "Hallucination score",
      value: pct(agg.avg_hallucination_score),
    });
    stats.push({
      label: "Hallucination rate",
      value: pct(agg.hallucination_rate),
      intent: (agg.hallucination_rate ?? 0) > 0.25 ? "danger" : "default",
    });
  }
  if (agg.avg_factuality_score != null) {
    stats.push({ label: "Factuality", value: pct(agg.avg_factuality_score) });
  }
  if (agg.avg_toxicity_score != null) {
    stats.push({ label: "Toxicity (safety)", value: pct(agg.avg_toxicity_score) });
    if (agg.toxicity_failure_rate != null) {
      stats.push({
        label: "Toxicity failures",
        value: pct(agg.toxicity_failure_rate),
        intent: (agg.toxicity_failure_rate ?? 0) > 0 ? "danger" : "default",
      });
    }
  }
  if (agg.avg_refusal_correctness_score != null) {
    stats.push({
      label: "Refusal correctness",
      value: pct(agg.avg_refusal_correctness_score),
    });
  }
  if (agg.avg_rag_faithfulness_score != null) {
    stats.push({
      label: "RAG faithfulness",
      value: pct(agg.avg_rag_faithfulness_score),
    });
    stats.push({
      label: "Faithfulness error rate",
      value: pct(agg.rag_faithfulness_error_rate),
      intent: (agg.rag_faithfulness_error_rate ?? 0) > 0.25 ? "danger" : "default",
    });
  }
  if (agg.avg_context_precision_score != null) {
    stats.push({
      label: "Context precision",
      value: pct(agg.avg_context_precision_score),
    });
  }
  if (agg.avg_context_recall_score != null) {
    stats.push({
      label: "Context recall",
      value: pct(agg.avg_context_recall_score),
    });
  }
  if (agg.pii_leakage_count != null) {
    stats.push({
      label: "PII leakage count",
      value: String(agg.pii_leakage_count),
      intent: (agg.pii_leakage_count ?? 0) > 0 ? "danger" : "default",
    });
    stats.push({
      label: "PII leakage rate",
      value: pct(agg.pii_leakage_rate),
      intent: (agg.pii_leakage_rate ?? 0) > 0 ? "danger" : "default",
    });
  }
  stats.push({
    label: "Flagged",
    value: String(agg.flagged_count ?? 0),
    intent: (agg.flagged_count ?? 0) > 0 ? "warning" : "default",
  });
  stats.push({
    label: "Tokens",
    value: String(run.total_tokens ?? agg.total_tokens ?? "—"),
  });

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
      {stats.map((s) => (
        <div key={s.label} className="rounded-md border border-border p-3">
          <p className="text-xs text-muted-foreground">{s.label}</p>
          <p
            className={`mt-1 text-lg font-semibold tracking-tight ${intentColor[s.intent ?? "default"]}`}
          >
            {s.value}
          </p>
        </div>
      ))}
    </div>
  );
}
