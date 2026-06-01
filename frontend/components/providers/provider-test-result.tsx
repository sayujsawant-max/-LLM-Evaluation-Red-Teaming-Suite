import { CheckCircle2, XCircle } from "lucide-react";

import { cn } from "@/lib/utils";
import type { ProviderTestResult } from "@/types";

export function ProviderTestResultView({ result }: { result: ProviderTestResult }) {
  const ok = result.success;
  return (
    <div
      className={cn(
        "mt-3 rounded-md border px-3 py-2 text-xs",
        ok
          ? "border-[hsl(var(--success)/0.4)] bg-[hsl(var(--success)/0.08)]"
          : "border-[hsl(var(--danger)/0.4)] bg-[hsl(var(--danger)/0.08)]"
      )}
    >
      <div className="flex items-center gap-2 font-medium">
        {ok ? (
          <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
        ) : (
          <XCircle className="h-4 w-4 text-[hsl(var(--danger))]" />
        )}
        {ok ? "Connection OK" : "Connection failed"}
        <span className="ml-auto font-normal text-muted-foreground">
          {result.latency_ms} ms
        </span>
      </div>

      {ok && result.response_text && (
        <p className="mt-2 break-words text-muted-foreground">
          “{result.response_text}”
        </p>
      )}
      {ok && result.total_tokens != null && (
        <p className="mt-1 text-muted-foreground">
          {result.prompt_tokens ?? 0} prompt + {result.completion_tokens ?? 0}{" "}
          completion = {result.total_tokens} tokens
        </p>
      )}
      {!ok && result.error && (
        <p className="mt-2 break-words text-muted-foreground">{result.error}</p>
      )}
    </div>
  );
}
