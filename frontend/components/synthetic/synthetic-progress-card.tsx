"use client";

import { Loader2 } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import type { SyntheticGeneration } from "@/types";

const ACTIVE = new Set(["pending", "running"]);

export function SyntheticProgressCard({ gen }: { gen: SyntheticGeneration }) {
  const isActive = ACTIVE.has(gen.status);
  const cards = [
    { label: "Requested", value: gen.requested_count },
    { label: "Generated", value: gen.generated_count },
    { label: "Valid", value: gen.valid_count, good: gen.valid_count > 0 },
    {
      label: "Duplicates",
      value: gen.duplicate_count,
      warn: gen.duplicate_count > 0,
    },
    { label: "Issues", value: gen.issue_count, warn: gen.issue_count > 0 },
  ];

  return (
    <Card>
      <CardContent className="p-5">
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {cards.map((c) => (
            <div key={c.label} className="rounded-md border border-border p-3">
              <p className="text-xs text-muted-foreground">{c.label}</p>
              <p
                className={`mt-1 text-lg font-semibold tracking-tight ${
                  c.good
                    ? "text-[hsl(var(--success))]"
                    : c.warn
                      ? "text-[hsl(var(--warning))]"
                      : ""
                }`}
              >
                {c.value}
              </p>
            </div>
          ))}
        </div>

        <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
          <div
            className="h-full rounded-full bg-primary transition-all"
            style={{ width: `${Math.min(100, gen.progress_percent)}%` }}
          />
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
          <span>{gen.progress_percent}% complete</span>
          {isActive && (
            <span className="flex items-center gap-1 text-primary">
              <Loader2 className="h-3 w-3 animate-spin" />
              Auto-refreshing…
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
