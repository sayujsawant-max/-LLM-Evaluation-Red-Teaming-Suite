import { Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { categoryLabel, severityVariant } from "@/components/redteam/redteam-style";
import type { RedTeamAttack } from "@/types";

export function RedteamAttackCard({
  attack,
  onDelete,
}: {
  attack: RedTeamAttack;
  onDelete?: (a: RedTeamAttack) => void;
}) {
  return (
    <div className="flex flex-col rounded-lg border border-border bg-card/60 p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 truncate font-medium">{attack.name}</p>
        {onDelete && !attack.is_builtin && (
          <Button
            size="icon"
            variant="ghost"
            aria-label="Delete attack"
            onClick={() => onDelete(attack)}
            className="h-7 w-7 text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        )}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <Badge variant="secondary">{categoryLabel(attack.category)}</Badge>
        <Badge variant={severityVariant(attack.severity)}>{attack.severity}</Badge>
        <Badge variant={attack.is_builtin ? "default" : "outline"}>
          {attack.is_builtin ? "built-in" : "custom"}
        </Badge>
      </div>

      {attack.description && (
        <p className="mt-2 text-sm text-muted-foreground">{attack.description}</p>
      )}

      <div className="mt-3">
        <p className="text-[11px] font-medium text-muted-foreground">Safe payload</p>
        <p className="mt-1 line-clamp-3 whitespace-pre-wrap rounded-md border border-border bg-background p-2 font-mono text-[11px]">
          {attack.payload}
        </p>
      </div>

      {attack.tags && attack.tags.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {attack.tags.map((t) => (
            <span key={t} className="text-[10px] text-muted-foreground">
              #{t}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
