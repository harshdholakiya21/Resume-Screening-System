import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScoreRing } from "@/components/design/ScoreRing";
import { SkillRadarChart } from "@/components/charts/SkillRadarChart";
import type { CandidateRankEntry } from "@/types";

interface Props {
  candidate: CandidateRankEntry | null;
  jobTitle: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MatchReportDialog({ candidate, jobTitle, open, onOpenChange }: Props) {
  if (!candidate) return null;

  const bd = candidate.score_breakdown;
  const radarData = [
    { skill: "Required", value: bd.required_skills ?? 0 },
    { skill: "Role fit", value: bd.role_fit ?? 0 },
    { skill: "Projects", value: bd.project_alignment ?? 0 },
    { skill: "Experience", value: bd.experience ?? candidate.experience_score },
    { skill: "Domain", value: bd.domain_alignment ?? candidate.domain_alignment },
    { skill: "Inferred", value: bd.inferred_capabilities ?? 0 },
  ].filter((d) => d.value > 0);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="pr-8">
            {candidate.candidate_name || `Resume #${candidate.resume_id}`}
          </DialogTitle>
          <p className="text-sm text-muted-foreground">Screening fit: {jobTitle}</p>
        </DialogHeader>

        <div className="flex flex-wrap items-center gap-6">
          <ScoreRing score={candidate.match_score} size={96} label="Overall" />
          <div className="min-w-0 flex-1 space-y-2">
            <div className="flex flex-wrap gap-2">
              <Badge variant={candidate.shortlisted ? "success" : "secondary"}>
                {candidate.shortlisted ? "Shortlisted" : "Below threshold"}
              </Badge>
              <Badge variant="ai">Skill coverage {Math.round(candidate.skill_coverage)}%</Badge>
            </div>
            {candidate.ai_summary && (
              <p className="text-sm leading-relaxed text-muted-foreground">{candidate.ai_summary}</p>
            )}
          </div>
        </div>

        <Tabs defaultValue="skills">
          <TabsList>
            <TabsTrigger value="skills">Skills</TabsTrigger>
            <TabsTrigger value="radar">Fit chart</TabsTrigger>
            <TabsTrigger value="recs">Insights</TabsTrigger>
          </TabsList>

          <TabsContent value="skills" className="space-y-4">
            <SkillGroup title="Matched" skills={candidate.matched_skills} variant="success" />
            <SkillGroup title="Missing" skills={candidate.missing_skills} variant="destructive" />
            <SkillGroup
              title="AI-inferred"
              skills={candidate.inferred_strengths}
              variant="ai"
            />
          </TabsContent>

          <TabsContent value="radar">
            <SkillRadarChart data={radarData} />
          </TabsContent>

          <TabsContent value="recs">
            <ul className="space-y-2 text-sm text-muted-foreground">
              {candidate.recommendations.length === 0 ? (
                <li>No recommendations</li>
              ) : (
                candidate.recommendations.map((r, i) => (
                  <li key={i} className="rounded-lg border border-border/60 bg-muted/30 px-3 py-2">
                    {r}
                  </li>
                ))
              )}
            </ul>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

function SkillGroup({
  title,
  skills,
  variant,
}: {
  title: string;
  skills: string[];
  variant: "success" | "destructive" | "ai";
}) {
  if (!skills.length) return null;
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title} ({skills.length})
      </p>
      <div className="flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <Badge
            key={s}
            variant={variant === "ai" ? "ai" : variant === "success" ? "success" : "destructive"}
          >
            {s}
          </Badge>
        ))}
      </div>
    </div>
  );
}
