import { Trophy } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function LeaderboardPage() {
  return (
    <DashboardShell
      title="Leaderboard"
      description="Rank providers and models across all evaluation runs."
    >
      <EmptyState
        icon={Trophy}
        title="Leaderboard is empty"
        description="Once you complete eval runs across providers, this page ranks them by hallucination rate, relevance, safety, cost, and latency."
        phase="Phase 8"
        features={[
          "Sortable columns: avg hallucination, relevance, safety",
          "Cost per 1k tokens and p95 latency",
          "Cross-run aggregates per provider config",
          "Filter by domain dataset",
        ]}
      />
    </DashboardShell>
  );
}
