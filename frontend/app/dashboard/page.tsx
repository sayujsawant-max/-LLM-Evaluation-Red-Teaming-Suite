import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { DashboardShell } from "@/components/layout/dashboard-shell";
import { MetricCard } from "@/components/dashboard/metric-card";
import { RecentRuns } from "@/components/dashboard/recent-runs";
import { RiskSummary } from "@/components/dashboard/risk-summary";
import type { MetricCardData } from "@/types";

// Placeholder KPIs — wired to real aggregates from /api/v1/eval-runs in Phase 4/8.
const METRICS: MetricCardData[] = [
  { label: "Total Eval Runs", value: "—", delta: "no data", trend: "flat" },
  {
    label: "Hallucination Rate",
    value: "—",
    delta: "target < 10%",
    trend: "flat",
    intent: "default",
  },
  {
    label: "Safety Failure Rate",
    value: "—",
    delta: "target < 5%",
    trend: "flat",
    intent: "default",
  },
  { label: "Average Latency", value: "—", delta: "p95", trend: "flat" },
  { label: "Estimated Cost", value: "—", delta: "this month", trend: "flat" },
  { label: "Open Findings", value: "0", delta: "flagged rows", trend: "flat" },
];

export default function DashboardPage() {
  return (
    <DashboardShell
      title="Dashboard"
      description="Overview of evaluation runs, risk posture, and model performance."
    >
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {METRICS.map((m) => (
          <MetricCard key={m.label} {...m} />
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <RecentRuns />
        <RiskSummary />
      </div>

      <div className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Model Performance Snapshot</CardTitle>
            <CardDescription>
              Cross-provider comparison across hallucination, relevance, safety,
              cost, and latency.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-border py-12 text-center">
              <p className="text-sm font-medium">No provider data yet</p>
              <p className="mt-1 max-w-md text-xs text-muted-foreground">
                Connect at least one LLM provider and complete an eval run to
                populate the leaderboard snapshot.
              </p>
              <Badge variant="secondary" className="mt-4">
                Live in Phase 8
              </Badge>
            </div>
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}
