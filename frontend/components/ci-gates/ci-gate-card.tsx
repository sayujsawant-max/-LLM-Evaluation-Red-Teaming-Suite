import { Pencil, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Baseline, CIGate } from "@/types";

export function CIGateCard({
  gate,
  baselines,
  onEdit,
  onDelete,
}: {
  gate: CIGate;
  baselines: Baseline[];
  onEdit: (g: CIGate) => void;
  onDelete: (g: CIGate) => void;
}) {
  const thresholdKeys = Object.keys(gate.thresholds ?? {});
  const baseline = baselines.find((b) => b.id === gate.baseline_id);
  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate font-medium">{gate.name}</p>
              <Badge variant={gate.is_active ? "success" : "secondary"}>
                {gate.is_active ? "active" : "inactive"}
              </Badge>
            </div>
            {gate.description && (
              <p className="mt-1 text-sm text-muted-foreground">{gate.description}</p>
            )}
          </div>
          <div className="flex shrink-0 gap-1">
            <Button
              size="icon"
              variant="ghost"
              aria-label="Edit gate"
              onClick={() => onEdit(gate)}
              className="h-7 w-7"
            >
              <Pencil className="h-4 w-4" />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label="Delete gate"
              onClick={() => onDelete(gate)}
              className="h-7 w-7 text-muted-foreground hover:text-[hsl(var(--danger))]"
            >
              <Trash2 className="h-4 w-4" />
            </Button>
          </div>
        </div>

        <div className="mt-3">
          <p className="text-xs font-medium text-muted-foreground">
            Thresholds ({thresholdKeys.length})
          </p>
          {thresholdKeys.length > 0 ? (
            <dl className="mt-1.5 space-y-1 text-xs">
              {thresholdKeys.map((k) => (
                <div key={k} className="flex justify-between gap-2">
                  <dt className="text-muted-foreground">{k}</dt>
                  <dd className="font-mono">{String(gate.thresholds[k])}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="mt-1 text-xs text-muted-foreground">No thresholds set.</p>
          )}
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {gate.fail_on_regression && (
            <Badge variant="warning">fail on regression</Badge>
          )}
          {baseline && <Badge variant="secondary">baseline: {baseline.name}</Badge>}
        </div>
      </CardContent>
    </Card>
  );
}
