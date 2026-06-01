import { cn } from "@/lib/utils";
import type { EvalRun } from "@/types";

export function EvalRunProgress({
  run,
  className,
}: {
  run: EvalRun;
  className?: string;
}) {
  const total = run.total_rows ?? 0;
  const done = run.completed_rows + run.failed_rows;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  const barColor =
    run.status === "failed"
      ? "bg-[hsl(var(--danger))]"
      : run.status === "completed"
        ? "bg-[hsl(var(--success))]"
        : "bg-primary";

  return (
    <div className={className}>
      <div className="mb-1 flex justify-between text-xs text-muted-foreground">
        <span>
          {done} / {total} rows
          {run.failed_rows > 0 && (
            <span className="text-[hsl(var(--danger))]">
              {" "}
              · {run.failed_rows} failed
            </span>
          )}
        </span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
        <div
          className={cn("h-full rounded-full transition-all", barColor)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
