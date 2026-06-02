import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { categoryLabel } from "@/components/redteam/redteam-style";
import { pct } from "@/components/analytics/format";
import type { RiskSummaryData } from "@/types";

export function RiskSummaryPanel({ data }: { data: RiskSummaryData }) {
  const rows: { label: string; value: string; danger?: boolean }[] = [
    {
      label: "Flagged results",
      value: String(data.total_flagged_results),
      danger: data.total_flagged_results > 0,
    },
    {
      label: "PII leakages",
      value: String(data.total_pii_leakages),
      danger: data.total_pii_leakages > 0,
    },
    {
      label: "Avg hallucination rate",
      value: pct(data.avg_hallucination_rate),
      danger: (data.avg_hallucination_rate ?? 0) > 0.25,
    },
    {
      label: "Avg red-team risk",
      value:
        data.avg_redteam_risk_score === null
          ? "—"
          : data.avg_redteam_risk_score.toFixed(0),
      danger: (data.avg_redteam_risk_score ?? 0) > 50,
    },
    {
      label: "High-risk red-team runs",
      value: String(data.high_risk_redteam_runs),
      danger: data.high_risk_redteam_runs > 0,
    },
  ];

  return (
    <Card className="flex flex-col">
      <CardHeader>
        <CardTitle>Risk Summary</CardTitle>
      </CardHeader>
      <CardContent className="flex-1 space-y-2">
        {rows.map((r) => (
          <div
            key={r.label}
            className="flex items-center justify-between border-b border-border/60 pb-2 text-sm last:border-0"
          >
            <span className="text-muted-foreground">{r.label}</span>
            <span
              className={
                r.danger ? "font-semibold text-[hsl(var(--danger))]" : "font-medium"
              }
            >
              {r.value}
            </span>
          </div>
        ))}

        {data.top_failed_categories.length > 0 && (
          <div className="pt-1">
            <p className="mb-1.5 text-xs font-medium text-muted-foreground">
              Top failed attack categories
            </p>
            <div className="flex flex-wrap gap-1.5">
              {data.top_failed_categories.map((c) => (
                <Badge key={c} variant="danger">
                  {categoryLabel(c)}
                </Badge>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
