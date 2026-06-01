// Thin API client for the EvalForge backend.
// The base URL is read from NEXT_PUBLIC_API_URL.

import type {
  HealthResponse,
  Provider,
  ProviderCreatePayload,
  ProviderListResponse,
  ProviderTestResult,
  ProviderUpdatePayload,
} from "@/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

const API_V1 = `${API_BASE}/api/v1`;

/** Structured error envelope returned by the backend. */
export interface ApiError {
  error: { code: string; message: string; details?: unknown };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_V1}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed with ${res.status}`;
    try {
      const body = (await res.json()) as ApiError;
      message = body.error?.message ?? message;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(message);
  }

  // 204 No Content (e.g. DELETE) has no body to parse.
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  version: () => request<HealthResponse>("/version"),

  // ---- Providers ----
  listProviders: () => request<ProviderListResponse>("/providers"),
  getProvider: (id: string) => request<Provider>(`/providers/${id}`),
  createProvider: (payload: ProviderCreatePayload) =>
    request<Provider>("/providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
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
};

export { API_BASE, API_V1 };
