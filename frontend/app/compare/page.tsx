"use client";

import * as React from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EvalRunComparisonView } from "@/components/analytics/eval-run-comparison";
import { RedTeamRunComparisonView } from "@/components/analytics/redteam-run-comparison";

type Tab = "eval" | "redteam";

export default function ComparePage() {
  const [tab, setTab] = React.useState<Tab>("eval");

  return (
    <DashboardShell
      title="Run Comparison"
      description="Compare two eval runs or two red-team runs side-by-side with per-metric deltas."
    >
      <div className="mb-6 flex gap-1 border-b border-border">
        {(["eval", "redteam"] as Tab[]).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={
              tab === t
                ? "border-b-2 border-primary px-3 py-2 text-sm font-medium text-foreground"
                : "border-b-2 border-transparent px-3 py-2 text-sm text-muted-foreground hover:text-foreground"
            }
          >
            {t === "eval" ? "Eval Run Comparison" : "Red-Team Run Comparison"}
          </button>
        ))}
      </div>

      {tab === "eval" ? <EvalRunComparisonView /> : <RedTeamRunComparisonView />}
    </DashboardShell>
  );
}
