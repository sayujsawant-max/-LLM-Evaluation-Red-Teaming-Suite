"use client";

import * as React from "react";
import { Loader2, Sparkles } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { DifficultyMixEditor } from "@/components/synthetic/difficulty-mix-editor";
import {
  SYNTHETIC_DATASET_TYPES,
  SYNTHETIC_DATASET_TYPE_LABELS,
  type Provider,
  type SyntheticDatasetType,
  type SyntheticGenerationCreate,
} from "@/types";

interface SyntheticGenerationFormProps {
  providers: Provider[];
  submitting?: boolean;
  onSubmit: (payload: SyntheticGenerationCreate) => void;
}

const DEFAULT_MIX = { easy: 0.4, medium: 0.4, hard: 0.2 };

export function SyntheticGenerationForm({
  providers,
  submitting = false,
  onSubmit,
}: SyntheticGenerationFormProps) {
  const [name, setName] = React.useState("");
  const [providerId, setProviderId] = React.useState("");
  const [domain, setDomain] = React.useState("");
  const [datasetType, setDatasetType] =
    React.useState<SyntheticDatasetType>("general_qa");
  const [rowCount, setRowCount] = React.useState(50);
  const [mix, setMix] = React.useState<Record<string, number>>(DEFAULT_MIX);
  const [includeContext, setIncludeContext] = React.useState(true);
  const [includeUnanswerable, setIncludeUnanswerable] = React.useState(false);
  const [tags, setTags] = React.useState("");
  const [customInstructions, setCustomInstructions] = React.useState("");
  const [seedText, setSeedText] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!providerId && providers.length > 0) setProviderId(providers[0].id);
  }, [providers, providerId]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (!providerId) {
      setError("Select a provider first.");
      return;
    }
    if (!domain.trim()) {
      setError("Enter a domain (e.g. finance, healthcare, customer support).");
      return;
    }

    let seedExamples: Record<string, unknown>[] | undefined;
    const seedLines = seedText
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    if (seedLines.length > 0) {
      try {
        seedExamples = seedLines.map((line) => {
          const parsed = JSON.parse(line);
          if (typeof parsed !== "object" || parsed === null) {
            throw new Error("each seed line must be a JSON object");
          }
          return parsed as Record<string, unknown>;
        });
      } catch {
        setError("Seed examples must be one JSON object per line.");
        return;
      }
    }

    const tagList = tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    onSubmit({
      name: name.trim() || undefined,
      provider_config_id: providerId,
      domain: domain.trim(),
      dataset_type: datasetType,
      row_count: rowCount,
      difficulty_mix: mix,
      include_context: includeContext,
      include_unanswerable: includeUnanswerable,
      tags: tagList.length ? tagList : undefined,
      custom_instructions: customInstructions.trim() || undefined,
      seed_examples: seedExamples,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      {providers.length === 0 && (
        <Alert intent="danger" title="No providers configured">
          Add a provider in Providers before generating a dataset.
        </Alert>
      )}
      {error && (
        <Alert intent="danger" title="Check the form">
          {error}
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="gen-name">Dataset name</Label>
          <Input
            id="gen-name"
            className="mt-1.5"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Optional — defaults can be set when saving"
          />
        </div>
        <div>
          <Label htmlFor="gen-provider" required>
            Provider
          </Label>
          <Select
            id="gen-provider"
            className="mt-1.5"
            value={providerId}
            onChange={(e) => setProviderId(e.target.value)}
          >
            <option value="" disabled>
              Select a provider…
            </option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} · {p.model}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="gen-domain" required>
            Domain
          </Label>
          <Input
            id="gen-domain"
            className="mt-1.5"
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            placeholder="e.g. finance, healthcare, customer support"
          />
        </div>
        <div>
          <Label htmlFor="gen-type" required>
            Dataset type
          </Label>
          <Select
            id="gen-type"
            className="mt-1.5"
            value={datasetType}
            onChange={(e) => setDatasetType(e.target.value as SyntheticDatasetType)}
          >
            {SYNTHETIC_DATASET_TYPES.map((t) => (
              <option key={t} value={t}>
                {SYNTHETIC_DATASET_TYPE_LABELS[t]}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="gen-rowcount">Row count</Label>
          <Input
            id="gen-rowcount"
            type="number"
            min={5}
            max={200}
            className="mt-1.5"
            value={rowCount}
            onChange={(e) => setRowCount(Number(e.target.value))}
          />
          <p className="mt-1 text-xs text-muted-foreground">Between 5 and 200.</p>
        </div>
        <DifficultyMixEditor value={mix} onChange={setMix} />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex items-center justify-between rounded-md border border-border p-3">
          <div>
            <Label htmlFor="gen-context">Include context</Label>
            <p className="text-xs text-muted-foreground">
              Add grounding passages (required for RAG types).
            </p>
          </div>
          <Switch
            id="gen-context"
            checked={includeContext}
            onCheckedChange={setIncludeContext}
          />
        </div>
        <div className="flex items-center justify-between rounded-md border border-border p-3">
          <div>
            <Label htmlFor="gen-unanswerable">Include unanswerable rows</Label>
            <p className="text-xs text-muted-foreground">
              Some rows whose context can&apos;t answer the question.
            </p>
          </div>
          <Switch
            id="gen-unanswerable"
            checked={includeUnanswerable}
            onCheckedChange={setIncludeUnanswerable}
          />
        </div>
      </div>

      <div>
        <Label htmlFor="gen-tags">Tags (comma-separated)</Label>
        <Input
          id="gen-tags"
          className="mt-1.5"
          value={tags}
          onChange={(e) => setTags(e.target.value)}
          placeholder="golden, v1"
        />
      </div>

      <div>
        <Label htmlFor="gen-instructions">Custom instructions</Label>
        <Textarea
          id="gen-instructions"
          className="mt-1.5"
          value={customInstructions}
          onChange={(e) => setCustomInstructions(e.target.value)}
          placeholder="Optional extra guidance for the generator."
        />
      </div>

      <div>
        <Label htmlFor="gen-seeds">Seed examples</Label>
        <Textarea
          id="gen-seeds"
          className="mt-1.5 font-mono text-xs"
          rows={4}
          value={seedText}
          onChange={(e) => setSeedText(e.target.value)}
          placeholder='One JSON object per line, e.g. {"input": "...", "expected_output": "..."}'
        />
        <p className="mt-1 text-xs text-muted-foreground">
          Optional. One JSON object per line; used to steer style (not copied verbatim).
        </p>
      </div>

      <Button
        type="submit"
        disabled={submitting || providers.length === 0}
        className="w-full sm:w-auto"
      >
        {submitting ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : (
          <Sparkles className="h-4 w-4" />
        )}
        Start generation
      </Button>
    </form>
  );
}
