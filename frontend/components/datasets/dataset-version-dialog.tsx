"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { api } from "@/lib/api";
import type { Dataset } from "@/types";

interface DatasetVersionDialogProps {
  dataset: Dataset | null;
  onClose: () => void;
  onCreated: (created: Dataset) => void;
}

export function DatasetVersionDialog({
  dataset,
  onClose,
  onCreated,
}: DatasetVersionDialogProps) {
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (dataset) {
      setName(`${dataset.name} (v${dataset.version + 1})`);
      setDescription("");
      setError(null);
    }
  }, [dataset]);

  async function handleSubmit() {
    if (!dataset) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createDatasetVersion(dataset.id, {
        name: name.trim() || undefined,
        description: description.trim() || undefined,
      });
      onCreated(created);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create version.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={Boolean(dataset)}
      onClose={onClose}
      title="Create new version"
      description={
        dataset
          ? `Fork "${dataset.name}" into a new immutable version. Rows are copied.`
          : ""
      }
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}
        <div className="space-y-2">
          <Label htmlFor="v-name">New dataset name</Label>
          <Input id="v-name" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="v-desc">Description (optional)</Label>
          <Textarea
            id="v-desc"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="What changed in this version."
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={submitting}>
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Create version
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
