"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Plug,
  Database,
  ListChecks,
  PlayCircle,
  ShieldAlert,
  Trophy,
  GitCompareArrows,
  FileText,
  GitPullRequestArrow,
  Settings,
  FlaskConical,
  Sparkles,
} from "lucide-react";

import { cn } from "@/lib/utils";

export const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/providers", label: "Providers", icon: Plug },
  { href: "/datasets", label: "Datasets", icon: Database },
  { href: "/synthetic", label: "Synthetic", icon: Sparkles },
  { href: "/eval-suites", label: "Eval Suites", icon: ListChecks },
  { href: "/eval-runs", label: "Eval Runs", icon: PlayCircle },
  { href: "/redteam", label: "Red Team", icon: ShieldAlert },
  { href: "/leaderboard", label: "Leaderboard", icon: Trophy },
  { href: "/compare", label: "Compare", icon: GitCompareArrows },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/ci-gates", label: "CI Gates", icon: GitPullRequestArrow },
  { href: "/settings", label: "Settings", icon: Settings },
] as const;

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-card/40 md:flex">
      <Link href="/" className="flex items-center gap-2 px-5 py-5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <FlaskConical className="h-5 w-5" />
        </span>
        <span className="text-base font-semibold tracking-tight">EvalForge</span>
      </Link>

      <nav className="flex-1 space-y-1 px-3 py-2">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-border px-5 py-4 text-xs text-muted-foreground">
        EvalForge AI · v0.1.0
        <span className="ml-1 rounded bg-secondary px-1.5 py-0.5 text-[10px] uppercase tracking-wide">
          demo
        </span>
      </div>
    </aside>
  );
}
