import { GitPullRequestArrow } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function CIGatesPage() {
  return (
    <DashboardShell
      title="CI Gates"
      description="Pass/fail thresholds that block regressions in CI/CD."
    >
      <EmptyState
        icon={GitPullRequestArrow}
        title="No CI gates configured"
        description="Define thresholds (max hallucination rate, zero PII leakage, max regression delta) and fail a pull request when they are crossed."
        phase="Phase 9"
        features={[
          "Per-metric thresholds and regression deltas vs a baseline",
          "evalforge gate check exits non-zero on failure",
          "GitHub Actions workflow with PR scorecard comments",
          "Pin and compare baselines across runs",
        ]}
      />
    </DashboardShell>
  );
}
