import { apiClient } from "./client";
import type {
  ActivateTemplateResponse,
  ScreeningTemplateListResponse,
  ScreeningTemplatePreview,
  ScreeningTemplateStats,
} from "../types";

export async function fetchTemplateStats(): Promise<ScreeningTemplateStats> {
  const { data } = await apiClient.get<ScreeningTemplateStats>(
    "/screening-templates/stats",
  );
  return data;
}

export async function searchScreeningTemplates(options?: {
  q?: string;
  companyId?: number;
  employmentType?: string;
  domain?: string;
  skip?: number;
  limit?: number;
}): Promise<ScreeningTemplateListResponse> {
  const { data } = await apiClient.get<ScreeningTemplateListResponse>(
    "/screening-templates/roles",
    {
      params: {
        q: options?.q,
        company_id: options?.companyId,
        employment_type: options?.employmentType,
        domain: options?.domain,
        skip: options?.skip ?? 0,
        limit: options?.limit ?? 50,
      },
    },
  );
  return data;
}

export async function fetchScreeningTemplate(
  jobRoleId: number,
): Promise<ScreeningTemplatePreview> {
  const { data } = await apiClient.get<ScreeningTemplatePreview>(
    `/screening-templates/roles/${jobRoleId}`,
  );
  return data;
}

export async function activateScreeningTemplate(
  jobRoleId: number,
): Promise<ActivateTemplateResponse> {
  const { data } = await apiClient.post<ActivateTemplateResponse>(
    `/screening-templates/roles/${jobRoleId}/activate`,
  );
  return data;
}
