import { Database } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function DatasetsPage() {
  return (
    <DashboardShell
      title="Datasets"
      description="Upload, generate, and version your evaluation datasets."
    >
      <EmptyState
        icon={Database}
        title="No datasets yet"
        description="Upload JSONL or CSV evaluation data, preview rows, and fork immutable versions. Synthetic generation arrives in a later phase."
        phase="Phase 3"
        features={[
          "Drag-and-drop JSONL/CSV upload with live validation",
          "Row preview with input, context, and expected output",
          "Immutable versioning (fork to a new version)",
          "Synthetic dataset generation by domain + difficulty",
        ]}
      />
    </DashboardShell>
  );
}
