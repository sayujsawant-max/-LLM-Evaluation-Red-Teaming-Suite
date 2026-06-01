"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Alert } from "@/components/ui/alert";
import {
  PROVIDER_LABELS,
  type Provider,
  type ProviderCreatePayload,
  type ProviderKind,
} from "@/types";

interface ProviderFormProps {
  /** When set, the form edits an existing provider. */
  initial?: Provider | null;
  submitting?: boolean;
  onSubmit: (payload: ProviderCreatePayload) => void;
  onCancel: () => void;
}

const KEY_REQUIRED: ProviderKind[] = ["openai", "anthropic", "gemini"];

export function ProviderForm({
  initial,
  submitting,
  onSubmit,
  onCancel,
}: ProviderFormProps) {
  const isEdit = Boolean(initial);
  const [name, setName] = React.useState(initial?.name ?? "");
  const [provider, setProvider] = React.useState<ProviderKind>(
    initial?.provider ?? "openai"
  );
  const [model, setModel] = React.useState(initial?.model ?? "");
  const [apiKey, setApiKey] = React.useState("");
  const [endpointUrl, setEndpointUrl] = React.useState(initial?.endpoint_url ?? "");
  const [temperature, setTemperature] = React.useState(
    String((initial?.default_params?.temperature as number | undefined) ?? "")
  );
  const [maxTokens, setMaxTokens] = React.useState(
    String((initial?.default_params?.max_tokens as number | undefined) ?? "")
  );
  const [isActive, setIsActive] = React.useState(initial?.is_active ?? true);
  const [error, setError] = React.useState<string | null>(null);

  const keyRequired = KEY_REQUIRED.includes(provider);
  const endpointRequired = provider === "custom";
  const hasExistingKey = Boolean(initial?.masked_key);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (!name.trim()) return setError("Display name is required.");
    if (!model.trim()) return setError("Model is required.");
    if (endpointRequired && !endpointUrl.trim())
      return setError("Endpoint URL is required for a custom provider.");
    if (keyRequired && !apiKey && !(isEdit && hasExistingKey))
      return setError(`An API key is required for ${PROVIDER_LABELS[provider]}.`);

    const default_params: Record<string, unknown> = {};
    if (temperature !== "") default_params.temperature = Number(temperature);
    if (maxTokens !== "") default_params.max_tokens = Number(maxTokens);

    const payload: ProviderCreatePayload = {
      name: name.trim(),
      provider,
      model: model.trim(),
      endpoint_url: endpointUrl.trim() || null,
      default_params,
      is_active: isActive,
    };
    // Only send api_key when the user actually entered one (keeps existing key).
    if (apiKey) payload.api_key = apiKey;

    onSubmit(payload);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && <Alert intent="danger">{error}</Alert>}

      <div className="space-y-2">
        <Label htmlFor="name" required>
          Display name
        </Label>
        <Input
          id="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Production GPT-4o"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="provider" required>
            Provider
          </Label>
          <Select
            id="provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value as ProviderKind)}
          >
            {(Object.keys(PROVIDER_LABELS) as ProviderKind[]).map((p) => (
              <option key={p} value={p}>
                {PROVIDER_LABELS[p]}
              </option>
            ))}
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="model" required>
            Model
          </Label>
          <Input
            id="model"
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder={
              provider === "anthropic" ? "claude-3-5-sonnet-20241022" : "gpt-4o"
            }
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="apiKey" required={keyRequired && !hasExistingKey}>
          API key
        </Label>
        <Input
          id="apiKey"
          type="password"
          autoComplete="off"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder={
            hasExistingKey
              ? "Leave blank to keep the current key"
              : provider === "ollama"
                ? "Not required for local Ollama"
                : "sk-…"
          }
        />
        <p className="text-xs text-muted-foreground">
          Keys are encrypted at rest (AES-256-GCM) and never shown again.
        </p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="endpoint" required={endpointRequired}>
          Endpoint URL{provider === "ollama" ? " (Ollama base URL)" : ""}
        </Label>
        <Input
          id="endpoint"
          value={endpointUrl}
          onChange={(e) => setEndpointUrl(e.target.value)}
          placeholder={
            provider === "ollama"
              ? "http://localhost:11434"
              : provider === "custom"
                ? "https://my-llm.example.com/v1"
                : "Optional"
          }
          disabled={!endpointRequired && provider !== "ollama"}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="temperature">Default temperature</Label>
          <Input
            id="temperature"
            type="number"
            step="0.1"
            min="0"
            max="2"
            value={temperature}
            onChange={(e) => setTemperature(e.target.value)}
            placeholder="0.0"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="maxTokens">Default max tokens</Label>
          <Input
            id="maxTokens"
            type="number"
            min="1"
            value={maxTokens}
            onChange={(e) => setMaxTokens(e.target.value)}
            placeholder="256"
          />
        </div>
      </div>

      <div className="flex items-center justify-between rounded-md border border-border px-4 py-3">
        <div>
          <Label htmlFor="active">Active</Label>
          <p className="text-xs text-muted-foreground">
            Inactive providers are hidden from eval run selection.
          </p>
        </div>
        <Switch id="active" checked={isActive} onCheckedChange={setIsActive} />
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <Button
          type="button"
          variant="outline"
          onClick={onCancel}
          disabled={submitting}
        >
          Cancel
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
          {isEdit ? "Save changes" : "Add provider"}
        </Button>
      </div>
    </form>
  );
}
