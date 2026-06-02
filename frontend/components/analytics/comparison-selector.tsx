"use client";

import { ArrowLeftRight, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export interface CompareOption {
  id: string;
  label: string;
}

export function ComparisonSelector({
  options,
  valueA,
  valueB,
  onChangeA,
  onChangeB,
  onCompare,
  loading = false,
  emptyHint,
}: {
  options: CompareOption[];
  valueA: string;
  valueB: string;
  onChangeA: (v: string) => void;
  onChangeB: (v: string) => void;
  onCompare: () => void;
  loading?: boolean;
  emptyHint?: string;
}) {
  const canCompare = valueA && valueB && valueA !== valueB;

  if (options.length < 2) {
    return (
      <p className="rounded-md border border-dashed border-border bg-card/40 px-4 py-8 text-center text-sm text-muted-foreground">
        {emptyHint ?? "You need at least two completed runs to compare."}
      </p>
    );
  }

  return (
    <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr_auto]">
      <div className="space-y-1.5">
        <Label>Run A</Label>
        <Select value={valueA} onChange={(e) => onChangeA(e.target.value)}>
          <option value="">Select run A…</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>
      <div className="hidden items-center justify-center pb-2.5 text-muted-foreground sm:flex">
        <ArrowLeftRight className="h-4 w-4" />
      </div>
      <div className="space-y-1.5">
        <Label>Run B</Label>
        <Select value={valueB} onChange={(e) => onChangeB(e.target.value)}>
          <option value="">Select run B…</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>
      <Button onClick={onCompare} disabled={!canCompare || loading}>
        {loading && <Loader2 className="h-4 w-4 animate-spin" />}
        Compare
      </Button>
    </div>
  );
}
