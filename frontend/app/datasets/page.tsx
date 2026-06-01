"use client";

import * as React from "react";
import { RefreshCw, Search, Upload } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { DatasetCard } from "@/components/datasets/dataset-card";
import { DatasetEmptyState } from "@/components/datasets/dataset-empty-state";
import { DatasetUploadDialog } from "@/components/datasets/dataset-upload-dialog";
import { DatasetVersionDialog } from "@/components/datasets/dataset-version-dialog";
import { api } from "@/lib/api";
import type { Dataset } from "@/types";

export default function DatasetsPage() {
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [search, setSearch] = React.useState("");
  const [domain, setDomain] = React.useState("");
  const [format, setFormat] = React.useState("");

  const [uploadOpen, setUploadOpen] = React.useState(false);
  const [versioning, setVersioning] = React.useState<Dataset | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listDatasets({
        search: search || undefined,
        domain: domain || undefined,
        format: format || undefined,
      });
      setDatasets(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load datasets.");
    } finally {
      setLoading(false);
    }
  }, [search, domain, format]);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleDelete(dataset: Dataset) {
    if (!window.confirm(`Delete dataset “${dataset.name}” and all its rows?`)) return;
    setError(null);
    try {
      await api.deleteDataset(dataset.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete dataset.");
    }
  }

  return (
    <DashboardShell
      title="Datasets"
      description="Upload, validate, preview, and version golden datasets for LLM evaluation."
    >
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name or description…"
              className="pl-9"
            />
          </div>
          <Input
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            placeholder="Domain"
            className="w-36"
          />
          <Select
            value={format}
            onChange={(e) => setFormat(e.target.value)}
            className="w-36"
          >
            <option value="">All formats</option>
            <option value="jsonl">JSONL</option>
            <option value="csv">CSV</option>
          </Select>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Button size="sm" onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" />
            Upload Dataset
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
                <div className="mt-3 h-3 w-1/2 rounded bg-secondary" />
                <div className="mt-6 h-8 w-full rounded bg-secondary" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : datasets.length === 0 ? (
        <DatasetEmptyState onUpload={() => setUploadOpen(true)} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {datasets.map((d) => (
            <DatasetCard
              key={d.id}
              dataset={d}
              onVersion={setVersioning}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      <DatasetUploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={load}
      />
      <DatasetVersionDialog
        dataset={versioning}
        onClose={() => setVersioning(null)}
        onCreated={() => void load()}
      />
    </DashboardShell>
  );
}
