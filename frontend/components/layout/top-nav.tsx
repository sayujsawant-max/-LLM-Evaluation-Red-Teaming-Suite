import { Search, Bell, CircleUser } from "lucide-react";

import { Button } from "@/components/ui/button";

interface TopNavProps {
  title: string;
  description?: string;
}

export function TopNav({ title, description }: TopNavProps) {
  return (
    <header className="flex items-center justify-between gap-4 border-b border-border bg-card/40 px-6 py-4">
      <div className="min-w-0">
        <h1 className="truncate text-lg font-semibold tracking-tight">{title}</h1>
        {description && (
          <p className="truncate text-sm text-muted-foreground">{description}</p>
        )}
      </div>

      <div className="flex items-center gap-2">
        <div className="hidden items-center gap-2 rounded-md border border-border bg-background px-3 py-1.5 text-sm text-muted-foreground lg:flex">
          <Search className="h-4 w-4" />
          <span>Search…</span>
        </div>
        <Button variant="ghost" size="icon" aria-label="Notifications">
          <Bell className="h-4 w-4" />
        </Button>
        <Button variant="ghost" size="icon" aria-label="Account">
          <CircleUser className="h-5 w-5" />
        </Button>
      </div>
    </header>
  );
}
