import { apiClient } from "./client";
import type { Job, JobCreate, JobUpdate, JobIntelligence } from "../types";

export async function fetchJobs(activeOnly = true): Promise<Job[]> {
  const { data } = await apiClient.get<Job[]>("/jobs", {
    params: { active_only: activeOnly },
  });
  return data;
}

export async function fetchJob(id: number): Promise<Job> {
  const { data } = await apiClient.get<Job>(`/jobs/${id}`);
  return data;
}

export async function createJob(payload: JobCreate): Promise<Job> {
  const { data } = await apiClient.post<Job>("/jobs", payload);
  return data;
}

export async function updateJob(id: number, payload: JobUpdate): Promise<Job> {
  const { data } = await apiClient.patch<Job>(`/jobs/${id}`, payload);
  return data;
}

export async function deleteJob(id: number): Promise<void> {
  await apiClient.delete(`/jobs/${id}`);
}

/** AI JD parser — returns structured intelligence WITHOUT persisting. */
export async function parseJobDescription(jdText: string): Promise<JobIntelligence> {
  const { data } = await apiClient.post<JobIntelligence>("/jobs/parse-jd", {
    jd_text: jdText,
  });
  return data;
}

/** Parse JD and apply intelligence to an existing job (persists). */
export async function applyJdToJob(jobId: number, jdText: string): Promise<Job> {
  const { data } = await apiClient.post<Job>(`/jobs/${jobId}/parse-jd`, {
    jd_text: jdText,
  });
  return data;
}
