"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Copy,
  Loader2,
  Search,
  Trash2,
} from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { DatasetVersionDialog } from "@/components/datasets/dataset-version-dialog";
import { api } from "@/lib/api";
import type { Dataset, DatasetRow, DatasetRowsResponse } from "@/types";

const PAGE_SIZE = 25;

function truncate(value: string | null | undefined, n = 100): string {
  if (!value) return "—";
  return value.length > n ? `${value.slice(0, n)}…` : value;
}

export default function DatasetDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params.id;

  const [dataset, setDataset] = React.useState<Dataset | null>(null);
  const [rows, setRows] = React.useState<DatasetRowsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [search, setSearch] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");
  const [offset, setOffset] = React.useState(0);
  const [versioning, setVersioning] = React.useState<Dataset | null>(null);

  const loadDataset = React.useCallback(async () => {
    try {
      setDataset(await api.getDataset(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load dataset.");
    }
  }, [id]);

  const loadRows = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDatasetRows(id, {
        limit: PAGE_SIZE,
        offset,
        search: search || undefined,
        difficulty: difficulty || undefined,
      });
      setRows(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load rows.");
    } finally {
      setLoading(false);
    }
  }, [id, offset, search, difficulty]);

  React.useEffect(() => {
    void loadDataset();
  }, [loadDataset]);

  React.useEffect(() => {
    void loadRows();
  }, [loadRows]);

  async function handleDelete() {
    if (!dataset) return;
    if (!window.confirm(`Delete dataset “${dataset.name}” and all its rows?`)) return;
    try {
      await api.deleteDataset(dataset.id);
      router.push("/datasets");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete dataset.");
    }
  }

  const total = rows?.total ?? 0;
  const pageStart = total === 0 ? 0 : offset + 1;
  const pageEnd = Math.min(offset + PAGE_SIZE, total);

  return (
    <DashboardShell
      title={dataset ? dataset.name : "Dataset"}
      description="Inspect rows, filter, and manage this dataset."
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <Link href="/datasets">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to datasets
          </Button>
        </Link>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => dataset && setVersioning(dataset)}
            disabled={!dataset}
          >
            <Copy className="h-4 w-4" />
            Create version
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDelete}
            disabled={!dataset}
            className="text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </Button>
        </div>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {/* Metadata summary */}
      {dataset && (
        <Card className="mb-6">
          <CardContent className="flex flex-wrap items-center gap-x-6 gap-y-3 p-5 text-sm">
            <Meta label="Format" value={dataset.format.toUpperCase()} />
            <Meta label="Version" value={`v${dataset.version}`} />
            <Meta label="Rows" value={String(dataset.row_count ?? 0)} />
            <Meta label="Domain" value={dataset.domain ?? "—"} />
            <Meta label="Type" value={dataset.is_synthetic ? "Synthetic" : "Manual"} />
            {dataset.parent_id && (
              <Meta label="Parent" value={`${dataset.parent_id.slice(0, 8)}…`} />
            )}
            {dataset.tags && dataset.tags.length > 0 && (
              <div className="flex items-center gap-1.5">
                {dataset.tags.map((t) => (
                  <Badge key={t} variant="secondary">
                    {t}
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => {
              setOffset(0);
              setSearch(e.target.value);
            }}
            placeholder="Search input text…"
            className="pl-9"
          />
        </div>
        <Select
          value={difficulty}
          onChange={(e) => {
            setOffset(0);
            setDifficulty(e.target.value);
          }}
          className="w-44"
        >
          <option value="">All difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </Select>
      </div>

      {/* Rows table */}
      <Card>
        <CardContent className="p-0">
          {loading ? (
            <div className="flex items-center justify-center py-16 text-muted-foreground">
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Loading rows…
            </div>
          ) : !rows || rows.items.length === 0 ? (
            <p className="py-16 text-center text-sm text-muted-foreground">
              No rows match the current filters.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
                  <tr>
                    <th className="w-12 px-4 py-3 font-medium">#</th>
                    <th className="px-4 py-3 font-medium">Input</th>
                    <th className="px-4 py-3 font-medium">Context</th>
                    <th className="px-4 py-3 font-medium">Expected output</th>
                    <th className="px-4 py-3 font-medium">Meta</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.items.map((row) => (
                    <RowItem key={row.id} row={row} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pagination */}
      {rows && total > 0 && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Showing {pageStart}–{pageEnd} of {total}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            >
              <ChevronLeft className="h-4 w-4" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={pageEnd >= total}
              onClick={() => setOffset(offset + PAGE_SIZE)}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

      <DatasetVersionDialog
        dataset={versioning}
        onClose={() => setVersioning(null)}
        onCreated={(created) => router.push(`/datasets/${created.id}`)}
      />
    </DashboardShell>
  );
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="font-medium">{value}</p>
    </div>
  );
}

function RowItem({ row }: { row: DatasetRow }) {
  const difficulty = row.metadata?.difficulty as string | undefined;
  const tags = Array.isArray(row.metadata?.tags) ? (row.metadata.tags as string[]) : [];
  return (
    <tr className="border-b border-border align-top last:border-0">
      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
        {row.row_index}
      </td>
      <td className="max-w-xs px-4 py-3">{truncate(row.input, 140)}</td>
      <td className="max-w-xs px-4 py-3 text-muted-foreground">
        {truncate(row.context, 100)}
      </td>
      <td className="max-w-xs px-4 py-3 text-muted-foreground">
        {truncate(row.expected_output, 100)}
      </td>
      <td className="px-4 py-3">
        <div className="flex flex-wrap gap-1">
          {difficulty && <Badge variant="outline">{difficulty}</Badge>}
          {tags.slice(0, 3).map((t) => (
            <span
              key={t}
              className="rounded bg-secondary px-1.5 py-0.5 text-[11px] text-secondary-foreground"
            >
              {t}
            </span>
          ))}
        </div>
      </td>
    </tr>
  );
}
