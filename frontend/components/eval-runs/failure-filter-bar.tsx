"use client";

import { Search } from "lucide-react";

import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { METRIC_CATALOG } from "@/types";

export interface FailureFilters {
  metric: string;
  severity: string;
  search: string;
}

const SEVERITIES = ["critical", "high", "medium", "low"];

export function FailureFilterBar({
  filters,
  onChange,
}: {
  filters: FailureFilters;
  onChange: (next: Partial<FailureFilters>) => void;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2">
      <div className="relative min-w-[220px] flex-1">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          value={filters.search}
          onChange={(e) => onChange({ search: e.target.value })}
          placeholder="Search input or output…"
          className="pl-9"
        />
      </div>
      <Select
        value={filters.metric}
        onChange={(e) => onChange({ metric: e.target.value })}
        className="w-52"
      >
        <option value="">All metrics</option>
        {METRIC_CATALOG.map((m) => (
          <option key={m.name} value={m.name}>
            {m.label}
          </option>
        ))}
      </Select>
      <Select
        value={filters.severity}
        onChange={(e) => onChange({ severity: e.target.value })}
        className="w-40"
      >
        <option value="">All severities</option>
        {SEVERITIES.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </Select>
    </div>
  );
}
