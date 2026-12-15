import { Link } from "react-router-dom";
import { Sparkles, FileUser, ArrowLeft } from "lucide-react";
import type { CandidateRankEntry } from "@/types";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreRing } from "@/components/design/ScoreRing";
import { MatchScoreBreakdown } from "@/components/candidate/MatchScoreBreakdown";
import { cn } from "@/lib/utils";
import type { AutoScreenMatch } from "@/types";

interface Props {
  candidate: CandidateRankEntry;
  jobTitle: string;
  companyName?: string;
  loading?: boolean;
  onOpenFullDialog?: () => void;
}

/**
 * Deep-link target from Candidates — shows the full role-specific report
 * (not just the multi-candidate leaderboard).
 */
export function CandidateFocusPanel({
  candidate,
  jobTitle,
  companyName,
  loading,
  onOpenFullDialog,
}: Props) {
  const name = candidate.candidate_name || `Resume #${candidate.resume_id}`;
  const components = candidate.score_breakdown as Record<string, number>;

  return (
    <Card className="border-2 border-primary/40 shadow-lg shadow-primary/10">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Badge variant="ai" className="mb-2">
              <Sparkles className="mr-1 h-3 w-3" />
              Full screening report
            </Badge>
            <CardTitle className="text-xl">{name}</CardTitle>
            <CardDescription className="mt-1">
              {companyName && <span className="font-medium text-primary">{companyName} · </span>}
              {jobTitle}
            </CardDescription>
          </div>
          <Button variant="outline" size="sm" asChild>
            <Link to="/resumes">
              <ArrowLeft className="mr-1 h-4 w-4" />
              Back to Candidates
            </Link>
          </Button>
        </div>
      </CardHeader>
      <CardContent className={cn(loading && "opacity-60 pointer-events-none")}>
        <div className="flex flex-col gap-6 lg:flex-row">
          <ScoreRing score={candidate.match_score} size={108} label="Role match" />
          <div className="flex-1 space-y-3">
            <div className="flex flex-wrap gap-2">
              {candidate.shortlisted ? (
                <Badge variant="success">Shortlisted</Badge>
              ) : (
                <Badge variant="secondary">Below shortlist threshold</Badge>
              )}
              <Badge variant="outline">{Math.round(candidate.skill_coverage)}% skill coverage</Badge>
            </div>
            {candidate.ai_summary && (
              <div className="rounded-lg border border-border/60 bg-muted/30 px-4 py-3 text-sm leading-relaxed">
                <p className="mb-1 text-[10px] font-semibold uppercase text-muted-foreground">
                  AI recruiter summary (from your DB + matcher — not generic ChatGPT)
                </p>
                {candidate.ai_summary}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Button variant="gradient" size="sm" onClick={onOpenFullDialog}>
                Detailed report
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link to={`/resumes`}>
                  <FileUser className="mr-1 h-4 w-4" />
                  Candidate profile
                </Link>
              </Button>
            </div>
          </div>
          <div className="w-full lg:max-w-xs">
            <MatchScoreBreakdown
              components={components}
              match={
                {
                  match_score: candidate.match_score,
                  skill_coverage: candidate.skill_coverage,
                  role_fit_score: components.role_fit,
                  project_alignment_score: components.project_alignment,
                  score_components: components,
                } as AutoScreenMatch
              }
            />
          </div>
        </div>
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <SkillBlock title="Matched skills" skills={candidate.matched_skills} variant="success" />
          <SkillBlock title="Gaps for this role" skills={candidate.missing_skills} variant="outline" />
        </div>
      </CardContent>
    </Card>
  );
}

function SkillBlock({
  title,
  skills,
  variant,
}: {
  title: string;
  skills: string[];
  variant: "success" | "outline";
}) {
  if (!skills.length) return null;
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">{title}</p>
      <div className="flex flex-wrap gap-1.5">
        {skills.slice(0, 14).map((s) => (
          <Badge key={s} variant={variant} className="text-[10px]">
            {s}
          </Badge>
        ))}
      </div>
    </div>
  );
}
