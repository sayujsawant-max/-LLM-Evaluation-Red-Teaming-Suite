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
import type { CostLatencyPoint } from "@/types";

export function CostLatencyChart({
  points,
  loading = false,
}: {
  points: CostLatencyPoint[];
  loading?: boolean;
}) {
  const data = points.map((p) => ({
    date: shortDate(p.date),
    cost: p.total_cost_usd,
    latency: p.avg_latency_ms,
  }));

  return (
    <Card>
      <CardContent className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <p className="text-sm font-semibold">Cost &amp; Latency Trend</p>
          <div className="flex gap-3 text-[11px] text-muted-foreground">
            <span className="flex items-center gap-1">
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ background: CHART_COLORS.warning }}
              />
              Cost ($)
            </span>
            <span className="flex items-center gap-1">
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ background: CHART_COLORS.primary }}
              />
              Latency (ms)
            </span>
          </div>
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
                yAxisId="cost"
                tick={{ fontSize: 11, fill: CHART_COLORS.muted }}
                tickLine={false}
                axisLine={false}
                width={48}
              />
              <YAxis
                yAxisId="latency"
                orientation="right"
                tick={{ fontSize: 11, fill: CHART_COLORS.muted }}
                tickLine={false}
                axisLine={false}
                width={40}
              />
              <Tooltip
                contentStyle={{
                  background: "hsl(222 47% 8%)",
                  border: "1px solid rgba(148,163,184,0.2)",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: "#94a3b8" }}
              />
              <Line
                yAxisId="cost"
                type="monotone"
                dataKey="cost"
                name="Cost ($)"
                stroke={CHART_COLORS.warning}
                strokeWidth={2}
                dot={false}
              />
              <Line
                yAxisId="latency"
                type="monotone"
                dataKey="latency"
                name="Latency (ms)"
                stroke={CHART_COLORS.primary}
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  );
}
