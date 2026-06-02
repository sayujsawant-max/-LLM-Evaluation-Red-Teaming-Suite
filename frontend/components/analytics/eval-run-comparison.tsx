"use client";

import * as React from "react";

import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import {
  ComparisonSelector,
  type CompareOption,
} from "@/components/analytics/comparison-selector";
import { ComparisonDeltaTable } from "@/components/analytics/comparison-delta-table";
import { money, ms, pct } from "@/components/analytics/format";
import { api } from "@/lib/api";
import type { EvalComparisonSummary, EvalRun, EvalRunComparison } from "@/types";

function SummaryCard({ s, tag }: { s: EvalComparisonSummary; tag: string }) {
  const rows: [string, string][] = [
    ["Provider", s.provider_name ?? "—"],
    ["Model", s.model ?? "—"],
    ["Dataset", s.dataset_name ?? "—"],
    ["Suite", s.suite_name ?? "—"],
    ["Status", s.status],
    ["Pass rate", pct(s.pass_rate)],
    ["Flagged", s.flagged_count === null ? "—" : String(s.flagged_count)],
    ["Avg latency", ms(s.avg_latency_ms)],
    ["Total cost", money(s.total_cost_usd)],
  ];
  return (
    <Card>
      <CardContent className="p-5">
        <p className="mb-3 text-xs font-semibold uppercase text-muted-foreground">
          Run {tag}
        </p>
        <p className="truncate font-medium">{s.name ?? s.run_id}</p>
        <dl className="mt-3 space-y-1.5 text-sm">
          {rows.map(([k, v]) => (
            <div key={k} className="flex justify-between gap-2">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="font-medium">{v}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

export function EvalRunComparisonView() {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [a, setA] = React.useState("");
  const [b, setB] = React.useState("");
  const [result, setResult] = React.useState<EvalRunComparison | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      try {
        const r = await api.listEvalRuns({ status: "completed" });
        setRuns(r.items);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load runs.");
      }
    })();
  }, []);

  const options: CompareOption[] = runs.map((r) => ({
    id: r.id,
    label: `${r.name ?? "Run"} · ${new Date(r.created_at).toLocaleDateString()}`,
  }));

  async function compare() {
    setLoading(true);
    setError(null);
    try {
      setResult(await api.compareEvalRuns(a, b));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to compare runs.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <ComparisonSelector
        options={options}
        valueA={a}
        valueB={b}
        onChangeA={setA}
        onChangeB={setB}
        onCompare={compare}
        loading={loading}
        emptyHint="Complete at least two eval runs to compare them."
      />

      {error && <Alert intent="danger">{error}</Alert>}

      {result && (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <SummaryCard s={result.run_a} tag="A" />
            <SummaryCard s={result.run_b} tag="B" />
          </div>
          <Card>
            <CardContent className="p-0">
              <ComparisonDeltaTable deltas={result.metric_deltas} />
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
