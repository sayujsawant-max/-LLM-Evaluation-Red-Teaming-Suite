"use client";

import Link from "next/link";
import { Eye, Share2, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ReportDownloadMenu } from "@/components/reports/report-download-menu";
import { api } from "@/lib/api";
import { REPORT_TYPE_LABELS, type ReportArtifact } from "@/types";

function formatDate(value: string): string {
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}

interface ReportCardProps {
  report: ReportArtifact;
  onShare: (report: ReportArtifact) => void;
  onDelete: (report: ReportArtifact) => void;
}

export function ReportCard({ report, onShare, onDelete }: ReportCardProps) {
  const formats = Object.keys(report.formats || {});
  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <Link
              href={`/reports/${report.id}`}
              className="font-medium hover:text-primary"
            >
              {report.title}
            </Link>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Badge variant="secondary">
                {REPORT_TYPE_LABELS[report.report_type] ?? report.report_type}
              </Badge>
              {report.source_id && (
                <span className="font-mono">src {report.source_id.slice(0, 8)}</span>
              )}
              {report.is_shareable && <Badge variant="success">Shared</Badge>}
              <span>{formatDate(report.created_at)}</span>
            </div>
          </div>
        </div>

        <div className="mt-4">
          <ReportDownloadMenu
            formats={formats}
            urlFor={(fmt) => api.reportDownloadUrl(report.id, fmt)}
            size="sm"
          />
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Link href={`/reports/${report.id}`}>
            <Button variant="outline" size="sm">
              <Eye className="h-4 w-4" />
              View
            </Button>
          </Link>
          <Button variant="outline" size="sm" onClick={() => onShare(report)}>
            <Share2 className="h-4 w-4" />
            {report.is_shareable ? "Share link" : "Share"}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onDelete(report)}
            className="text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
