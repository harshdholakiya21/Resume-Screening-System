import { PageHeader } from "@/components/design/PageHeader";
import { WorkflowGuide } from "@/components/design/WorkflowGuide";
import { AiStatusBadge } from "@/components/design/AiStatusBadge";
import ResumeUploadZone from "@/components/resume/ResumeUploadZone";

export default function ResumesPage() {
  return (
    <div className="pb-20 lg:pb-0">
      <PageHeader
        badge="Resume Intelligence"
        title="Index candidates"
        description="Upload a resume — AI extracts intelligence and automatically screens against 2,000+ company roles. Use “Full screening report” to open the deep role-specific view in AI Screening."
        action={<AiStatusBadge />}
      />
      <WorkflowGuide />
      <ResumeUploadZone />
    </div>
  );
}
