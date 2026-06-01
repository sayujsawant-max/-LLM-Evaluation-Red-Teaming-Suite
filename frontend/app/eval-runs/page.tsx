import { PlayCircle } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function EvalRunsPage() {
  return (
    <DashboardShell
      title="Eval Runs"
      description="Launch, monitor, and inspect asynchronous evaluation runs."
    >
      <EmptyState
        icon={PlayCircle}
        title="No eval runs yet"
        description="Run a suite against a dataset and provider. Jobs execute asynchronously on Celery workers with a live progress monitor."
        phase="Phase 4"
        features={[
          "Run launcher wizard (suite + dataset + provider)",
          "Live progress monitor with per-metric bar charts",
          "Scorecard, risk heatmap, and failure explorer",
          "Trace viewer with per-row judge reasoning",
        ]}
      />
    </DashboardShell>
  );
}
