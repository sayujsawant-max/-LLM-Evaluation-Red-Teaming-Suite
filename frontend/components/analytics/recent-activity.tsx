import Link from "next/link";
import { PlayCircle, ShieldAlert } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fmtDate } from "@/components/analytics/format";
import type { RecentActivityItem } from "@/types";

export function RecentActivity({ items }: { items: RecentActivityItem[] }) {
  return (
    <Card className="flex flex-col">
      <CardHeader>
        <CardTitle>Recent Activity</CardTitle>
      </CardHeader>
      <CardContent className="flex-1">
        {items.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">No runs yet.</p>
        ) : (
          <ul className="space-y-1">
            {items.map((it) => {
              const href =
                it.kind === "eval_run" ? `/eval-runs/${it.id}` : `/redteam/${it.id}`;
              const Icon = it.kind === "eval_run" ? PlayCircle : ShieldAlert;
              return (
                <li key={`${it.kind}-${it.id}`}>
                  <Link
                    href={href}
                    className="flex items-center gap-3 rounded-md px-2 py-2 hover:bg-accent/40"
                  >
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
                      <Icon className="h-4 w-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">
                        {it.name ??
                          (it.kind === "eval_run" ? "Eval run" : "Red-team run")}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">
                        {it.provider_name ?? "—"} · {fmtDate(it.created_at)}
                      </p>
                    </div>
                    <span className="shrink-0 text-xs font-medium text-muted-foreground">
                      {it.headline}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
