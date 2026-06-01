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

// ---- Providers (Phase 2) ----
export type ProviderKind = "openai" | "anthropic" | "gemini" | "ollama" | "custom";

export interface Provider {
  id: string;
  name: string;
  provider: ProviderKind;
  model: string;
  endpoint_url: string | null;
  masked_key: string | null;
  default_params: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export interface ProviderListResponse {
  items: Provider[];
  total: number;
}

export interface ProviderCreatePayload {
  name: string;
  provider: ProviderKind;
  model: string;
  api_key?: string | null;
  endpoint_url?: string | null;
  default_params?: Record<string, unknown>;
  is_active?: boolean;
}

export type ProviderUpdatePayload = Partial<ProviderCreatePayload>;

export interface ProviderTestResult {
  success: boolean;
  provider: string;
  model: string;
  response_text?: string | null;
  latency_ms: number;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  error?: string | null;
}

export const PROVIDER_LABELS: Record<ProviderKind, string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  gemini: "Google Gemini",
  ollama: "Ollama (local)",
  custom: "Custom (OpenAI-compatible)",
};

// ---- Datasets (Phase 3) ----
export type DatasetFormat = "jsonl" | "csv";

export interface Dataset {
  id: string;
  name: string;
  description: string | null;
  domain: string | null;
  format: DatasetFormat;
  version: number;
  row_count: number | null;
  storage_path: string | null;
  tags: string[] | null;
  is_synthetic: boolean;
  parent_id: string | null;
  created_at: string;
}

export interface DatasetListResponse {
  items: Dataset[];
  total: number;
}

export interface DatasetRow {
  id: string;
  dataset_id: string;
  row_index: number;
  input: string;
  context: string | null;
  expected_output: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DatasetRowsResponse {
  items: DatasetRow[];
  total: number;
  limit: number;
  offset: number;
}

export interface DatasetValidationIssue {
  severity: "error" | "warning";
  message: string;
  row: number | null;
  field: string | null;
}

export interface DatasetPreviewRow {
  row_index: number;
  input: string;
  context: string | null;
  expected_output: string | null;
  metadata: Record<string, unknown>;
}

export interface DatasetValidationResponse {
  valid: boolean;
  detected_format: string;
  row_count: number;
  error_count: number;
  warning_count: number;
  issues: DatasetValidationIssue[];
  preview_rows: DatasetPreviewRow[];
}

export interface DatasetUploadResponse {
  dataset: Dataset;
  validation: DatasetValidationResponse;
}

export interface DatasetListFilters {
  domain?: string;
  format?: string;
  is_synthetic?: boolean;
  search?: string;
}

export interface DatasetRowsParams {
  limit?: number;
  offset?: number;
  search?: string;
  difficulty?: string;
}
