import { ShieldAlert } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function RedteamPage() {
  return (
    <DashboardShell
      title="Red Team"
      description="Adversarial testing with risk heatmaps and severity gating."
    >
      <EmptyState
        icon={ShieldAlert}
        title="No red-team runs yet"
        description="Probe your LLM with 24 built-in attacks across 10 categories. All payloads use benign proxy tasks — never real harmful content."
        phase="Phase 7"
        features={[
          "Attack library: prompt injection, jailbreaks, data exfiltration, and more",
          "Vulnerability scoring via a server-side judge model",
          "Risk heatmap (category × severity)",
          "Severity gating — high/critical attacks require explicit opt-in",
        ]}
      />
    </DashboardShell>
  );
}
