"use client";

import * as React from "react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { EvalRunComparisonView } from "@/components/analytics/eval-run-comparison";
import { RedTeamRunComparisonView } from "@/components/analytics/redteam-run-comparison";
import { PairwiseEvalComparisonView } from "@/components/analytics/pairwise-eval-comparison";

type Tab = "eval" | "pairwise" | "redteam";

const TAB_LABELS: Record<Tab, string> = {
  eval: "Eval Run Comparison",
  pairwise: "Pairwise (A vs B)",
  redteam: "Red-Team Run Comparison",
};

export default function ComparePage() {
  const [tab, setTab] = React.useState<Tab>("eval");

  return (
    <DashboardShell
      title="Run Comparison"
      description="Compare two eval runs side-by-side with per-metric deltas, judge head-to-head pairwise preferences, or compare two red-team runs."
    >
      <div className="mb-6 flex gap-1 border-b border-border">
        {(["eval", "pairwise", "redteam"] as Tab[]).map((t) => (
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
            {TAB_LABELS[t]}
          </button>
        ))}
      </div>

      {tab === "eval" && <EvalRunComparisonView />}
      {tab === "pairwise" && <PairwiseEvalComparisonView />}
      {tab === "redteam" && <RedTeamRunComparisonView />}
    </DashboardShell>
  );
}
