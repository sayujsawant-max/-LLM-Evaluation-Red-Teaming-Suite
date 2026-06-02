"use client";

import * as React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { FailureCard } from "@/components/eval-runs/failure-card";
import {
  FailureFilterBar,
  type FailureFilters,
} from "@/components/eval-runs/failure-filter-bar";
import { api } from "@/lib/api";
import type { EvalFailuresResponse } from "@/types";

const PAGE_SIZE = 25;

interface SummaryCard {
  label: string;
  value: number;
  intent?: "default" | "warning" | "danger";
}

const intentColor: Record<NonNullable<SummaryCard["intent"]>, string> = {
  default: "",
  warning: "text-[hsl(var(--warning))]",
  danger: "text-[hsl(var(--danger))]",
};

export function FailureExplorer({ runId }: { runId: string }) {
  const [data, setData] = React.useState<EvalFailuresResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [offset, setOffset] = React.useState(0);
  const [filters, setFilters] = React.useState<FailureFilters>({
    metric: "",
    severity: "",
    search: "",
  });

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(
        await api.getEvalRunFailures(runId, {
          limit: PAGE_SIZE,
          offset,
          metric: filters.metric || undefined,
          severity: filters.severity || undefined,
          search: filters.search || undefined,
        })
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load failures.");
    } finally {
      setLoading(false);
    }
  }, [runId, offset, filters]);

  React.useEffect(() => {
    void load();
  }, [load]);

  function updateFilters(next: Partial<FailureFilters>) {
    setOffset(0);
    setFilters((f) => ({ ...f, ...next }));
  }

  const summary = data?.summary;
  const cards: SummaryCard[] = [
    { label: "Flagged rows", value: summary?.total_flagged ?? 0 },
    {
      label: "Critical",
      value: summary?.critical ?? 0,
      intent: (summary?.critical ?? 0) > 0 ? "danger" : "default",
    },
    {
      label: "High",
      value: summary?.high ?? 0,
      intent: (summary?.high ?? 0) > 0 ? "warning" : "default",
    },
    {
      label: "PII failures",
      value: summary?.pii_failures ?? 0,
      intent: (summary?.pii_failures ?? 0) > 0 ? "danger" : "default",
    },
    {
      label: "RAG faithfulness failures",
      value: summary?.rag_faithfulness_failures ?? 0,
      intent: (summary?.rag_faithfulness_failures ?? 0) > 0 ? "warning" : "default",
    },
  ];

  const total = data?.total ?? 0;
  const pageEnd = Math.min(offset + PAGE_SIZE, total);

  return (
    <div>
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {cards.map((c) => (
          <div key={c.label} className="rounded-md border border-border p-3">
            <p className="text-xs text-muted-foreground">{c.label}</p>
            <p
              className={`mt-1 text-2xl font-semibold tracking-tight ${intentColor[c.intent ?? "default"]}`}
            >
              {c.value}
            </p>
          </div>
        ))}
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      <FailureFilterBar filters={filters} onChange={updateFilters} />

      <Card>
        <CardContent className="space-y-2 p-4">
          {loading ? (
            <p className="py-12 text-center text-sm text-muted-foreground">Loading…</p>
          ) : (data?.items.length ?? 0) === 0 ? (
            <p className="py-12 text-center text-sm text-muted-foreground">
              No failures match these filters. 🎉
            </p>
          ) : (
            data?.items.map((f) => <FailureCard key={f.result_id} failure={f} />)
          )}
        </CardContent>
      </Card>

      {total > 0 && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Showing {offset + 1}–{pageEnd} of {total}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            >
              <ChevronLeft className="h-4 w-4" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={pageEnd >= total}
              onClick={() => setOffset(offset + PAGE_SIZE)}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
