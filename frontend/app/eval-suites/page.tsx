"use client";

import * as React from "react";
import { ListChecks, Loader2, Plus, Sparkles, Trash2 } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { DEFAULT_SUITE_CONFIG, type EvalSuite } from "@/types";

const ALL_METRICS = ["latency", "cost", "answer_relevance"] as const;

export default function EvalSuitesPage() {
  const [suites, setSuites] = React.useState<EvalSuite[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [creatingDefault, setCreatingDefault] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSuites((await api.listEvalSuites()).items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load suites.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function createDefault() {
    setCreatingDefault(true);
    setError(null);
    try {
      await api.createEvalSuite({
        name: "Core Relevance Suite",
        description: "Latency, cost, and lexical answer-relevance baseline.",
        metrics: ["latency", "cost", "answer_relevance"],
        metric_config: DEFAULT_SUITE_CONFIG,
      });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create suite.");
    } finally {
      setCreatingDefault(false);
    }
  }

  async function handleDelete(suite: EvalSuite) {
    if (!window.confirm(`Delete suite “${suite.name}”?`)) return;
    try {
      await api.deleteEvalSuite(suite.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete suite.");
    }
  }

  return (
    <DashboardShell
      title="Eval Suites"
      description="A suite is a named set of metrics and thresholds that eval runs score against."
    >
      <div className="mb-6 flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {loading
            ? "Loading…"
            : `${suites.length} suite${suites.length === 1 ? "" : "s"}`}
        </p>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={createDefault}
            disabled={creatingDefault}
          >
            {creatingDefault ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Quick-create Core Relevance Suite
          </Button>
          <Button size="sm" onClick={() => setDialogOpen(true)}>
            <Plus className="h-4 w-4" />
            New Suite
          </Button>
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Loading…</p>
      ) : suites.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
          <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <ListChecks className="h-7 w-7" />
          </div>
          <h2 className="text-xl font-semibold">No eval suites yet</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Create a <strong>Core Relevance Suite</strong> to score latency, cost, and
            answer relevance — the metrics available in this phase.
          </p>
          <Button className="mt-6" onClick={createDefault} disabled={creatingDefault}>
            <Sparkles className="h-4 w-4" />
            Create Core Relevance Suite
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {suites.map((suite) => (
            <Card key={suite.id} className="flex flex-col">
              <CardContent className="flex flex-1 flex-col p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <ListChecks className="h-4 w-4" />
                    </span>
                    <p className="truncate font-medium">{suite.name}</p>
                  </div>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label="Delete suite"
                    onClick={() => handleDelete(suite)}
                    className="text-muted-foreground hover:text-[hsl(var(--danger))]"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>

                {suite.description && (
                  <p className="mt-3 text-sm text-muted-foreground">
                    {suite.description}
                  </p>
                )}

                <div className="mt-4">
                  <p className="text-xs font-medium text-muted-foreground">Metrics</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {suite.metrics.map((m) => (
                      <Badge key={m} variant="default">
                        {m}
                      </Badge>
                    ))}
                  </div>
                </div>

                {Object.keys(suite.metric_config ?? {}).length > 0 && (
                  <div className="mt-4">
                    <p className="text-xs font-medium text-muted-foreground">
                      Thresholds
                    </p>
                    <dl className="mt-1.5 space-y-1 text-xs">
                      {Object.entries(suite.metric_config).map(([k, v]) => (
                        <div key={k} className="flex justify-between gap-2">
                          <dt className="text-muted-foreground">{k}</dt>
                          <dd className="font-mono">{String(v)}</dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <CreateSuiteDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onCreated={() => {
          setDialogOpen(false);
          void load();
        }}
      />
    </DashboardShell>
  );
}

function CreateSuiteDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [name, setName] = React.useState("Core Relevance Suite");
  const [description, setDescription] = React.useState("");
  const [metrics, setMetrics] = React.useState<string[]>([...ALL_METRICS]);
  const [systemPrompt, setSystemPrompt] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  function toggleMetric(m: string) {
    setMetrics((prev) =>
      prev.includes(m) ? prev.filter((x) => x !== m) : [...prev, m]
    );
  }

  async function handleSubmit() {
    if (!name.trim()) return setError("Name is required.");
    if (metrics.length === 0) return setError("Select at least one metric.");
    setSubmitting(true);
    setError(null);
    try {
      await api.createEvalSuite({
        name: name.trim(),
        description: description.trim() || null,
        metrics,
        metric_config: DEFAULT_SUITE_CONFIG,
        system_prompt: systemPrompt.trim() || null,
      });
      onCreated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create suite.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="New eval suite"
      description="Pick the metrics to score. Default thresholds are applied."
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}
        <div className="space-y-2">
          <Label htmlFor="s-name" required>
            Name
          </Label>
          <Input id="s-name" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="s-desc">Description</Label>
          <Textarea
            id="s-desc"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label>Metrics</Label>
          <div className="flex flex-wrap gap-2">
            {ALL_METRICS.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => toggleMetric(m)}
                className={
                  metrics.includes(m)
                    ? "rounded-full border border-primary bg-primary/15 px-3 py-1 text-xs font-medium text-primary"
                    : "rounded-full border border-border px-3 py-1 text-xs text-muted-foreground"
                }
              >
                {m}
              </button>
            ))}
          </div>
        </div>
        <div className="space-y-2">
          <Label htmlFor="s-prompt">System prompt (optional)</Label>
          <Textarea
            id="s-prompt"
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            placeholder="Instructions sent to the model under test."
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={submitting}>
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Create suite
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
