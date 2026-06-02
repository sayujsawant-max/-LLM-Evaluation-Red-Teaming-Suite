import { Badge } from "@/components/ui/badge";
import type { FailureSeverity } from "@/types";

const VARIANT: Record<FailureSeverity, "danger" | "warning" | "secondary" | "default"> =
  {
    critical: "danger",
    high: "warning",
    medium: "default",
    low: "secondary",
  };

export function FailureSeverityBadge({ severity }: { severity: FailureSeverity }) {
  return <Badge variant={VARIANT[severity]}>{severity}</Badge>;
}
