"use client";

import * as React from "react";
import { Check, Copy, Link2 } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { API_BASE } from "@/lib/api";

interface ReportShareDialogProps {
  open: boolean;
  /** Relative share URL (e.g. /reports/shared/<token>), or null until enabled. */
  shareUrl: string | null;
  enabling: boolean;
  onClose: () => void;
  onEnable: () => void;
}

export function ReportShareDialog({
  open,
  shareUrl,
  enabling,
  onClose,
  onEnable,
}: ReportShareDialogProps) {
  const [copied, setCopied] = React.useState(false);

  // Build an absolute URL the user can paste. The shared page lives in the app.
  const absolute = React.useMemo(() => {
    if (!shareUrl) return "";
    if (typeof window !== "undefined") return `${window.location.origin}${shareUrl}`;
    return shareUrl;
  }, [shareUrl]);

  async function copy() {
    if (!absolute) return;
    try {
      await navigator.clipboard.writeText(absolute);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard not available */
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Share report"
      description="Anyone with the link can view this report — no account required."
    >
      <div className="space-y-4">
        <Alert intent="info">
          Shared links use a long, unguessable token. The link exposes only the rendered
          report — never provider keys or internal paths.
        </Alert>

        {shareUrl ? (
          <div className="flex items-center gap-2">
            <Input readOnly value={absolute} className="font-mono text-xs" />
            <Button variant="outline" size="icon" onClick={copy} aria-label="Copy link">
              {copied ? (
                <Check className="h-4 w-4 text-[hsl(var(--success))]" />
              ) : (
                <Copy className="h-4 w-4" />
              )}
            </Button>
          </div>
        ) : (
          <Button onClick={onEnable} disabled={enabling}>
            <Link2 className="h-4 w-4" />
            {enabling ? "Enabling…" : "Enable share link"}
          </Button>
        )}

        <p className="text-xs text-muted-foreground">
          Backend API base: <code>{API_BASE}</code>
        </p>

        <div className="flex justify-end">
          <Button variant="outline" onClick={onClose}>
            Done
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
