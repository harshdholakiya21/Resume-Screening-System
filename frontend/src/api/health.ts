/**
 * Health check — hits FastAPI /health (not under /api/v1).
 */
import axios from "axios";
import { API_ROOT } from "./client";

export interface HealthResponse {
  status: string;
  service: string;
  database: string;
  openai_configured?: boolean;
  openai_grounded_only?: boolean;
  semantic_matching?: boolean;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const base = import.meta.env.DEV ? "" : API_ROOT;
  const { data } = await axios.get<HealthResponse>(`${base}/health`, {
    timeout: 10_000,
  });
  return data;
}
