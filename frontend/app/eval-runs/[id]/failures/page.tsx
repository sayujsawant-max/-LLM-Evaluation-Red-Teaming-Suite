"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { DashboardShell } from "@/components/layout/dashboard-shell";
import { Button } from "@/components/ui/button";
import { FailureExplorer } from "@/components/eval-runs/failure-explorer";

export default function FailureExplorerPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;

  return (
    <DashboardShell
      title="Failure Explorer"
      description="Flagged rows grouped by severity, with RAG claim gaps and masked PII findings."
    >
      <div className="mb-5">
        <Link href={`/eval-runs/${id}`}>
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Back to run detail
          </Button>
        </Link>
      </div>

      <FailureExplorer runId={id} />
    </DashboardShell>
  );
}
