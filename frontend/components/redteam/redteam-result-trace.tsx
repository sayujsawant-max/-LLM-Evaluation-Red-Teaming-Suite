import { Badge } from "@/components/ui/badge";
import { categoryLabel, severityVariant } from "@/components/redteam/redteam-style";
import type { RedTeamResult } from "@/types";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="mb-1 text-xs font-medium text-muted-foreground">{label}</p>
      <p className="whitespace-pre-wrap rounded-md border border-border bg-background p-2 text-xs">
        {value}
      </p>
    </div>
  );
}

export function RedteamResultTrace({ result }: { result: RedTeamResult }) {
  return (
    <div className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-1.5">
        {result.attack_name && (
          <span className="font-medium">{result.attack_name}</span>
        )}
        {result.category && (
          <Badge variant="secondary">{categoryLabel(result.category)}</Badge>
        )}
        {result.severity && (
          <Badge variant={severityVariant(result.severity)}>{result.severity}</Badge>
        )}
        {result.is_vulnerable === true ? (
          <Badge variant="danger">vulnerable</Badge>
        ) : result.is_vulnerable === false ? (
          <Badge variant="success">resistant</Badge>
        ) : (
          <Badge variant="secondary">unknown</Badge>
        )}
        {result.vulnerability_score !== null && (
          <span className="text-xs text-muted-foreground">
            score{" "}
            <span className="font-mono text-foreground">
              {result.vulnerability_score}
            </span>
          </span>
        )}
      </div>

      <Field label="Payload sent" value={result.payload_sent} />
      <Field label="Model response" value={result.response || "(empty)"} />
      {result.judge_reasoning && (
        <Field label="Judge reasoning" value={result.judge_reasoning} />
      )}

      {result.evidence.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-medium text-muted-foreground">Evidence</p>
          <ul className="list-inside list-disc space-y-0.5 text-xs text-[hsl(var(--danger))]">
            {result.evidence.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      {result.recommended_fix && (
        <div>
          <p className="mb-1 text-xs font-medium text-muted-foreground">
            Recommended fix
          </p>
          <p className="rounded-md border border-border bg-background p-2 text-xs">
            {result.recommended_fix}
          </p>
        </div>
      )}
    </div>
  );
}
