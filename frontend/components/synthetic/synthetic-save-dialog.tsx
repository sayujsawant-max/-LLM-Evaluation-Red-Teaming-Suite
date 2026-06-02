"use client";

import * as React from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { SyntheticGenerationSaveRequest } from "@/types";

interface SyntheticSaveDialogProps {
  open: boolean;
  validCount: number;
  defaultName?: string;
  saving?: boolean;
  onClose: () => void;
  onSave: (payload: SyntheticGenerationSaveRequest) => void;
}

export function SyntheticSaveDialog({
  open,
  validCount,
  defaultName = "",
  saving = false,
  onClose,
  onSave,
}: SyntheticSaveDialogProps) {
  const [name, setName] = React.useState(defaultName);
  const [description, setDescription] = React.useState("");
  const [tags, setTags] = React.useState("");

  React.useEffect(() => {
    if (open) setName(defaultName);
  }, [open, defaultName]);

  function handleSave() {
    const tagList = tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    onSave({
      dataset_name: name.trim(),
      description: description.trim() || undefined,
      tags: tagList.length ? tagList : undefined,
    });
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Save as dataset"
      description="Generated rows are saved as a new dataset (flagged synthetic)."
    >
      <div className="space-y-4">
        <Alert intent="info">
          {validCount} valid row{validCount === 1 ? "" : "s"} will be saved. Rows with
          validation errors are skipped.
        </Alert>
        <div>
          <Label htmlFor="save-name" required>
            Dataset name
          </Label>
          <Input
            id="save-name"
            className="mt-1.5"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. HR policy RAG (synthetic)"
          />
        </div>
        <div>
          <Label htmlFor="save-description">Description</Label>
          <Textarea
            id="save-description"
            className="mt-1.5"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="save-tags">Tags (comma-separated)</Label>
          <Input
            id="save-tags"
            className="mt-1.5"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="synthetic, rag"
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button
            onClick={handleSave}
            disabled={saving || !name.trim() || validCount === 0}
          >
            {saving ? "Saving…" : "Save as dataset"}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
