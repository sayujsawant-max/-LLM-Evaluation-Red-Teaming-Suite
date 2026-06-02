import Link from "next/link";
import { ChevronRight } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { RedteamStatusBadge } from "@/components/redteam/redteam-status-badge";
import { riskLevelTextColor } from "@/components/redteam/redteam-style";
import type { RedTeamRun } from "@/types";

function fmtDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function RedteamRunCard({ run }: { run: RedTeamRun }) {
  const level = run.results_summary?.risk_level;
  return (
    <Link href={`/redteam/${run.id}`}>
      <Card className="transition-colors hover:border-primary/40">
        <CardContent className="flex items-center gap-4 p-4">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <p className="truncate font-medium">{run.name ?? "Red-team run"}</p>
              <RedteamStatusBadge status={run.status} />
            </div>
            <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
              <span>{run.total_attacks} attacks</span>
              <span className="text-[hsl(var(--danger))]">
                {run.vulnerable_count} vulnerable
              </span>
              <span>{fmtDate(run.created_at)}</span>
            </div>
          </div>
          <div className="text-right">
            <p
              className={`text-lg font-semibold ${riskLevelTextColor(level ?? "low")}`}
            >
              {run.risk_score === null || run.risk_score === undefined
                ? "—"
                : run.risk_score.toFixed(1)}
            </p>
            <p className="text-[10px] text-muted-foreground">risk</p>
          </div>
          <ChevronRight className="h-4 w-4 text-muted-foreground" />
        </CardContent>
      </Card>
    </Link>
  );
}
