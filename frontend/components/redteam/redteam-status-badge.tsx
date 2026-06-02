import { Badge } from "@/components/ui/badge";
import type { RedTeamRunStatus } from "@/types";

const VARIANT: Record<
  RedTeamRunStatus,
  "secondary" | "warning" | "success" | "danger"
> = {
  pending: "secondary",
  running: "warning",
  completed: "success",
  failed: "danger",
  cancelled: "secondary",
};

export function RedteamStatusBadge({ status }: { status: RedTeamRunStatus }) {
  return <Badge variant={VARIANT[status] ?? "secondary"}>{status}</Badge>;
}
