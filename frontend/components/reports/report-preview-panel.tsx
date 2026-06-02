"use client";

import { AlertTriangle } from "lucide-react";

import { ReportSummaryCards } from "@/components/reports/report-summary-cards";
import type { ReportPreviewResponse } from "@/types";

export function ReportPreviewPanel({ preview }: { preview: ReportPreviewResponse }) {
  return (
    <div className="space-y-4 rounded-md border border-border bg-card/40 p-4">
      <div>
        <p className="text-xs uppercase tracking-wide text-muted-foreground">Preview</p>
        <p className="font-medium">{preview.title}</p>
      </div>

      <ReportSummaryCards summary={preview.summary} />

      {preview.sections.length > 0 && (
        <div>
          <p className="mb-1.5 text-xs font-medium text-muted-foreground">
            Sections ({preview.sections.length})
          </p>
          <div className="flex flex-wrap gap-1.5">
            {preview.sections.map((s) => (
              <span
                key={s}
                className="rounded-full border border-border px-2.5 py-0.5 text-xs"
              >
                {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {preview.warnings.length > 0 && (
        <div className="space-y-1">
          {preview.warnings.map((w) => (
            <p
              key={w}
              className="flex items-start gap-1.5 text-xs text-[hsl(var(--warning))]"
            >
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {w}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
