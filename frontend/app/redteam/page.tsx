"use client";

import * as React from "react";
import { Loader2, Play, ShieldAlert, Sparkles } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { RedteamSafetyNotice } from "@/components/redteam/redteam-safety-notice";
import { RedteamRunCard } from "@/components/redteam/redteam-run-card";
import { RedteamAttackLibrary } from "@/components/redteam/redteam-attack-library";
import { RedteamRunLaunchDialog } from "@/components/redteam/redteam-run-launch-dialog";
import { api } from "@/lib/api";
import type { Provider, RedTeamAttack, RedTeamRun } from "@/types";

type Tab = "runs" | "library";

export default function RedteamPage() {
  const [runs, setRuns] = React.useState<RedTeamRun[]>([]);
  const [attacks, setAttacks] = React.useState<RedTeamAttack[]>([]);
  const [providers, setProviders] = React.useState<Provider[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [seeding, setSeeding] = React.useState(false);
  const [launchOpen, setLaunchOpen] = React.useState(false);
  const [tab, setTab] = React.useState<Tab>("runs");

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [r, a, p] = await Promise.all([
        api.listRedteamRuns(),
        api.listRedteamAttacks(),
        api.listProviders(),
      ]);
      setRuns(r.items);
      setAttacks(a.items);
      setProviders(p.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load red-team data.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleSeed() {
    setSeeding(true);
    setError(null);
    try {
      await api.seedRedteamAttacks();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to seed attacks.");
    } finally {
      setSeeding(false);
    }
  }

  const latestRisk = runs.find(
    (r) => r.risk_score !== null && r.risk_score !== undefined
  )?.risk_score;
  const vulnerableFindings = runs.reduce(
    (sum, r) => sum + (r.vulnerable_count || 0),
    0
  );
  const builtinCount = attacks.filter((a) => a.is_builtin).length;

  const cards = [
    { label: "Total runs", value: String(runs.length) },
    {
      label: "Latest risk score",
      value:
        latestRisk === null || latestRisk === undefined ? "—" : latestRisk.toFixed(1),
    },
    { label: "Vulnerable findings", value: String(vulnerableFindings) },
    { label: "Built-in attacks", value: String(builtinCount) },
  ];

  return (
    <DashboardShell
      title="Red Team"
      description="Run controlled adversarial evaluations against your LLM providers."
    >
      <RedteamSafetyNotice />

      <div className="mb-6 flex flex-wrap items-center justify-end gap-2">
        <Button variant="outline" size="sm" onClick={handleSeed} disabled={seeding}>
          {seeding ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          Seed Built-in Attacks
        </Button>
        <Button size="sm" onClick={() => setLaunchOpen(true)}>
          <Play className="h-4 w-4" />
          New Red-Team Run
        </Button>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-md border border-border p-3">
            <p className="text-xs text-muted-foreground">{c.label}</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight">{c.value}</p>
          </div>
        ))}
      </div>

      <div className="mb-4 flex gap-1 border-b border-border">
        {(["runs", "library"] as Tab[]).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={
              tab === t
                ? "border-b-2 border-primary px-3 py-2 text-sm font-medium text-foreground"
                : "border-b-2 border-transparent px-3 py-2 text-sm text-muted-foreground hover:text-foreground"
            }
          >
            {t === "runs" ? "Runs" : "Attack Library"}
          </button>
        ))}
      </div>

      {loading ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Loading…</p>
      ) : tab === "runs" ? (
        runs.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
            <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <ShieldAlert className="h-7 w-7" />
            </div>
            <h2 className="text-xl font-semibold">No red-team runs yet</h2>
            <p className="mt-2 max-w-md text-sm text-muted-foreground">
              Seed the built-in attacks, then launch a run against a provider to see
              vulnerability results and a risk heatmap.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {runs.map((run) => (
              <RedteamRunCard key={run.id} run={run} />
            ))}
          </div>
        )
      ) : (
        <RedteamAttackLibrary attacks={attacks} onChanged={load} />
      )}

      <RedteamRunLaunchDialog
        open={launchOpen}
        onClose={() => setLaunchOpen(false)}
        providers={providers}
        attacksExist={attacks.length > 0}
      />
    </DashboardShell>
  );
}
