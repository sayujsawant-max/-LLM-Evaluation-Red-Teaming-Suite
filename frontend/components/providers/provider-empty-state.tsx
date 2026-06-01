import { Plug, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";

export function ProviderEmptyState({ onAdd }: { onAdd: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
        <Plug className="h-7 w-7" />
      </div>
      <h2 className="text-xl font-semibold">No providers connected yet</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">
        Connect OpenAI, Anthropic, Gemini, Ollama, or any OpenAI-compatible endpoint.
        Keys are encrypted at rest and used to run evaluations and red-team tests.
      </p>
      <Button className="mt-6" onClick={onAdd}>
        <Plus className="h-4 w-4" />
        Add your first provider
      </Button>
    </div>
  );
}
