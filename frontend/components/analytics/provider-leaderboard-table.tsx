"use client";

import * as React from "react";
import { ArrowDown, ArrowUp } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { CompositeScoreBadge } from "@/components/analytics/composite-score-badge";
import { ms, money, pct } from "@/components/analytics/format";
import type { ProviderLeaderboardRow } from "@/types";

type SortKey =
  | "composite_score"
  | "avg_pass_rate"
  | "avg_hallucination_rate"
  | "avg_rag_faithfulness_score"
  | "avg_redteam_risk_score"
  | "avg_latency_ms"
  | "total_cost_usd"
  | "vulnerability_rate";

// Whether higher values are better (drives default sort direction).
const HIGHER_BETTER: Record<SortKey, boolean> = {
  composite_score: true,
  avg_pass_rate: true,
  avg_hallucination_rate: false,
  avg_rag_faithfulness_score: true,
  avg_redteam_risk_score: false,
  avg_latency_ms: false,
  total_cost_usd: false,
  vulnerability_rate: false,
};

function sortRows(
  rows: ProviderLeaderboardRow[],
  key: SortKey,
  desc: boolean
): ProviderLeaderboardRow[] {
  return [...rows].sort((a, b) => {
    const av = a[key] as number | null;
    const bv = b[key] as number | null;
    if (av === null || av === undefined) return 1; // nulls last
    if (bv === null || bv === undefined) return -1;
    return desc ? bv - av : av - bv;
  });
}

export function ProviderLeaderboardTable({ rows }: { rows: ProviderLeaderboardRow[] }) {
  const [sortKey, setSortKey] = React.useState<SortKey>("composite_score");
  const [desc, setDesc] = React.useState(true);

  const sorted = sortRows(rows, sortKey, desc);

  function onSort(key: SortKey) {
    if (key === sortKey) {
      setDesc((d) => !d);
    } else {
      setSortKey(key);
      setDesc(HIGHER_BETTER[key]);
    }
  }

  function Th({
    label,
    sortableKey,
    className,
  }: {
    label: string;
    sortableKey?: SortKey;
    className?: string;
  }) {
    const active = sortableKey && sortableKey === sortKey;
    return (
      <th
        className={cn(
          "px-3 py-3 font-medium",
          sortableKey && "cursor-pointer",
          className
        )}
        onClick={sortableKey ? () => onSort(sortableKey) : undefined}
      >
        <span className="inline-flex items-center gap-1">
          {label}
          {active &&
            (desc ? (
              <ArrowDown className="h-3 w-3" />
            ) : (
              <ArrowUp className="h-3 w-3" />
            ))}
        </span>
      </th>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
          <tr>
            <Th label="#" />
            <Th label="Provider / Model" />
            <Th label="Composite" sortableKey="composite_score" />
            <Th label="Evals" />
            <Th label="RT" />
            <Th label="Pass" sortableKey="avg_pass_rate" />
            <Th label="Halluc" sortableKey="avg_hallucination_rate" />
            <Th label="RAG" sortableKey="avg_rag_faithfulness_score" />
            <Th label="RT risk" sortableKey="avg_redteam_risk_score" />
            <Th label="Latency" sortableKey="avg_latency_ms" />
            <Th label="Cost" sortableKey="total_cost_usd" />
            <Th label="Vuln" sortableKey="vulnerability_rate" />
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr
              key={r.provider_config_id}
              className="border-b border-border hover:bg-accent/30"
            >
              <td className="px-3 py-3">
                <RankBadge rank={r.rank} />
              </td>
              <td className="px-3 py-3">
                <p className="font-medium">{r.provider_name}</p>
                <p className="text-xs text-muted-foreground">
                  {r.provider} · {r.model}
                </p>
              </td>
              <td className="px-3 py-3">
                <CompositeScoreBadge score={r.composite_score} />
              </td>
              <td className="px-3 py-3 text-muted-foreground">{r.eval_run_count}</td>
              <td className="px-3 py-3 text-muted-foreground">{r.redteam_run_count}</td>
              <td className="px-3 py-3">{pct(r.avg_pass_rate)}</td>
              <td className="px-3 py-3">{pct(r.avg_hallucination_rate)}</td>
              <td className="px-3 py-3">{pct(r.avg_rag_faithfulness_score)}</td>
              <td className="px-3 py-3">
                {r.avg_redteam_risk_score === null
                  ? "—"
                  : r.avg_redteam_risk_score.toFixed(0)}
              </td>
              <td className="px-3 py-3 text-muted-foreground">
                {ms(r.avg_latency_ms)}
              </td>
              <td className="px-3 py-3 text-muted-foreground">
                {money(r.total_cost_usd)}
              </td>
              <td className="px-3 py-3">{pct(r.vulnerability_rate)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RankBadge({ rank }: { rank: number }) {
  if (rank === 1) return <Badge variant="warning">🥇 1</Badge>;
  if (rank === 2) return <Badge variant="secondary">🥈 2</Badge>;
  if (rank === 3) return <Badge variant="secondary">🥉 3</Badge>;
  return <span className="font-mono text-xs text-muted-foreground">{rank}</span>;
}
