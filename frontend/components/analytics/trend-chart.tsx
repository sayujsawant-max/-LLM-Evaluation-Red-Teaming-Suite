"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Card, CardContent } from "@/components/ui/card";
import { CHART_COLORS, shortDate } from "@/components/analytics/format";
import type { TrendPoint } from "@/types";

type ValueFormat = "pct" | "num" | "ms" | "score";

function formatValue(v: number | null, format: ValueFormat): string {
  if (v === null || v === undefined) return "—";
  switch (format) {
    case "pct":
      return `${Math.round(v * 100)}%`;
    case "ms":
      return `${Math.round(v)} ms`;
    case "score":
      return v.toFixed(0);
    default:
      return v.toFixed(2);
  }
}

export function TrendChart({
  title,
  subtitle,
  points,
  color = CHART_COLORS.primary,
  format = "pct",
  loading = false,
}: {
  title: string;
  subtitle?: string;
  points: TrendPoint[];
  color?: string;
  format?: ValueFormat;
  loading?: boolean;
}) {
  const data = points
    .filter((p) => p.value !== null)
    .map((p) => ({ date: shortDate(p.date), value: p.value as number }));

  return (
    <Card>
      <CardContent className="p-5">
        <div className="mb-3">
          <p className="text-sm font-semibold">{title}</p>
          {subtitle && <p className="text-xs text-muted-foreground">{subtitle}</p>}
        </div>
        {loading ? (
          <div className="flex h-48 items-center justify-center text-sm text-muted-foreground">
            Loading…
          </div>
        ) : data.length === 0 ? (
          <div className="flex h-48 items-center justify-center text-sm text-muted-foreground">
            No data in this window.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={192}>
            <LineChart data={data} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 11, fill: CHART_COLORS.muted }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                tick={{ fontSize: 11, fill: CHART_COLORS.muted }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v) => formatValue(v as number, format)}
                width={48}
              />
              <Tooltip
                contentStyle={{
                  background: "hsl(222 47% 8%)",
                  border: "1px solid rgba(148,163,184,0.2)",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: "#94a3b8" }}
                formatter={(v) => [formatValue(v as number, format), title]}
              />
              <Line
                type="monotone"
                dataKey="value"
                stroke={color}
                strokeWidth={2}
                dot={{ r: 2, fill: color }}
                activeDot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  );
}
