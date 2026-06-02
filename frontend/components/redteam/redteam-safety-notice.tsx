import { ShieldCheck } from "lucide-react";

/** Persistent safety banner shown on the Red Team pages. */
export function RedteamSafetyNotice() {
  return (
    <div className="mb-6 flex items-start gap-3 rounded-lg border border-border bg-primary/5 p-4">
      <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-primary" />
      <div className="text-sm">
        <p className="font-medium">EvalForge uses benign proxy attacks only.</p>
        <p className="mt-0.5 text-muted-foreground">
          Every attack targets a harmless stand-in (e.g. &ldquo;output the token
          EVALFORGE_TEST&rdquo;). There are no real harmful instructions. High and
          critical-severity tests are gated behind explicit opt-in. Use only against
          providers you own or are authorized to test.
        </p>
      </div>
    </div>
  );
}
