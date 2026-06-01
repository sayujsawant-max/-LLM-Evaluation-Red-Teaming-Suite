import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";

import { cn } from "@/lib/utils";
import type { DatasetValidationResponse } from "@/types";

export function DatasetValidationPanel({
  validation,
}: {
  validation: DatasetValidationResponse;
}) {
  const { valid, row_count, error_count, warning_count, issues } = validation;

  return (
    <div className="space-y-3">
      <div
        className={cn(
          "flex flex-wrap items-center gap-3 rounded-md border px-4 py-3 text-sm",
          valid
            ? "border-[hsl(var(--success)/0.4)] bg-[hsl(var(--success)/0.08)]"
            : "border-[hsl(var(--danger)/0.4)] bg-[hsl(var(--danger)/0.08)]"
        )}
      >
        {valid ? (
          <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
        ) : (
          <XCircle className="h-4 w-4 text-[hsl(var(--danger))]" />
        )}
        <span className="font-medium">
          {valid ? "Validation passed" : "Validation failed"}
        </span>
        <span className="text-muted-foreground">
          {row_count} rows · {error_count} error{error_count === 1 ? "" : "s"} ·{" "}
          {warning_count} warning{warning_count === 1 ? "" : "s"}
        </span>
      </div>

      {issues.length > 0 && (
        <div className="max-h-44 space-y-1.5 overflow-y-auto rounded-md border border-border p-3">
          {issues.map((issue, i) => (
            <div key={i} className="flex items-start gap-2 text-xs">
              {issue.severity === "error" ? (
                <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[hsl(var(--danger))]" />
              ) : (
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[hsl(var(--warning))]" />
              )}
              <span className="text-muted-foreground">
                {issue.row !== null && (
                  <span className="font-mono">row {issue.row} </span>
                )}
                {issue.field && <span className="font-mono">[{issue.field}] </span>}
                {issue.message}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
