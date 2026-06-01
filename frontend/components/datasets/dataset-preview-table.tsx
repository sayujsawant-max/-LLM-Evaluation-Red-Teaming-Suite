import type { DatasetPreviewRow } from "@/types";

function truncate(value: string | null | undefined, n = 80): string {
  if (!value) return "—";
  return value.length > n ? `${value.slice(0, n)}…` : value;
}

function metaLabel(meta: Record<string, unknown>): string {
  const parts: string[] = [];
  if (meta.difficulty) parts.push(String(meta.difficulty));
  if (Array.isArray(meta.tags) && meta.tags.length)
    parts.push((meta.tags as string[]).join(", "));
  return parts.join(" · ") || "—";
}

export function DatasetPreviewTable({ rows }: { rows: DatasetPreviewRow[] }) {
  if (rows.length === 0) {
    return (
      <p className="rounded-md border border-dashed border-border py-6 text-center text-sm text-muted-foreground">
        No rows to preview.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-md border border-border">
      <table className="w-full text-left text-xs">
        <thead className="border-b border-border bg-secondary/40 text-muted-foreground">
          <tr>
            <th className="w-10 px-3 py-2 font-medium">#</th>
            <th className="px-3 py-2 font-medium">Input</th>
            <th className="px-3 py-2 font-medium">Context</th>
            <th className="px-3 py-2 font-medium">Expected</th>
            <th className="px-3 py-2 font-medium">Meta</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.row_index} className="border-b border-border last:border-0">
              <td className="px-3 py-2 font-mono text-muted-foreground">
                {row.row_index}
              </td>
              <td className="px-3 py-2">{truncate(row.input)}</td>
              <td className="px-3 py-2 text-muted-foreground">
                {truncate(row.context, 60)}
              </td>
              <td className="px-3 py-2 text-muted-foreground">
                {truncate(row.expected_output, 60)}
              </td>
              <td className="px-3 py-2 text-muted-foreground">
                {metaLabel(row.metadata)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
