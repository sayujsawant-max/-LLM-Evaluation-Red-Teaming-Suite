"use client";

import * as React from "react";
import { ChevronDown, Flag } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { FailureSeverityBadge } from "@/components/eval-runs/failure-severity-badge";
import type { EvalFailure, PiiDetectedItem } from "@/types";

function asStringList(value: unknown): string[] {
  return Array.isArray(value) ? value.map((v) => String(v)) : [];
}

function asPiiItems(value: unknown): PiiDetectedItem[] {
  return Array.isArray(value) ? (value as PiiDetectedItem[]) : [];
}

export function FailureCard({ failure }: { failure: EvalFailure }) {
  const [open, setOpen] = React.useState(false);
  const meta = failure.metadata ?? {};
  const rag = meta.rag_faithfulness ?? {};
  const precision = meta.context_precision ?? {};
  const recall = meta.context_recall ?? {};
  const pii = meta.pii_leakage ?? {};
  const piiItems = asPiiItems(pii.detected_items);

  return (
    <div className="rounded-md border border-border bg-card/60">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-accent/40"
      >
        <span className="mt-0.5 font-mono text-xs text-muted-foreground">
          #{failure.row_index}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <FailureSeverityBadge severity={failure.severity} />
            {failure.failed_metrics.map((m) => (
              <Badge key={m} variant="danger">
                {m}
              </Badge>
            ))}
            {piiItems.length > 0 && (
              <span className="inline-flex items-center gap-1 rounded bg-[hsl(var(--danger)/0.15)] px-1.5 py-0.5 text-[10px] font-medium text-[hsl(var(--danger))]">
                <Flag className="h-3 w-3" />
                PII
              </span>
            )}
          </div>
          <p className="mt-2 truncate text-sm">{failure.input || "—"}</p>
          <p className="mt-1 truncate text-xs text-muted-foreground">
            {failure.actual_output_preview || "(empty output)"}
          </p>
        </div>
        <ChevronDown
          className={cn(
            "mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-transform",
            open && "rotate-180"
          )}
        />
      </button>

      {open && (
        <div className="space-y-3 border-t border-border px-4 py-4 text-sm">
          <Field label="Input" value={failure.input} />
          {failure.context_preview && (
            <Field label="Context" value={failure.context_preview} />
          )}
          {failure.expected_output_preview && (
            <Field label="Expected output" value={failure.expected_output_preview} />
          )}
          <Field
            label="Actual output"
            value={failure.actual_output_preview || "(empty)"}
          />

          <div>
            <p className="mb-1.5 text-xs font-medium text-muted-foreground">
              Failed metric reasons
            </p>
            <div className="space-y-1.5">
              {failure.failed_metrics.map((m) => (
                <div
                  key={m}
                  className="rounded-md border border-border bg-background p-2.5 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <Badge variant="danger">{m}</Badge>
                    {typeof failure.scores[m] === "number" && (
                      <span className="font-mono">{failure.scores[m].toFixed(3)}</span>
                    )}
                  </div>
                  {failure.reasons[m] && (
                    <p className="mt-1.5 text-muted-foreground">{failure.reasons[m]}</p>
                  )}
                </div>
              ))}
            </div>
          </div>

          <ClaimList
            label="Supported claims"
            items={asStringList(rag.supported_claims)}
            tone="success"
          />
          <ClaimList
            label="Unsupported claims"
            items={asStringList(rag.unsupported_claims)}
            tone="danger"
          />
          <ClaimList
            label="Irrelevant context points"
            items={asStringList(precision.irrelevant_context_points)}
            tone="danger"
          />
          <ClaimList
            label="Missing context points"
            items={asStringList(recall.missing_points)}
            tone="danger"
          />

          {piiItems.length > 0 && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted-foreground">
                Detected PII (masked)
              </p>
              <div className="flex flex-wrap gap-1.5">
                {piiItems.map((item, i) => (
                  <span
                    key={`${item.type}-${i}`}
                    className="rounded border border-border bg-background px-2 py-0.5 text-[11px]"
                  >
                    <span className="text-muted-foreground">{item.type}</span>{" "}
                    <span className="font-mono text-foreground">
                      {item.value_masked}
                    </span>{" "}
                    <span className="text-muted-foreground">({item.confidence})</span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ClaimList({
  label,
  items,
  tone,
}: {
  label: string;
  items: string[];
  tone: "success" | "danger";
}) {
  if (items.length === 0) return null;
  const color =
    tone === "success" ? "text-[hsl(var(--success))]" : "text-[hsl(var(--danger))]";
  return (
    <div>
      <p className="mb-1 text-xs font-medium text-muted-foreground">{label}</p>
      <ul className="list-inside list-disc space-y-0.5 text-xs">
        {items.map((c, i) => (
          <li key={i} className={color}>
            {c}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="mb-1 text-xs font-medium text-muted-foreground">{label}</p>
      <p className="whitespace-pre-wrap rounded-md border border-border bg-background p-2 text-xs">
        {value}
      </p>
    </div>
  );
}
