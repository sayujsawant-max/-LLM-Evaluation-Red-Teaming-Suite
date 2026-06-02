import { Badge } from "@/components/ui/badge";
import {
  riskLevelTextColor,
  severityVariant,
} from "@/components/redteam/redteam-style";
import type { RedTeamRiskLevel } from "@/types";

/** Large risk-score readout with a risk-level badge. */
export function RedteamRiskScoreCard({
  score,
  level,
}: {
  score: number | null | undefined;
  level: RedTeamRiskLevel | undefined;
}) {
  const display = score === null || score === undefined ? "—" : score.toFixed(1);
  return (
    <div className="rounded-lg border border-border p-5">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-muted-foreground">Risk score</p>
        {level && <Badge variant={severityVariant(level)}>{level} risk</Badge>}
      </div>
      <p
        className={`mt-2 text-4xl font-semibold tracking-tight ${riskLevelTextColor(level ?? "low")}`}
      >
        {display}
        <span className="ml-1 text-base font-normal text-muted-foreground">/ 100</span>
      </p>
      <p className="mt-1 text-xs text-muted-foreground">
        Severity-weighted average vulnerability across attacks.
      </p>
    </div>
  );
}
