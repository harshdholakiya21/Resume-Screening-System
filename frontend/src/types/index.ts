/** Types aligned with Resume Intelligence Engine v2 API schemas */

export interface PersonalInfo {
  full_name?: string;
  email?: string;
  phone?: string;
  linkedin?: string;
  github?: string;
  portfolio?: string;
  location?: string;
  headline?: string;
  confidence?: number;
}

export interface EducationRecord {
  degree?: string;
  specialization?: string;
  college?: string;
  university?: string;
  cgpa?: string;
  graduation_year?: string;
  raw?: string;
  confidence?: number;
}

export interface ExperienceRecord {
  company_name?: string;
  role?: string;
  duration?: string;
  responsibilities?: string[];
  technologies?: string[];
  raw?: string;
  confidence?: number;
}

export interface ProjectRecord {
  project_name?: string;
  duration?: string;
  description?: string;
  technologies?: string[];
  github_link?: string;
  live_link?: string;
  raw?: string;
  confidence?: number;
}

export interface CertificationRecord {
  title?: string;
  issuer?: string;
  issue_date?: string;
  related_skills?: string[];
  raw?: string;
  confidence?: number;
}

export interface AchievementRecord {
  title?: string;
  category?: string;
  description?: string;
  raw?: string;
  confidence?: number;
}

export interface CodingProfile {
  platform: string;
  url: string;
  confidence?: number;
}

export interface CategorizedSkills {
  programming_languages?: string[];
  frontend?: string[];
  backend?: string[];
  databases?: string[];
  cloud?: string[];
  devops?: string[];
  ai_ml?: string[];
  tools?: string[];
  cybersecurity?: string[];
  methodologies?: string[];
  engineering?: string[];
  soft_skills?: string[];
}

export interface ExtractionMeta {
  engine_version?: string;
  spacy_enabled?: boolean;
  overall_confidence?: number;
  skills_confidence?: number;
  experience_confidence?: number;
  education_confidence?: number;
  projects_confidence?: number;
  section_coverage?: Record<string, boolean>;
  ontology_enabled?: boolean;
  ontology_confidence?: number;
  canonical_skill_count?: number;
  inferred_skill_count?: number;
}

export interface OntologyMatch {
  canonical_name: string;
  matched_alias?: string;
  confidence?: number;
  source?: string;
  implied_from?: string | null;
  category?: string | null;
}

export interface ReconstructionQuality {
  email_valid?: boolean;
  email_repaired?: boolean;
  urls_reconstructed?: string[];
  cid_artifacts_removed?: number;
  separator_lines_removed?: number;
  label_lines_expanded?: number;
  reconstruction_confidence?: number;
}

export interface PreprocessingAudit {
  chars_before?: number;
  chars_after?: number;
  text_preview_before?: string;
  text_preview_after?: string;
  domain_primary?: string;
  domain_confidence?: number;
  domain_scores?: Record<string, number>;
  repaired_email?: string | null;
  normalization_changes?: string[];
  rejected_tokens?: string[];
  quality?: ReconstructionQuality;
}

export interface DocumentSegment {
  key: string;
  confidence?: number;
  start_line?: number;
  end_line?: number;
  boundary_reason?: string;
  char_count?: number;
}

export interface OwnershipDecision {
  skill: string;
  kept_category: string;
  removed_from?: string[];
  reason?: string;
}

export interface DocumentStructureAudit {
  domain_primary?: string;
  segments?: DocumentSegment[];
  section_confidence?: Record<string, number>;
  rejected_section_candidates?: string[];
  ownership_decisions?: OwnershipDecision[];
  layout_hints?: Record<string, unknown>;
  contact?: Record<string, string | undefined>;
  header_lines?: number;
}

export interface OntologyIntelligence {
  ontology_version?: string;
  canonical_skill_count?: number;
  inferred_skill_count?: number;
  direct_matches?: OntologyMatch[];
  inferred_matches?: OntologyMatch[];
  rejected_tokens?: string[];
  normalization_log?: string[];
  /** Skills blocked by domain-aware inference guard (e.g. frontend on aerospace) */
  suppressed_inferences?: string[];
  preprocessing?: PreprocessingAudit;
  document_structure?: DocumentStructureAudit;
}

export interface ExtractedResumeDetails {
  personal_info?: PersonalInfo;
  education?: EducationRecord[];
  experience?: ExperienceRecord[];
  projects?: ProjectRecord[];
  skills?: CategorizedSkills;
  certifications?: CertificationRecord[];
  achievements?: AchievementRecord[];
  coding_profiles?: CodingProfile[];
  soft_skills?: string[];
  domains?: string[];
  summary?: string;
  extraction_meta?: ExtractionMeta;
  ontology_intelligence?: OntologyIntelligence;
  // Legacy flat fields
  full_name?: string;
  email?: string;
  phone?: string;
  linkedin_url?: string;
  github_url?: string;
  portfolio_url?: string;
  location?: string;
  headline?: string;
  skills_flat?: string[];
}

export interface Resume {
  id: number;
  candidate_name?: string;
  email?: string;
  phone?: string;
  original_filename: string;
  file_type: string;
  file_path: string;
  page_count?: number;
  status: string;
  extracted_skills: string[];
  extracted_details?: ExtractedResumeDetails;
  uploaded_at: string;
  created_at: string;
}

export interface AutoScreenMatch {
  rank: number;
  job_role_id: number;
  job_id: number;
  company_name: string;
  role_title: string;
  employment_type?: string;
  employment_type_label?: string;
  location?: string;
  match_score: number;
  skill_coverage: number;
  direct_matches?: number;
  inferred_matches?: number;
  required_skills?: string[];
  matched_skills: string[];
  missing_skills: string[];
  domain_alignment: number;
  role_fit_score?: number;
  project_alignment_score?: number;
  score_components?: Record<string, number>;
  match_tier?: "strong" | "good" | "moderate" | "weak" | string;
  shortlisted: boolean;
  domain_routing?: Record<string, unknown>;
  job_primary_domain?: string;
  job_role_family?: string;
}

export interface DomainRoutingAudit {
  candidate_context: {
    primary_family: string;
    primary_label?: string;
    primary_confidence?: number;
    secondary_family?: string;
    compatible_families?: string[];
    rejected_families?: string[];
    specialty_skill_hits?: string[];
    domain_scores?: { family: string; label: string; confidence: number }[];
  };
  roles_considered: number;
  roles_gated_out: number;
  compatible_role_families: string[];
  rejected_role_families: string[];
  gated_samples?: {
    company_name: string;
    role_title: string;
    role_family?: string;
    job_domain?: string;
    reason: string;
  }[];
}

export interface AutoScreenResponse {
  resume_id: number;
  screened_roles: number;
  matches: AutoScreenMatch[];
  domain_routing_audit?: DomainRoutingAudit;
  processing_ms?: number;
}

export interface ScreeningRoleOption {
  job_id: number;
  job_role_id?: number;
  label: string;
  company_name?: string;
  role_title: string;
  required_skills_count: number;
  from_dataset: boolean;
}

export interface ResumeUploadResponse {
  resume_id: number;
  filename: string;
  text_preview: string;
  pages: number;
  status: string;
  extracted_details: ExtractedResumeDetails;
  auto_screen_matches?: AutoScreenMatch[];
  auto_screen_ms?: number;
  domain_routing_audit?: DomainRoutingAudit;
}

export interface Job {
  id: number;
  title: string;
  description?: string;
  required_skills: string[];
  preferred_skills: string[];
  optional_skills: string[];
  domains: string[];
  responsibilities: string[];
  education_requirements: string[];
  certification_requirements: string[];
  min_experience_years?: number;
  domain_profile: string;
  jd_parsed?: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  candidate_count?: number;
  top_score?: number;
}

export interface JobCreate {
  title: string;
  description?: string;
  required_skills: string[];
  preferred_skills: string[];
  optional_skills: string[];
  domains: string[];
  responsibilities: string[];
  education_requirements: string[];
  certification_requirements: string[];
  min_experience_years?: number;
  domain_profile: string;
  jd_raw_text?: string;
}

export interface JobUpdate extends Partial<JobCreate> {
  is_active?: boolean;
}

export interface JobIntelligence {
  required_skills: string[];
  preferred_skills: string[];
  optional_skills: string[];
  domains: string[];
  responsibilities: string[];
  education_requirements: string[];
  certification_requirements: string[];
  min_experience_years?: number;
  domain_profile: string;
  ontology_version: string;
}

export interface ScoreBreakdown {
  required_skills?: number;
  preferred_skills?: number;
  inferred_capabilities?: number;
  experience?: number;
  education?: number;
  certifications?: number;
  domain_alignment?: number;
  role_fit?: number;
  project_alignment?: number;
  overall?: number;
}

export interface CandidateRankEntry {
  rank: number;
  resume_id: number;
  candidate_name?: string;
  email?: string;
  match_score: number;
  skill_coverage: number;
  experience_score: number;
  domain_alignment: number;
  matched_skills: string[];
  missing_skills: string[];
  inferred_strengths: string[];
  recommendations: string[];
  score_breakdown: ScoreBreakdown;
  screening_id?: number;
  screened_at?: string;
  shortlisted: boolean;
  ai_summary?: string;
}

export interface JobRanking {
  job_id: number;
  job_title: string;
  total_candidates: number;
  shortlisted_count: number;
  shortlist_threshold: number;
  candidates: CandidateRankEntry[];
}

export interface BulkScreeningRequest {
  job_id: number;
  resume_ids: number[];
  domain_profile?: string;
}

export interface BulkScreeningResponse {
  job_id: number;
  screened: number;
  failed: number;
  results: ScreeningResult[];
  errors: string[];
}

export interface AnalyticsStats {
  total_resumes: number;
  total_jobs: number;
  total_screenings: number;
  top_skills: Array<{ canonical_name: string; count: number }>;
  domain_distribution: Array<{ domain: string; count: number }>;
  avg_match_score?: number;
}

export interface ScreeningRequest {
  resume_id: number;
  job_id: number;
  domain_profile?: string;
}

export interface Company {
  id: number;
  name: string;
  normalized_name: string;
  created_at: string;
  updated_at: string;
}

export interface CompanyListResponse {
  total: number;
  skip: number;
  limit: number;
  items: Company[];
}

export interface ScreeningTemplatePreview {
  job_role_id: number;
  company_id: number;
  company_name: string;
  title: string;
  employment_type: string;
  employment_type_label?: string;
  source_sheet: string;
  location?: string;
  experience?: string;
  required_skills: string[];
  normalized_skills: string[];
  domain_profile: string;
  domains: string[];
  ontology_version: string;
  job_link?: string;
  posted_date?: string;
}

export interface ScreeningTemplateListResponse {
  total: number;
  skip: number;
  limit: number;
  items: ScreeningTemplatePreview[];
}

export interface ScreeningTemplateStats {
  companies: number;
  job_roles: number;
  active_job_roles: number;
  employment_types: string[];
}

export interface ActivateTemplateResponse {
  job: Job;
  created: boolean;
  template: ScreeningTemplatePreview;
}

export interface ScreeningTemplateMeta {
  job_role_id: number;
  company_id: number;
  company_name: string;
  employment_type: string;
  source_sheet: string;
}

export interface ScreeningResult {
  id: number;
  resume_id: number;
  job_id: number;
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  ai_summary?: string;
  skill_breakdown: Record<string, number>;
  created_at: string;
}
