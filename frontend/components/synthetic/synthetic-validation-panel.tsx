"use client";

import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";

import type { SyntheticGenerationIssue } from "@/types";

export function SyntheticValidationPanel({
  issues,
}: {
  issues: SyntheticGenerationIssue[];
}) {
  if (issues.length === 0) {
    return (
      <div className="flex items-center gap-2 rounded-md border border-border bg-card/40 px-4 py-3 text-sm text-muted-foreground">
        <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
        No validation issues — all generated rows look good.
      </div>
    );
  }

  const errors = issues.filter((i) => i.severity === "error");
  const warnings = issues.filter((i) => i.severity === "warning");

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
        <span className="flex items-center gap-1">
          <XCircle className="h-3.5 w-3.5 text-[hsl(var(--danger))]" />
          {errors.length} error{errors.length === 1 ? "" : "s"}
        </span>
        <span className="flex items-center gap-1">
          <AlertTriangle className="h-3.5 w-3.5 text-[hsl(var(--warning))]" />
          {warnings.length} warning{warnings.length === 1 ? "" : "s"}
        </span>
      </div>
      <ul className="max-h-64 space-y-1.5 overflow-y-auto">
        {issues.map((issue, idx) => {
          const isError = issue.severity === "error";
          return (
            <li
              key={`${issue.temp_id ?? "g"}-${idx}`}
              className={`flex items-start gap-2 rounded-md border px-3 py-2 text-sm ${
                isError
                  ? "border-[hsl(var(--danger)/0.4)] bg-[hsl(var(--danger)/0.08)]"
                  : "border-[hsl(var(--warning)/0.4)] bg-[hsl(var(--warning)/0.08)]"
              }`}
            >
              {isError ? (
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[hsl(var(--danger))]" />
              ) : (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[hsl(var(--warning))]" />
              )}
              <div className="min-w-0">
                <p>{issue.message}</p>
                {(issue.temp_id || issue.field) && (
                  <p className="mt-0.5 font-mono text-xs text-muted-foreground">
                    {issue.temp_id ? `row ${issue.temp_id}` : ""}
                    {issue.temp_id && issue.field ? " · " : ""}
                    {issue.field ?? ""}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
