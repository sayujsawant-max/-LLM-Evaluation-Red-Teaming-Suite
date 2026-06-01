"use client";

import * as React from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";

import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { api } from "@/lib/api";
import type { Dataset, EvalSuite, Provider } from "@/types";

interface EvalRunLaunchDialogProps {
  open: boolean;
  onClose: () => void;
  onLaunched: () => void;
}

export function EvalRunLaunchDialog({
  open,
  onClose,
  onLaunched,
}: EvalRunLaunchDialogProps) {
  const [providers, setProviders] = React.useState<Provider[]>([]);
  const [datasets, setDatasets] = React.useState<Dataset[]>([]);
  const [suites, setSuites] = React.useState<EvalSuite[]>([]);
  const [loading, setLoading] = React.useState(false);

  const [name, setName] = React.useState("");
  const [providerId, setProviderId] = React.useState("");
  const [datasetId, setDatasetId] = React.useState("");
  const [suiteId, setSuiteId] = React.useState("");

  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open) return;
    setError(null);
    setLoading(true);
    Promise.all([api.listProviders(), api.listDatasets(), api.listEvalSuites()])
      .then(([p, d, s]) => {
        setProviders(p.items);
        setDatasets(d.items);
        setSuites(s.items);
        setProviderId((prev) => prev || p.items[0]?.id || "");
        setDatasetId((prev) => prev || d.items[0]?.id || "");
        setSuiteId((prev) => prev || s.items[0]?.id || "");
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load options.")
      )
      .finally(() => setLoading(false));
  }, [open]);

  async function handleLaunch() {
    if (!providerId || !datasetId || !suiteId) {
      return setError("Select a provider, dataset, and suite.");
    }
    setSubmitting(true);
    setError(null);
    try {
      await api.launchEvalRun({
        name: name.trim() || undefined,
        provider_config_id: providerId,
        dataset_id: datasetId,
        suite_id: suiteId,
      });
      onLaunched();
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to launch run.");
    } finally {
      setSubmitting(false);
    }
  }

  const missing: string[] = [];
  if (!loading && providers.length === 0) missing.push("a provider");
  if (!loading && datasets.length === 0) missing.push("a dataset");
  if (!loading && suites.length === 0) missing.push("an eval suite");

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Launch eval run"
      description="Benchmark a provider against a dataset using an eval suite."
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}

        {loading ? (
          <p className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading providers, datasets, and suites…
          </p>
        ) : missing.length > 0 ? (
          <Alert intent="info" title="Missing prerequisites">
            You need {missing.join(", ")} before launching a run.
            {suites.length === 0 && (
              <>
                {" "}
                <Link href="/eval-suites" className="text-primary underline">
                  Create a Core Relevance Suite first.
                </Link>
              </>
            )}
          </Alert>
        ) : (
          <>
            <div className="space-y-2">
              <Label htmlFor="r-name">Run name (optional)</Label>
              <Input
                id="r-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="PR #142 eval"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="r-provider" required>
                Provider
              </Label>
              <Select
                id="r-provider"
                value={providerId}
                onChange={(e) => setProviderId(e.target.value)}
              >
                {providers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.model})
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="r-dataset" required>
                Dataset
              </Label>
              <Select
                id="r-dataset"
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.row_count ?? 0} rows)
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="r-suite" required>
                Eval suite
              </Label>
              <Select
                id="r-suite"
                value={suiteId}
                onChange={(e) => setSuiteId(e.target.value)}
              >
                {suites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
          </>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            onClick={handleLaunch}
            disabled={submitting || loading || missing.length > 0}
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Launch run
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
