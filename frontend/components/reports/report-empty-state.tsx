import { FileText } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";

export function ReportEmptyState() {
  return (
    <EmptyState
      icon={FileText}
      title="No reports yet"
      description="Generate a shareable report from an eval run, red-team run, synthetic dataset, CI gate, or the leaderboard. Export as HTML, JSON, CSV, or PDF."
    />
  );
}
