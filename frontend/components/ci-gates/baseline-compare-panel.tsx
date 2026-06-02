"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Baseline, BaselineCompareResponse, EvalRun } from "@/types";

function fmt(v: number | null): string {
  if (v === null || v === undefined) return "—";
  return Number.isInteger(v) ? String(v) : v.toFixed(3);
}

export function BaselineComparePanel({ baselines }: { baselines: Baseline[] }) {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [baselineId, setBaselineId] = React.useState("");
  const [runId, setRunId] = React.useState("");
  const [result, setResult] = React.useState<BaselineCompareResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      try {
        const r = await api.listEvalRuns({ status: "completed" });
        setRuns(r.items);
      } catch {
        /* ignore */
      }
    })();
  }, []);

  async function compare() {
    if (!baselineId || !runId) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await api.compareBaseline(baselineId, runId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to compare.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        <div className="space-y-1.5">
          <Label>Baseline</Label>
          <Select value={baselineId} onChange={(e) => setBaselineId(e.target.value)}>
            <option value="">Select baseline…</option>
            {baselines.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="space-y-1.5">
          <Label>Eval run</Label>
          <Select value={runId} onChange={(e) => setRunId(e.target.value)}>
            <option value="">Select run…</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {(r.name ?? "Run") +
                  " · " +
                  new Date(r.created_at).toLocaleDateString()}
              </option>
            ))}
          </Select>
        </div>
        <Button onClick={compare} disabled={!baselineId || !runId || loading}>
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Compare
        </Button>
      </div>

      {error && <Alert intent="danger">{error}</Alert>}

      {result && (
        <Card>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 font-medium">Metric</th>
                    <th className="px-3 py-2 font-medium">Baseline</th>
                    <th className="px-3 py-2 font-medium">Run</th>
                    <th className="px-3 py-2 font-medium">Δ</th>
                    <th className="px-3 py-2 font-medium">Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {result.metric_deltas.map((d) => (
                    <tr key={d.metric} className="border-b border-border/60">
                      <td className="px-3 py-2 font-medium">{d.metric}</td>
                      <td className="px-3 py-2">{fmt(d.baseline_value)}</td>
                      <td className="px-3 py-2">{fmt(d.run_value)}</td>
                      <td className="px-3 py-2 text-muted-foreground">
                        {fmt(d.delta)}
                      </td>
                      <td className="px-3 py-2">
                        {d.regressed ? (
                          <span className="text-xs font-medium text-[hsl(var(--danger))]">
                            regressed
                          </span>
                        ) : d.better === "run" ? (
                          <span className="text-xs font-medium text-[hsl(var(--success))]">
                            improved
                          </span>
                        ) : (
                          <span className="text-xs text-muted-foreground">
                            {d.better}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
