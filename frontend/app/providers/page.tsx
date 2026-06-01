"use client";

import * as React from "react";
import { Plus, RefreshCw } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";
import { Card, CardContent } from "@/components/ui/card";
import { ProviderForm } from "@/components/providers/provider-form";
import { ProviderCard } from "@/components/providers/provider-card";
import { ProviderEmptyState } from "@/components/providers/provider-empty-state";
import { api } from "@/lib/api";
import type { Provider, ProviderCreatePayload, ProviderTestResult } from "@/types";

export default function ProvidersPage() {
  const [providers, setProviders] = React.useState<Provider[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [editing, setEditing] = React.useState<Provider | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const [testingId, setTestingId] = React.useState<string | null>(null);
  const [testResults, setTestResults] = React.useState<
    Record<string, ProviderTestResult>
  >({});

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listProviders();
      setProviders(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load providers.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  function openCreate() {
    setEditing(null);
    setDialogOpen(true);
  }

  function openEdit(provider: Provider) {
    setEditing(provider);
    setDialogOpen(true);
  }

  async function handleSubmit(payload: ProviderCreatePayload) {
    setSubmitting(true);
    setError(null);
    try {
      if (editing) {
        await api.updateProvider(editing.id, payload);
      } else {
        await api.createProvider(payload);
      }
      setDialogOpen(false);
      setEditing(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save provider.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleTest(provider: Provider) {
    setTestingId(provider.id);
    try {
      const result = await api.testProvider(provider.id);
      setTestResults((prev) => ({ ...prev, [provider.id]: result }));
    } catch (e) {
      setTestResults((prev) => ({
        ...prev,
        [provider.id]: {
          success: false,
          provider: provider.provider,
          model: provider.model,
          latency_ms: 0,
          error: e instanceof Error ? e.message : "Test request failed.",
        },
      }));
    } finally {
      setTestingId(null);
    }
  }

  async function handleDelete(provider: Provider) {
    if (!window.confirm(`Delete provider “${provider.name}”?`)) return;
    setError(null);
    try {
      await api.deleteProvider(provider.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete provider.");
    }
  }

  return (
    <DashboardShell
      title="Provider Connections"
      description="Connect the LLM providers used for evaluation runs and red-team tests."
    >
      <div className="mb-6 flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {loading
            ? "Loading providers…"
            : `${providers.length} provider${providers.length === 1 ? "" : "s"} configured`}
        </p>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Button size="sm" onClick={openCreate}>
            <Plus className="h-4 w-4" />
            Add Provider
          </Button>
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Card key={i} className="animate-pulse">
              <CardContent className="p-5">
                <div className="h-9 w-9 rounded-lg bg-secondary" />
                <div className="mt-4 h-3 w-2/3 rounded bg-secondary" />
                <div className="mt-2 h-3 w-1/2 rounded bg-secondary" />
                <div className="mt-6 h-8 w-full rounded bg-secondary" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : providers.length === 0 ? (
        <ProviderEmptyState onAdd={openCreate} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {providers.map((p) => (
            <ProviderCard
              key={p.id}
              provider={p}
              testing={testingId === p.id}
              testResult={testResults[p.id]}
              onTest={handleTest}
              onEdit={openEdit}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      <Dialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false);
          setEditing(null);
        }}
        title={editing ? "Edit provider" : "Add provider"}
        description="Configure an LLM provider connection. Keys are encrypted at rest."
      >
        <ProviderForm
          key={editing?.id ?? "new"}
          initial={editing}
          submitting={submitting}
          onSubmit={handleSubmit}
          onCancel={() => {
            setDialogOpen(false);
            setEditing(null);
          }}
        />
      </Dialog>
    </DashboardShell>
  );
}
