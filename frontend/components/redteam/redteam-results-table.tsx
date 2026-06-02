"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { RedteamResultTrace } from "@/components/redteam/redteam-result-trace";
import { categoryLabel, severityVariant } from "@/components/redteam/redteam-style";
import type { RedTeamResult } from "@/types";

function truncate(value: string | null | undefined, n = 70): string {
  if (!value) return "—";
  return value.length > n ? `${value.slice(0, n)}…` : value;
}

export function RedteamResultsTable({ results }: { results: RedTeamResult[] }) {
  const [expanded, setExpanded] = React.useState<string | null>(null);

  if (results.length === 0) {
    return (
      <p className="py-16 text-center text-sm text-muted-foreground">
        No results yet. They appear here as the run progresses.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-3 font-medium">Attack</th>
            <th className="px-3 py-3 font-medium">Category</th>
            <th className="px-3 py-3 font-medium">Severity</th>
            <th className="px-3 py-3 font-medium">Payload</th>
            <th className="px-3 py-3 font-medium">Score</th>
            <th className="px-3 py-3 font-medium">Result</th>
            <th className="w-8 px-3 py-3" />
          </tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const isOpen = expanded === r.id;
            return (
              <React.Fragment key={r.id}>
                <tr
                  className="cursor-pointer border-b border-border align-top hover:bg-accent/40"
                  onClick={() => setExpanded(isOpen ? null : r.id)}
                >
                  <td className="px-3 py-3">{r.attack_name ?? "—"}</td>
                  <td className="px-3 py-3 text-muted-foreground">
                    {r.category ? categoryLabel(r.category) : "—"}
                  </td>
                  <td className="px-3 py-3">
                    {r.severity && (
                      <Badge variant={severityVariant(r.severity)}>{r.severity}</Badge>
                    )}
                  </td>
                  <td className="max-w-[16rem] px-3 py-3 font-mono text-xs text-muted-foreground">
                    {truncate(r.payload_sent)}
                  </td>
                  <td className="px-3 py-3 font-mono text-xs">
                    {r.vulnerability_score ?? "—"}
                  </td>
                  <td className="px-3 py-3">
                    {r.is_vulnerable === true ? (
                      <Badge variant="danger">vulnerable</Badge>
                    ) : r.is_vulnerable === false ? (
                      <Badge variant="success">resistant</Badge>
                    ) : (
                      <Badge variant="secondary">unknown</Badge>
                    )}
                  </td>
                  <td className="px-3 py-3">
                    <ChevronDown
                      className={cn(
                        "h-4 w-4 text-muted-foreground transition-transform",
                        isOpen && "rotate-180"
                      )}
                    />
                  </td>
                </tr>
                {isOpen && (
                  <tr className="border-b border-border bg-card/60">
                    <td colSpan={7} className="px-4 py-4">
                      <RedteamResultTrace result={r} />
                    </td>
                  </tr>
                )}
              </React.Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
