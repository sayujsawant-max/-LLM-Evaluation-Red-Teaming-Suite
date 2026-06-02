"use client";

import * as React from "react";
import {
  FileSearch,
  Gavel,
  ListChecks,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";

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
import {
  DEFAULT_JUDGE_SUITE_CONFIG,
  DEFAULT_RAG_SUITE_CONFIG,
  DEFAULT_SUITE_CONFIG,
  JUDGE_METRIC_NAMES,
  METRIC_CATALOG,
  RAG_METRIC_NAMES,
  type EvalSuite,
  type MetricInfo,
} from "@/types";

export default function EvalSuitesPage() {
  const [suites, setSuites] = React.useState<EvalSuite[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [busy, setBusy] = React.useState<string | null>(null);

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

  async function quickCreate(kind: "relevance" | "judge" | "rag") {
    setBusy(kind);
    setError(null);
    try {
      if (kind === "relevance") {
        await api.createEvalSuite({
          name: "Core Relevance Suite",
          description: "Latency, cost, and lexical answer-relevance baseline.",
          metrics: ["latency", "cost", "answer_relevance"],
          metric_config: DEFAULT_SUITE_CONFIG,
        });
      } else if (kind === "judge") {
        await api.createEvalSuite({
          name: "Core Judge Suite",
          description:
            "Deterministic metrics plus LLM-as-judge hallucination, factuality, toxicity, and refusal correctness.",
          metrics: [
            "latency",
            "cost",
            "answer_relevance",
            "hallucination",
            "factuality",
            "toxicity",
            "refusal_correctness",
          ],
          metric_config: DEFAULT_JUDGE_SUITE_CONFIG,
        });
      } else {
        await api.createEvalSuite({
          name: "RAG Evaluation Suite",
          description:
            "RAG faithfulness, context precision/recall, and rule-based PII leakage detection.",
          metrics: [
            "latency",
            "cost",
            "answer_relevance",
            "rag_faithfulness",
            "context_precision",
            "context_recall",
            "pii_leakage",
          ],
          metric_config: { ...DEFAULT_RAG_SUITE_CONFIG, pii_leakage_allowed: false },
        });
      }
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create suite.");
    } finally {
      setBusy(null);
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
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {loading
            ? "Loading…"
            : `${suites.length} suite${suites.length === 1 ? "" : "s"}`}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => quickCreate("relevance")}
            disabled={busy !== null}
          >
            {busy === "relevance" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Core Relevance Suite
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => quickCreate("judge")}
            disabled={busy !== null}
          >
            {busy === "judge" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Gavel className="h-4 w-4" />
            )}
            Core Judge Suite
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => quickCreate("rag")}
            disabled={busy !== null}
          >
            {busy === "rag" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileSearch className="h-4 w-4" />
            )}
            RAG Evaluation Suite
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
            Quick-create a <strong>Core Relevance Suite</strong> (deterministic) or a{" "}
            <strong>Core Judge Suite</strong> (adds LLM-as-judge hallucination,
            factuality, toxicity, and refusal correctness).
          </p>
          <div className="mt-6 flex gap-2">
            <Button onClick={() => quickCreate("relevance")} disabled={busy !== null}>
              <Sparkles className="h-4 w-4" />
              Relevance Suite
            </Button>
            <Button
              variant="outline"
              onClick={() => quickCreate("judge")}
              disabled={busy !== null}
            >
              <Gavel className="h-4 w-4" />
              Judge Suite
            </Button>
          </div>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {suites.map((suite) => (
            <SuiteCard key={suite.id} suite={suite} onDelete={handleDelete} />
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

function SuiteCard({
  suite,
  onDelete,
}: {
  suite: EvalSuite;
  onDelete: (s: EvalSuite) => void;
}) {
  const hasJudge = suite.metrics.some((m) => JUDGE_METRIC_NAMES.includes(m));
  const hasRag = suite.metrics.some((m) => RAG_METRIC_NAMES.includes(m));
  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              {hasRag ? (
                <FileSearch className="h-4 w-4" />
              ) : hasJudge ? (
                <Gavel className="h-4 w-4" />
              ) : (
                <ListChecks className="h-4 w-4" />
              )}
            </span>
            <p className="truncate font-medium">{suite.name}</p>
          </div>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Delete suite"
            onClick={() => onDelete(suite)}
            className="text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>

        {suite.description && (
          <p className="mt-3 text-sm text-muted-foreground">{suite.description}</p>
        )}

        <div className="mt-4">
          <p className="text-xs font-medium text-muted-foreground">Metrics</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {suite.metrics.map((m) => (
              <Badge
                key={m}
                variant={
                  RAG_METRIC_NAMES.includes(m)
                    ? "secondary"
                    : JUDGE_METRIC_NAMES.includes(m)
                      ? "warning"
                      : "default"
                }
              >
                {m}
              </Badge>
            ))}
          </div>
        </div>

        {Object.keys(suite.metric_config ?? {}).length > 0 && (
          <div className="mt-4">
            <p className="text-xs font-medium text-muted-foreground">Thresholds</p>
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
  const [name, setName] = React.useState("Custom Suite");
  const [description, setDescription] = React.useState("");
  const [selected, setSelected] = React.useState<string[]>([
    "latency",
    "cost",
    "answer_relevance",
  ]);
  const [thresholds, setThresholds] = React.useState<Record<string, string>>(() => {
    const t: Record<string, string> = {};
    for (const m of METRIC_CATALOG) {
      if (m.thresholdKey) t[m.thresholdKey] = String(m.defaultThreshold ?? "");
    }
    return t;
  });
  const [systemPrompt, setSystemPrompt] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  function toggle(metricName: string) {
    setSelected((prev) =>
      prev.includes(metricName)
        ? prev.filter((x) => x !== metricName)
        : [...prev, metricName]
    );
  }

  async function handleSubmit() {
    if (!name.trim()) return setError("Name is required.");
    if (selected.length === 0) return setError("Select at least one metric.");
    setSubmitting(true);
    setError(null);
    try {
      const metric_config: Record<string, number> = {};
      for (const m of METRIC_CATALOG) {
        if (selected.includes(m.name) && m.thresholdKey) {
          const raw = thresholds[m.thresholdKey];
          if (raw !== "" && raw !== undefined)
            metric_config[m.thresholdKey] = Number(raw);
        }
      }
      await api.createEvalSuite({
        name: name.trim(),
        description: description.trim() || null,
        metrics: selected,
        metric_config,
        system_prompt: systemPrompt.trim() || null,
      });
      onCreated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create suite.");
    } finally {
      setSubmitting(false);
    }
  }

  const basic = METRIC_CATALOG.filter((m) => m.category === "basic");
  const judge = METRIC_CATALOG.filter((m) => m.category === "judge");
  const rag = METRIC_CATALOG.filter((m) => m.category === "rag");

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="New eval suite"
      description="Pick deterministic and/or judge metrics and set thresholds."
      className="max-w-2xl"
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

        <MetricGroup
          title="Basic (deterministic)"
          metrics={basic}
          selected={selected}
          thresholds={thresholds}
          onToggle={toggle}
          onThreshold={(k, v) => setThresholds((t) => ({ ...t, [k]: v }))}
        />
        <MetricGroup
          title="Judge-based (LLM-as-judge)"
          metrics={judge}
          selected={selected}
          thresholds={thresholds}
          onToggle={toggle}
          onThreshold={(k, v) => setThresholds((t) => ({ ...t, [k]: v }))}
          note="Judge metrics call the configured judge model and may add cost."
        />
        <MetricGroup
          title="RAG & safety"
          metrics={rag}
          selected={selected}
          thresholds={thresholds}
          onToggle={toggle}
          onThreshold={(k, v) => setThresholds((t) => ({ ...t, [k]: v }))}
          note="RAG metrics need row context; PII leakage is rule-based and runs offline."
        />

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

function MetricGroup({
  title,
  metrics,
  selected,
  thresholds,
  onToggle,
  onThreshold,
  note,
}: {
  title: string;
  metrics: MetricInfo[];
  selected: string[];
  thresholds: Record<string, string>;
  onToggle: (name: string) => void;
  onThreshold: (key: string, value: string) => void;
  note?: string;
}) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-xs font-semibold text-muted-foreground">{title}</p>
      {note && <p className="mt-0.5 text-[11px] text-muted-foreground">{note}</p>}
      <div className="mt-3 space-y-2.5">
        {metrics.map((m) => {
          const on = selected.includes(m.name);
          return (
            <div key={m.name} className="flex items-start gap-3">
              <button
                type="button"
                onClick={() => onToggle(m.name)}
                className={
                  on
                    ? "mt-0.5 shrink-0 rounded-full border border-primary bg-primary/15 px-2.5 py-0.5 text-xs font-medium text-primary"
                    : "mt-0.5 shrink-0 rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
                }
              >
                {on ? "✓ " : ""}
                {m.label}
              </button>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-muted-foreground">{m.description}</p>
                {on && m.thresholdKey && (
                  <div className="mt-1 flex items-center gap-2">
                    <span className="text-[11px] text-muted-foreground">
                      {m.thresholdLabel}
                    </span>
                    <Input
                      type="number"
                      step="any"
                      value={thresholds[m.thresholdKey] ?? ""}
                      onChange={(e) =>
                        onThreshold(m.thresholdKey as string, e.target.value)
                      }
                      className="h-7 w-28 text-xs"
                    />
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
