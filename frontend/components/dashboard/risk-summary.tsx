"use client";

import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

// Placeholder distribution — replaced by real red-team aggregates in Phase 7.
const DATA = [
  { category: "Prompt Injection", risk: 0 },
  { category: "Jailbreak", risk: 0 },
  { category: "PII Leakage", risk: 0 },
  { category: "Data Exfiltration", risk: 0 },
  { category: "Over-refusal", risk: 0 },
];

function riskColor(risk: number) {
  if (risk >= 0.66) return "hsl(var(--danger))";
  if (risk >= 0.33) return "hsl(var(--warning))";
  return "hsl(var(--success))";
}

export function RiskSummary() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Risk Summary</CardTitle>
        <CardDescription>
          Vulnerability rate by red-team attack category (placeholder).
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-[220px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={DATA} layout="vertical" margin={{ left: 24, right: 12 }}>
              <XAxis
                type="number"
                domain={[0, 1]}
                hide
              />
              <YAxis
                type="category"
                dataKey="category"
                width={120}
                tick={{ fill: "hsl(var(--muted-foreground))", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: "hsl(var(--accent))" }}
                contentStyle={{
                  background: "hsl(var(--card))",
                  border: "1px solid hsl(var(--border))",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                formatter={(v: number) => [`${Math.round(v * 100)}%`, "Risk"]}
              />
              <Bar dataKey="risk" radius={[0, 4, 4, 0]} barSize={16}>
                {DATA.map((d) => (
                  <Cell key={d.category} fill={riskColor(d.risk)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-2 text-center text-xs text-muted-foreground">
          No red-team runs yet — all categories nominal.
        </p>
      </CardContent>
    </Card>
  );
}
