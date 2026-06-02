"use client";

import * as React from "react";
import Link from "next/link";
import {
  Database,
  ListChecks,
  PlayCircle,
  Plug,
  ShieldAlert,
  Trophy,
} from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AnalyticsMetricCard } from "@/components/analytics/analytics-metric-card";
import { TrendChart } from "@/components/analytics/trend-chart";
import { CostLatencyChart } from "@/components/analytics/cost-latency-chart";
import { RecentActivity } from "@/components/analytics/recent-activity";
import { RiskSummaryPanel } from "@/components/analytics/risk-summary-panel";
import { CompositeScoreBadge } from "@/components/analytics/composite-score-badge";
import { CHART_COLORS, pct } from "@/components/analytics/format";
import { api } from "@/lib/api";
import type {
  CostLatencyTrendResponse,
  DashboardOverview,
  MetricTrendResponse,
} from "@/types";

const QUICK_ACTIONS = [
  { href: "/providers", label: "Add Provider", icon: Plug },
  { href: "/datasets", label: "Upload Dataset", icon: Database },
  { href: "/eval-suites", label: "Create Suite", icon: ListChecks },
  { href: "/eval-runs", label: "Launch Eval Run", icon: PlayCircle },
  { href: "/redteam", label: "Run Red Team", icon: ShieldAlert },
];

export default function DashboardPage() {
  const [overview, setOverview] = React.useState<DashboardOverview | null>(null);
  const [passTrend, setPassTrend] = React.useState<MetricTrendResponse | null>(null);
  const [hallucTrend, setHallucTrend] = React.useState<MetricTrendResponse | null>(
    null
  );
  const [riskTrend, setRiskTrend] = React.useState<MetricTrendResponse | null>(null);
  const [costLatency, setCostLatency] = React.useState<CostLatencyTrendResponse | null>(
    null
  );
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const [o, pt, ht, rt, cl] = await Promise.all([
          api.getDashboardOverview(),
          api.getMetricTrend("pass_rate"),
          api.getMetricTrend("hallucination_rate"),
          api.getMetricTrend("redteam_risk_score"),
          api.getCostLatencyTrend(),
        ]);
        setOverview(o);
        setPassTrend(pt);
        setHallucTrend(ht);
        setRiskTrend(rt);
        setCostLatency(cl);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load dashboard.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const hasRuns =
    (overview?.total_eval_runs ?? 0) > 0 || (overview?.total_redteam_runs ?? 0) > 0;
  const top = overview?.top_provider_summary;

  return (
    <DashboardShell
      title="Evaluation Dashboard"
      description="Track quality, safety, cost, latency, and red-team risk across your LLM systems."
    >
      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      <div className="mb-6 flex flex-wrap gap-2">
        {QUICK_ACTIONS.map((a) => (
          <Link key={a.href} href={a.href}>
            <Button variant="outline" size="sm">
              <a.icon className="h-4 w-4" />
              {a.label}
            </Button>
          </Link>
        ))}
      </div>

      {loading ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Loading…</p>
      ) : !hasRuns ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
          <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Trophy className="h-7 w-7" />
          </div>
          <h2 className="text-xl font-semibold">No runs yet</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Connect a provider, upload a dataset, create an eval suite, and launch a
            run. Your quality, safety, cost, and risk analytics will appear here.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <Link href="/providers">
              <Button>
                <Plug className="h-4 w-4" />
                Add a provider
              </Button>
            </Link>
            <Link href="/eval-runs">
              <Button variant="outline">
                <PlayCircle className="h-4 w-4" />
                Launch an eval run
              </Button>
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {overview?.cards.map((c) => (
              <AnalyticsMetricCard key={c.label} card={c} />
            ))}
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            <TrendChart
              title="Pass Rate Trend"
              subtitle="Eval pass rate per day"
              points={passTrend?.points ?? []}
              color={CHART_COLORS.success}
              format="pct"
            />
            <TrendChart
              title="Hallucination Rate Trend"
              subtitle="Lower is better"
              points={hallucTrend?.points ?? []}
              color={CHART_COLORS.danger}
              format="pct"
            />
            <TrendChart
              title="Red-Team Risk Trend"
              subtitle="Severity-weighted risk (0-100)"
              points={riskTrend?.points ?? []}
              color={CHART_COLORS.warning}
              format="score"
            />
            <CostLatencyChart points={costLatency?.points ?? []} />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <RecentActivity items={overview?.recent_activity ?? []} />
            <div className="space-y-6">
              {overview && <RiskSummaryPanel data={overview.risk_summary} />}
              <Card>
                <CardContent className="p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-semibold">Top Provider</p>
                    <Link href="/leaderboard">
                      <Button variant="ghost" size="sm">
                        <Trophy className="h-4 w-4" />
                        Leaderboard
                      </Button>
                    </Link>
                  </div>
                  {top ? (
                    <div className="mt-3 flex items-center justify-between">
                      <div>
                        <p className="font-medium">{top.provider_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {top.provider} · {top.model}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          Pass {pct(top.avg_pass_rate)}
                          {top.avg_redteam_risk_score !== null &&
                            ` · Risk ${top.avg_redteam_risk_score.toFixed(0)}`}
                        </p>
                      </div>
                      <CompositeScoreBadge score={top.composite_score} />
                    </div>
                  ) : (
                    <p className="mt-3 text-sm text-muted-foreground">
                      No ranked providers yet.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}
    </DashboardShell>
  );
}
