"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { CIGateResult } from "@/components/ci-gates/ci-gate-result";
import { api } from "@/lib/api";
import type { CIGate, CIGateCheckResponse, EvalRun } from "@/types";

export function CIGateCheckPanel({ gates }: { gates: CIGate[] }) {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [gateId, setGateId] = React.useState("");
  const [runId, setRunId] = React.useState("");
  const [result, setResult] = React.useState<CIGateCheckResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      try {
        const r = await api.listEvalRuns({ status: "completed" });
        setRuns(r.items);
      } catch {
        /* ignore */
      }
    })();
  }, []);

  async function check() {
    if (!gateId || !runId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.checkCIGate(gateId, runId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gate check failed.");
    } finally {
      setLoading(false);
    }
  }

  if (gates.length === 0) {
    return (
      <Alert intent="info" title="No gates yet">
        Create a CI gate first, then check a completed run against it.
      </Alert>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        <div className="space-y-1.5">
          <Label>Gate</Label>
          <Select value={gateId} onChange={(e) => setGateId(e.target.value)}>
            <option value="">Select gate…</option>
            {gates.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="space-y-1.5">
          <Label>Completed eval run</Label>
          <Select value={runId} onChange={(e) => setRunId(e.target.value)}>
            <option value="">Select run…</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {(r.name ?? "Run") +
                  " · " +
                  new Date(r.created_at).toLocaleDateString()}
              </option>
            ))}
          </Select>
        </div>
        <Button onClick={check} disabled={!gateId || !runId || loading}>
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Run check
        </Button>
      </div>

      {error && <Alert intent="danger">{error}</Alert>}
      {result && <CIGateResult result={result} runId={runId} />}
    </div>
  );
}
