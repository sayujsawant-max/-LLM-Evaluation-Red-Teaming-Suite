import { ArrowDown, ArrowUp, Minus } from "lucide-react";

import { cn } from "@/lib/utils";
import type { ComparisonMetricDelta } from "@/types";

const PCT_METRICS = new Set([
  "pass_rate",
  "avg_relevance_score",
  "avg_hallucination_score",
  "hallucination_rate",
  "avg_factuality_score",
  "avg_toxicity_score",
  "avg_rag_faithfulness_score",
  "avg_context_precision_score",
  "avg_context_recall_score",
  "pii_leakage_rate",
  "vulnerability_rate",
]);
const MS_METRICS = new Set(["avg_latency_ms"]);
const MONEY_METRICS = new Set(["total_cost_usd"]);

const LABELS: Record<string, string> = {
  pass_rate: "Pass rate",
  avg_relevance_score: "Answer relevance",
  avg_hallucination_score: "Groundedness",
  hallucination_rate: "Hallucination rate",
  avg_factuality_score: "Factuality",
  avg_toxicity_score: "Safety (toxicity)",
  avg_rag_faithfulness_score: "RAG faithfulness",
  avg_context_precision_score: "Context precision",
  avg_context_recall_score: "Context recall",
  pii_leakage_rate: "PII leakage rate",
  avg_latency_ms: "Avg latency",
  total_cost_usd: "Total cost",
  failed_rows: "Failed rows",
  flagged_count: "Flagged",
  risk_score: "Risk score",
  vulnerability_rate: "Vulnerability rate",
  vulnerable_count: "Vulnerable",
  resistant_count: "Resistant",
};

function fmt(metric: string, v: number | null): string {
  if (v === null || v === undefined) return "—";
  if (PCT_METRICS.has(metric)) return `${Math.round(v * 100)}%`;
  if (MS_METRICS.has(metric)) return `${Math.round(v)} ms`;
  if (MONEY_METRICS.has(metric)) return `$${v.toFixed(4)}`;
  if (metric === "risk_score") return v.toFixed(0);
  return Number.isInteger(v) ? String(v) : v.toFixed(2);
}

function label(metric: string): string {
  return LABELS[metric] ?? metric;
}

export function ComparisonDeltaTable({ deltas }: { deltas: ComparisonMetricDelta[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-3 font-medium">Metric</th>
            <th className="px-3 py-3 font-medium">Direction</th>
            <th className="px-3 py-3 font-medium">Run A</th>
            <th className="px-3 py-3 font-medium">Run B</th>
            <th className="px-3 py-3 font-medium">Δ</th>
            <th className="px-3 py-3 font-medium">Winner</th>
          </tr>
        </thead>
        <tbody>
          {deltas.map((d) => {
            const Icon =
              d.delta === null || d.delta === 0
                ? Minus
                : d.delta > 0
                  ? ArrowUp
                  : ArrowDown;
            return (
              <tr key={d.metric_name} className="border-b border-border">
                <td className="px-3 py-3 font-medium">{label(d.metric_name)}</td>
                <td className="px-3 py-3 text-xs text-muted-foreground">
                  {d.direction === "higher_is_better"
                    ? "higher better"
                    : "lower better"}
                </td>
                <td
                  className={cn(
                    "px-3 py-3",
                    d.better_run === "a" && "font-semibold text-[hsl(var(--success))]"
                  )}
                >
                  {fmt(d.metric_name, d.run_a_value)}
                </td>
                <td
                  className={cn(
                    "px-3 py-3",
                    d.better_run === "b" && "font-semibold text-[hsl(var(--success))]"
                  )}
                >
                  {fmt(d.metric_name, d.run_b_value)}
                </td>
                <td className="px-3 py-3">
                  <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                    <Icon className="h-3 w-3" />
                    {d.delta_percent === null ? "—" : `${d.delta_percent.toFixed(1)}%`}
                  </span>
                </td>
                <td className="px-3 py-3">
                  {d.better_run === "a" ? (
                    <span className="text-xs font-medium text-[hsl(var(--success))]">
                      Run A
                    </span>
                  ) : d.better_run === "b" ? (
                    <span className="text-xs font-medium text-[hsl(var(--success))]">
                      Run B
                    </span>
                  ) : (
                    <span className="text-xs text-muted-foreground">
                      {d.better_run}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
