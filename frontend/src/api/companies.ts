import { apiClient } from "./client";
import type { CompanyListResponse } from "../types";

export async function fetchCompanies(options?: {
  q?: string;
  skip?: number;
  limit?: number;
}): Promise<CompanyListResponse> {
  const { data } = await apiClient.get<CompanyListResponse>("/companies", {
    params: {
      q: options?.q,
      skip: options?.skip ?? 0,
      limit: options?.limit ?? 100,
    },
  });
  return data;
}
