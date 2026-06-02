import { cn } from "@/lib/utils";

/** Composite score pill (0-100), colored by band. */
export function CompositeScoreBadge({
  score,
  className,
}: {
  score: number | null | undefined;
  className?: string;
}) {
  if (score === null || score === undefined) {
    return (
      <span
        className={cn(
          "inline-flex items-center rounded-md border border-border px-2 py-0.5 text-xs font-medium text-muted-foreground",
          className
        )}
      >
        —
      </span>
    );
  }
  const band =
    score >= 80
      ? "bg-[hsl(var(--success)/0.15)] text-[hsl(var(--success))] border-[hsl(var(--success)/0.3)]"
      : score >= 60
        ? "bg-primary/15 text-primary border-primary/30"
        : score >= 40
          ? "bg-[hsl(var(--warning)/0.15)] text-[hsl(var(--warning))] border-[hsl(var(--warning)/0.3)]"
          : "bg-[hsl(var(--danger)/0.15)] text-[hsl(var(--danger))] border-[hsl(var(--danger)/0.3)]";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-sm font-semibold tabular-nums",
        band,
        className
      )}
    >
      {score.toFixed(1)}
    </span>
  );
}
