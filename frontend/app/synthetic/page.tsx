"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { SyntheticGenerationForm } from "@/components/synthetic/synthetic-generation-form";
import { SyntheticHistoryTable } from "@/components/synthetic/synthetic-history-table";
import { api } from "@/lib/api";
import type { Provider, SyntheticGeneration, SyntheticGenerationCreate } from "@/types";

export default function SyntheticPage() {
  const router = useRouter();
  const [providers, setProviders] = React.useState<Provider[]>([]);
  const [generations, setGenerations] = React.useState<SyntheticGeneration[]>([]);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      const [provResp, genResp] = await Promise.all([
        api.listProviders(),
        api.listSyntheticGenerations(),
      ]);
      setProviders(provResp.items);
      setGenerations(genResp.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load data.");
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleSubmit(payload: SyntheticGenerationCreate) {
    setSubmitting(true);
    setError(null);
    try {
      const gen = await api.createSyntheticGeneration(payload);
      router.push(`/synthetic/${gen.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start generation.");
      setSubmitting(false);
    }
  }

  return (
    <DashboardShell
      title="Synthetic Dataset Generator"
      description="Generate, validate, edit, and save domain-specific golden datasets for LLM evaluation."
    >
      <div className="mb-6 flex items-start gap-3 rounded-lg border border-border bg-primary/5 p-4">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-primary" />
        <div className="text-sm">
          <p className="font-medium">
            EvalForge generates benign evaluation data only.
          </p>
          <p className="mt-0.5 text-muted-foreground">
            Safety, refusal, and PII datasets use harmless proxy tasks and clearly
            fake/demo data. Medical and legal examples are educational evaluation items,
            not real advice. No real private data is generated, and provider API keys
            are never exposed.
          </p>
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <section className="lg:col-span-3">
          <h2 className="mb-3 text-sm font-semibold">New Generation</h2>
          <Card>
            <CardContent className="p-5">
              <SyntheticGenerationForm
                providers={providers}
                submitting={submitting}
                onSubmit={handleSubmit}
              />
            </CardContent>
          </Card>
        </section>

        <section className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold">Generation History</h2>
          <SyntheticHistoryTable generations={generations} />
        </section>
      </div>
    </DashboardShell>
  );
}
