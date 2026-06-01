"use client";

import * as React from "react";
import { PlayCircle, Plus, RefreshCw } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { EvalRunCard } from "@/components/eval-runs/eval-run-card";
import { EvalRunLaunchDialog } from "@/components/eval-runs/eval-run-launch-dialog";
import { api } from "@/lib/api";
import type { EvalRun } from "@/types";

const ACTIVE = new Set(["pending", "running"]);

export default function EvalRunsPage() {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [statusFilter, setStatusFilter] = React.useState("");
  const [launchOpen, setLaunchOpen] = React.useState(false);

  const load = React.useCallback(async () => {
    setError(null);
    try {
      const res = await api.listEvalRuns({ status: statusFilter || undefined });
      setRuns(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load runs.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  React.useEffect(() => {
    setLoading(true);
    void load();
  }, [load]);

  // Auto-refresh while any run is active.
  React.useEffect(() => {
    const hasActive = runs.some((r) => ACTIVE.has(r.status));
    if (!hasActive) return;
    const t = setInterval(() => void load(), 4000);
    return () => clearInterval(t);
  }, [runs, load]);

  async function handleCancel(run: EvalRun) {
    if (!window.confirm(`Cancel run “${run.name ?? run.id}”?`)) return;
    try {
      await api.cancelEvalRun(run.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to cancel run.");
    }
  }

  return (
    <DashboardShell
      title="Eval Runs"
      description="Benchmark a provider against a dataset using an eval suite, then inspect the scores."
    >
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-44"
        >
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="running">Running</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="cancelled">Cancelled</option>
        </Select>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Button size="sm" onClick={() => setLaunchOpen(true)}>
            <Plus className="h-4 w-4" />
            Launch Eval Run
          </Button>
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Card key={i} className="animate-pulse">
              <CardContent className="p-5">
                <div className="h-9 w-9 rounded-lg bg-secondary" />
                <div className="mt-4 h-2 w-full rounded bg-secondary" />
                <div className="mt-4 h-8 w-full rounded bg-secondary" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : runs.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
          <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <PlayCircle className="h-7 w-7" />
          </div>
          <h2 className="text-xl font-semibold">No eval runs yet</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Launch a run to benchmark a provider against a dataset. You&apos;ll need at
            least one provider, dataset, and eval suite.
          </p>
          <Button className="mt-6" onClick={() => setLaunchOpen(true)}>
            <Plus className="h-4 w-4" />
            Launch your first run
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {runs.map((run) => (
            <EvalRunCard key={run.id} run={run} onCancel={handleCancel} />
          ))}
        </div>
      )}

      <EvalRunLaunchDialog
        open={launchOpen}
        onClose={() => setLaunchOpen(false)}
        onLaunched={load}
      />
    </DashboardShell>
  );
}
