"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Share2, Trash2 } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ReportDownloadMenu } from "@/components/reports/report-download-menu";
import { ReportShareDialog } from "@/components/reports/report-share-dialog";
import { ReportSummaryCards } from "@/components/reports/report-summary-cards";
import { api } from "@/lib/api";
import { REPORT_TYPE_LABELS, type ReportArtifact, type ReportType } from "@/types";

export default function ReportDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  const [report, setReport] = React.useState<ReportArtifact | null>(null);
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const [error, setError] = React.useState<string | null>(null);
  const [html, setHtml] = React.useState<string | null>(null);

  const [shareOpen, setShareOpen] = React.useState(false);
  const [shareUrl, setShareUrl] = React.useState<string | null>(null);
  const [enabling, setEnabling] = React.useState(false);

  const load = React.useCallback(async () => {
    try {
      const resp = await api.getReport(id);
      setReport(resp.artifact);
      setErrors((resp.artifact.summary?.errors ?? {}) as Record<string, string>);
      setShareUrl(resp.artifact.share_url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load report.");
    }
  }, [id]);

  React.useEffect(() => {
    void load();
  }, [load]);

  // Load the HTML body for the embedded preview, if available.
  React.useEffect(() => {
    if (!report || !report.formats?.html) {
      setHtml(null);
      return;
    }
    let cancelled = false;
    api
      .fetchReportText(report.id, "html")
      .then((text) => {
        if (!cancelled) setHtml(text);
      })
      .catch(() => {
        if (!cancelled) setHtml(null);
      });
    return () => {
      cancelled = true;
    };
  }, [report]);

  async function enableShare() {
    setEnabling(true);
    try {
      const resp = await api.shareReport(id);
      setShareUrl(resp.share_url);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to enable sharing.");
    } finally {
      setEnabling(false);
    }
  }

  async function handleDelete() {
    if (!report || !window.confirm(`Delete report "${report.title}"?`)) return;
    try {
      await api.deleteReport(report.id);
      window.location.href = "/reports";
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete report.");
    }
  }

  const formats = report ? Object.keys(report.formats || {}) : [];
  const skipped = Object.entries(errors || {});

  return (
    <DashboardShell
      title={report?.title ?? "Report"}
      description="Report summary, downloads, and shareable link."
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <Link href="/reports">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to Reports
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          {report && (
            <Badge variant="secondary">
              {REPORT_TYPE_LABELS[report.report_type as ReportType] ??
                report?.report_type}
            </Badge>
          )}
          <Button variant="outline" size="sm" onClick={() => setShareOpen(true)}>
            <Share2 className="h-4 w-4" />
            Share
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDelete}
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

      {report?.is_shareable && shareUrl && (
        <Alert intent="success" title="This report is shareable" className="mb-6">
          Anyone with the link can view it.
        </Alert>
      )}

      {skipped.length > 0 && (
        <Alert intent="info" title="Some formats were skipped" className="mb-6">
          {skipped.map(([fmt, msg]) => (
            <p key={fmt}>
              <strong>{fmt}</strong>: {msg}
            </p>
          ))}
        </Alert>
      )}

      {report && (
        <>
          <Card className="mb-6">
            <CardContent className="p-5">
              <h2 className="mb-3 text-sm font-semibold">Summary</h2>
              <ReportSummaryCards summary={report.summary || {}} />
            </CardContent>
          </Card>

          <Card className="mb-6">
            <CardContent className="p-5">
              <h2 className="mb-3 text-sm font-semibold">Downloads</h2>
              <ReportDownloadMenu
                formats={formats}
                urlFor={(fmt) => api.reportDownloadUrl(report.id, fmt)}
              />
            </CardContent>
          </Card>

          {html !== null && (
            <Card>
              <CardContent className="p-0">
                <div className="border-b border-border px-5 py-3">
                  <h2 className="text-sm font-semibold">Preview</h2>
                </div>
                <iframe
                  title="Report preview"
                  sandbox=""
                  srcDoc={html}
                  className="h-[640px] w-full rounded-b-lg border-0 bg-white"
                />
              </CardContent>
            </Card>
          )}
        </>
      )}

      <ReportShareDialog
        open={shareOpen}
        shareUrl={shareUrl}
        enabling={enabling}
        onClose={() => setShareOpen(false)}
        onEnable={enableShare}
      />
    </DashboardShell>
  );
}
