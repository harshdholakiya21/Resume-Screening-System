import { apiClient } from "./client";
import type {
  ScreeningRequest,
  ScreeningResult,
  BulkScreeningRequest,
  BulkScreeningResponse,
  JobRanking,
  CandidateRankEntry,
} from "../types";

export async function runScreening(payload: ScreeningRequest): Promise<ScreeningResult> {
  const { data } = await apiClient.post<ScreeningResult>("/screening/run", payload);
  return data;
}

export async function bulkScreening(
  payload: BulkScreeningRequest,
): Promise<BulkScreeningResponse> {
  const { data } = await apiClient.post<BulkScreeningResponse>("/screening/bulk", payload);
  return data;
}

export async function fetchScreeningResults(jobId: number): Promise<ScreeningResult[]> {
  const { data } = await apiClient.get<ScreeningResult[]>(`/screening/job/${jobId}`);
  return data;
}

export async function fetchCandidateScreening(
  jobId: number,
  resumeId: number,
): Promise<CandidateRankEntry> {
  const { data } = await apiClient.get<CandidateRankEntry>(
    `/screening/job/${jobId}/candidate/${resumeId}`,
  );
  return data;
}

export async function fetchJobRanking(
  jobId: number,
  options?: { minScore?: number; domain?: string; limit?: number },
): Promise<JobRanking> {
  const { data } = await apiClient.get<JobRanking>(`/screening/job/${jobId}/ranking`, {
    params: {
      min_score: options?.minScore,
      domain: options?.domain,
      limit: options?.limit,
    },
  });
  return data;
}
