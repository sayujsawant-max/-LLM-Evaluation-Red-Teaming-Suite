import type { EvalRun } from "@/types";

function fmtRelevance(v: number | null | undefined): string {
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
}

export function EvalScoreSummary({ run }: { run: EvalRun }) {
  const agg = run.aggregate_scores ?? {};
  const stats: Stat[] = [
    { label: "Avg relevance", value: fmtRelevance(agg.answer_relevance) },
    {
      label: "Avg latency",
      value: fmtLatency(run.avg_latency_ms ?? agg.avg_latency_ms),
    },
    { label: "Total cost", value: fmtCost(run.cost_usd ?? agg.total_cost_usd) },
    {
      label: "Pass rate",
      value:
        agg.pass_rate === undefined
          ? "—"
          : `${Math.round((agg.pass_rate ?? 0) * 100)}%`,
    },
    { label: "Tokens", value: String(run.total_tokens ?? agg.total_tokens ?? "—") },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
      {stats.map((s) => (
        <div key={s.label} className="rounded-md border border-border p-3">
          <p className="text-xs text-muted-foreground">{s.label}</p>
          <p className="mt-1 text-lg font-semibold tracking-tight">{s.value}</p>
        </div>
      ))}
    </div>
  );
}
