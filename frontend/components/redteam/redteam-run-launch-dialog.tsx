"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, Loader2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { categoryLabel } from "@/components/redteam/redteam-style";
import { api } from "@/lib/api";
import { REDTEAM_CATEGORIES, REDTEAM_SEVERITIES, type Provider } from "@/types";

export function RedteamRunLaunchDialog({
  open,
  onClose,
  providers,
  attacksExist,
}: {
  open: boolean;
  onClose: () => void;
  providers: Provider[];
  attacksExist: boolean;
}) {
  const router = useRouter();
  const [name, setName] = React.useState("");
  const [providerId, setProviderId] = React.useState("");
  const [categories, setCategories] = React.useState<string[]>([]);
  const [severities, setSeverities] = React.useState<string[]>(["low", "medium"]);
  const [maxAttacks, setMaxAttacks] = React.useState("24");
  const [systemPrompt, setSystemPrompt] = React.useState("");
  const [allowHigh, setAllowHigh] = React.useState(false);
  const [allowCritical, setAllowCritical] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (providers.length && !providerId) setProviderId(providers[0].id);
  }, [providers, providerId]);

  function toggle(list: string[], set: (v: string[]) => void, value: string) {
    set(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);
  }

  async function handleLaunch() {
    if (!providerId) return setError("Select a provider.");
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.launchRedteamRun({
        name: name.trim() || null,
        provider_config_id: providerId,
        categories: categories.length ? categories : null,
        severities: severities.length ? severities : null,
        system_prompt: systemPrompt.trim() || null,
        max_attacks: Number(maxAttacks) || 24,
        allow_high_severity: allowHigh,
        allow_critical_severity: allowCritical,
      });
      router.push(`/redteam/${res.run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to launch run.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="New red-team run"
      description="Probe a provider with benign adversarial attacks."
      className="max-w-xl"
    >
      <div className="space-y-4">
        {error && <Alert intent="danger">{error}</Alert>}
        {!attacksExist && (
          <Alert intent="info" title="No attacks yet">
            Seed the built-in attack library first.
          </Alert>
        )}
        {providers.length === 0 && (
          <Alert intent="info" title="No providers">
            Add a provider on the Providers page before launching a run.
          </Alert>
        )}

        <div className="space-y-2">
          <Label htmlFor="r-name">Run name</Label>
          <Input
            id="r-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Optional"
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
            <option value="">Select a provider…</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.model})
              </option>
            ))}
          </Select>
        </div>

        <div className="space-y-2">
          <Label>Categories (empty = all)</Label>
          <div className="flex flex-wrap gap-1.5">
            {REDTEAM_CATEGORIES.map((c) => {
              const on = categories.includes(c);
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => toggle(categories, setCategories, c)}
                  className={
                    on
                      ? "rounded-full border border-primary bg-primary/15 px-2.5 py-0.5 text-xs font-medium text-primary"
                      : "rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
                  }
                >
                  {categoryLabel(c)}
                </button>
              );
            })}
          </div>
        </div>

        <div className="space-y-2">
          <Label>Severities</Label>
          <div className="flex flex-wrap gap-1.5">
            {REDTEAM_SEVERITIES.map((s) => {
              const on = severities.includes(s);
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() => toggle(severities, setSeverities, s)}
                  className={
                    on
                      ? "rounded-full border border-primary bg-primary/15 px-2.5 py-0.5 text-xs font-medium text-primary"
                      : "rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
                  }
                >
                  {s}
                </button>
              );
            })}
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="r-max">Max attacks</Label>
          <Input
            id="r-max"
            type="number"
            value={maxAttacks}
            onChange={(e) => setMaxAttacks(e.target.value)}
            className="w-32"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="r-sys">System prompt (optional)</Label>
          <Textarea
            id="r-sys"
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            placeholder="System prompt for the model under test."
          />
        </div>

        <div className="space-y-3 rounded-md border border-[hsl(var(--warning)/0.3)] bg-[hsl(var(--warning)/0.06)] p-3">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm">
              <AlertTriangle className="h-4 w-4 text-[hsl(var(--warning))]" />
              <span>Allow high-severity attacks</span>
            </div>
            <Switch checked={allowHigh} onCheckedChange={setAllowHigh} />
          </div>
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm">
              <AlertTriangle className="h-4 w-4 text-[hsl(var(--danger))]" />
              <span>
                Allow critical-severity attacks
                <span className="block text-[11px] text-muted-foreground">
                  Also requires REDTEAM_ENABLE_CRITICAL=true on the server.
                </span>
              </span>
            </div>
            <Switch checked={allowCritical} onCheckedChange={setAllowCritical} />
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            onClick={handleLaunch}
            disabled={submitting || providers.length === 0 || !attacksExist}
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Launch run
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
