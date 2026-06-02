"use client";

import * as React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  Settings as SettingsIcon,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { DemoReadiness, SystemStatus } from "@/types";

function StatusPill({ value }: { value: string }) {
  const ok = value === "ok";
  const variant = ok ? "success" : value === "not_configured" ? "secondary" : "warning";
  return <Badge variant={variant}>{value}</Badge>;
}

function CheckRow({ label, ok }: { label: string; ok: boolean }) {
  return (
    <li className="flex items-center gap-2 text-sm">
      {ok ? (
        <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
      ) : (
        <XCircle className="h-4 w-4 text-[hsl(var(--warning))]" />
      )}
      <span className={ok ? "" : "text-muted-foreground"}>{label}</span>
    </li>
  );
}

const CHECK_LABELS: Record<string, string> = {
  has_provider: "At least one provider",
  has_dataset: "At least one dataset",
  has_eval_suite: "At least one eval suite",
  has_completed_eval_run: "A completed eval run",
  has_completed_redteam_run: "A completed red-team run",
  has_report: "At least one report",
  frontend_url_configured: "Frontend URL configured",
};

export default function SettingsPage() {
  const [status, setStatus] = React.useState<SystemStatus | null>(null);
  const [readiness, setReadiness] = React.useState<DemoReadiness | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    Promise.all([api.getSystemStatus(), api.getDemoReadiness()])
      .then(([s, r]) => {
        setStatus(s);
        setReadiness(r);
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load system status.")
      );
  }, []);

  return (
    <DashboardShell
      title="Settings"
      description="System status, diagnostics, and demo readiness."
    >
      {error && (
        <Alert intent="danger" title="Could not reach the backend" className="mb-6">
          {error}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* System status */}
        <Card>
          <CardContent className="p-5">
            <div className="mb-4 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold">System status</h2>
            </div>
            {status ? (
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
                <Row label="Version" value={status.version} />
                <Row label="Environment" value={status.environment} />
                <Row label="Auth mode" value={status.auth_mode} />
                <Row label="Require auth" value={status.require_auth ? "yes" : "no"} />
                <div className="flex items-center justify-between">
                  <dt className="text-muted-foreground">Database</dt>
                  <dd>
                    <StatusPill value={status.database} />
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-muted-foreground">Redis</dt>
                  <dd>
                    <StatusPill value={status.redis} />
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-muted-foreground">Storage</dt>
                  <dd>
                    <StatusPill value={status.storage} />
                  </dd>
                </div>
                <Row
                  label="PDF (reportlab)"
                  value={status.reportlab_available ? "available" : "missing"}
                />
                <Row
                  label="Rate limiting"
                  value={status.rate_limit_enabled ? "on" : "off"}
                />
                <Row
                  label="Celery"
                  value={status.celery_configured ? "configured" : "off"}
                />
              </dl>
            ) : (
              <p className="text-sm text-muted-foreground">Loading…</p>
            )}
          </CardContent>
        </Card>

        {/* Modules */}
        <Card>
          <CardContent className="p-5">
            <div className="mb-4 flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold">Enabled modules</h2>
            </div>
            {status ? (
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(status.modules).map(([name, on]) => (
                  <Badge key={name} variant={on ? "success" : "secondary"}>
                    {name}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">Loading…</p>
            )}
          </CardContent>
        </Card>

        {/* Demo readiness */}
        <Card>
          <CardContent className="p-5">
            <div className="mb-4 flex items-center gap-2">
              <Database className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold">Demo readiness</h2>
              {readiness && (
                <Badge variant={readiness.ready ? "success" : "warning"}>
                  {readiness.ready ? "ready" : "incomplete"}
                </Badge>
              )}
            </div>
            {readiness ? (
              <>
                <ul className="space-y-2">
                  {Object.entries(readiness.checks).map(([key, ok]) => (
                    <CheckRow key={key} label={CHECK_LABELS[key] ?? key} ok={ok} />
                  ))}
                </ul>
                {readiness.warnings.length > 0 && (
                  <p className="mt-4 text-xs text-muted-foreground">
                    Tip: run{" "}
                    <code className="rounded bg-secondary px-1 py-0.5">
                      python -m app.scripts.seed_demo
                    </code>{" "}
                    to populate demo data.
                  </p>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">Loading…</p>
            )}
          </CardContent>
        </Card>

        {/* Docs */}
        <Card>
          <CardContent className="p-5">
            <div className="mb-4 flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold">Documentation</h2>
            </div>
            <ul className="space-y-2 text-sm">
              <li>
                <Link href="/reports" className="text-primary hover:underline">
                  Reports &amp; exports
                </Link>
              </li>
              <li>
                <Link href="/ci-gates" className="text-primary hover:underline">
                  CI gates &amp; baselines
                </Link>
              </li>
              <li>
                <Link href="/synthetic" className="text-primary hover:underline">
                  Synthetic dataset generator
                </Link>
              </li>
              <li className="flex items-center gap-2 text-muted-foreground">
                <SettingsIcon className="h-3.5 w-3.5" />
                Auth, deployment, and security docs ship in <code>docs/</code>.
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}
