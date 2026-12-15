import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { Building2, MapPin, Sparkles, ArrowRight, Briefcase } from "lucide-react";
import type { AutoScreenMatch } from "@/types";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreRing } from "@/components/design/ScoreRing";
import { MatchScoreBreakdown } from "@/components/candidate/MatchScoreBreakdown";
import {
  tierBadgeClass,
  formatEmploymentType,
  formatPercent,
  formatStatLine,
} from "@/components/candidate/matchDisplayUtils";
import { cn } from "@/lib/utils";
import { twGradients } from "@/styles/tailwind-gradients";

interface Props {
  matches: AutoScreenMatch[];
  processingMs?: number;
  resumeId: number;
}

/**
 * Primary AI deliverable on the Candidates page — differentiated scores per company role.
 */
export function AutoScreenMatchesPanel({ matches, processingMs, resumeId }: Props) {
  if (!matches.length) {
    return (
      <Card className="border-dashed border-amber-500/40 bg-amber-500/5">
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          No automatic matches yet — ensure skills were extracted from the resume.
        </CardContent>
      </Card>
    );
  }

  const top = matches[0];
  const scoreSpread =
    matches.length > 1
      ? Math.max(...matches.map((m) => m.match_score)) -
        Math.min(...matches.map((m) => m.match_score))
      : 0;

  return (
    <div className="space-y-6">
      <Card className={cn("border-primary/30", twGradients.surfaceBrandBrSoft)}>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            <CardTitle>AI screening — best company fit</CardTitle>
          </div>
          <CardDescription>
            Ranked by skills, role title, projects &amp; experience vs {matches.length} dataset roles
            {processingMs != null && ` · ${(processingMs / 1000).toFixed(1)}s`}
            {scoreSpread > 0.5 && ` · ${scoreSpread.toFixed(1)} pt spread`}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-6 lg:flex-row">
            <ScoreRing score={top.match_score} size={100} label="Match score" />
            <div className="min-w-0 flex-1 space-y-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-primary">
                  {top.company_name}
                </p>
                <h3 className="text-xl font-bold">{top.role_title}</h3>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  {top.location && (
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3 w-3" />
                      {top.location}
                    </span>
                  )}
                  {top.employment_type && (
                    <span className="inline-flex items-center gap-1">
                      <Briefcase className="h-3 w-3" />
                      {formatEmploymentType(top)}
                    </span>
                  )}
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {top.shortlisted && <Badge variant="success">Shortlisted</Badge>}
                {top.match_tier && (
                  <Badge className={cn("capitalize", tierBadgeClass(top.match_tier))}>
                    {top.match_tier} fit
                  </Badge>
                )}
                <Badge variant="secondary">
                  {top.direct_matches ?? 0} direct · {top.inferred_matches ?? 0} inferred
                </Badge>
                <Badge variant="ai">{formatPercent(top.skill_coverage, 0)} coverage</Badge>
              </div>
              {top.required_skills && top.required_skills.length > 0 && (
                <div>
                  <p className="mb-1 text-[10px] font-medium uppercase text-muted-foreground">
                    Role requires
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {top.required_skills.map((s) => (
                      <Badge key={s} variant="outline" className="text-[10px]">
                        {s}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
              <Button variant="gradient" className="mt-1" asChild>
                <Link to={`/screening?job=${top.job_id}&resume=${resumeId}`}>
                  Full screening report <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </div>
            <div className="w-full shrink-0 lg:w-72 xl:w-80">
              <p className="mb-2 text-xs font-semibold text-foreground">Match analytics</p>
              <MatchScoreBreakdown match={top} />
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Ranked matches (company + role)</CardTitle>
            <CardDescription>Domain-first routing, then skills &amp; role fit</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {matches.map((m, i) => (
              <motion.div
                key={`${m.job_role_id}-${m.rank}`}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.04 }}
                className="rounded-lg border border-border/60 p-3 transition-colors hover:bg-muted/40"
              >
                <div className="flex items-start gap-3">
                  <span className="w-7 shrink-0 text-center text-sm font-bold text-muted-foreground">
                    {m.rank === 1 ? "🥇" : m.rank === 2 ? "🥈" : m.rank === 3 ? "🥉" : m.rank}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-1 text-xs font-semibold text-primary">
                      <Building2 className="h-3 w-3 shrink-0" />
                      {m.company_name}
                    </p>
                    <p className="font-medium leading-snug">{m.role_title}</p>
                    {(m.job_primary_domain || m.job_role_family) && (
                      <p className="mt-0.5 text-[10px] text-muted-foreground">
                        {m.job_primary_domain?.replace(/_/g, " ")}
                        {m.job_role_family ? ` · ${m.job_role_family.replace(/_/g, " ")}` : ""}
                      </p>
                    )}
                    <p className="mt-1 text-[10px] text-muted-foreground">
                      {[
                        formatStatLine(m.skill_coverage, "skills"),
                        formatStatLine(m.role_fit_score, "role"),
                        formatStatLine(m.project_alignment_score, "projects"),
                      ]
                        .filter(Boolean)
                        .join(" · ") || "—"}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <ScoreRing score={m.match_score} size={52} />
                    {m.match_tier && (
                      <span
                        className={cn(
                          "mt-1 inline-block rounded px-1.5 py-0.5 text-[9px] font-semibold capitalize",
                          tierBadgeClass(m.match_tier),
                        )}
                      >
                        {m.match_tier}
                      </span>
                    )}
                  </div>
                </div>
              </motion.div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Matched vs missing — #{top.rank}</CardTitle>
            <CardDescription>
              {top.company_name} · {top.role_title}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="mb-1.5 text-[10px] font-medium uppercase text-emerald-600 dark:text-emerald-400">
                Matched
              </p>
              <div className="flex flex-wrap gap-1.5">
                {(top.matched_skills ?? []).slice(0, 12).map((s) => (
                  <Badge key={s} variant="success" className="text-[10px]">
                    {s}
                  </Badge>
                ))}
              </div>
            </div>
            {(top.missing_skills?.length ?? 0) > 0 && (
              <div>
                <p className="mb-1.5 text-[10px] font-medium uppercase text-amber-600 dark:text-amber-400">
                  Gaps for this role
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {(top.missing_skills ?? []).slice(0, 10).map((s) => (
                    <Badge key={s} variant="outline" className="text-[10px]">
                      {s}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
