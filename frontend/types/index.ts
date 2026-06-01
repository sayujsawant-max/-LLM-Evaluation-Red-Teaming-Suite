// Shared TypeScript types for the EvalForge frontend.
// These mirror the backend schemas and grow as later phases add real data.

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export type RunStatus = "pending" | "running" | "completed" | "failed";

export interface EvalRunSummary {
  id: string;
  name: string;
  status: RunStatus;
  provider: string;
  dataset: string;
  hallucinationRate?: number;
  createdAt: string;
}

export type Severity = "low" | "medium" | "high" | "critical";

export interface RiskCategory {
  category: string;
  vulnerable: number;
  total: number;
  severity: Severity;
}

export interface MetricCardData {
  label: string;
  value: string;
  delta?: string;
  trend?: "up" | "down" | "flat";
  intent?: "default" | "success" | "warning" | "danger";
}
