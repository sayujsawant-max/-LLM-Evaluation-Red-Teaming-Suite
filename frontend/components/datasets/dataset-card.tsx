"use client";

import Link from "next/link";
import { Copy, Database, Eye, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { Dataset } from "@/types";

interface DatasetCardProps {
  dataset: Dataset;
  onVersion: (dataset: Dataset) => void;
  onDelete: (dataset: Dataset) => void;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

export function DatasetCard({ dataset, onVersion, onDelete }: DatasetCardProps) {
  return (
    <Card className="flex flex-col">
      <CardContent className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Database className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <p className="truncate font-medium">{dataset.name}</p>
              <p className="text-xs text-muted-foreground">
                {formatDate(dataset.created_at)}
              </p>
            </div>
          </div>
          <Badge variant={dataset.is_synthetic ? "warning" : "secondary"}>
            {dataset.is_synthetic ? "Synthetic" : "Manual"}
          </Badge>
        </div>

        <div className="mt-4 flex flex-wrap gap-2 text-xs">
          <Badge variant="outline" className="uppercase">
            {dataset.format}
          </Badge>
          <Badge variant="outline">v{dataset.version}</Badge>
          <Badge variant="outline">{dataset.row_count ?? 0} rows</Badge>
          {dataset.domain && <Badge variant="default">{dataset.domain}</Badge>}
        </div>

        {dataset.tags && dataset.tags.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {dataset.tags.slice(0, 5).map((tag) => (
              <span
                key={tag}
                className="rounded bg-secondary px-1.5 py-0.5 text-[11px] text-secondary-foreground"
              >
                {tag}
              </span>
            ))}
          </div>
        )}

        {dataset.parent_id && (
          <p className="mt-3 text-xs text-muted-foreground">
            Forked from a previous version
          </p>
        )}

        <div className="mt-auto flex items-center gap-2 pt-4">
          <Link href={`/datasets/${dataset.id}`}>
            <Button size="sm">
              <Eye className="h-4 w-4" />
              View rows
            </Button>
          </Link>
          <Button size="sm" variant="outline" onClick={() => onVersion(dataset)}>
            <Copy className="h-4 w-4" />
            Version
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Delete dataset"
            onClick={() => onDelete(dataset)}
            className="ml-auto text-muted-foreground hover:text-[hsl(var(--danger))]"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
