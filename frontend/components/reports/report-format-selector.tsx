"use client";

import { Label } from "@/components/ui/label";
import { REPORT_FORMATS, type ReportFormat } from "@/types";

const FORMAT_LABELS: Record<ReportFormat, string> = {
  html: "HTML",
  json: "JSON",
  csv: "CSV",
  pdf: "PDF",
  markdown: "Markdown",
};

interface ReportFormatSelectorProps {
  selected: ReportFormat[];
  onChange: (formats: ReportFormat[]) => void;
}

export function ReportFormatSelector({
  selected,
  onChange,
}: ReportFormatSelectorProps) {
  function toggle(fmt: ReportFormat) {
    onChange(
      selected.includes(fmt) ? selected.filter((f) => f !== fmt) : [...selected, fmt]
    );
  }

  return (
    <div>
      <Label>Formats</Label>
      <div className="mt-1.5 flex flex-wrap gap-2">
        {REPORT_FORMATS.map((fmt) => {
          const active = selected.includes(fmt);
          return (
            <button
              key={fmt}
              type="button"
              onClick={() => toggle(fmt)}
              aria-pressed={active}
              className={
                "rounded-md border px-3 py-1.5 text-sm font-medium transition-colors " +
                (active
                  ? "border-primary bg-primary/15 text-primary"
                  : "border-border text-muted-foreground hover:bg-accent")
              }
            >
              {FORMAT_LABELS[fmt]}
            </button>
          );
        })}
      </div>
    </div>
  );
}
