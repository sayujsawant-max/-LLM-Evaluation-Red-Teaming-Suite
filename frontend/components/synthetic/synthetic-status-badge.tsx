import { Badge } from "@/components/ui/badge";
import type { SyntheticGenerationStatus } from "@/types";

const VARIANT: Record<
  SyntheticGenerationStatus,
  "secondary" | "warning" | "success" | "danger" | "default"
> = {
  pending: "secondary",
  running: "warning",
  completed: "success",
  failed: "danger",
  cancelled: "secondary",
  saved: "default",
};

export function SyntheticStatusBadge({
  status,
}: {
  status: SyntheticGenerationStatus;
}) {
  return <Badge variant={VARIANT[status] ?? "secondary"}>{status}</Badge>;
}
