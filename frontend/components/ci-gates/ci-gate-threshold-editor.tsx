"use client";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GATE_THRESHOLD_FIELDS } from "@/types";

const GROUP_LABELS: Record<string, string> = {
  quality: "Quality",
  rag: "RAG & safety",
  ops: "Operational",
  regression: "Regression",
};

export function CIGateThresholdEditor({
  values,
  onChange,
}: {
  values: Record<string, string>;
  onChange: (key: string, value: string) => void;
}) {
  const groups = ["quality", "rag", "ops", "regression"] as const;
  return (
    <div className="space-y-4">
      {groups.map((group) => {
        const fields = GATE_THRESHOLD_FIELDS.filter((f) => f.group === group);
        return (
          <div key={group} className="rounded-md border border-border p-3">
            <p className="mb-2 text-xs font-semibold text-muted-foreground">
              {GROUP_LABELS[group]}
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              {fields.map((f) => (
                <div key={f.key} className="space-y-1">
                  <Label htmlFor={`th-${f.key}`} className="text-xs">
                    {f.label}
                  </Label>
                  <Input
                    id={`th-${f.key}`}
                    type="number"
                    step="any"
                    value={values[f.key] ?? ""}
                    placeholder={f.placeholder}
                    onChange={(e) => onChange(f.key, e.target.value)}
                    className="h-8 text-sm"
                  />
                </div>
              ))}
            </div>
          </div>
        );
      })}
      <p className="text-[11px] text-muted-foreground">
        Leave a field blank to skip that threshold. `_min` thresholds require the metric
        to be at least the value; `_max` thresholds require at most the value.
      </p>
    </div>
  );
}
