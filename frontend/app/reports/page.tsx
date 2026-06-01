import { FileText } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function ReportsPage() {
  return (
    <DashboardShell
      title="Reports"
      description="Export evaluation and red-team results for sharing."
    >
      <EmptyState
        icon={FileText}
        title="No reports yet"
        description="Generate shareable PDF, JSON, and CSV reports from any completed run, including the GitHub PR scorecard comment."
        phase="Phase 11"
        features={[
          "PDF report with scorecard, failure list, and risk summary",
          "JSON / CSV export for downstream analysis",
          "GitHub PR scorecard comment formatter",
          "Org-scoped and authenticated downloads",
        ]}
      />
    </DashboardShell>
  );
}
