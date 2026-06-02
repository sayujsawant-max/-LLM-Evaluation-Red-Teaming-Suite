"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { EvalRun } from "@/types";

export function BaselineCreateDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [runs, setRuns] = React.useState<EvalRun[]>([]);
  const [runId, setRunId] = React.useState("");
  const [name, setName] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open) return;
    setError(null);
    void (async () => {
      try {
        const r = await api.listEvalRuns({ status: "completed" });
        setRuns(r.items);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load runs.");
      }
    })();
  }, [open]);

  async function handleSubmit() {
    if (!runId) return setError("Select a completed eval run.");
    if (!name.trim()) return setError("Name is required.");
    setSubmitting(true);
    setError(null);
    try {
      await api.createBaseline({ run_id: runId, name: name.trim() });
      onCreated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create baseline.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Pin a baseline"
      description="Snapshot a completed eval run's scores to compare future runs against."
      className="max-w-lg"
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}
        {runs.length === 0 ? (
          <Alert intent="info" title="No completed runs">
            Complete an eval run first, then pin it as a baseline.
          </Alert>
        ) : (
          <>
            <div className="space-y-2">
              <Label htmlFor="b-run" required>
                Completed eval run
              </Label>
              <Select
                id="b-run"
                value={runId}
                onChange={(e) => setRunId(e.target.value)}
              >
                <option value="">Select a run…</option>
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {(r.name ?? "Run") +
                      " · " +
                      new Date(r.created_at).toLocaleDateString()}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="b-name" required>
                Baseline name
              </Label>
              <Input
                id="b-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. v1 baseline"
              />
            </div>
          </>
        )}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={submitting || runs.length === 0}>
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Pin baseline
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
