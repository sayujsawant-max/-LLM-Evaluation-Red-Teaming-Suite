"use client";

import { Pencil, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Sparkles } from "lucide-react";
import type { SyntheticGeneratedRow, SyntheticRowValidationStatus } from "@/types";

const STATUS_VARIANT: Record<
  SyntheticRowValidationStatus,
  "success" | "warning" | "danger"
> = {
  valid: "success",
  warning: "warning",
  error: "danger",
};

function truncate(value: string | null | undefined, max = 120): string {
  if (!value) return "—";
  return value.length > max ? `${value.slice(0, max)}…` : value;
}

interface SyntheticPreviewTableProps {
  rows: SyntheticGeneratedRow[];
  onEdit?: (row: SyntheticGeneratedRow) => void;
  onDelete?: (tempId: string) => void;
  readOnly?: boolean;
}

export function SyntheticPreviewTable({
  rows,
  onEdit,
  onDelete,
  readOnly = false,
}: SyntheticPreviewTableProps) {
  if (rows.length === 0) {
    return (
      <EmptyState
        icon={Sparkles}
        title="No rows yet"
        description="Generated rows will appear here once the job completes."
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-muted-foreground">
            <th className="px-4 py-2.5 font-medium">Input</th>
            <th className="px-4 py-2.5 font-medium">Context</th>
            <th className="px-4 py-2.5 font-medium">Expected output</th>
            <th className="px-4 py-2.5 font-medium">Difficulty</th>
            <th className="px-4 py-2.5 font-medium">Tags</th>
            <th className="px-4 py-2.5 font-medium">Status</th>
            {!readOnly && <th className="px-4 py-2.5 font-medium">Actions</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const difficulty = (row.metadata?.difficulty as string) ?? "—";
            const tags = Array.isArray(row.metadata?.tags)
              ? (row.metadata.tags as string[])
              : [];
            return (
              <tr
                key={row.temp_id}
                className="border-b border-border/60 align-top last:border-0"
              >
                <td className="max-w-xs px-4 py-3">{truncate(row.input)}</td>
                <td className="max-w-xs px-4 py-3 text-muted-foreground">
                  {truncate(row.context, 80)}
                </td>
                <td className="max-w-xs px-4 py-3 text-muted-foreground">
                  {truncate(row.expected_output, 80)}
                </td>
                <td className="px-4 py-3 capitalize">{difficulty}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {tags.slice(0, 3).map((t) => (
                      <Badge key={t} variant="outline" className="text-[11px]">
                        {t}
                      </Badge>
                    ))}
                    {tags.length === 0 && (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <Badge variant={STATUS_VARIANT[row.validation_status]}>
                    {row.validation_status}
                  </Badge>
                </td>
                {!readOnly && (
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1">
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8"
                        aria-label="Edit row"
                        onClick={() => onEdit?.(row)}
                      >
                        <Pencil className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-muted-foreground hover:text-[hsl(var(--danger))]"
                        aria-label="Delete row"
                        onClick={() => onDelete?.(row.temp_id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
