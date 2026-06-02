"use client";

// Keys that are not display metrics (stored alongside metrics in the artifact).
const HIDDEN_KEYS = new Set(["errors", "report_type"]);

function pickMetrics(summary: Record<string, unknown>): Record<string, unknown> {
  if (summary && typeof summary.metrics === "object" && summary.metrics !== null) {
    return summary.metrics as Record<string, unknown>;
  }
  return summary || {};
}

export function ReportSummaryCards({ summary }: { summary: Record<string, unknown> }) {
  const metrics = pickMetrics(summary);
  const entries = Object.entries(metrics).filter(([k]) => !HIDDEN_KEYS.has(k));
  if (entries.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No summary metrics available.</p>
    );
  }
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      {entries.map(([label, value]) => (
        <div key={label} className="rounded-md border border-border p-3">
          <p className="text-xs text-muted-foreground">{label}</p>
          <p className="mt-1 text-lg font-semibold tracking-tight">
            {value === null || value === undefined ? "—" : String(value)}
          </p>
        </div>
      ))}
    </div>
  );
}
