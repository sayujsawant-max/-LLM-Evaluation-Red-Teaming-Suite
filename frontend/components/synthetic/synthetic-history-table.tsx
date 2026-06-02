"use client";

import Link from "next/link";
import { Sparkles } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";
import { SyntheticStatusBadge } from "@/components/synthetic/synthetic-status-badge";
import { SYNTHETIC_DATASET_TYPE_LABELS, type SyntheticGeneration } from "@/types";

function formatDate(value: string): string {
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}

export function SyntheticHistoryTable({
  generations,
}: {
  generations: SyntheticGeneration[];
}) {
  if (generations.length === 0) {
    return (
      <EmptyState
        icon={Sparkles}
        title="No generations yet"
        description="Start a generation above to create your first synthetic dataset."
      />
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-card/40 text-left text-xs text-muted-foreground">
            <th className="px-4 py-2.5 font-medium">Name</th>
            <th className="px-4 py-2.5 font-medium">Type</th>
            <th className="px-4 py-2.5 font-medium">Domain</th>
            <th className="px-4 py-2.5 font-medium">Status</th>
            <th className="px-4 py-2.5 font-medium">Valid / Requested</th>
            <th className="px-4 py-2.5 font-medium">Created</th>
          </tr>
        </thead>
        <tbody>
          {generations.map((g) => (
            <tr
              key={g.id}
              className="border-b border-border/60 transition-colors last:border-0 hover:bg-accent/40"
            >
              <td className="px-4 py-3 font-medium">
                <Link href={`/synthetic/${g.id}`} className="hover:text-primary">
                  {g.name || "Untitled generation"}
                </Link>
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {SYNTHETIC_DATASET_TYPE_LABELS[g.dataset_type] ?? g.dataset_type}
              </td>
              <td className="px-4 py-3 text-muted-foreground">{g.domain}</td>
              <td className="px-4 py-3">
                <SyntheticStatusBadge status={g.status} />
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {g.valid_count} / {g.requested_count}
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {formatDate(g.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
