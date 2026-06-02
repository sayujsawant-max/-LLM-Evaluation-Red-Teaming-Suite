"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { FilePlus2, Search } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ReportCard } from "@/components/reports/report-card";
import { ReportEmptyState } from "@/components/reports/report-empty-state";
import { ReportGenerateDialog } from "@/components/reports/report-generate-dialog";
import { ReportShareDialog } from "@/components/reports/report-share-dialog";
import { api } from "@/lib/api";
import { REPORT_TYPES, REPORT_TYPE_LABELS, type ReportArtifact } from "@/types";

export default function ReportsPage() {
  const router = useRouter();
  const [reports, setReports] = React.useState<ReportArtifact[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [typeFilter, setTypeFilter] = React.useState("");
  const [search, setSearch] = React.useState("");

  const [genOpen, setGenOpen] = React.useState(false);
  const [shareTarget, setShareTarget] = React.useState<ReportArtifact | null>(null);
  const [shareUrl, setShareUrl] = React.useState<string | null>(null);
  const [enabling, setEnabling] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const resp = await api.listReports(typeFilter ? { report_type: typeFilter } : {});
      setReports(resp.items);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, [typeFilter]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const filtered = reports.filter((r) =>
    search ? r.title.toLowerCase().includes(search.toLowerCase()) : true
  );

  async function openShare(report: ReportArtifact) {
    setShareTarget(report);
    setShareUrl(report.share_url);
    if (!report.is_shareable) {
      setEnabling(true);
      try {
        const resp = await api.shareReport(report.id);
        setShareUrl(resp.share_url);
        await load();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to enable sharing.");
      } finally {
        setEnabling(false);
      }
    }
  }

  async function handleDelete(report: ReportArtifact) {
    if (!window.confirm(`Delete report "${report.title}"?`)) return;
    try {
      await api.deleteReport(report.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete report.");
    }
  }

  return (
    <DashboardShell
      title="Reports"
      description="Generate shareable reports for eval runs, red-team runs, synthetic datasets, CI gates, and leaderboards."
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search reports…"
              className="pl-9"
            />
          </div>
          <Select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="w-48"
          >
            <option value="">All types</option>
            {REPORT_TYPES.map((t) => (
              <option key={t} value={t}>
                {REPORT_TYPE_LABELS[t]}
              </option>
            ))}
          </Select>
        </div>
        <Button onClick={() => setGenOpen(true)}>
          <FilePlus2 className="h-4 w-4" />
          Generate Report
        </Button>
      </div>

      {error && (
        <Alert intent="danger" title="Something went wrong" className="mb-6">
          {error}
        </Alert>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading reports…</p>
      ) : filtered.length === 0 ? (
        <ReportEmptyState />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((r) => (
            <ReportCard
              key={r.id}
              report={r}
              onShare={openShare}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      <ReportGenerateDialog
        open={genOpen}
        onClose={() => setGenOpen(false)}
        onGenerated={(id) => {
          setGenOpen(false);
          router.push(`/reports/${id}`);
        }}
      />
      <ReportShareDialog
        open={shareTarget !== null}
        shareUrl={shareUrl}
        enabling={enabling}
        onClose={() => setShareTarget(null)}
        onEnable={() => shareTarget && openShare(shareTarget)}
      />
    </DashboardShell>
  );
}
