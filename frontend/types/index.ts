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

// ---- Eval suites & runs (Phase 4) ----
export interface EvalSuite {
  id: string;
  name: string;
  description: string | null;
  metrics: string[];
  metric_config: Record<string, unknown>;
  system_prompt: string | null;
  tags: string[] | null;
  created_at: string;
}

export interface EvalSuiteListResponse {
  items: EvalSuite[];
  total: number;
}

export interface EvalSuiteCreatePayload {
  name: string;
  description?: string | null;
  metrics: string[];
  metric_config?: Record<string, unknown>;
  system_prompt?: string | null;
  tags?: string[] | null;
}

export type EvalRunStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface EvalAggregateScores {
  answer_relevance?: number | null;
  avg_latency_ms?: number;
  total_cost_usd?: number;
  total_tokens?: number;
  pass_rate?: number;
  completed_rows?: number;
  failed_rows?: number;
  error?: string;
  [key: string]: unknown;
}

export interface EvalRun {
  id: string;
  name: string | null;
  status: EvalRunStatus;
  suite_id: string | null;
  dataset_id: string | null;
  provider_config_id: string | null;
  triggered_by: string;
  total_rows: number | null;
  completed_rows: number;
  failed_rows: number;
  aggregate_scores: EvalAggregateScores;
  cost_usd: string | number | null;
  total_tokens: number | null;
  avg_latency_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface EvalRunListResponse {
  items: EvalRun[];
  total: number;
}

export interface EvalRunLaunchPayload {
  name?: string;
  suite_id: string;
  dataset_id: string;
  provider_config_id: string;
  triggered_by?: string;
}

export interface EvalRunLaunchResponse {
  run: EvalRun;
  task_id: string | null;
  message: string;
}

export interface MetricScore {
  score: number;
  passed: boolean;
  reason: string;
  metadata: Record<string, unknown>;
}

export interface EvalResult {
  id: string;
  run_id: string;
  row_index: number;
  input: string;
  context: string | null;
  expected_output: string | null;
  actual_output: string;
  scores: Record<string, MetricScore | unknown>;
  pass_fail: Record<string, boolean>;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  cost_usd: string | number | null;
  flagged: boolean;
  review_status: string;
  created_at: string;
}

export interface EvalResultsResponse {
  items: EvalResult[];
  total: number;
  limit: number;
  offset: number;
}

export interface EvalRunFilters {
  status?: string;
  dataset_id?: string;
  provider_config_id?: string;
  suite_id?: string;
}

export interface EvalRunResultsParams {
  limit?: number;
  offset?: number;
  flagged?: boolean;
  search?: string;
}

export const DEFAULT_SUITE_CONFIG: Record<string, number> = {
  latency_ms_max: 10000,
  cost_usd_max: 0.1,
  answer_relevance_min: 0.25,
};
