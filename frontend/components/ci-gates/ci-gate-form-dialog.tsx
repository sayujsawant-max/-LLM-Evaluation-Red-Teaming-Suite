"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { CIGateThresholdEditor } from "@/components/ci-gates/ci-gate-threshold-editor";
import { api } from "@/lib/api";
import type { Baseline, CIGate } from "@/types";

function thresholdsToStrings(
  thresholds: Record<string, number>
): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(thresholds ?? {})) out[k] = String(v);
  return out;
}

export function CIGateFormDialog({
  open,
  onClose,
  onSaved,
  gate,
  baselines,
}: {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  gate?: CIGate | null;
  baselines: Baseline[];
}) {
  const editing = Boolean(gate);
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [baselineId, setBaselineId] = React.useState("");
  const [failOnRegression, setFailOnRegression] = React.useState(true);
  const [isActive, setIsActive] = React.useState(true);
  const [thresholds, setThresholds] = React.useState<Record<string, string>>({});
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open) return;
    setName(gate?.name ?? "");
    setDescription(gate?.description ?? "");
    setBaselineId(gate?.baseline_id ?? "");
    setFailOnRegression(gate?.fail_on_regression ?? true);
    setIsActive(gate?.is_active ?? true);
    setThresholds(thresholdsToStrings(gate?.thresholds ?? {}));
    setError(null);
  }, [open, gate]);

  async function handleSubmit() {
    if (!name.trim()) return setError("Name is required.");
    setSubmitting(true);
    setError(null);
    try {
      const thresholdNums: Record<string, number> = {};
      for (const [k, v] of Object.entries(thresholds)) {
        if (v !== "" && v !== undefined && !Number.isNaN(Number(v))) {
          thresholdNums[k] = Number(v);
        }
      }
      const payload = {
        name: name.trim(),
        description: description.trim() || null,
        thresholds: thresholdNums,
        fail_on_regression: failOnRegression,
        baseline_id: baselineId || null,
        is_active: isActive,
      };
      if (editing && gate) {
        await api.updateCIGate(gate.id, payload);
      } else {
        await api.createCIGate(payload);
      }
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save gate.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={editing ? "Edit CI gate" : "New CI gate"}
      description="Define thresholds and optional regression checks against a baseline."
      className="max-w-2xl"
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}
        <div className="space-y-2">
          <Label htmlFor="g-name" required>
            Name
          </Label>
          <Input id="g-name" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="g-desc">Description</Label>
          <Textarea
            id="g-desc"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="g-baseline">Baseline (for regression checks)</Label>
            <Select
              id="g-baseline"
              value={baselineId}
              onChange={(e) => setBaselineId(e.target.value)}
            >
              <option value="">No baseline</option>
              {baselines.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex items-end gap-6 pb-1">
            <div className="flex items-center gap-2">
              <Switch
                checked={failOnRegression}
                onCheckedChange={setFailOnRegression}
              />
              <Label>Fail on regression</Label>
            </div>
            <div className="flex items-center gap-2">
              <Switch checked={isActive} onCheckedChange={setIsActive} />
              <Label>Active</Label>
            </div>
          </div>
        </div>

        <CIGateThresholdEditor
          values={thresholds}
          onChange={(k, v) => setThresholds((t) => ({ ...t, [k]: v }))}
        />

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={submitting}>
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {editing ? "Save changes" : "Create gate"}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
