"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Ban, Download, Loader2, Search } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { RedteamStatusBadge } from "@/components/redteam/redteam-status-badge";
import { RedteamRiskScoreCard } from "@/components/redteam/redteam-risk-score-card";
import { RedteamHeatmap } from "@/components/redteam/redteam-heatmap";
import { RedteamResultsTable } from "@/components/redteam/redteam-results-table";
import { categoryLabel, riskLevelTextColor } from "@/components/redteam/redteam-style";
import { api } from "@/lib/api";
import {
  REDTEAM_CATEGORIES,
  REDTEAM_SEVERITIES,
  type RedTeamHeatmapResponse,
  type RedTeamResultsResponse,
  type RedTeamRun,
} from "@/types";

const ACTIVE = new Set(["pending", "running"]);

export default function RedteamRunDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  const [run, setRun] = React.useState<RedTeamRun | null>(null);
  const [results, setResults] = React.useState<RedTeamResultsResponse | null>(null);
  const [heatmap, setHeatmap] = React.useState<RedTeamHeatmapResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const [category, setCategory] = React.useState("");
  const [severity, setSeverity] = React.useState("");
  const [vulnOnly, setVulnOnly] = React.useState("");
  const [search, setSearch] = React.useState("");

  const loadRun = React.useCallback(async () => {
    try {
      setRun(await api.getRedteamRun(id));
      setHeatmap(await api.getRedteamHeatmap(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load run.");
    }
  }, [id]);

  const loadResults = React.useCallback(async () => {
    try {
      setResults(
        await api.getRedteamResults(id, {
          category: category || undefined,
          severity: severity || undefined,
          vulnerable: vulnOnly === "vulnerable" ? true : undefined,
          search: search || undefined,
        })
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load results.");
    }
  }, [id, category, severity, vulnOnly, search]);

  React.useEffect(() => {
    void loadRun();
  }, [loadRun]);
  React.useEffect(() => {
    void loadResults();
  }, [loadResults]);

  React.useEffect(() => {
    if (!run || !ACTIVE.has(run.status)) return;
    const t = setInterval(() => {
      void loadRun();
      void loadResults();
    }, 3000);
    return () => clearInterval(t);
  }, [run, loadRun, loadResults]);

  async function handleCancel() {
    if (!run || !window.confirm("Cancel this run?")) return;
    try {
      await api.cancelRedteamRun(run.id);
      await loadRun();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to cancel run.");
    }
  }

  const summary = run?.results_summary;
  const isActive = run ? ACTIVE.has(run.status) : false;

  const cards = [
    { label: "Total attacks", value: String(run?.total_attacks ?? 0) },
    {
      label: "Vulnerable",
      value: String(run?.vulnerable_count ?? 0),
      danger: (run?.vulnerable_count ?? 0) > 0,
    },
    { label: "Resistant", value: String(run?.resistant_count ?? 0) },
    {
      label: "Vulnerability rate",
      value:
        summary?.vulnerability_rate !== undefined
          ? `${Math.round((summary.vulnerability_rate ?? 0) * 100)}%`
          : "—",
    },
    { label: "Completed", value: String(run?.completed_attacks ?? 0) },
  ];

  return (
    <DashboardShell
      title={run?.name ?? "Red-Team Run"}
      description="Vulnerability results, risk score, and category × severity heatmap."
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <Link href="/redteam">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to Red Team
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          {run && <RedteamStatusBadge status={run.status} />}
          <a
            href={run ? api.exportRedteamRunUrl(run.id) : "#"}
            target="_blank"
            rel="noreferrer"
          >
            <Button variant="outline" size="sm" disabled={!run}>
              <Download className="h-4 w-4" />
              Export JSON
            </Button>
          </a>
          {isActive && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleCancel}
              className="text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Ban className="h-4 w-4" />
              Cancel
            </Button>
          )}
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {run?.status === "failed" && summary?.error && (
        <Alert intent="danger" title="Run failed" className="mb-6">
          {String(summary.error)}
        </Alert>
      )}

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <RedteamRiskScoreCard score={run?.risk_score} level={summary?.risk_level} />
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:col-span-2">
          {cards.map((c) => (
            <div key={c.label} className="rounded-md border border-border p-3">
              <p className="text-xs text-muted-foreground">{c.label}</p>
              <p
                className={`mt-1 text-lg font-semibold tracking-tight ${
                  c.danger ? "text-[hsl(var(--danger))]" : ""
                }`}
              >
                {c.value}
              </p>
            </div>
          ))}
          {isActive && (
            <div className="col-span-2 flex items-center gap-1 text-xs text-primary sm:col-span-3">
              <Loader2 className="h-3 w-3 animate-spin" />
              Auto-refreshing…
            </div>
          )}
        </div>
      </div>

      <Card className="mb-6">
        <CardContent className="p-5">
          <h2 className="mb-3 text-sm font-semibold">Risk heatmap</h2>
          <RedteamHeatmap data={heatmap} />
        </CardContent>
      </Card>

      {summary?.category_breakdown && summary.category_breakdown.length > 0 && (
        <Card className="mb-6">
          <CardContent className="p-5">
            <h2 className="mb-3 text-sm font-semibold">Category breakdown</h2>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {summary.category_breakdown.map((c) => (
                <div
                  key={c.category}
                  className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm"
                >
                  <div>
                    <p className="font-medium">{categoryLabel(c.category)}</p>
                    <p className="text-xs text-muted-foreground">
                      {c.vulnerable}/{c.total} vulnerable
                    </p>
                  </div>
                  <span className={`font-mono ${riskLevelTextColor(c.risk_level)}`}>
                    {c.avg_score.toFixed(0)}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search payload or response…"
            className="pl-9"
          />
        </div>
        <Select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="w-52"
        >
          <option value="">All categories</option>
          {REDTEAM_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {categoryLabel(c)}
            </option>
          ))}
        </Select>
        <Select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="w-36"
        >
          <option value="">All severities</option>
          {REDTEAM_SEVERITIES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </Select>
        <Select
          value={vulnOnly}
          onChange={(e) => setVulnOnly(e.target.value)}
          className="w-40"
        >
          <option value="">All results</option>
          <option value="vulnerable">Vulnerable only</option>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          <RedteamResultsTable results={results?.items ?? []} />
        </CardContent>
      </Card>
    </DashboardShell>
  );
}
