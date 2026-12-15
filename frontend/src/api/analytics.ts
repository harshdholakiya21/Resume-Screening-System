import { apiClient } from "./client";
import type { AnalyticsStats } from "../types";

export interface IntelligenceDashboard {
  skill_frequencies: Array<{ canonical_name: string; count: number }>;
  domain_distributions: Array<{ domain: string; count: number }>;
  top_inferred_skills: Array<{ skill: string; count: number }>;
  ontology_usage: Record<string, number | string>;
  scoring_metrics?: Record<string, number | string>;
  recruiter_scoring?: Record<string, number | string>;
}

export async function fetchAnalyticsStats(): Promise<AnalyticsStats> {
  // /analytics/stats returns { companies, job_roles, skill_trends, jobs, resumes, ... }
  const { data } = await apiClient.get<{
    resumes: number;
    jobs: number;
    companies?: number;
  }>("/analytics/stats");
  return {
    total_resumes: data.resumes ?? 0,
    total_jobs: data.jobs ?? 0,
    total_screenings: 0,
    top_skills: [],
    domain_distribution: [],
  };
}

export async function fetchIntelligenceDashboard(): Promise<IntelligenceDashboard> {
  const { data } = await apiClient.get<IntelligenceDashboard>("/analytics/intelligence");
  return data;
}
