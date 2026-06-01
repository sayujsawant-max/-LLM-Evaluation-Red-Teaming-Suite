import { Plug } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function ProvidersPage() {
  return (
    <DashboardShell
      title="Providers"
      description="Connect and manage your LLM provider configurations."
    >
      <EmptyState
        icon={Plug}
        title="No providers connected"
        description="Connect OpenAI, Anthropic, Gemini, Ollama, or any OpenAI-compatible endpoint. Keys are encrypted at rest with AES-256."
        phase="Phase 2"
        features={[
          "Add provider configs with model + default parameters",
          "Encrypted API key storage (keys never returned in responses)",
          "Test a connection with a live ping + sample completion",
          "Toggle providers active/inactive per workspace",
        ]}
      />
    </DashboardShell>
  );
}
