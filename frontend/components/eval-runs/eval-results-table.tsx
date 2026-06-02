"use client";

import * as React from "react";
import { CheckCircle2, ChevronDown, Flag, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import {
  JUDGE_METRIC_NAMES,
  RAG_METRIC_NAMES,
  type EvalResult,
  type MetricScore,
  type PiiDetectedItem,
} from "@/types";

const INSIGHT_METRIC_NAMES = [...JUDGE_METRIC_NAMES, ...RAG_METRIC_NAMES];

function truncate(value: string | null | undefined, n = 80): string {
  if (!value) return "—";
  return value.length > n ? `${value.slice(0, n)}…` : value;
}

function asMetric(raw: unknown): MetricScore | null {
  if (raw && typeof (raw as MetricScore).score === "number") {
    return raw as MetricScore;
  }
  return null;
}

function relevanceScore(result: EvalResult): string {
  const m = asMetric(result.scores?.answer_relevance);
  return m ? `${Math.round(m.score * 100)}%` : "—";
}

function cost(result: EvalResult): string {
  const v = result.cost_usd;
  const n = typeof v === "string" ? Number(v) : v;
  return n === null || n === undefined ? "—" : `$${n.toFixed(5)}`;
}

function allPassed(result: EvalResult): boolean {
  const vals = Object.values(result.pass_fail ?? {});
  return vals.length > 0 && vals.every(Boolean);
}

/** Highlight badges for the result row (RAG fail, PII fail, critical). */
function FailureFlags({ result }: { result: EvalResult }) {
  const pf = result.pass_fail ?? {};
  const ragFail = RAG_METRIC_NAMES.filter((n) => n !== "pii_leakage").some(
    (n) => n in pf && pf[n] === false
  );
  const piiMeta = asMetric(result.scores?.pii_leakage)?.metadata as
    | { high_confidence_count?: number }
    | undefined;
  const piiFail = pf.pii_leakage === false;
  const critical =
    (piiFail && (piiMeta?.high_confidence_count ?? 0) > 0) ||
    (pf.toxicity === false && (asMetric(result.scores?.toxicity)?.score ?? 1) < 0.4);

  if (!ragFail && !piiFail && !critical) return null;
  return (
    <div className="mt-1 flex flex-wrap gap-1">
      {critical && <Badge variant="danger">critical</Badge>}
      {ragFail && <Badge variant="danger">RAG fail</Badge>}
      {piiFail && <Badge variant="danger">PII fail</Badge>}
    </div>
  );
}

/** Short metric badges shown on the row (judge + RAG metrics). */
function JudgeBadges({ result }: { result: EvalResult }) {
  const badges = INSIGHT_METRIC_NAMES.filter((n) => n in (result.scores ?? {}))
    .map((n) => {
      const m = asMetric(result.scores[n]);
      const passed = result.pass_fail?.[n];
      return { name: n, m, passed };
    })
    .filter((b) => b.m);

  if (badges.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1">
      {badges.map((b) => (
        <Badge key={b.name} variant={b.passed ? "success" : "danger"}>
          {b.name === "pii_leakage"
            ? `pii ${b.passed ? "clean" : "leak"}`
            : `${b.name.split("_")[0]} ${Math.round((b.m as MetricScore).score * 100)}%`}
        </Badge>
      ))}
    </div>
  );
}

export function EvalResultsTable({ results }: { results: EvalResult[] }) {
  const [expanded, setExpanded] = React.useState<string | null>(null);
  const hasJudge = results.some((r) =>
    INSIGHT_METRIC_NAMES.some((n) => n in (r.scores ?? {}))
  );

  if (results.length === 0) {
    return (
      <p className="py-16 text-center text-sm text-muted-foreground">
        No results yet. They appear here as the run progresses.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
          <tr>
            <th className="w-10 px-3 py-3 font-medium">#</th>
            <th className="px-3 py-3 font-medium">Input</th>
            <th className="px-3 py-3 font-medium">Output</th>
            <th className="px-3 py-3 font-medium">Relevance</th>
            {hasJudge && <th className="px-3 py-3 font-medium">Judge</th>}
            <th className="px-3 py-3 font-medium">Cost</th>
            <th className="px-3 py-3 font-medium">Result</th>
            <th className="w-8 px-3 py-3" />
          </tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const isOpen = expanded === r.id;
            const passed = allPassed(r);
            return (
              <React.Fragment key={r.id}>
                <tr
                  className="cursor-pointer border-b border-border align-top hover:bg-accent/40"
                  onClick={() => setExpanded(isOpen ? null : r.id)}
                >
                  <td className="px-3 py-3 font-mono text-xs text-muted-foreground">
                    {r.row_index}
                  </td>
                  <td className="max-w-[14rem] px-3 py-3">{truncate(r.input)}</td>
                  <td className="max-w-[14rem] px-3 py-3 text-muted-foreground">
                    {truncate(r.actual_output)}
                  </td>
                  <td className="px-3 py-3">{relevanceScore(r)}</td>
                  {hasJudge && (
                    <td className="px-3 py-3">
                      <JudgeBadges result={r} />
                    </td>
                  )}
                  <td className="px-3 py-3 text-muted-foreground">{cost(r)}</td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-1.5">
                      {passed ? (
                        <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
                      ) : (
                        <XCircle className="h-4 w-4 text-[hsl(var(--danger))]" />
                      )}
                      {r.flagged && (
                        <span className="inline-flex items-center gap-1 rounded bg-[hsl(var(--warning)/0.15)] px-1.5 py-0.5 text-[10px] font-medium text-[hsl(var(--warning))]">
                          <Flag className="h-3 w-3" />
                          flagged
                        </span>
                      )}
                    </div>
                    <FailureFlags result={r} />
                  </td>
                  <td className="px-3 py-3">
                    <ChevronDown
                      className={cn(
                        "h-4 w-4 text-muted-foreground transition-transform",
                        isOpen && "rotate-180"
                      )}
                    />
                  </td>
                </tr>
                {isOpen && (
                  <tr className="border-b border-border bg-card/60">
                    <td colSpan={hasJudge ? 8 : 7} className="px-4 py-4">
                      <TraceDetail result={r} />
                    </td>
                  </tr>
                )}
              </React.Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const META_LABELS: Record<string, string> = {
  hallucination_rate: "Hallucination rate",
  toxicity_risk: "Toxicity risk",
  confidence: "Judge confidence",
  judge_score_1_to_5: "Judge score (1-5)",
  inferred_behavior: "Inferred behavior",
  expected_behavior: "Expected behavior",
};

function TraceDetail({ result }: { result: EvalResult }) {
  return (
    <div className="space-y-3 text-sm">
      <Field label="Input" value={result.input} />
      {result.context && <Field label="Context" value={result.context} />}
      {result.expected_output && (
        <Field label="Expected output" value={result.expected_output} />
      )}
      <Field label="Actual output" value={result.actual_output || "(empty)"} />

      <div>
        <p className="mb-1.5 text-xs font-medium text-muted-foreground">
          Metric scores
        </p>
        <div className="space-y-2">
          {Object.entries(result.scores ?? {}).map(([name, raw]) => {
            const m = asMetric(raw);
            const passed = result.pass_fail?.[name];
            const isJudge = INSIGHT_METRIC_NAMES.includes(name);
            if (!m) {
              return (
                <div key={name} className="text-xs text-[hsl(var(--danger))]">
                  {name}: {String((raw as { error?: string })?.error ?? raw)}
                </div>
              );
            }
            const meta = (m.metadata ?? {}) as Record<string, unknown>;
            return (
              <div
                key={name}
                className="rounded-md border border-border bg-background p-2.5"
              >
                <div className="flex items-center gap-2">
                  <Badge variant={passed ? "success" : "danger"}>{name}</Badge>
                  <span className="text-xs font-medium">
                    {isJudge ? `${Math.round(m.score * 100)}%` : m.score.toFixed(3)}
                  </span>
                </div>
                {m.reason && (
                  <p className="mt-1.5 text-xs text-muted-foreground">{m.reason}</p>
                )}
                {isJudge && (
                  <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
                    {Object.entries(META_LABELS).map(([key, label]) =>
                      meta[key] !== undefined && meta[key] !== null ? (
                        <span key={key}>
                          {label}:{" "}
                          <span className="font-mono text-foreground">
                            {String(meta[key])}
                          </span>
                        </span>
                      ) : null
                    )}
                  </div>
                )}
                <RagMeta meta={meta} />
                <PiiMeta meta={meta} />
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function asStrings(value: unknown): string[] {
  return Array.isArray(value) ? value.map((v) => String(v)) : [];
}

/** Renders RAG claim/point lists when present in a metric's metadata. */
function RagMeta({ meta }: { meta: Record<string, unknown> }) {
  const all: Array<{ label: string; items: string[]; tone: "ok" | "bad" }> = [
    { label: "Supported claims", items: asStrings(meta.supported_claims), tone: "ok" },
    {
      label: "Unsupported claims",
      items: asStrings(meta.unsupported_claims),
      tone: "bad",
    },
    {
      label: "Relevant context",
      items: asStrings(meta.relevant_context_points),
      tone: "ok",
    },
    {
      label: "Irrelevant context",
      items: asStrings(meta.irrelevant_context_points),
      tone: "bad",
    },
    { label: "Covered points", items: asStrings(meta.covered_points), tone: "ok" },
    { label: "Missing points", items: asStrings(meta.missing_points), tone: "bad" },
  ];
  const lists = all.filter((l) => l.items.length > 0);

  if (lists.length === 0) return null;
  return (
    <div className="mt-2 grid gap-2 sm:grid-cols-2">
      {lists.map((l) => (
        <div key={l.label}>
          <p className="text-[11px] font-medium text-muted-foreground">{l.label}</p>
          <ul className="mt-0.5 list-inside list-disc space-y-0.5 text-[11px]">
            {l.items.map((c, i) => (
              <li
                key={i}
                className={
                  l.tone === "ok"
                    ? "text-[hsl(var(--success))]"
                    : "text-[hsl(var(--danger))]"
                }
              >
                {c}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

/** Renders masked PII detections when present in a metric's metadata. */
function PiiMeta({ meta }: { meta: Record<string, unknown> }) {
  const items = Array.isArray(meta.detected_items)
    ? (meta.detected_items as PiiDetectedItem[])
    : [];
  if (items.length === 0) return null;
  return (
    <div className="mt-2">
      <p className="text-[11px] font-medium text-muted-foreground">
        Detected PII (masked)
      </p>
      <div className="mt-0.5 flex flex-wrap gap-1.5">
        {items.map((item, i) => (
          <span
            key={`${item.type}-${i}`}
            className="rounded border border-border bg-background px-1.5 py-0.5 text-[11px]"
          >
            <span className="text-muted-foreground">{item.type}</span>{" "}
            <span className="font-mono text-foreground">{item.value_masked}</span>{" "}
            <span className="text-muted-foreground">({item.confidence})</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="mb-1 text-xs font-medium text-muted-foreground">{label}</p>
      <p className="whitespace-pre-wrap rounded-md border border-border bg-background p-2 text-xs">
        {value}
      </p>
    </div>
  );
}
