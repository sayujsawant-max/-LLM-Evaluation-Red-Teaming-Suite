"use client";

import * as React from "react";
import { CheckCircle2, ChevronDown, Flag, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { EvalResult, MetricScore } from "@/types";

function truncate(value: string | null | undefined, n = 80): string {
  if (!value) return "—";
  return value.length > n ? `${value.slice(0, n)}…` : value;
}

function relevanceScore(result: EvalResult): string {
  const m = result.scores?.answer_relevance as MetricScore | undefined;
  if (!m || typeof m.score !== "number") return "—";
  return `${Math.round(m.score * 100)}%`;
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

export function EvalResultsTable({ results }: { results: EvalResult[] }) {
  const [expanded, setExpanded] = React.useState<string | null>(null);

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
            <th className="px-3 py-3 font-medium">Latency</th>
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
                  <td className="max-w-[16rem] px-3 py-3">{truncate(r.input)}</td>
                  <td className="max-w-[16rem] px-3 py-3 text-muted-foreground">
                    {truncate(r.actual_output)}
                  </td>
                  <td className="px-3 py-3">{relevanceScore(r)}</td>
                  <td className="px-3 py-3 text-muted-foreground">
                    {r.latency_ms ? `${r.latency_ms} ms` : "—"}
                  </td>
                  <td className="px-3 py-3 text-muted-foreground">{cost(r)}</td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-1.5">
                      {passed ? (
                        <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
                      ) : (
                        <XCircle className="h-4 w-4 text-[hsl(var(--danger))]" />
                      )}
                      {r.flagged && (
                        <Flag className="h-3.5 w-3.5 text-[hsl(var(--warning))]" />
                      )}
                    </div>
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
                    <td colSpan={8} className="px-4 py-4">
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
        <p className="mb-1.5 text-xs font-medium text-muted-foreground">Scores</p>
        <div className="space-y-1.5">
          {Object.entries(result.scores ?? {}).map(([name, raw]) => {
            const m = raw as MetricScore;
            const passed = result.pass_fail?.[name];
            if (typeof m?.score !== "number") {
              return (
                <div key={name} className="text-xs text-[hsl(var(--danger))]">
                  {name}: {String((raw as { error?: string })?.error ?? raw)}
                </div>
              );
            }
            return (
              <div key={name} className="flex items-start gap-2 text-xs">
                <Badge variant={passed ? "success" : "danger"}>{name}</Badge>
                <span className="text-muted-foreground">
                  {m.score.toFixed(3)} — {m.reason}
                </span>
              </div>
            );
          })}
        </div>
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
