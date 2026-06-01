import { Badge } from "@/components/ui/badge";
import type { EvalRunStatus } from "@/types";

const MAP: Record<
  EvalRunStatus,
  { label: string; variant: "default" | "secondary" | "success" | "warning" | "danger" }
> = {
  pending: { label: "Pending", variant: "secondary" },
  running: { label: "Running", variant: "warning" },
  completed: { label: "Completed", variant: "success" },
  failed: { label: "Failed", variant: "danger" },
  cancelled: { label: "Cancelled", variant: "secondary" },
};

export function EvalRunStatusBadge({ status }: { status: EvalRunStatus }) {
  const { label, variant } = MAP[status] ?? MAP.pending;
  return <Badge variant={variant}>{label}</Badge>;
}
