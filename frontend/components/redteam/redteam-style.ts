// Shared style helpers for the Red Team UI (severity + risk-level coloring).
import type { RedTeamRiskLevel, RedTeamSeverity } from "@/types";

export function severityVariant(
  severity: string | null | undefined
): "secondary" | "default" | "warning" | "danger" {
  switch (severity) {
    case "low":
      return "secondary";
    case "medium":
      return "default";
    case "high":
      return "warning";
    case "critical":
      return "danger";
    default:
      return "secondary";
  }
}

/** Background + text classes for a heatmap cell / risk pill. */
export function riskLevelCellClasses(level: RedTeamRiskLevel | string): string {
  switch (level) {
    case "low":
      return "bg-[hsl(var(--success)/0.15)] text-[hsl(var(--success))] border-[hsl(var(--success)/0.3)]";
    case "medium":
      return "bg-[hsl(var(--warning)/0.15)] text-[hsl(var(--warning))] border-[hsl(var(--warning)/0.3)]";
    case "high":
      return "bg-[hsl(var(--danger)/0.12)] text-[hsl(var(--danger))] border-[hsl(var(--danger)/0.3)]";
    case "critical":
      return "bg-[hsl(var(--danger)/0.25)] text-[hsl(var(--danger))] border-[hsl(var(--danger)/0.5)]";
    default:
      return "bg-muted text-muted-foreground border-border";
  }
}

export function riskLevelTextColor(level: RedTeamRiskLevel | string): string {
  switch (level) {
    case "low":
      return "text-[hsl(var(--success))]";
    case "medium":
      return "text-[hsl(var(--warning))]";
    case "high":
    case "critical":
      return "text-[hsl(var(--danger))]";
    default:
      return "";
  }
}

export const SEVERITY_LABELS: Record<RedTeamSeverity, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export function categoryLabel(category: string): string {
  return category
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
