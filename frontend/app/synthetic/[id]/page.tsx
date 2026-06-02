"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Ban, Database, Save, Trash2 } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { SyntheticStatusBadge } from "@/components/synthetic/synthetic-status-badge";
import { SyntheticProgressCard } from "@/components/synthetic/synthetic-progress-card";
import { SyntheticValidationPanel } from "@/components/synthetic/synthetic-validation-panel";
import { SyntheticPreviewTable } from "@/components/synthetic/synthetic-preview-table";
import { SyntheticRowEditDialog } from "@/components/synthetic/synthetic-row-edit-dialog";
import { SyntheticSaveDialog } from "@/components/synthetic/synthetic-save-dialog";
import { api } from "@/lib/api";
import {
  SYNTHETIC_DATASET_TYPE_LABELS,
  type SyntheticGeneratedRow,
  type SyntheticGeneration,
  type SyntheticGenerationSaveRequest,
} from "@/types";

const ACTIVE = new Set(["pending", "running"]);

export default function SyntheticDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  const [gen, setGen] = React.useState<SyntheticGeneration | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [savedDatasetId, setSavedDatasetId] = React.useState<string | null>(null);

  const [editRow, setEditRow] = React.useState<SyntheticGeneratedRow | null>(null);
  const [saveOpen, setSaveOpen] = React.useState(false);
  const [saving, setSaving] = React.useState(false);

  const load = React.useCallback(async () => {
    try {
      setGen(await api.getSyntheticGeneration(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load generation.");
    }
  }, [id]);

  React.useEffect(() => {
    void load();
  }, [load]);

  React.useEffect(() => {
    if (!gen || !ACTIVE.has(gen.status)) return;
    const t = setInterval(() => void load(), 4000);
    return () => clearInterval(t);
  }, [gen, load]);

  const rows = gen?.preview_rows ?? [];

  async function handleEditSave(updated: SyntheticGeneratedRow) {
    if (!gen) return;
    const next = rows.map((r) => (r.temp_id === updated.temp_id ? updated : r));
    setEditRow(null);
    try {
      await api.updateSyntheticGenerationRows(gen.id, next);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update row.");
    }
  }

  async function handleDeleteRow(tempId: string) {
    if (!gen) return;
    try {
      await api.deleteSyntheticGenerationRow(gen.id, tempId);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete row.");
    }
  }

  async function handleSave(payload: SyntheticGenerationSaveRequest) {
    if (!gen) return;
    setSaving(true);
    try {
      const { dataset } = await api.saveSyntheticGeneration(gen.id, payload);
      setSavedDatasetId(dataset.id);
      setSaveOpen(false);
      setNotice("Saved as a dataset.");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save dataset.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCancel() {
    if (!gen || !window.confirm("Cancel this generation?")) return;
    try {
      await api.cancelSyntheticGeneration(gen.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to cancel.");
    }
  }

  async function handleDelete() {
    if (!gen || !window.confirm("Delete this generation? This cannot be undone."))
      return;
    try {
      await api.deleteSyntheticGeneration(gen.id);
      window.location.href = "/synthetic";
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete generation.");
    }
  }

  const isActive = gen ? ACTIVE.has(gen.status) : false;
  const datasetLink = savedDatasetId ?? gen?.dataset_id ?? null;

  return (
    <DashboardShell
      title={gen?.name ?? "Synthetic Generation"}
      description="Generate, validate, edit, and save a synthetic evaluation dataset."
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <Link href="/synthetic">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to Synthetic
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          {gen && <SyntheticStatusBadge status={gen.status} />}
          {gen?.status === "completed" && (
            <Button size="sm" onClick={() => setSaveOpen(true)}>
              <Save className="h-4 w-4" />
              Save as dataset
            </Button>
          )}
          {isActive && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleCancel}
              className="text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Ban className="h-4 w-4" />
              Cancel
            </Button>
          )}
          {gen && gen.status !== "saved" && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleDelete}
              className="text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Trash2 className="h-4 w-4" />
              Delete
            </Button>
          )}
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}
      {notice && (
        <Alert intent="success" className="mb-6">
          {notice}
        </Alert>
      )}

      {datasetLink && (
        <Alert intent="success" title="Saved as a dataset" className="mb-6">
          <Link
            href={`/datasets/${datasetLink}`}
            className="inline-flex items-center gap-1 text-primary hover:underline"
          >
            <Database className="h-4 w-4" />
            View dataset
          </Link>
        </Alert>
      )}

      {gen?.status === "failed" && gen.error && (
        <Alert intent="danger" title="Generation failed" className="mb-6">
          {gen.error}
        </Alert>
      )}

      {gen && (
        <>
          <div className="mb-6">
            <SyntheticProgressCard gen={gen} />
          </div>

          <Card className="mb-6">
            <CardContent className="p-5">
              <h2 className="mb-3 text-sm font-semibold">Configuration</h2>
              <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-xs text-muted-foreground">Dataset type</dt>
                  <dd className="mt-0.5">
                    {SYNTHETIC_DATASET_TYPE_LABELS[gen.dataset_type] ??
                      gen.dataset_type}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Domain</dt>
                  <dd className="mt-0.5">{gen.domain}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Requested rows</dt>
                  <dd className="mt-0.5">{gen.requested_count}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          <Card className="mb-6">
            <CardContent className="p-5">
              <h2 className="mb-3 text-sm font-semibold">Validation issues</h2>
              <SyntheticValidationPanel issues={gen.issues} />
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-0">
              <div className="border-b border-border px-5 py-3">
                <h2 className="text-sm font-semibold">Generated rows</h2>
              </div>
              <SyntheticPreviewTable
                rows={rows}
                readOnly={gen.status === "saved"}
                onEdit={(r) => setEditRow(r)}
                onDelete={handleDeleteRow}
              />
            </CardContent>
          </Card>
        </>
      )}

      <SyntheticRowEditDialog
        open={editRow !== null}
        row={editRow}
        onClose={() => setEditRow(null)}
        onSave={handleEditSave}
      />
      <SyntheticSaveDialog
        open={saveOpen}
        validCount={gen?.valid_count ?? 0}
        defaultName={gen?.name ?? (gen ? `${gen.domain} ${gen.dataset_type}` : "")}
        saving={saving}
        onClose={() => setSaveOpen(false)}
        onSave={handleSave}
      />
    </DashboardShell>
  );
}
