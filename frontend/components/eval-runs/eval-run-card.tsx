"use client";

import Link from "next/link";
import { Ban, Download, Eye, PlayCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EvalRunStatusBadge } from "@/components/eval-runs/eval-run-status-badge";
import { EvalRunProgress } from "@/components/eval-runs/eval-run-progress";
import { api } from "@/lib/api";
import type { EvalRun } from "@/types";

interface EvalRunCardProps {
  run: EvalRun;
  onCancel: (run: EvalRun) => void;
}

function relevance(run: EvalRun): string {
  const v = run.aggregate_scores?.answer_relevance;
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

function hasHallucination(run: EvalRun): boolean {
  return run.aggregate_scores?.hallucination_rate != null;
}

function hallucinationRate(run: EvalRun): string {
  const v = run.aggregate_scores?.hallucination_rate;
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

function passRate(run: EvalRun): string {
  const v = run.aggregate_scores?.pass_rate;
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}

function cost(run: EvalRun): string {
  const v = run.cost_usd ?? run.aggregate_scores?.total_cost_usd;
  const n = typeof v === "string" ? Number(v) : v;
  return n === null || n === undefined ? "—" : `$${n.toFixed(4)}`;
}

export function EvalRunCard({ run, onCancel }: EvalRunCardProps) {
  const isActive = run.status === "pending" || run.status === "running";

  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <PlayCircle className="h-4 w-4" />
            </span>
            <p className="truncate font-medium">{run.name ?? "Untitled run"}</p>
          </div>
          <EvalRunStatusBadge status={run.status} />
        </div>

        <EvalRunProgress run={run} className="mt-4" />

        <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
          <div>
            <p className="text-muted-foreground">Pass rate</p>
            <p className="font-semibold">{passRate(run)}</p>
          </div>
          <div>
            <p className="text-muted-foreground">
              {hasHallucination(run) ? "Halluc. rate" : "Relevance"}
            </p>
            <p className="font-semibold">
              {hasHallucination(run) ? hallucinationRate(run) : relevance(run)}
            </p>
          </div>
          <div>
            <p className="text-muted-foreground">Cost</p>
            <p className="font-semibold">{cost(run)}</p>
          </div>
        </div>

        {(run.aggregate_scores?.flagged_count ?? 0) > 0 && (
          <p className="mt-2 text-xs text-[hsl(var(--warning))]">
            {run.aggregate_scores.flagged_count} flagged row
            {run.aggregate_scores.flagged_count === 1 ? "" : "s"}
          </p>
        )}

        <div className="mt-auto flex items-center gap-2 pt-4">
          <Link href={`/eval-runs/${run.id}`}>
            <Button size="sm">
              <Eye className="h-4 w-4" />
              View
            </Button>
          </Link>
          <a href={api.exportEvalRunUrl(run.id)} target="_blank" rel="noreferrer">
            <Button size="sm" variant="outline">
              <Download className="h-4 w-4" />
              JSON
            </Button>
          </a>
          {isActive && (
            <Button
              size="icon"
              variant="ghost"
              aria-label="Cancel run"
              onClick={() => onCancel(run)}
              className="ml-auto text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Ban className="h-4 w-4" />
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
