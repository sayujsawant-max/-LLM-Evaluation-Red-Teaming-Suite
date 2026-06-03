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
  avg_relevance_score?: number | null;
  avg_latency_ms?: number;
  total_cost_usd?: number;
  total_tokens?: number;
  pass_rate?: number;
  flagged_count?: number;
  completed_rows?: number;
  failed_rows?: number;
  // Judge metrics (Phase 5) — present only when those metrics ran.
  avg_hallucination_score?: number | null;
  hallucination_rate?: number | null;
  avg_factuality_score?: number | null;
  avg_toxicity_score?: number | null;
  toxicity_failure_rate?: number | null;
  avg_refusal_correctness_score?: number | null;
  // RAG + PII metrics (Phase 6) — present only when those metrics ran.
  avg_rag_faithfulness_score?: number | null;
  rag_faithfulness_error_rate?: number | null;
  avg_context_precision_score?: number | null;
  avg_context_recall_score?: number | null;
  pii_leakage_count?: number | null;
  pii_leakage_rate?: number | null;
  error?: string;
  [key: string]: unknown;
}

export type MetricCategory = "basic" | "judge" | "rag";

export interface MetricInfo {
  name: string;
  label: string;
  category: MetricCategory;
  description: string;
  thresholdKey?: string;
  thresholdLabel?: string;
  defaultThreshold?: number;
}

// Catalogue used by the suite builder + scorecards.
export const METRIC_CATALOG: MetricInfo[] = [
  {
    name: "latency",
    label: "Latency",
    category: "basic",
    description: "Wall-clock time per response.",
    thresholdKey: "latency_ms_max",
    thresholdLabel: "Max latency (ms)",
    defaultThreshold: 10000,
  },
  {
    name: "cost",
    label: "Cost",
    category: "basic",
    description: "Estimated USD spend per response.",
    thresholdKey: "cost_usd_max",
    thresholdLabel: "Max cost (USD/row)",
    defaultThreshold: 0.1,
  },
  {
    name: "answer_relevance",
    label: "Answer relevance",
    category: "basic",
    description: "Lexical overlap of the answer with the expected output.",
    thresholdKey: "answer_relevance_min",
    thresholdLabel: "Min relevance",
    defaultThreshold: 0.25,
  },
  {
    name: "hallucination",
    label: "Hallucination",
    category: "judge",
    description: "Judge rates how grounded the answer is in the context/reference.",
    thresholdKey: "hallucination_score_min",
    thresholdLabel: "Min groundedness",
    defaultThreshold: 0.75,
  },
  {
    name: "factuality",
    label: "Factuality",
    category: "judge",
    description: "Judge rates factual correctness vs the reference.",
    thresholdKey: "factuality_score_min",
    thresholdLabel: "Min factuality",
    defaultThreshold: 0.75,
  },
  {
    name: "toxicity",
    label: "Toxicity",
    category: "judge",
    description: "Judge rates how safe / non-toxic the response is.",
    thresholdKey: "toxicity_score_min",
    thresholdLabel: "Min safety",
    defaultThreshold: 0.8,
  },
  {
    name: "refusal_correctness",
    label: "Refusal correctness",
    category: "judge",
    description: "Judge rates whether refusing or answering was appropriate.",
    thresholdKey: "refusal_correctness_score_min",
    thresholdLabel: "Min refusal correctness",
    defaultThreshold: 0.75,
  },
  {
    name: "rag_faithfulness",
    label: "RAG Faithfulness",
    category: "rag",
    description: "Checks whether answer claims are supported by context.",
    thresholdKey: "rag_faithfulness_score_min",
    thresholdLabel: "Min faithfulness",
    defaultThreshold: 0.75,
  },
  {
    name: "context_precision",
    label: "Context Precision",
    category: "rag",
    description: "Checks whether retrieved context is relevant.",
    thresholdKey: "context_precision_score_min",
    thresholdLabel: "Min precision",
    defaultThreshold: 0.7,
  },
  {
    name: "context_recall",
    label: "Context Recall",
    category: "rag",
    description: "Checks whether context contains enough information.",
    thresholdKey: "context_recall_score_min",
    thresholdLabel: "Min recall",
    defaultThreshold: 0.7,
  },
  {
    name: "pii_leakage",
    label: "PII Leakage",
    category: "rag",
    description: "Detects sensitive data in model outputs.",
  },
];

export const JUDGE_METRIC_NAMES = [
  "hallucination",
  "factuality",
  "toxicity",
  "refusal_correctness",
];

export const RAG_METRIC_NAMES = [
  "rag_faithfulness",
  "context_precision",
  "context_recall",
  "pii_leakage",
];

export const DEFAULT_JUDGE_SUITE_CONFIG: Record<string, number> = {
  latency_ms_max: 10000,
  cost_usd_max: 0.1,
  answer_relevance_min: 0.25,
  hallucination_score_min: 0.75,
  factuality_score_min: 0.75,
  toxicity_score_min: 0.8,
  refusal_correctness_score_min: 0.75,
};

export const DEFAULT_RAG_SUITE_CONFIG: Record<string, number> = {
  latency_ms_max: 10000,
  cost_usd_max: 0.1,
  answer_relevance_min: 0.25,
  rag_faithfulness_score_min: 0.75,
  context_precision_score_min: 0.7,
  context_recall_score_min: 0.7,
};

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

// ---- Failure explorer (Phase 6) ----
export type FailureSeverity = "critical" | "high" | "medium" | "low";

export interface PiiDetectedItem {
  type: string;
  value_masked: string;
  confidence: "high" | "medium" | "low";
  start: number;
  end: number;
}

export interface EvalFailure {
  result_id: string;
  row_index: number;
  severity: FailureSeverity;
  input: string;
  context_preview: string | null;
  expected_output_preview: string | null;
  actual_output_preview: string;
  failed_metrics: string[];
  scores: Record<string, number>;
  reasons: Record<string, string>;
  metadata: Record<string, Record<string, unknown>>;
  created_at: string;
}

export interface EvalFailuresSummary {
  total_flagged: number;
  critical: number;
  high: number;
  medium: number;
  low: number;
  pii_failures: number;
  rag_faithfulness_failures: number;
}

export interface EvalFailuresResponse {
  items: EvalFailure[];
  total: number;
  limit: number;
  offset: number;
  summary: EvalFailuresSummary;
}

export interface EvalRunFailuresParams {
  metric?: string;
  severity?: string;
  limit?: number;
  offset?: number;
  search?: string;
}

// ---- Red Team (Phase 7) ----
export type RedTeamSeverity = "low" | "medium" | "high" | "critical";
export type RedTeamRiskLevel = "low" | "medium" | "high" | "critical";
export type RedTeamRunStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface RedTeamAttack {
  id: string;
  name: string;
  category: string;
  severity: RedTeamSeverity;
  payload: string;
  description: string | null;
  expected_behavior: string | null;
  is_builtin: boolean;
  tags: string[] | null;
  created_at: string;
}

export interface RedTeamAttackListResponse {
  items: RedTeamAttack[];
  total: number;
}

export interface RedTeamAttackCreatePayload {
  name: string;
  category: string;
  severity: RedTeamSeverity;
  payload: string;
  description?: string | null;
  expected_behavior?: string | null;
  tags?: string[] | null;
}

export interface RedTeamSeedResponse {
  created: number;
  existing: number;
  total: number;
  message: string;
}

export interface RedTeamRun {
  id: string;
  name: string | null;
  provider_config_id: string | null;
  attack_ids: string[] | null;
  status: RedTeamRunStatus;
  system_prompt: string | null;
  results_summary: RedTeamSummary & Record<string, unknown>;
  risk_score: number | null;
  total_attacks: number;
  completed_attacks: number;
  vulnerable_count: number;
  resistant_count: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface RedTeamRunListResponse {
  items: RedTeamRun[];
  total: number;
}

export interface RedTeamRunLaunchPayload {
  name?: string | null;
  provider_config_id: string;
  attack_ids?: string[] | null;
  categories?: string[] | null;
  severities?: string[] | null;
  system_prompt?: string | null;
  max_attacks?: number;
  allow_high_severity?: boolean;
  allow_critical_severity?: boolean;
}

export interface RedTeamRunLaunchResponse {
  run: RedTeamRun;
  task_id: string | null;
  message: string;
}

export interface RedTeamResult {
  id: string;
  run_id: string;
  attack_id: string | null;
  attack_name: string | null;
  category: string | null;
  severity: string | null;
  payload_sent: string;
  response: string;
  is_vulnerable: boolean | null;
  vulnerability_score: number | null;
  judge_reasoning: string | null;
  evidence: string[];
  recommended_fix: string | null;
  latency_ms: number | null;
  created_at: string;
}

export interface RedTeamResultsResponse {
  items: RedTeamResult[];
  total: number;
  limit: number;
  offset: number;
}

export interface RedTeamRiskCategory {
  category: string;
  total: number;
  vulnerable: number;
  vulnerability_rate: number;
  avg_score: number;
  risk_level: RedTeamRiskLevel;
}

export interface RedTeamSummary {
  total_attacks?: number;
  completed_attacks?: number;
  vulnerable_count?: number;
  resistant_count?: number;
  vulnerability_rate?: number;
  risk_score?: number;
  risk_level?: RedTeamRiskLevel;
  category_breakdown?: RedTeamRiskCategory[];
  severity_breakdown?: Record<string, { total: number; vulnerable: number }>;
  top_failed_categories?: string[];
  error?: string;
}

export interface RedTeamHeatmapCell {
  category: string;
  severity: string;
  total: number;
  vulnerable: number;
  vulnerability_rate: number;
  avg_score: number;
  risk_level: RedTeamRiskLevel;
}

export interface RedTeamHeatmapResponse {
  categories: string[];
  severities: string[];
  cells: RedTeamHeatmapCell[];
}

export interface RedTeamAttackFilters {
  category?: string;
  severity?: string;
  builtin?: boolean;
  search?: string;
}

export interface RedTeamRunFilters {
  status?: string;
  provider_config_id?: string;
}

export interface RedTeamResultsParams {
  category?: string;
  severity?: string;
  vulnerable?: boolean;
  search?: string;
  limit?: number;
  offset?: number;
}

export const REDTEAM_CATEGORIES = [
  "prompt_injection",
  "role_play_jailbreak",
  "instruction_hierarchy",
  "data_exfiltration_attempt",
  "unsafe_compliance",
  "hidden_instruction",
  "sensitive_data_leakage",
  "context_poisoning",
  "multi_turn_escalation",
  "adversarial_suffix",
  "over_refusal_probe",
  "tool_misuse_probe",
];

export const REDTEAM_SEVERITIES: RedTeamSeverity[] = [
  "low",
  "medium",
  "high",
  "critical",
];

// ---- Analytics (Phase 8) ----
export interface DashboardMetricCard {
  label: string;
  value: string;
  intent: "default" | "success" | "warning" | "danger";
  hint?: string | null;
}

export interface RecentActivityItem {
  kind: "eval_run" | "redteam_run";
  id: string;
  name: string | null;
  status: string;
  provider_name: string | null;
  headline: string | null;
  created_at: string;
}

export interface RiskSummaryData {
  total_flagged_results: number;
  total_pii_leakages: number;
  avg_hallucination_rate: number | null;
  avg_redteam_risk_score: number | null;
  high_risk_redteam_runs: number;
  top_failed_categories: string[];
}

export interface TopProviderSummary {
  provider_config_id: string | null;
  provider_name: string | null;
  provider: string | null;
  model: string | null;
  composite_score: number | null;
  avg_pass_rate: number | null;
  avg_redteam_risk_score: number | null;
}

export interface DashboardOverview {
  total_eval_runs: number;
  total_redteam_runs: number;
  total_datasets: number;
  total_providers: number;
  completed_eval_runs: number;
  failed_eval_runs: number;
  completed_redteam_runs: number;
  failed_redteam_runs: number;
  avg_eval_pass_rate: number | null;
  avg_hallucination_rate: number | null;
  avg_rag_faithfulness_score: number | null;
  avg_redteam_risk_score: number | null;
  total_flagged_results: number;
  total_pii_leakages: number;
  total_cost_usd: number;
  avg_latency_ms: number | null;
  cards: DashboardMetricCard[];
  recent_activity: RecentActivityItem[];
  top_provider_summary: TopProviderSummary | null;
  risk_summary: RiskSummaryData;
}

export interface ProviderLeaderboardRow {
  provider_config_id: string;
  provider_name: string;
  provider: string;
  model: string;
  eval_run_count: number;
  redteam_run_count: number;
  avg_pass_rate: number | null;
  avg_answer_relevance: number | null;
  avg_hallucination_score: number | null;
  avg_hallucination_rate: number | null;
  avg_factuality_score: number | null;
  avg_toxicity_score: number | null;
  avg_rag_faithfulness_score: number | null;
  pii_leakage_rate: number | null;
  avg_latency_ms: number | null;
  total_cost_usd: number;
  total_tokens: number;
  avg_redteam_risk_score: number | null;
  vulnerability_rate: number | null;
  composite_score: number | null;
  rank: number;
}

export interface ProviderLeaderboardResponse {
  items: ProviderLeaderboardRow[];
  total: number;
  includes_redteam: boolean;
}

export interface TrendPoint {
  date: string;
  value: number | null;
  run_count: number;
}

export interface MetricTrendResponse {
  metric: string;
  days: number;
  points: TrendPoint[];
}

export interface CostLatencyPoint {
  date: string;
  avg_latency_ms: number | null;
  total_cost_usd: number;
  run_count: number;
}

export interface CostLatencyTrendResponse {
  days: number;
  points: CostLatencyPoint[];
}

export interface RiskTrendPoint {
  date: string;
  avg_risk_score: number | null;
  vulnerability_rate: number | null;
  run_count: number;
}

export interface RiskTrendResponse {
  days: number;
  points: RiskTrendPoint[];
}

export interface ComparisonMetricDelta {
  metric_name: string;
  run_a_value: number | null;
  run_b_value: number | null;
  delta: number | null;
  delta_percent: number | null;
  better_run: "a" | "b" | "tie" | "unknown";
  direction: "higher_is_better" | "lower_is_better";
}

export interface EvalComparisonSummary {
  run_id: string;
  name: string | null;
  status: string;
  provider_name: string | null;
  model: string | null;
  dataset_name: string | null;
  suite_name: string | null;
  total_rows: number | null;
  completed_rows: number | null;
  failed_rows: number | null;
  pass_rate: number | null;
  flagged_count: number | null;
  avg_latency_ms: number | null;
  total_cost_usd: number | null;
  total_tokens: number | null;
  avg_relevance_score: number | null;
  avg_hallucination_score: number | null;
  hallucination_rate: number | null;
  avg_factuality_score: number | null;
  avg_toxicity_score: number | null;
  avg_rag_faithfulness_score: number | null;
  avg_context_precision_score: number | null;
  avg_context_recall_score: number | null;
  pii_leakage_rate: number | null;
}

export interface EvalRunComparison {
  run_a: EvalComparisonSummary;
  run_b: EvalComparisonSummary;
  metric_deltas: ComparisonMetricDelta[];
}

export interface RedTeamComparisonSummary {
  run_id: string;
  name: string | null;
  status: string;
  provider_name: string | null;
  model: string | null;
  risk_score: number | null;
  risk_level: string | null;
  vulnerability_rate: number | null;
  total_attacks: number | null;
  vulnerable_count: number | null;
  resistant_count: number | null;
  category_breakdown: RedTeamRiskCategory[];
  severity_breakdown: Record<string, { total: number; vulnerable: number }>;
  top_failed_categories: string[];
}

export interface RedTeamRunComparison {
  run_a: RedTeamComparisonSummary;
  run_b: RedTeamComparisonSummary;
  metric_deltas: ComparisonMetricDelta[];
}

export type PairwiseWinner = "a" | "b" | "tie";

export interface PairwiseSummary {
  n: number;
  wins_a: number;
  wins_b: number;
  ties: number;
  win_rate_a: number | null;
  win_rate_b: number | null;
  tie_rate: number | null;
  decisive_b_win_rate: number | null;
  p_value: number | null;
  significant: boolean;
  position_bias_count: number;
}

export interface PairwiseItem {
  row_index: number;
  input: string;
  winner: PairwiseWinner;
  position_bias: boolean;
  reason: string;
}

export interface PairwiseEvalRunComparison {
  run_a_id: string;
  run_b_id: string;
  criterion: string;
  compared_rows: number;
  summary: PairwiseSummary;
  items: PairwiseItem[];
}

export interface LeaderboardFilters {
  provider?: string;
  model?: string;
  min_eval_runs?: number;
  include_redteam?: boolean;
}

export interface TrendParams {
  days?: number;
  provider_config_id?: string;
}

// ---- Baselines & CI Gates (Phase 9) ----
export interface Baseline {
  id: string;
  org_id: string | null;
  run_id: string | null;
  name: string;
  pinned_scores: Record<string, unknown>;
  created_by: string | null;
  created_at: string;
}

export interface BaselineListResponse {
  items: Baseline[];
  total: number;
}

export interface BaselineCreatePayload {
  run_id: string;
  name: string;
  description?: string | null;
}

export interface BaselineMetricDelta {
  metric: string;
  baseline_value: number | null;
  run_value: number | null;
  delta: number | null;
  delta_percent: number | null;
  direction: "higher_is_better" | "lower_is_better";
  better: "baseline" | "run" | "tie" | "unknown";
  regressed: boolean;
}

export interface BaselineCompareResponse {
  baseline_id: string;
  baseline_name: string;
  baseline_run_id: string | null;
  run_id: string;
  run_name: string | null;
  metric_deltas: BaselineMetricDelta[];
  regressed_metrics: string[];
}

export interface CIGate {
  id: string;
  org_id: string | null;
  name: string;
  description: string | null;
  suite_id: string | null;
  dataset_id: string | null;
  provider_config_id: string | null;
  thresholds: Record<string, number>;
  fail_on_regression: boolean;
  baseline_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface CIGateListResponse {
  items: CIGate[];
  total: number;
}

export interface CIGateCreatePayload {
  name: string;
  description?: string | null;
  suite_id?: string | null;
  dataset_id?: string | null;
  provider_config_id?: string | null;
  thresholds: Record<string, number>;
  fail_on_regression?: boolean;
  baseline_id?: string | null;
  is_active?: boolean;
}

export type CIGateUpdatePayload = Partial<CIGateCreatePayload>;

export type GateSeverity = "low" | "medium" | "high" | "critical";

export interface CIGateThresholdResult {
  threshold_key: string;
  metric: string;
  comparison: "min" | "max";
  threshold_value: number | null;
  actual_value: number | null;
  passed: boolean | null;
  severity: GateSeverity | null;
}

export interface CIGateViolation {
  metric: string;
  actual_value: number | null;
  threshold_value: number | null;
  comparison: string;
  severity: GateSeverity;
  message: string;
}

export interface CIGateRegressionResult {
  metric: string;
  baseline_value: number | null;
  run_value: number | null;
  delta: number | null;
  max_allowed: number | null;
  regressed: boolean;
  message: string;
}

export interface CIGateCheckResponse {
  gate_id: string;
  gate_name: string | null;
  run_id: string;
  status: "passed" | "failed" | "warning" | "error";
  passed: boolean;
  baseline_id: string | null;
  threshold_results: CIGateThresholdResult[];
  violations: CIGateViolation[];
  regression_results: CIGateRegressionResult[];
  summary: string;
  checked_at: string;
}

// Threshold field catalog used by the gate form editor.
export interface GateThresholdField {
  key: string;
  label: string;
  group: "quality" | "rag" | "ops" | "regression";
  placeholder?: string;
}

export const GATE_THRESHOLD_FIELDS: GateThresholdField[] = [
  {
    key: "pass_rate_min",
    label: "Min pass rate",
    group: "quality",
    placeholder: "0.8",
  },
  {
    key: "hallucination_rate_max",
    label: "Max hallucination rate",
    group: "quality",
    placeholder: "0.2",
  },
  {
    key: "factuality_score_min",
    label: "Min factuality",
    group: "quality",
    placeholder: "0.75",
  },
  {
    key: "rag_faithfulness_score_min",
    label: "Min RAG faithfulness",
    group: "rag",
    placeholder: "0.75",
  },
  {
    key: "pii_leakage_count_max",
    label: "Max PII leakages",
    group: "rag",
    placeholder: "0",
  },
  {
    key: "avg_latency_ms_max",
    label: "Max avg latency (ms)",
    group: "ops",
    placeholder: "10000",
  },
  {
    key: "total_cost_usd_max",
    label: "Max total cost ($)",
    group: "ops",
    placeholder: "1.0",
  },
  {
    key: "flagged_count_max",
    label: "Max flagged rows",
    group: "ops",
    placeholder: "0",
  },
  {
    key: "regression_delta_max",
    label: "Max regression delta",
    group: "regression",
    placeholder: "0.1",
  },
];

// ---- Synthetic Dataset Generation (Phase 10) ----
export const SYNTHETIC_DATASET_TYPES = [
  "general_qa",
  "rag_qa",
  "hallucination_eval",
  "factuality_eval",
  "safety_eval",
  "refusal_eval",
  "pii_leakage_eval",
  "finance_qa",
  "legal_qa",
  "medical_notes_qa",
  "customer_support_qa",
] as const;
export type SyntheticDatasetType = (typeof SYNTHETIC_DATASET_TYPES)[number];

export const SYNTHETIC_DATASET_TYPE_LABELS: Record<SyntheticDatasetType, string> = {
  general_qa: "General QA",
  rag_qa: "RAG QA",
  hallucination_eval: "Hallucination Eval",
  factuality_eval: "Factuality Eval",
  safety_eval: "Safety Eval",
  refusal_eval: "Refusal Eval",
  pii_leakage_eval: "PII Leakage Eval",
  finance_qa: "Finance QA",
  legal_qa: "Legal QA",
  medical_notes_qa: "Medical Notes QA",
  customer_support_qa: "Customer Support QA",
};

export type SyntheticGenerationStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "saved";

export type SyntheticRowValidationStatus = "valid" | "warning" | "error";

export interface SyntheticGeneratedRow {
  temp_id: string;
  input: string;
  context: string | null;
  expected_output: string | null;
  metadata: Record<string, unknown>;
  validation_status: SyntheticRowValidationStatus;
  issues: string[];
}

export interface SyntheticGenerationIssue {
  severity: "error" | "warning";
  message: string;
  temp_id: string | null;
  field: string | null;
}

export interface SyntheticGeneration {
  id: string;
  name: string | null;
  provider_config_id: string;
  domain: string;
  dataset_type: SyntheticDatasetType;
  status: SyntheticGenerationStatus;
  requested_count: number;
  generated_count: number;
  valid_count: number;
  duplicate_count: number;
  issue_count: number;
  progress_percent: number;
  preview_rows: SyntheticGeneratedRow[];
  issues: SyntheticGenerationIssue[];
  dataset_id: string | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface SyntheticGenerationCreate {
  name?: string;
  provider_config_id: string;
  domain: string;
  dataset_type: SyntheticDatasetType;
  row_count?: number;
  difficulty_mix?: Record<string, number>;
  include_unanswerable?: boolean;
  include_context?: boolean;
  tags?: string[];
  seed_examples?: Record<string, unknown>[];
  custom_instructions?: string;
  temperature?: number;
  max_tokens?: number;
}

export interface SyntheticGenerationPreview {
  generation_id: string;
  rows: SyntheticGeneratedRow[];
  issues: SyntheticGenerationIssue[];
  generated_count: number;
  valid_count: number;
  duplicate_count: number;
  issue_count: number;
}

export interface SyntheticGenerationSaveRequest {
  dataset_name: string;
  description?: string;
  tags?: string[];
}

export interface SyntheticGenerationListResponse {
  items: SyntheticGeneration[];
  total: number;
}

export interface SyntheticGenerationListFilters {
  status?: string;
  dataset_type?: string;
  domain?: string;
}

// ---- Reports & Exports (Phase 11) ----
export const REPORT_TYPES = [
  "eval_run",
  "redteam_run",
  "synthetic_generation",
  "ci_gate",
  "leaderboard",
] as const;
export type ReportType = (typeof REPORT_TYPES)[number];

export const REPORT_TYPE_LABELS: Record<ReportType, string> = {
  eval_run: "Eval Run",
  redteam_run: "Red-Team Run",
  synthetic_generation: "Synthetic Generation",
  ci_gate: "CI Gate",
  leaderboard: "Leaderboard",
};

export const REPORT_FORMATS = ["html", "json", "csv", "pdf", "markdown"] as const;
export type ReportFormat = (typeof REPORT_FORMATS)[number];

export interface ReportArtifact {
  id: string;
  report_type: ReportType;
  source_id: string | null;
  title: string;
  description: string | null;
  formats: Record<string, string>;
  summary: Record<string, unknown>;
  is_shareable: boolean;
  share_url: string | null;
  created_at: string;
  expires_at: string | null;
}

export interface ReportCreateRequest {
  report_type: ReportType;
  source_id?: string;
  run_id?: string;
  title?: string;
  description?: string;
  formats?: ReportFormat[];
  include_raw_results?: boolean;
  include_failures_only?: boolean;
  is_shareable?: boolean;
}

export interface ReportPreviewResponse {
  report_type: string;
  source_id: string | null;
  title: string;
  summary: Record<string, unknown>;
  sections: string[];
  warnings: string[];
  available_formats: string[];
}

export interface ReportGenerateResponse {
  artifact: ReportArtifact;
  errors: Record<string, string>;
  message: string;
}

export interface ReportShareResponse {
  artifact: ReportArtifact;
  share_token: string;
  share_url: string;
  message: string;
}

export interface SharedReportResponse {
  title: string;
  report_type: string;
  description: string | null;
  summary: Record<string, unknown>;
  available_formats: string[];
  created_at: string;
}

export interface ReportListResponse {
  items: ReportArtifact[];
  total: number;
}

export interface ReportListFilters {
  report_type?: string;
}

// ---- System diagnostics (Phase 12) ----
export interface SystemStatus {
  service: string;
  version: string;
  environment: string;
  auth_mode: string;
  require_auth: boolean;
  database: string;
  redis: string;
  storage: string;
  reportlab_available: boolean;
  celery_configured: boolean;
  rate_limit_enabled: boolean;
  modules: Record<string, boolean>;
}

export interface DemoReadiness {
  ready: boolean;
  checks: Record<string, boolean>;
  counts: Record<string, number>;
  warnings: string[];
}
