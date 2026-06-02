import { Badge } from "@/components/ui/badge";
import type { CIGateViolation, GateSeverity } from "@/types";

const SEVERITY_VARIANT: Record<
  GateSeverity,
  "danger" | "warning" | "default" | "secondary"
> = {
  critical: "danger",
  high: "warning",
  medium: "default",
  low: "secondary",
};

function fmt(v: number | null): string {
  if (v === null || v === undefined) return "—";
  return Number.isInteger(v) ? String(v) : v.toFixed(3);
}

export function ViolationTable({ violations }: { violations: CIGateViolation[] }) {
  if (violations.length === 0) {
    return (
      <p className="py-4 text-center text-sm text-[hsl(var(--success))]">
        No violations — all thresholds met. ✅
      </p>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-2 font-medium">Severity</th>
            <th className="px-3 py-2 font-medium">Metric</th>
            <th className="px-3 py-2 font-medium">Actual</th>
            <th className="px-3 py-2 font-medium">Threshold</th>
            <th className="px-3 py-2 font-medium">Message</th>
          </tr>
        </thead>
        <tbody>
          {violations.map((v, i) => (
            <tr key={`${v.metric}-${i}`} className="border-b border-border/60">
              <td className="px-3 py-2">
                <Badge variant={SEVERITY_VARIANT[v.severity]}>{v.severity}</Badge>
              </td>
              <td className="px-3 py-2 font-medium">{v.metric}</td>
              <td className="px-3 py-2">{fmt(v.actual_value)}</td>
              <td className="px-3 py-2 text-muted-foreground">
                {fmt(v.threshold_value)}
              </td>
              <td className="px-3 py-2 text-muted-foreground">{v.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
