import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { DashboardMetricCard } from "@/types";

const intentColor: Record<DashboardMetricCard["intent"], string> = {
  default: "text-foreground",
  success: "text-[hsl(var(--success))]",
  warning: "text-[hsl(var(--warning))]",
  danger: "text-[hsl(var(--danger))]",
};

export function AnalyticsMetricCard({ card }: { card: DashboardMetricCard }) {
  return (
    <Card>
      <CardContent className="p-5">
        <p className="text-sm text-muted-foreground">{card.label}</p>
        <p
          className={cn(
            "mt-2 text-2xl font-semibold tracking-tight",
            intentColor[card.intent]
          )}
        >
          {card.value}
        </p>
        {card.hint && <p className="mt-1 text-xs text-muted-foreground">{card.hint}</p>}
      </CardContent>
    </Card>
  );
}
