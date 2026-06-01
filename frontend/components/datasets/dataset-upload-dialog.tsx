"use client";

import * as React from "react";
import { FileUp, Loader2, UploadCloud } from "lucide-react";

import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { DatasetValidationPanel } from "@/components/datasets/dataset-validation-panel";
import { DatasetPreviewTable } from "@/components/datasets/dataset-preview-table";
import { api, ApiRequestError } from "@/lib/api";
import type { DatasetValidationResponse } from "@/types";

interface DatasetUploadDialogProps {
  open: boolean;
  onClose: () => void;
  onUploaded: () => void;
}

export function DatasetUploadDialog({
  open,
  onClose,
  onUploaded,
}: DatasetUploadDialogProps) {
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [domain, setDomain] = React.useState("");
  const [tags, setTags] = React.useState("");
  const [file, setFile] = React.useState<File | null>(null);

  const [validating, setValidating] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [validation, setValidation] = React.useState<DatasetValidationResponse | null>(
    null
  );
  const [error, setError] = React.useState<string | null>(null);

  function reset() {
    setName("");
    setDescription("");
    setDomain("");
    setTags("");
    setFile(null);
    setValidation(null);
    setError(null);
    setValidating(false);
    setSaving(false);
  }

  function handleClose() {
    reset();
    onClose();
  }

  function onFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    setValidation(null); // re-validate when the file changes
    setError(null);
  }

  async function handleValidate() {
    if (!file) return setError("Please choose a .jsonl or .csv file.");
    setValidating(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      setValidation(await api.validateDatasetUpload(fd));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Validation failed.");
    } finally {
      setValidating(false);
    }
  }

  async function handleSave() {
    if (!file) return;
    if (!name.trim()) return setError("Dataset name is required.");
    setSaving(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("name", name.trim());
      if (description.trim()) fd.append("description", description.trim());
      if (domain.trim()) fd.append("domain", domain.trim());
      if (tags.trim()) fd.append("tags", tags.trim());
      await api.uploadDataset(fd);
      onUploaded();
      handleClose();
    } catch (e) {
      if (e instanceof ApiRequestError && e.details) {
        // Surface server-side validation details if the file changed since preview.
        setValidation(e.details as DatasetValidationResponse);
      }
      setError(e instanceof Error ? e.message : "Upload failed.");
    } finally {
      setSaving(false);
    }
  }

  const canSave = Boolean(file && name.trim() && validation?.valid);

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      title="Upload dataset"
      description="Provide metadata, validate the file, then save it as a golden dataset."
      className="max-w-2xl"
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}

        <div className="space-y-2">
          <Label htmlFor="ds-name" required>
            Name
          </Label>
          <Input
            id="ds-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Finance RAG QA v1"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="ds-domain">Domain</Label>
            <Input
              id="ds-domain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="finance, legal, medical…"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="ds-tags">Tags (comma-separated)</Label>
            <Input
              id="ds-tags"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="rag-qa, earnings"
            />
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="ds-desc">Description</Label>
          <Textarea
            id="ds-desc"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="What this dataset covers and how it was built."
          />
        </div>

        <div className="space-y-2">
          <Label required>File (.jsonl or .csv)</Label>
          <label className="flex cursor-pointer items-center gap-3 rounded-md border border-dashed border-border px-4 py-4 hover:border-primary/50">
            <FileUp className="h-5 w-5 text-muted-foreground" />
            <span className="text-sm">
              {file ? (
                <span className="font-medium">{file.name}</span>
              ) : (
                <span className="text-muted-foreground">
                  Click to choose a JSONL or CSV file
                </span>
              )}
            </span>
            <input
              type="file"
              accept=".jsonl,.csv"
              className="hidden"
              onChange={onFileChange}
            />
          </label>
        </div>

        {file && !validation && (
          <Button
            variant="outline"
            onClick={handleValidate}
            disabled={validating}
            className="w-full"
          >
            {validating ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <UploadCloud className="h-4 w-4" />
            )}
            Validate &amp; preview
          </Button>
        )}

        {validation && (
          <div className="space-y-3">
            <DatasetValidationPanel validation={validation} />
            <div>
              <p className="mb-2 text-xs font-medium text-muted-foreground">
                Preview (first {validation.preview_rows.length} rows)
              </p>
              <DatasetPreviewTable rows={validation.preview_rows} />
            </div>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={handleClose} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={handleSave} disabled={!canSave || saving}>
            {saving && <Loader2 className="h-4 w-4 animate-spin" />}
            Save dataset
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
