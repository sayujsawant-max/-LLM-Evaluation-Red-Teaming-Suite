"use client";

import * as React from "react";
import { CheckCircle2, Copy, XCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ViolationTable } from "@/components/ci-gates/violation-table";
import type { CIGateCheckResponse } from "@/types";

export function CIGateResult({
  result,
  runId,
}: {
  result: CIGateCheckResponse;
  runId: string;
}) {
  const [copied, setCopied] = React.useState(false);
  const cli = `evalforge gate check --gate-id ${result.gate_id} --run-id ${runId}`;

  async function copy() {
    try {
      await navigator.clipboard.writeText(cli);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  }

  const regressed = result.regression_results.filter((r) => r.regressed);

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex items-start gap-3">
          {result.passed ? (
            <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-[hsl(var(--success))]" />
          ) : (
            <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-[hsl(var(--danger))]" />
          )}
          <div>
            <p className="font-semibold">
              {result.passed ? "Gate passed" : "Gate failed"}
              <span className="ml-2 text-xs font-normal text-muted-foreground">
                status: {result.status}
              </span>
            </p>
            <p className="text-sm text-muted-foreground">{result.summary}</p>
          </div>
        </div>

        <div>
          <p className="mb-1.5 text-xs font-medium text-muted-foreground">Violations</p>
          <ViolationTable violations={result.violations} />
        </div>

        {regressed.length > 0 && (
          <div>
            <p className="mb-1.5 text-xs font-medium text-muted-foreground">
              Regressions vs baseline
            </p>
            <ul className="space-y-1 text-sm">
              {regressed.map((r) => (
                <li key={r.metric} className="text-[hsl(var(--danger))]">
                  {r.message}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="rounded-md border border-border bg-background p-3">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-medium text-muted-foreground">Run this in CI</p>
            <Button size="sm" variant="ghost" onClick={copy}>
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <code className="mt-1 block overflow-x-auto whitespace-nowrap font-mono text-xs">
            {cli}
          </code>
        </div>
      </CardContent>
    </Card>
  );
}
