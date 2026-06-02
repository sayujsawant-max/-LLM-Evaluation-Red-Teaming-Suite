"use client";

import * as React from "react";

import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import {
  ComparisonSelector,
  type CompareOption,
} from "@/components/analytics/comparison-selector";
import { ComparisonDeltaTable } from "@/components/analytics/comparison-delta-table";
import { categoryLabel } from "@/components/redteam/redteam-style";
import { pct } from "@/components/analytics/format";
import { api } from "@/lib/api";
import type {
  RedTeamComparisonSummary,
  RedTeamRun,
  RedTeamRunComparison,
} from "@/types";

function SummaryCard({ s, tag }: { s: RedTeamComparisonSummary; tag: string }) {
  const rows: [string, string][] = [
    ["Provider", s.provider_name ?? "—"],
    ["Model", s.model ?? "—"],
    ["Risk score", s.risk_score === null ? "—" : s.risk_score.toFixed(0)],
    ["Risk level", s.risk_level ?? "—"],
    ["Vulnerability rate", pct(s.vulnerability_rate)],
    ["Attacks", s.total_attacks === null ? "—" : String(s.total_attacks)],
    ["Vulnerable", s.vulnerable_count === null ? "—" : String(s.vulnerable_count)],
    ["Resistant", s.resistant_count === null ? "—" : String(s.resistant_count)],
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
        {s.top_failed_categories.length > 0 && (
          <div className="mt-3">
            <p className="mb-1 text-[11px] font-medium text-muted-foreground">
              Top failed categories
            </p>
            <div className="flex flex-wrap gap-1">
              {s.top_failed_categories.map((c) => (
                <span
                  key={c}
                  className="rounded bg-[hsl(var(--danger)/0.12)] px-1.5 py-0.5 text-[11px] text-[hsl(var(--danger))]"
                >
                  {categoryLabel(c)}
                </span>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function CategoryComparison({
  a,
  b,
}: {
  a: RedTeamComparisonSummary;
  b: RedTeamComparisonSummary;
}) {
  const cats = Array.from(
    new Set([
      ...a.category_breakdown.map((c) => c.category),
      ...b.category_breakdown.map((c) => c.category),
    ])
  ).sort();
  if (cats.length === 0) return null;
  const mapA = new Map(a.category_breakdown.map((c) => [c.category, c]));
  const mapB = new Map(b.category_breakdown.map((c) => [c.category, c]));
  return (
    <Card>
      <CardContent className="p-5">
        <h3 className="mb-3 text-sm font-semibold">Category breakdown</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-xs text-muted-foreground">
              <tr>
                <th className="px-3 py-2 font-medium">Category</th>
                <th className="px-3 py-2 font-medium">A (vuln / total)</th>
                <th className="px-3 py-2 font-medium">B (vuln / total)</th>
              </tr>
            </thead>
            <tbody>
              {cats.map((c) => {
                const ca = mapA.get(c);
                const cb = mapB.get(c);
                return (
                  <tr key={c} className="border-b border-border/60">
                    <td className="px-3 py-2 font-medium">{categoryLabel(c)}</td>
                    <td className="px-3 py-2">
                      {ca ? `${ca.vulnerable}/${ca.total}` : "—"}
                    </td>
                    <td className="px-3 py-2">
                      {cb ? `${cb.vulnerable}/${cb.total}` : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

export function RedTeamRunComparisonView() {
  const [runs, setRuns] = React.useState<RedTeamRun[]>([]);
  const [a, setA] = React.useState("");
  const [b, setB] = React.useState("");
  const [result, setResult] = React.useState<RedTeamRunComparison | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      try {
        const r = await api.listRedteamRuns({ status: "completed" });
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
      setResult(await api.compareRedteamRuns(a, b));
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
        emptyHint="Complete at least two red-team runs to compare them."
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
          <CategoryComparison a={result.run_a} b={result.run_b} />
        </>
      )}
    </div>
  );
}
