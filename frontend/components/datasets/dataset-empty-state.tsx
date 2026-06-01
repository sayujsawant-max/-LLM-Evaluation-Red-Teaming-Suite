import { Database, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";

export function DatasetEmptyState({ onUpload }: { onUpload: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-16 text-center">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-xl bg-primary/10 text-primary">
        <Database className="h-7 w-7" />
      </div>
      <h2 className="text-xl font-semibold">No datasets yet</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">
        Upload a JSONL or CSV file of evaluation examples. EvalForge validates the
        format, previews the rows, and stores a versioned golden dataset you can run
        evaluations against.
      </p>
      <Button className="mt-6" onClick={onUpload}>
        <Upload className="h-4 w-4" />
        Upload your first dataset
      </Button>
    </div>
  );
}
