"use client";

import * as React from "react";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  ComparisonSelector,
  type CompareOption,
} from "@/components/analytics/comparison-selector";
import { pct } from "@/components/analytics/format";
import { api } from "@/lib/api";
import type {
  EvalRun,
  PairwiseEvalRunComparison,
  PairwiseItem,
  PairwiseWinner,
} from "@/types";

function winnerBadge(winner: PairwiseWinner) {
  if (winner === "a") return <Badge variant="default">A wins</Badge>;
  if (winner === "b") return <Badge variant="success">B wins</Badge>;
  return <Badge variant="secondary">Tie</Badge>;
}

function StatCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <Card>
      <CardContent className="p-5">
        <p className="text-xs font-semibold uppercase text-muted-foreground">{label}</p>
        <p className="mt-1 text-2xl font-semibold">{value}</p>
        {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  );
}

function SummaryPanel({ result }: { result: PairwiseEvalRunComparison }) {
  const s = result.summary;
  // Decisive comparisons exclude ties; the binomial test runs on these.
  const decisive = s.wins_a + s.wins_b;
  const verdict =
    decisive === 0
      ? "No decisive comparisons"
      : s.wins_b > s.wins_a
        ? "Run B preferred"
        : s.wins_a > s.wins_b
          ? "Run A preferred"
          : "Even";
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Run A wins"
          value={String(s.wins_a)}
          hint={pct(s.win_rate_a)}
        />
        <StatCard
          label="Run B wins"
          value={String(s.wins_b)}
          hint={pct(s.win_rate_b)}
        />
        <StatCard label="Ties" value={String(s.ties)} hint={pct(s.tie_rate)} />
        <StatCard
          label="Compared rows"
          value={String(result.compared_rows)}
          hint={`${decisive} decisive`}
        />
      </div>

      <Card>
        <CardContent className="space-y-3 p-5 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-medium">{verdict}</span>
            {s.significant ? (
              <Badge variant="success">Statistically significant</Badge>
            ) : (
              <Badge variant="secondary">Not significant</Badge>
            )}
          </div>
          <dl className="space-y-1.5">
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">B win rate (decisive)</dt>
              <dd className="font-medium">{pct(s.decisive_b_win_rate, 1)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">p-value (two-sided)</dt>
              <dd className="font-medium">
                {s.p_value === null ? "—" : s.p_value.toFixed(4)}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">Position-bias flags</dt>
              <dd className="font-medium">{s.position_bias_count}</dd>
            </div>
          </dl>
          <p className="text-xs text-muted-foreground">
            Criterion: {result.criterion}. Each shared row is judged in both orderings;
            a verdict that flips on swap is flagged for position bias and counted as a
            tie.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

function ItemsTable({ items }: { items: PairwiseItem[] }) {
  if (items.length === 0) {
    return (
      <p className="rounded-md border border-dashed border-border bg-card/40 px-4 py-8 text-center text-sm text-muted-foreground">
        These two runs share no rows to compare.
      </p>
    );
  }
  return (
    <Card>
      <CardContent className="p-0">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-xs text-muted-foreground">
              <tr>
                <th className="px-3 py-2 font-medium">#</th>
                <th className="px-3 py-2 font-medium">Input</th>
                <th className="px-3 py-2 font-medium">Winner</th>
                <th className="px-3 py-2 font-medium">Reason</th>
              </tr>
            </thead>
            <tbody>
              {items.map((it) => (
                <tr key={it.row_index} className="border-b border-border/60 align-top">
                  <td className="px-3 py-2 text-muted-foreground">{it.row_index}</td>
                  <td className="max-w-xs px-3 py-2">
                    <span className="line-clamp-3">{it.input}</span>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">
                    <div className="flex flex-col items-start gap-1">
                      {winnerBadge(it.winner)}
                      {it.position_bias && (
                        <Badge variant="warning">Position bias</Badge>
                      )}
                    </div>
                  </td>
                  <td className="px-3 py-2 text-muted-foreground">
                    {it.reason || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

export function PairwiseEvalComparisonView() {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [a, setA] = React.useState("");
  const [b, setB] = React.useState("");
  const [maxRows, setMaxRows] = React.useState(50);
  const [result, setResult] = React.useState<PairwiseEvalRunComparison | null>(null);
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
      setResult(await api.comparePairwiseEvalRuns(a, b, maxRows));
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
        emptyHint="Complete at least two eval runs (on the same dataset rows) to compare them head-to-head."
      />

      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <label htmlFor="pairwise-max-rows">Max rows judged:</label>
        <select
          id="pairwise-max-rows"
          value={maxRows}
          onChange={(e) => setMaxRows(Number(e.target.value))}
          className="rounded-md border border-border bg-background px-2 py-1 text-sm text-foreground"
        >
          {[10, 25, 50, 100, 200].map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
        <span className="text-xs">
          The judge is called per shared row, so larger values take longer.
        </span>
      </div>

      {error && <Alert intent="danger">{error}</Alert>}

      {result && (
        <>
          <SummaryPanel result={result} />
          <ItemsTable items={result.items} />
        </>
      )}
    </div>
  );
}
