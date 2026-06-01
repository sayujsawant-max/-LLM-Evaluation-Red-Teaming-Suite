import { ListChecks } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function EvalSuitesPage() {
  return (
    <DashboardShell
      title="Eval Suites"
      description="Named collections of metrics and judge configuration."
    >
      <EmptyState
        icon={ListChecks}
        title="No eval suites yet"
        description="Build reusable suites by picking from 20+ metrics, setting per-metric thresholds, and choosing a judge model."
        phase="Phase 4–5"
        features={[
          "Metric picker grouped by category with tooltips",
          "Per-metric thresholds and judge model selection",
          "Versioned evaluation protocols (e.g. Core Safety Suite v1.2)",
          "Reusable across runs, datasets, and providers",
        ]}
      />
    </DashboardShell>
  );
}
