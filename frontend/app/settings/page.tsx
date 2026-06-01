import { Settings } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function SettingsPage() {
  return (
    <DashboardShell
      title="Settings"
      description="Workspace, team, API keys, and billing."
    >
      <EmptyState
        icon={Settings}
        title="Settings coming soon"
        description="Manage your workspace, invite teammates, issue service API keys for CI, and review billing. Authentication lands in a later phase."
        phase="Phase 9+"
        features={[
          "Team management (owner / member / viewer roles)",
          "Service API keys (evf_sk_…) for CLI and CI",
          "Workspace and billing settings",
          "Supabase JWT authentication",
        ]}
      />
    </DashboardShell>
  );
}
