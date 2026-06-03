// Thin API client for the EvalForge backend.
// The base URL is read from NEXT_PUBLIC_API_URL.

import type {
  Dataset,
  DatasetListFilters,
  DatasetListResponse,
  DatasetRowsParams,
  DatasetRowsResponse,
  DatasetUploadResponse,
  DatasetValidationResponse,
  EvalFailuresResponse,
  EvalResultsResponse,
  EvalRun,
  EvalRunFailuresParams,
  EvalRunFilters,
  EvalRunLaunchPayload,
  EvalRunLaunchResponse,
  EvalRunListResponse,
  EvalRunResultsParams,
  EvalSuite,
  EvalSuiteCreatePayload,
  EvalSuiteListResponse,
  HealthResponse,
  Provider,
  ProviderCreatePayload,
  ProviderListResponse,
  ProviderTestResult,
  ProviderUpdatePayload,
  RedTeamAttack,
  RedTeamAttackCreatePayload,
  RedTeamAttackFilters,
  RedTeamAttackListResponse,
  RedTeamHeatmapResponse,
  RedTeamResultsParams,
  RedTeamResultsResponse,
  RedTeamRun,
  RedTeamRunFilters,
  RedTeamRunLaunchPayload,
  RedTeamRunLaunchResponse,
  RedTeamRunListResponse,
  RedTeamSeedResponse,
  CostLatencyTrendResponse,
  DashboardOverview,
  EvalRunComparison,
  LeaderboardFilters,
  MetricTrendResponse,
  ProviderLeaderboardResponse,
  RedTeamRunComparison,
  PairwiseEvalRunComparison,
  RiskTrendResponse,
  TrendParams,
  Baseline,
  BaselineCompareResponse,
  BaselineCreatePayload,
  BaselineListResponse,
  CIGate,
  CIGateCheckResponse,
  CIGateCreatePayload,
  CIGateListResponse,
  CIGateUpdatePayload,
  SyntheticGeneration,
  SyntheticGeneratedRow,
  SyntheticGenerationCreate,
  SyntheticGenerationListFilters,
  SyntheticGenerationListResponse,
  SyntheticGenerationPreview,
  SyntheticGenerationSaveRequest,
  ReportArtifact,
  ReportCreateRequest,
  ReportGenerateResponse,
  ReportListFilters,
  ReportListResponse,
  ReportPreviewResponse,
  ReportShareResponse,
  SharedReportResponse,
  SystemStatus,
  DemoReadiness,
} from "@/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

const API_V1 = `${API_BASE}/api/v1`;

/** Structured error envelope returned by the backend. */
export interface ApiError {
  error: { code: string; message: string; details?: unknown };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  // Let the browser set the multipart boundary for FormData uploads.
  const headers: HeadersInit = isForm
    ? { ...init?.headers }
    : { "Content-Type": "application/json", ...init?.headers };

  const res = await fetch(`${API_V1}${path}`, { ...init, headers, cache: "no-store" });

  if (!res.ok) {
    let message = `Request failed with ${res.status}`;
    let details: unknown;
    try {
      const body = (await res.json()) as ApiError;
      message = body.error?.message ?? message;
      details = body.error?.details;
    } catch {
      /* non-JSON error body */
    }
    const err = new ApiRequestError(message, res.status, details);
    throw err;
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

/** Error that preserves the HTTP status and structured details envelope. */
export class ApiRequestError extends Error {
  status: number;
  details: unknown;
  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.details = details;
  }
}

function qs(params: Record<string, unknown>): string {
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") usp.set(k, String(v));
  }
  const s = usp.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  version: () => request<HealthResponse>("/version"),

  // ---- Providers ----
  listProviders: () => request<ProviderListResponse>("/providers"),
  getProvider: (id: string) => request<Provider>(`/providers/${id}`),
  createProvider: (payload: ProviderCreatePayload) =>
    request<Provider>("/providers", { method: "POST", body: JSON.stringify(payload) }),
  updateProvider: (id: string, payload: ProviderUpdatePayload) =>
    request<Provider>(`/providers/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteProvider: (id: string) =>
    request<void>(`/providers/${id}`, { method: "DELETE" }),
  testProvider: (id: string, payload?: { prompt?: string }) =>
    request<ProviderTestResult>(`/providers/${id}/test`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),

  // ---- Datasets ----
  listDatasets: (filters: DatasetListFilters = {}) =>
    request<DatasetListResponse>(`/datasets${qs(filters as Record<string, unknown>)}`),
  validateDatasetUpload: (formData: FormData) =>
    request<DatasetValidationResponse>("/datasets/validate", {
      method: "POST",
      body: formData,
    }),
  uploadDataset: (formData: FormData) =>
    request<DatasetUploadResponse>("/datasets/upload", {
      method: "POST",
      body: formData,
    }),
  getDataset: (id: string) => request<Dataset>(`/datasets/${id}`),
  getDatasetRows: (id: string, params: DatasetRowsParams = {}) =>
    request<DatasetRowsResponse>(
      `/datasets/${id}/rows${qs(params as Record<string, unknown>)}`
    ),
  updateDataset: (id: string, payload: Partial<Dataset>) =>
    request<Dataset>(`/datasets/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteDataset: (id: string) => request<void>(`/datasets/${id}`, { method: "DELETE" }),
  createDatasetVersion: (
    id: string,
    payload: { name?: string; description?: string }
  ) =>
    request<Dataset>(`/datasets/${id}/version`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // ---- Eval suites ----
  listEvalSuites: () => request<EvalSuiteListResponse>("/eval-suites"),
  createEvalSuite: (payload: EvalSuiteCreatePayload) =>
    request<EvalSuite>("/eval-suites", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateEvalSuite: (id: string, payload: Partial<EvalSuiteCreatePayload>) =>
    request<EvalSuite>(`/eval-suites/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteEvalSuite: (id: string) =>
    request<void>(`/eval-suites/${id}`, { method: "DELETE" }),

  // ---- Eval runs ----
  listEvalRuns: (filters: EvalRunFilters = {}) =>
    request<EvalRunListResponse>(`/eval-runs${qs(filters as Record<string, unknown>)}`),
  launchEvalRun: (payload: EvalRunLaunchPayload) =>
    request<EvalRunLaunchResponse>("/eval-runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getEvalRun: (id: string) => request<EvalRun>(`/eval-runs/${id}`),
  getEvalRunResults: (id: string, params: EvalRunResultsParams = {}) =>
    request<EvalResultsResponse>(
      `/eval-runs/${id}/results${qs(params as Record<string, unknown>)}`
    ),
  getEvalRunFailures: (id: string, params: EvalRunFailuresParams = {}) =>
    request<EvalFailuresResponse>(
      `/eval-runs/${id}/failures${qs(params as Record<string, unknown>)}`
    ),
  cancelEvalRun: (id: string) =>
    request<{ run: EvalRun; message: string }>(`/eval-runs/${id}/cancel`, {
      method: "POST",
    }),
  exportEvalRunUrl: (id: string) => `${API_V1}/eval-runs/${id}/export`,
  evalRunStreamUrl: (id: string) => `${API_V1}/eval-runs/${id}/stream`,
  exportEvalRun: (id: string) =>
    request<{ run: EvalRun; results: unknown[] }>(`/eval-runs/${id}/export`),

  // ---- Red Team ----
  listRedteamAttacks: (filters: RedTeamAttackFilters = {}) =>
    request<RedTeamAttackListResponse>(
      `/redteam/attacks${qs(filters as Record<string, unknown>)}`
    ),
  seedRedteamAttacks: () =>
    request<RedTeamSeedResponse>("/redteam/attacks/seed", { method: "POST" }),
  createRedteamAttack: (payload: RedTeamAttackCreatePayload) =>
    request<RedTeamAttack>("/redteam/attacks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateRedteamAttack: (id: string, payload: Partial<RedTeamAttackCreatePayload>) =>
    request<RedTeamAttack>(`/redteam/attacks/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteRedteamAttack: (id: string) =>
    request<void>(`/redteam/attacks/${id}`, { method: "DELETE" }),
  listRedteamRuns: (filters: RedTeamRunFilters = {}) =>
    request<RedTeamRunListResponse>(
      `/redteam/runs${qs(filters as Record<string, unknown>)}`
    ),
  launchRedteamRun: (payload: RedTeamRunLaunchPayload) =>
    request<RedTeamRunLaunchResponse>("/redteam/runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getRedteamRun: (id: string) => request<RedTeamRun>(`/redteam/runs/${id}`),
  getRedteamResults: (id: string, params: RedTeamResultsParams = {}) =>
    request<RedTeamResultsResponse>(
      `/redteam/runs/${id}/results${qs(params as Record<string, unknown>)}`
    ),
  getRedteamHeatmap: (id: string) =>
    request<RedTeamHeatmapResponse>(`/redteam/runs/${id}/heatmap`),
  cancelRedteamRun: (id: string) =>
    request<{ run: RedTeamRun; message: string }>(`/redteam/runs/${id}/cancel`, {
      method: "POST",
    }),
  exportRedteamRunUrl: (id: string) => `${API_V1}/redteam/runs/${id}/export`,
  exportRedteamRun: (id: string) =>
    request<{ run: RedTeamRun; results: unknown[] }>(`/redteam/runs/${id}/export`),

  // ---- Analytics ----
  getDashboardOverview: () => request<DashboardOverview>("/analytics/overview"),
  getProviderLeaderboard: (filters: LeaderboardFilters = {}) =>
    request<ProviderLeaderboardResponse>(
      `/analytics/leaderboard${qs(filters as Record<string, unknown>)}`
    ),
  getMetricTrend: (metric: string, params: TrendParams = {}) =>
    request<MetricTrendResponse>(
      `/analytics/trends${qs({ metric, ...params } as Record<string, unknown>)}`
    ),
  getCostLatencyTrend: (params: TrendParams = {}) =>
    request<CostLatencyTrendResponse>(
      `/analytics/cost-latency${qs(params as Record<string, unknown>)}`
    ),
  getRiskTrend: (params: TrendParams = {}) =>
    request<RiskTrendResponse>(
      `/analytics/risk-trend${qs(params as Record<string, unknown>)}`
    ),
  compareEvalRuns: (runAId: string, runBId: string) =>
    request<EvalRunComparison>(
      `/analytics/compare/eval-runs${qs({ run_a_id: runAId, run_b_id: runBId })}`
    ),
  compareRedteamRuns: (runAId: string, runBId: string) =>
    request<RedTeamRunComparison>(
      `/analytics/compare/redteam-runs${qs({ run_a_id: runAId, run_b_id: runBId })}`
    ),
  // Pairwise (A vs B) is a POST: the judge is called per shared row.
  comparePairwiseEvalRuns: (runAId: string, runBId: string, maxRows = 50) =>
    request<PairwiseEvalRunComparison>(
      `/analytics/compare/pairwise-eval-runs${qs({
        run_a_id: runAId,
        run_b_id: runBId,
        max_rows: maxRows,
      })}`,
      { method: "POST" }
    ),

  // ---- Baselines ----
  listBaselines: () => request<BaselineListResponse>("/baselines"),
  createBaseline: (payload: BaselineCreatePayload) =>
    request<Baseline>("/baselines", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getBaseline: (id: string) => request<Baseline>(`/baselines/${id}`),
  deleteBaseline: (id: string) =>
    request<void>(`/baselines/${id}`, { method: "DELETE" }),
  compareBaseline: (baselineId: string, runId: string) =>
    request<BaselineCompareResponse>(`/baselines/${baselineId}/compare/${runId}`),

  // ---- CI Gates ----
  listCIGates: () => request<CIGateListResponse>("/ci-gates"),
  createCIGate: (payload: CIGateCreatePayload) =>
    request<CIGate>("/ci-gates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCIGate: (id: string, payload: CIGateUpdatePayload) =>
    request<CIGate>(`/ci-gates/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteCIGate: (id: string) => request<void>(`/ci-gates/${id}`, { method: "DELETE" }),
  checkCIGate: (gateId: string, runId: string) =>
    request<CIGateCheckResponse>(`/ci-gates/${gateId}/check`, {
      method: "POST",
      body: JSON.stringify({ run_id: runId }),
    }),

  // ---- Synthetic dataset generation ----
  listSyntheticGenerations: (filters: SyntheticGenerationListFilters = {}) =>
    request<SyntheticGenerationListResponse>(
      `/synthetic/generations${qs(filters as Record<string, unknown>)}`
    ),
  createSyntheticGeneration: (payload: SyntheticGenerationCreate) =>
    request<SyntheticGeneration>("/synthetic/generations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getSyntheticGeneration: (id: string) =>
    request<SyntheticGeneration>(`/synthetic/generations/${id}`),
  getSyntheticGenerationPreview: (id: string) =>
    request<SyntheticGenerationPreview>(`/synthetic/generations/${id}/preview`),
  updateSyntheticGenerationRows: (id: string, rows: SyntheticGeneratedRow[]) =>
    request<SyntheticGenerationPreview>(`/synthetic/generations/${id}/rows`, {
      method: "PUT",
      body: JSON.stringify({ rows }),
    }),
  deleteSyntheticGenerationRow: (id: string, tempId: string) =>
    request<SyntheticGenerationPreview>(
      `/synthetic/generations/${id}/rows/${encodeURIComponent(tempId)}`,
      { method: "DELETE" }
    ),
  saveSyntheticGeneration: (id: string, payload: SyntheticGenerationSaveRequest) =>
    request<{ dataset: Dataset; message: string }>(
      `/synthetic/generations/${id}/save`,
      { method: "POST", body: JSON.stringify(payload) }
    ),
  cancelSyntheticGeneration: (id: string) =>
    request<{ generation: SyntheticGeneration; message: string }>(
      `/synthetic/generations/${id}/cancel`,
      { method: "POST" }
    ),
  deleteSyntheticGeneration: (id: string) =>
    request<void>(`/synthetic/generations/${id}`, { method: "DELETE" }),

  // ---- Reports & exports ----
  listReports: (filters: ReportListFilters = {}) =>
    request<ReportListResponse>(`/reports${qs(filters as Record<string, unknown>)}`),
  previewReport: (payload: ReportCreateRequest) =>
    request<ReportPreviewResponse>("/reports/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  generateReport: (payload: ReportCreateRequest) =>
    request<ReportGenerateResponse>("/reports", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getReport: (id: string) => request<ReportGenerateResponse>(`/reports/${id}`),
  deleteReport: (id: string) => request<void>(`/reports/${id}`, { method: "DELETE" }),
  shareReport: (id: string) =>
    request<ReportShareResponse>(`/reports/${id}/share`, { method: "POST" }),
  getSharedReport: (token: string) =>
    request<SharedReportResponse>(`/reports/shared/${encodeURIComponent(token)}`),
  // Direct download URLs (used by anchors / new-tab opens).
  reportDownloadUrl: (id: string, format: string) =>
    `${API_V1}/reports/${id}/download?format=${encodeURIComponent(format)}`,
  sharedReportDownloadUrl: (token: string, format: string) =>
    `${API_V1}/reports/shared/${encodeURIComponent(token)}/download?format=${encodeURIComponent(format)}`,
  // Fetch a rendered report's text body (for the HTML preview iframe srcdoc).
  fetchReportText: async (id: string, format: string): Promise<string> => {
    const res = await fetch(api.reportDownloadUrl(id, format), { cache: "no-store" });
    if (!res.ok)
      throw new ApiRequestError(`Download failed (${res.status})`, res.status);
    return res.text();
  },
  fetchSharedReportText: async (token: string, format: string): Promise<string> => {
    const res = await fetch(api.sharedReportDownloadUrl(token, format), {
      cache: "no-store",
    });
    if (!res.ok)
      throw new ApiRequestError(`Download failed (${res.status})`, res.status);
    return res.text();
  },

  getReportArtifact: (id: string): Promise<ReportArtifact> =>
    request<ReportGenerateResponse>(`/reports/${id}`).then((r) => r.artifact),

  // ---- System diagnostics ----
  getSystemStatus: () => request<SystemStatus>("/system/status"),
  getDemoReadiness: () => request<DemoReadiness>("/system/demo-readiness"),
};

export { API_BASE, API_V1 };
