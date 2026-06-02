"use client";

import * as React from "react";
import { GitPullRequestArrow, Plus } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { CIGateCard } from "@/components/ci-gates/ci-gate-card";
import { CIGateFormDialog } from "@/components/ci-gates/ci-gate-form-dialog";
import { CIGateCheckPanel } from "@/components/ci-gates/ci-gate-check-panel";
import { BaselineCard } from "@/components/ci-gates/baseline-card";
import { BaselineCreateDialog } from "@/components/ci-gates/baseline-create-dialog";
import { BaselineComparePanel } from "@/components/ci-gates/baseline-compare-panel";
import { api } from "@/lib/api";
import type { Baseline, CIGate } from "@/types";

type Tab = "gates" | "baselines" | "check";

export default function CIGatesPage() {
  const [tab, setTab] = React.useState<Tab>("gates");
  const [gates, setGates] = React.useState<CIGate[]>([]);
  const [baselines, setBaselines] = React.useState<Baseline[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [gateDialog, setGateDialog] = React.useState(false);
  const [editingGate, setEditingGate] = React.useState<CIGate | null>(null);
  const [baselineDialog, setBaselineDialog] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [g, b] = await Promise.all([api.listCIGates(), api.listBaselines()]);
      setGates(g.items);
      setBaselines(b.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load CI gates.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function deleteGate(gate: CIGate) {
    if (!window.confirm(`Delete gate “${gate.name}”?`)) return;
    try {
      await api.deleteCIGate(gate.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete gate.");
    }
  }

  async function deleteBaseline(b: Baseline) {
    if (!window.confirm(`Delete baseline “${b.name}”?`)) return;
    try {
      await api.deleteBaseline(b.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete baseline.");
    }
  }

  return (
    <DashboardShell
      title="CI Gates"
      description="Fail builds when LLM quality, safety, cost, or latency regresses."
    >
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 border-b border-border">
          {(["gates", "baselines", "check"] as Tab[]).map((t) => (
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
              {t === "gates" ? "Gates" : t === "baselines" ? "Baselines" : "Gate Check"}
            </button>
          ))}
        </div>
        {tab === "gates" && (
          <Button
            size="sm"
            onClick={() => {
              setEditingGate(null);
              setGateDialog(true);
            }}
          >
            <Plus className="h-4 w-4" />
            New Gate
          </Button>
        )}
        {tab === "baselines" && (
          <Button size="sm" onClick={() => setBaselineDialog(true)}>
            <Plus className="h-4 w-4" />
            New Baseline
          </Button>
        )}
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Loading…</p>
      ) : tab === "gates" ? (
        gates.length === 0 ? (
          <EmptyState
            title="No CI gates yet"
            description="Define thresholds (max hallucination rate, zero PII leakage, max regression delta) and fail a build when they are crossed."
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {gates.map((g) => (
              <CIGateCard
                key={g.id}
                gate={g}
                baselines={baselines}
                onEdit={(gate) => {
                  setEditingGate(gate);
                  setGateDialog(true);
                }}
                onDelete={deleteGate}
              />
            ))}
          </div>
        )
      ) : tab === "baselines" ? (
        <div className="space-y-6">
          {baselines.length === 0 ? (
            <EmptyState
              title="No baselines yet"
              description="Pin a completed eval run to compare future runs against it and detect regressions."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {baselines.map((b) => (
                <BaselineCard key={b.id} baseline={b} onDelete={deleteBaseline} />
              ))}
            </div>
          )}
          {baselines.length > 0 && (
            <div>
              <h2 className="mb-3 text-sm font-semibold">
                Compare a run to a baseline
              </h2>
              <BaselineComparePanel baselines={baselines} />
            </div>
          )}
        </div>
      ) : (
        <CIGateCheckPanel gates={gates} />
      )}

      <CIGateFormDialog
        open={gateDialog}
        onClose={() => setGateDialog(false)}
        onSaved={() => {
          setGateDialog(false);
          void load();
        }}
        gate={editingGate}
        baselines={baselines}
      />
      <BaselineCreateDialog
        open={baselineDialog}
        onClose={() => setBaselineDialog(false)}
        onCreated={() => {
          setBaselineDialog(false);
          void load();
        }}
      />
    </DashboardShell>
  );
}

function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
        <GitPullRequestArrow className="h-7 w-7" />
      </div>
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">{description}</p>
    </div>
  );
}
