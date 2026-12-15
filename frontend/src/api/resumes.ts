/**
 * Resume API — POST /api/v1/resumes/upload
 */
import { apiClient } from "./client";
import type { Resume, ResumeUploadResponse } from "../types";

export async function fetchResumes(): Promise<Resume[]> {
  const { data } = await apiClient.get<Resume[]>("/resumes");
  return data;
}

export async function deleteResume(id: number): Promise<void> {
  await apiClient.delete(`/resumes/${id}`);
}

export async function uploadResume(
  file: File,
  candidateName?: string,
  email?: string
): Promise<ResumeUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (candidateName?.trim()) formData.append("candidate_name", candidateName.trim());
  if (email?.trim()) formData.append("email", email.trim());

  const { data } = await apiClient.post<ResumeUploadResponse>(
    "/resumes/upload",
    formData,
    {
      headers: { "Content-Type": "multipart/form-data" },
    }
  );
  return data;
}
