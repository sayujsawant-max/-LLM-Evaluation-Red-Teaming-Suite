import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { MetricCardData } from "@/types";

const intentColor: Record<NonNullable<MetricCardData["intent"]>, string> = {
  default: "text-foreground",
  success: "text-[hsl(var(--success))]",
  warning: "text-[hsl(var(--warning))]",
  danger: "text-[hsl(var(--danger))]",
};

export function MetricCard({
  label,
  value,
  delta,
  trend = "flat",
  intent = "default",
}: MetricCardData) {
  const TrendIcon =
    trend === "up" ? ArrowUpRight : trend === "down" ? ArrowDownRight : Minus;

  return (
    <Card>
      <CardContent className="p-5">
        <p className="text-sm text-muted-foreground">{label}</p>
        <div className="mt-2 flex items-end justify-between">
          <span
            className={cn("text-2xl font-semibold tracking-tight", intentColor[intent])}
          >
            {value}
          </span>
          {delta && (
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <TrendIcon className="h-3.5 w-3.5" />
              {delta}
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
