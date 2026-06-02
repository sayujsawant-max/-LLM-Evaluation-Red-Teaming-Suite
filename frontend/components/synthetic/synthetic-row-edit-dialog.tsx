"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { SyntheticGeneratedRow } from "@/types";

interface SyntheticRowEditDialogProps {
  open: boolean;
  row: SyntheticGeneratedRow | null;
  onClose: () => void;
  onSave: (row: SyntheticGeneratedRow) => void;
}

export function SyntheticRowEditDialog({
  open,
  row,
  onClose,
  onSave,
}: SyntheticRowEditDialogProps) {
  const [input, setInput] = React.useState("");
  const [context, setContext] = React.useState("");
  const [expected, setExpected] = React.useState("");
  const [metadataText, setMetadataText] = React.useState("{}");
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!row) return;
    setInput(row.input ?? "");
    setContext(row.context ?? "");
    setExpected(row.expected_output ?? "");
    setMetadataText(JSON.stringify(row.metadata ?? {}, null, 2));
    setError(null);
  }, [row]);

  function handleSave() {
    if (!row) return;
    let metadata: Record<string, unknown>;
    try {
      const parsed = JSON.parse(metadataText || "{}");
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("Metadata must be a JSON object.");
      }
      metadata = parsed as Record<string, unknown>;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Invalid JSON in metadata.");
      return;
    }
    onSave({
      ...row,
      input: input.trim(),
      context: context.trim() ? context : null,
      expected_output: expected.trim() ? expected : null,
      metadata,
    });
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Edit generated row"
      description="Changes are revalidated and deduplicated when you save."
      className="max-w-2xl"
    >
      <div className="space-y-4">
        <div>
          <Label htmlFor="edit-input" required>
            Input
          </Label>
          <Textarea
            id="edit-input"
            className="mt-1.5"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="edit-context">Context</Label>
          <Textarea
            id="edit-context"
            className="mt-1.5"
            value={context}
            onChange={(e) => setContext(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="edit-expected">Expected output</Label>
          <Textarea
            id="edit-expected"
            className="mt-1.5"
            value={expected}
            onChange={(e) => setExpected(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="edit-metadata">Metadata (JSON)</Label>
          <Textarea
            id="edit-metadata"
            className="mt-1.5 font-mono text-xs"
            rows={6}
            value={metadataText}
            onChange={(e) => setMetadataText(e.target.value)}
          />
          {error && <p className="mt-1.5 text-xs text-[hsl(var(--danger))]">{error}</p>}
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={handleSave}>Save edits</Button>
        </div>
      </div>
    </Dialog>
  );
}
