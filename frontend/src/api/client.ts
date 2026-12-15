/**
 * Axios API client — frontend ↔ FastAPI bridge.
 *
 * Flow:
 *   React page → api/resumes.ts → apiClient → FastAPI (localhost:8000/api/v1/...)
 *
 * In dev, Vite proxies /api to the backend (see vite.config.ts).
 * Set VITE_API_BASE_URL for direct calls or production builds.
 */

import axios, { AxiosError, type AxiosInstance } from "axios";

/** Backend root without trailing slash */
export const API_ROOT = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000").replace(
  /\/$/,
  ""
);

/** REST base: http://localhost:8000/api/v1 */
export const API_V1_BASE = `${API_ROOT}/api/v1`;

/**
 * Use relative path in dev so requests go through Vite proxy (/api → :8000).
 * In production, use full API_V1_BASE URL.
 */
const clientBaseURL = import.meta.env.DEV ? "/api/v1" : API_V1_BASE;

export const apiClient: AxiosInstance = axios.create({
  baseURL: clientBaseURL,
  timeout: 120_000,
  headers: {
    Accept: "application/json",
  },
});

/** Human-readable errors for UI */
export interface ApiErrorPayload {
  message: string;
  status?: number;
  code?: string;
}

export function parseApiError(err: unknown): ApiErrorPayload {
  if (!axios.isAxiosError(err)) {
    if (err && typeof err === "object" && "message" in err) {
      return err as ApiErrorPayload;
    }
    return { message: err instanceof Error ? err.message : "Something went wrong" };
  }

  const axiosErr = err as AxiosError<{ detail?: string | { msg: string }[] }>;

  if (axiosErr.code === "ECONNABORTED") {
    return { message: "Request timed out. Try again.", code: "timeout" };
  }

  if (!axiosErr.response) {
    return {
      message:
        "Cannot reach the backend. Start FastAPI on http://localhost:8000 (uvicorn app.main:app --reload).",
      code: "network",
    };
  }

  const status = axiosErr.response.status;
  const detail = axiosErr.response.data?.detail;

  let message = `Request failed (${status})`;
  if (typeof detail === "string") {
    message = detail;
  } else if (Array.isArray(detail) && detail.length > 0) {
    message = detail.map((d) => d.msg).join("; ");
  }

  return { message, status, code: "api" };
}

apiClient.interceptors.response.use(
  (res) => res,
  (error) => Promise.reject(parseApiError(error))
);
