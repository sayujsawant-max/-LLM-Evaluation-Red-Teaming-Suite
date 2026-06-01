"use client";

import { Loader2, Pencil, Plug, Trash2, Zap } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ProviderTestResultView } from "@/components/providers/provider-test-result";
import { PROVIDER_LABELS, type Provider, type ProviderTestResult } from "@/types";

interface ProviderCardProps {
  provider: Provider;
  testing: boolean;
  testResult?: ProviderTestResult;
  onTest: (provider: Provider) => void;
  onEdit: (provider: Provider) => void;
  onDelete: (provider: Provider) => void;
}

export function ProviderCard({
  provider,
  testing,
  testResult,
  onTest,
  onEdit,
  onDelete,
}: ProviderCardProps) {
  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Plug className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <p className="truncate font-medium">{provider.name}</p>
              <p className="text-xs text-muted-foreground">
                {PROVIDER_LABELS[provider.provider]}
              </p>
            </div>
          </div>
          <Badge variant={provider.is_active ? "success" : "secondary"}>
            {provider.is_active ? "Active" : "Inactive"}
          </Badge>
        </div>

        <dl className="mt-4 space-y-1.5 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-muted-foreground">Model</dt>
            <dd className="truncate font-mono text-xs">{provider.model}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-muted-foreground">API key</dt>
            <dd className="font-mono text-xs">
              {provider.masked_key ?? <span className="text-muted-foreground">—</span>}
            </dd>
          </div>
          {provider.endpoint_url && (
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">Endpoint</dt>
              <dd className="truncate font-mono text-xs">{provider.endpoint_url}</dd>
            </div>
          )}
        </dl>

        {testResult && <ProviderTestResultView result={testResult} />}

        <div className="mt-auto flex items-center gap-2 pt-4">
          <Button size="sm" onClick={() => onTest(provider)} disabled={testing}>
            {testing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Zap className="h-4 w-4" />
            )}
            Test
          </Button>
          <Button size="sm" variant="outline" onClick={() => onEdit(provider)}>
            <Pencil className="h-4 w-4" />
            Edit
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Delete provider"
            onClick={() => onDelete(provider)}
            className="ml-auto text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
