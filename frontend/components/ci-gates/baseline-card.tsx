import { Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Baseline } from "@/types";

function pct(v: unknown): string {
  return typeof v === "number" ? `${Math.round(v * 100)}%` : "—";
}

export function BaselineCard({
  baseline,
  onDelete,
}: {
  baseline: Baseline;
  onDelete: (b: Baseline) => void;
}) {
  const pinned = (baseline.pinned_scores ?? {}) as Record<string, unknown>;
  const metrics = (pinned.metrics ?? {}) as Record<string, unknown>;
  const rows: [string, string][] = [
    ["Pass rate", pct(metrics.pass_rate)],
    ["Hallucination rate", pct(metrics.hallucination_rate)],
    ["RAG faithfulness", pct(metrics.avg_rag_faithfulness_score)],
    [
      "Avg latency",
      typeof metrics.avg_latency_ms === "number" ? `${metrics.avg_latency_ms} ms` : "—",
    ],
    [
      "Cost",
      typeof metrics.total_cost_usd === "number"
        ? `$${(metrics.total_cost_usd as number).toFixed(4)}`
        : "—",
    ],
  ];

  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate font-medium">{baseline.name}</p>
            <p className="text-xs text-muted-foreground">
              {new Date(baseline.created_at).toLocaleString()}
            </p>
          </div>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Delete baseline"
            onClick={() => onDelete(baseline)}
            className="h-7 w-7 text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>

        <dl className="mt-3 space-y-1 text-sm">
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
