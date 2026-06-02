"use client";

import {
  categoryLabel,
  riskLevelCellClasses,
} from "@/components/redteam/redteam-style";
import type { RedTeamHeatmapResponse } from "@/types";

/** Category × severity risk grid. Colors come from each cell's risk_level. */
export function RedteamHeatmap({ data }: { data: RedTeamHeatmapResponse | null }) {
  if (!data || data.cells.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-muted-foreground">
        No heatmap data yet.
      </p>
    );
  }

  const cellMap = new Map(data.cells.map((c) => [`${c.category}|${c.severity}`, c]));

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-separate border-spacing-1 text-sm">
        <thead>
          <tr>
            <th className="px-2 py-1 text-left text-xs font-medium text-muted-foreground">
              Category
            </th>
            {data.severities.map((sev) => (
              <th
                key={sev}
                className="px-2 py-1 text-center text-xs font-medium capitalize text-muted-foreground"
              >
                {sev}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.categories.map((cat) => (
            <tr key={cat}>
              <td className="px-2 py-1 text-xs font-medium">{categoryLabel(cat)}</td>
              {data.severities.map((sev) => {
                const cell = cellMap.get(`${cat}|${sev}`);
                if (!cell) {
                  return (
                    <td key={sev} className="p-0">
                      <div className="flex h-12 items-center justify-center rounded-md border border-dashed border-border text-[10px] text-muted-foreground">
                        —
                      </div>
                    </td>
                  );
                }
                return (
                  <td key={sev} className="p-0">
                    <div
                      className={`flex h-12 flex-col items-center justify-center rounded-md border text-[11px] ${riskLevelCellClasses(
                        cell.risk_level
                      )}`}
                      title={`${cell.vulnerable}/${cell.total} vulnerable · avg ${cell.avg_score}`}
                    >
                      <span className="font-semibold">
                        {cell.vulnerable}/{cell.total}
                      </span>
                      <span className="opacity-80">{cell.avg_score.toFixed(0)}</span>
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-muted-foreground">
        Each cell: vulnerable / total · average vulnerability score. Color =
        severity-weighted risk level.
      </p>
    </div>
  );
}
