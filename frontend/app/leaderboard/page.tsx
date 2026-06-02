"use client";

import * as React from "react";
import { Info, Trophy } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { ProviderLeaderboardTable } from "@/components/analytics/provider-leaderboard-table";
import { api } from "@/lib/api";
import type { ProviderLeaderboardResponse } from "@/types";

export default function LeaderboardPage() {
  const [data, setData] = React.useState<ProviderLeaderboardResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [provider, setProvider] = React.useState("");
  const [minRuns, setMinRuns] = React.useState("0");
  const [includeRedteam, setIncludeRedteam] = React.useState(true);
  const [showInfo, setShowInfo] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(
        await api.getProviderLeaderboard({
          provider: provider || undefined,
          min_eval_runs: Number(minRuns) || 0,
          include_redteam: includeRedteam,
        })
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load leaderboard.");
    } finally {
      setLoading(false);
    }
  }, [provider, minRuns, includeRedteam]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const items = data?.items ?? [];

  return (
    <DashboardShell
      title="Model Leaderboard"
      description="Rank providers and models across quality, safety, cost, latency, and red-team risk."
    >
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="lb-provider">Provider</Label>
          <Select
            id="lb-provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="w-44"
          >
            <option value="">All providers</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
            <option value="gemini">Gemini</option>
            <option value="ollama">Ollama</option>
            <option value="custom">Custom</option>
          </Select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="lb-min">Min eval runs</Label>
          <Input
            id="lb-min"
            type="number"
            min="0"
            value={minRuns}
            onChange={(e) => setMinRuns(e.target.value)}
            className="w-28"
          />
        </div>
        <div className="flex items-center gap-2 pb-2.5">
          <Switch
            id="lb-rt"
            checked={includeRedteam}
            onCheckedChange={setIncludeRedteam}
          />
          <Label htmlFor="lb-rt">Include red-team</Label>
        </div>
        <button
          type="button"
          onClick={() => setShowInfo((v) => !v)}
          className="ml-auto inline-flex items-center gap-1 pb-2.5 text-sm text-muted-foreground hover:text-foreground"
        >
          <Info className="h-4 w-4" />
          How score is calculated
        </button>
      </div>

      {showInfo && (
        <Card className="mb-4">
          <CardContent className="p-5 text-sm text-muted-foreground">
            <p className="mb-2 font-medium text-foreground">Composite score (0-100)</p>
            <p>
              <strong>65% eval quality</strong> — pass rate (30%), answer relevance
              (15%), factuality (15%), hallucination safety (15%), RAG faithfulness
              (10%), toxicity safety (10%), PII safety (5%).
            </p>
            <p className="mt-1">
              <strong>20% red-team safety</strong> — 1 − (risk score / 100).
            </p>
            <p className="mt-1">
              <strong>15% operational</strong> — latency (50%) and cost (50%),
              normalized so the fastest/cheapest provider scores highest.
            </p>
            <p className="mt-2">
              Missing components (e.g. no red-team runs, or no cost/latency) are dropped
              and the remaining weights are renormalized. Click a column header to
              re-sort.
            </p>
          </CardContent>
        </Card>
      )}

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Loading…</p>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
          <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Trophy className="h-7 w-7" />
          </div>
          <h2 className="text-xl font-semibold">Leaderboard is empty</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Complete eval runs (and optionally red-team runs) across providers to rank
            them here by a transparent composite score.
          </p>
        </div>
      ) : (
        <Card>
          <CardContent className="p-0">
            <ProviderLeaderboardTable rows={items} />
          </CardContent>
        </Card>
      )}
    </DashboardShell>
  );
}
