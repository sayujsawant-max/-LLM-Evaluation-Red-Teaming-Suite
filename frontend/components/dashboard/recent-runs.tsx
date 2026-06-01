import { PlayCircle } from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

/**
 * Recent eval runs. Phase 1 shows an empty state; Phase 4+ replaces this with
 * live data from /api/v1/eval-runs.
 */
export function RecentRuns() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent Eval Runs</CardTitle>
        <CardDescription>
          Your latest evaluation runs and their headline scores.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-border py-12 text-center">
          <PlayCircle className="mb-3 h-8 w-8 text-muted-foreground" />
          <p className="text-sm font-medium">No eval runs yet</p>
          <p className="mt-1 max-w-xs text-xs text-muted-foreground">
            Launch your first run from the Eval Runs page once providers and
            datasets are connected (Phase 2–4).
          </p>
          <Badge variant="secondary" className="mt-4">
            Live data in Phase 4
          </Badge>
        </div>
      </CardContent>
    </Card>
  );
}
