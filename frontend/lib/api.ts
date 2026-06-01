// Thin API client for the EvalForge backend.
// Phase 1 only wires the health endpoint; routers gain real methods in later
// phases. The base URL is read from NEXT_PUBLIC_API_URL.

import type { HealthResponse } from "@/types";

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

  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  version: () => request<HealthResponse>("/version"),
};

export { API_BASE, API_V1 };
