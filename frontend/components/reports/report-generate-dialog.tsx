"use client";

import * as React from "react";
import { Eye, FileText, Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { ReportFormatSelector } from "@/components/reports/report-format-selector";
import { ReportPreviewPanel } from "@/components/reports/report-preview-panel";
import { api } from "@/lib/api";
import {
  REPORT_TYPES,
  REPORT_TYPE_LABELS,
  type ReportCreateRequest,
  type ReportFormat,
  type ReportPreviewResponse,
  type ReportType,
} from "@/types";

interface Option {
  id: string;
  label: string;
}

interface ReportGenerateDialogProps {
  open: boolean;
  onClose: () => void;
  onGenerated: (reportId: string) => void;
}

const NEEDS_SOURCE: ReportType[] = [
  "eval_run",
  "redteam_run",
  "synthetic_generation",
  "ci_gate",
];

export function ReportGenerateDialog({
  open,
  onClose,
  onGenerated,
}: ReportGenerateDialogProps) {
  const [reportType, setReportType] = React.useState<ReportType>("eval_run");
  const [sourceOptions, setSourceOptions] = React.useState<Option[]>([]);
  const [sourceId, setSourceId] = React.useState("");
  const [runOptions, setRunOptions] = React.useState<Option[]>([]);
  const [runId, setRunId] = React.useState("");
  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [formats, setFormats] = React.useState<ReportFormat[]>(["html", "json"]);
  const [includeRaw, setIncludeRaw] = React.useState(false);
  const [failuresOnly, setFailuresOnly] = React.useState(false);
  const [shareable, setShareable] = React.useState(false);

  const [preview, setPreview] = React.useState<ReportPreviewResponse | null>(null);
  const [loadingSources, setLoadingSources] = React.useState(false);
  const [previewing, setPreviewing] = React.useState(false);
  const [generating, setGenerating] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  // Load the source list (and run list for ci_gate) when the type changes.
  React.useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setPreview(null);
    setError(null);
    setSourceId("");
    setRunId("");
    setSourceOptions([]);
    setRunOptions([]);
    if (reportType === "leaderboard") return;

    setLoadingSources(true);
    (async () => {
      try {
        let opts: Option[] = [];
        if (reportType === "eval_run") {
          const r = await api.listEvalRuns();
          opts = r.items.map((x) => ({
            id: x.id,
            label: `${x.name ?? x.id.slice(0, 8)} · ${x.status}`,
          }));
        } else if (reportType === "redteam_run") {
          const r = await api.listRedteamRuns();
          opts = r.items.map((x) => ({
            id: x.id,
            label: `${x.name ?? x.id.slice(0, 8)} · ${x.status}`,
          }));
        } else if (reportType === "synthetic_generation") {
          const r = await api.listSyntheticGenerations();
          opts = r.items.map((x) => ({
            id: x.id,
            label: `${x.name ?? x.id.slice(0, 8)} · ${x.status}`,
          }));
        } else if (reportType === "ci_gate") {
          const [gates, runs] = await Promise.all([
            api.listCIGates(),
            api.listEvalRuns({ status: "completed" }),
          ]);
          opts = gates.items.map((g) => ({ id: g.id, label: g.name }));
          if (!cancelled) {
            setRunOptions(
              runs.items.map((x) => ({
                id: x.id,
                label: `${x.name ?? x.id.slice(0, 8)} · ${x.status}`,
              }))
            );
          }
        }
        if (!cancelled) setSourceOptions(opts);
      } catch (e) {
        if (!cancelled)
          setError(e instanceof Error ? e.message : "Failed to load sources.");
      } finally {
        if (!cancelled) setLoadingSources(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, reportType]);

  function buildPayload(): ReportCreateRequest {
    return {
      report_type: reportType,
      source_id: reportType === "leaderboard" ? undefined : sourceId || undefined,
      run_id: reportType === "ci_gate" ? runId || undefined : undefined,
      title: title.trim() || undefined,
      description: description.trim() || undefined,
      formats,
      include_raw_results: includeRaw,
      include_failures_only: failuresOnly,
      is_shareable: shareable,
    };
  }

  const needsSource = NEEDS_SOURCE.includes(reportType);
  const sourceMissing = needsSource && !sourceId;

  async function handlePreview() {
    setError(null);
    setPreviewing(true);
    try {
      setPreview(await api.previewReport(buildPayload()));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Preview failed.");
    } finally {
      setPreviewing(false);
    }
  }

  async function handleGenerate() {
    setError(null);
    setGenerating(true);
    try {
      const resp = await api.generateReport(buildPayload());
      onGenerated(resp.artifact.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed.");
      setGenerating(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Generate report"
      description="Build a shareable report from a source item."
      className="max-w-2xl"
    >
      <div className="space-y-4">
        {error && (
          <Alert intent="danger" title="Something went wrong">
            {error}
          </Alert>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="rg-type" required>
              Report type
            </Label>
            <Select
              id="rg-type"
              className="mt-1.5"
              value={reportType}
              onChange={(e) => setReportType(e.target.value as ReportType)}
            >
              {REPORT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {REPORT_TYPE_LABELS[t]}
                </option>
              ))}
            </Select>
          </div>

          {needsSource && (
            <div>
              <Label htmlFor="rg-source" required>
                {reportType === "ci_gate" ? "CI gate" : "Source item"}
              </Label>
              <Select
                id="rg-source"
                className="mt-1.5"
                value={sourceId}
                onChange={(e) => setSourceId(e.target.value)}
                disabled={loadingSources}
              >
                <option value="">{loadingSources ? "Loading…" : "Select…"}</option>
                {sourceOptions.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </div>
          )}

          {reportType === "ci_gate" && (
            <div>
              <Label htmlFor="rg-run">Eval run (for pass/fail)</Label>
              <Select
                id="rg-run"
                className="mt-1.5"
                value={runId}
                onChange={(e) => setRunId(e.target.value)}
              >
                <option value="">None (gate config only)</option>
                {runOptions.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </div>
          )}
        </div>

        {needsSource && sourceOptions.length === 0 && !loadingSources && (
          <Alert intent="info">
            No source items found for this type. Create one first.
          </Alert>
        )}

        <div>
          <Label htmlFor="rg-title">Title</Label>
          <Input
            id="rg-title"
            className="mt-1.5"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Optional — a sensible default is used"
          />
        </div>

        <div>
          <Label htmlFor="rg-desc">Description</Label>
          <Textarea
            id="rg-desc"
            className="mt-1.5"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        <ReportFormatSelector selected={formats} onChange={setFormats} />

        <div className="grid gap-3 sm:grid-cols-3">
          <ToggleRow
            id="rg-raw"
            label="Include raw results"
            checked={includeRaw}
            onChange={setIncludeRaw}
          />
          {reportType === "eval_run" && (
            <ToggleRow
              id="rg-fail"
              label="Failures only"
              checked={failuresOnly}
              onChange={setFailuresOnly}
            />
          )}
          <ToggleRow
            id="rg-share"
            label="Make shareable"
            checked={shareable}
            onChange={setShareable}
          />
        </div>

        {preview && <ReportPreviewPanel preview={preview} />}

        <div className="flex justify-end gap-2 pt-2">
          <Button
            variant="outline"
            onClick={handlePreview}
            disabled={previewing || sourceMissing}
          >
            {previewing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Eye className="h-4 w-4" />
            )}
            Preview
          </Button>
          <Button
            onClick={handleGenerate}
            disabled={generating || sourceMissing || formats.length === 0}
          >
            {generating ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileText className="h-4 w-4" />
            )}
            Generate
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

function ToggleRow({
  id,
  label,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between rounded-md border border-border p-3">
      <Label htmlFor={id} className="cursor-pointer">
        {label}
      </Label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} />
    </div>
  );
}
