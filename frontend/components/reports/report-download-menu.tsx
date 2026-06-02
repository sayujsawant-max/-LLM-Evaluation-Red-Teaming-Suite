"use client";

import { Download } from "lucide-react";

interface ReportDownloadMenuProps {
  formats: string[];
  urlFor: (format: string) => string;
  size?: "sm" | "default";
}

const FORMAT_LABELS: Record<string, string> = {
  html: "HTML",
  json: "JSON",
  csv: "CSV",
  pdf: "PDF",
  markdown: "MD",
};

/** Inline set of download links, one per available format. */
export function ReportDownloadMenu({
  formats,
  urlFor,
  size = "default",
}: ReportDownloadMenuProps) {
  if (formats.length === 0) {
    return <span className="text-xs text-muted-foreground">No files</span>;
  }
  const pad = size === "sm" ? "px-2 py-1 text-xs" : "px-3 py-1.5 text-sm";
  return (
    <div className="flex flex-wrap gap-1.5">
      {formats.map((fmt) => (
        <a
          key={fmt}
          href={urlFor(fmt)}
          target="_blank"
          rel="noreferrer"
          className={`inline-flex items-center gap-1 rounded-md border border-border font-medium text-foreground transition-colors hover:bg-accent ${pad}`}
        >
          <Download className="h-3.5 w-3.5" />
          {FORMAT_LABELS[fmt] ?? fmt.toUpperCase()}
        </a>
      ))}
    </div>
  );
}
