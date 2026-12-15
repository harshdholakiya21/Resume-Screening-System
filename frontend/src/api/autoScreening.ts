import { apiClient } from "./client";
import type { AutoScreenResponse, ScreeningRoleOption } from "../types";

export async function fetchScreeningRoleOptions(
  limit = 80,
): Promise<ScreeningRoleOption[]> {
  const { data } = await apiClient.get<ScreeningRoleOption[]>("/screening/role-options", {
    params: { limit },
  });
  return data;
}

export async function activateScreeningRole(
  jobRoleId: number,
): Promise<{ job_id: number; created: boolean; label: string }> {
  const { data } = await apiClient.post<{ job_id: number; created: boolean; label: string }>(
    `/screening/role-options/${jobRoleId}/activate`,
  );
  return data;
}

export async function autoScreenResume(
  resumeId: number,
  limit = 8,
): Promise<AutoScreenResponse> {
  const { data } = await apiClient.post<AutoScreenResponse>(
    `/screening/auto-screen/${resumeId}`,
    null,
    { params: { limit } },
  );
  return data;
}
