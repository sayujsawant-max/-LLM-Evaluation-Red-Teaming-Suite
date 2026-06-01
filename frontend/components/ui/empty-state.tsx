import * as React from "react";
import { type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  phase?: string;
  /** Bullet list of what this page will eventually do. */
  features?: string[];
  className?: string;
}

/** Polished empty state used by the placeholder section pages. */
export function EmptyState({
  icon: Icon,
  title,
  description,
  phase,
  features,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center",
        className
      )}
    >
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
        <Icon className="h-7 w-7" />
      </div>
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">{description}</p>

      {features && features.length > 0 && (
        <ul className="mt-6 grid max-w-lg gap-2 text-left text-sm text-muted-foreground">
          {features.map((f) => (
            <li key={f} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
              {f}
            </li>
          ))}
        </ul>
      )}

      {phase && (
        <Badge variant="secondary" className="mt-6">
          Coming in {phase}
        </Badge>
      )}
    </div>
  );
}
