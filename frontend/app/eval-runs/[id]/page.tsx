"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Ban,
  ChevronLeft,
  ChevronRight,
  Download,
  Loader2,
  Search,
  ShieldAlert,
} from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { EvalRunStatusBadge } from "@/components/eval-runs/eval-run-status-badge";
import { EvalRunProgress } from "@/components/eval-runs/eval-run-progress";
import { EvalScoreSummary } from "@/components/eval-runs/eval-score-summary";
import { EvalResultsTable } from "@/components/eval-runs/eval-results-table";
import { api } from "@/lib/api";
import type { EvalResultsResponse, EvalRun } from "@/types";

const PAGE_SIZE = 25;
const ACTIVE = new Set(["pending", "running"]);

function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function EvalRunDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  const [run, setRun] = React.useState<EvalRun | null>(null);
  const [results, setResults] = React.useState<EvalResultsResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const [search, setSearch] = React.useState("");
  const [flaggedOnly, setFlaggedOnly] = React.useState("");
  const [offset, setOffset] = React.useState(0);

  const loadRun = React.useCallback(async () => {
    try {
      setRun(await api.getEvalRun(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load run.");
    }
  }, [id]);

  const loadResults = React.useCallback(async () => {
    try {
      setResults(
        await api.getEvalRunResults(id, {
          limit: PAGE_SIZE,
          offset,
          search: search || undefined,
          flagged: flaggedOnly === "flagged" ? true : undefined,
        })
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load results.");
    }
  }, [id, offset, search, flaggedOnly]);

  React.useEffect(() => {
    void loadRun();
  }, [loadRun]);

  React.useEffect(() => {
    void loadResults();
  }, [loadResults]);

  // Live updates while the run is active: prefer Server-Sent Events, fall back
  // to 3s polling if EventSource is unavailable or errors.
  React.useEffect(() => {
    if (!run || !ACTIVE.has(run.status)) return;

    if (typeof EventSource !== "undefined") {
      const es = new EventSource(api.evalRunStreamUrl(id));
      es.onmessage = (ev) => {
        try {
          setRun(JSON.parse(ev.data) as EvalRun);
          void loadResults();
        } catch {
          /* ignore malformed frame */
        }
      };
      es.onerror = () => {
        // Stream closed (run finished) or failed — refresh once and stop.
        es.close();
        void loadRun();
        void loadResults();
      };
      return () => es.close();
    }

    const t = setInterval(() => {
      void loadRun();
      void loadResults();
    }, 3000);
    return () => clearInterval(t);
  }, [run, id, loadRun, loadResults]);

  async function handleCancel() {
    if (!run) return;
    if (!window.confirm("Cancel this run?")) return;
    try {
      await api.cancelEvalRun(run.id);
      await loadRun();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to cancel run.");
    }
  }

  const total = results?.total ?? 0;
  const pageEnd = Math.min(offset + PAGE_SIZE, total);
  const isActive = run ? ACTIVE.has(run.status) : false;

  return (
    <DashboardShell
      title={run?.name ?? "Eval Run"}
      description="Live progress, aggregate scores, and per-row results."
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <Link href="/eval-runs">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to runs
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          {run && <EvalRunStatusBadge status={run.status} />}
          {run && (run.aggregate_scores?.flagged_count ?? 0) > 0 && (
            <Link href={`/eval-runs/${run.id}/failures`}>
              <Button variant="outline" size="sm">
                <ShieldAlert className="h-4 w-4" />
                Failure Explorer ({String(run.aggregate_scores?.flagged_count)})
              </Button>
            </Link>
          )}
          <a
            href={run ? api.exportEvalRunUrl(run.id) : "#"}
            target="_blank"
            rel="noreferrer"
          >
            <Button variant="outline" size="sm" disabled={!run}>
              <Download className="h-4 w-4" />
              Export JSON
            </Button>
          </a>
          {isActive && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleCancel}
              className="text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Ban className="h-4 w-4" />
              Cancel
            </Button>
          )}
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {run?.status === "failed" && run.aggregate_scores?.error && (
        <Alert intent="danger" title="Run failed" className="mb-6">
          {String(run.aggregate_scores.error)}
        </Alert>
      )}

      {run && (
        <Card className="mb-6">
          <CardContent className="space-y-4 p-5">
            <EvalRunProgress run={run} />
            <EvalScoreSummary run={run} />
            <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-muted-foreground">
              <span>Started: {fmtTime(run.started_at)}</span>
              <span>Completed: {fmtTime(run.completed_at)}</span>
              <span>Triggered by: {run.triggered_by}</span>
              {isActive && (
                <span className="flex items-center gap-1 text-primary">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  Auto-refreshing…
                </span>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => {
              setOffset(0);
              setSearch(e.target.value);
            }}
            placeholder="Search input or output…"
            className="pl-9"
          />
        </div>
        <Select
          value={flaggedOnly}
          onChange={(e) => {
            setOffset(0);
            setFlaggedOnly(e.target.value);
          }}
          className="w-44"
        >
          <option value="">All rows</option>
          <option value="flagged">Flagged only</option>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          <EvalResultsTable results={results?.items ?? []} />
        </CardContent>
      </Card>

      {results && total > 0 && (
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
    </DashboardShell>
  );
}
