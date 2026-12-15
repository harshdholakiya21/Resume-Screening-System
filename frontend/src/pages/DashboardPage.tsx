import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Users,
  Target,
  Brain,
  TrendingUp,
  Building2,
  ScanSearch,
  FileUser,
  ArrowRight,
  Sparkles,
} from "lucide-react";
import { fetchHealth } from "@/api/health";
import { fetchIntelligenceDashboard } from "@/api/analytics";
import type { IntelligenceDashboard } from "@/api/analytics";
import { fetchTemplateStats } from "@/api/screeningTemplates";
import { fetchJobs } from "@/api/jobs";
import { fetchResumes } from "@/api/resumes";
import type { ScreeningTemplateStats, Job } from "@/types";
import { PageHeader } from "@/components/design/PageHeader";
import { KpiCard } from "@/components/design/KpiCard";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { twGradients } from "@/styles/tailwind-gradients";
import { Badge } from "@/components/ui/badge";
import { DomainBarChart } from "@/components/charts/DomainBarChart";
import { Skeleton } from "@/components/ui/skeleton";

export default function DashboardPage() {
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [templateStats, setTemplateStats] = useState<ScreeningTemplateStats | null>(null);
  const [intel, setIntel] = useState<IntelligenceDashboard | null>(null);
  const [resumeCount, setResumeCount] = useState(0);
  const [totalJobsCount, setTotalJobsCount] = useState(0);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [health, tpl, analytics, resumes, jobList] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchTemplateStats().catch(() => null),
          fetchIntelligenceDashboard().catch(() => null),
          fetchResumes().catch(() => []),
          fetchJobs(false).catch(() => []),
        ]);
        if (cancelled) return;
        setBackendOk(health?.status === "ok");
        setTemplateStats(tpl);
        setIntel(analytics);
        setResumeCount(resumes.length);
        setTotalJobsCount(jobList.length);
        setJobs(jobList.slice(0, 5));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const domainData =
    intel?.domain_distributions?.map((d) => ({
      name: d.domain,
      count: d.count,
    })) ?? [];

  const scoring = intel?.scoring_metrics ?? intel?.recruiter_scoring;
  const avgScore =
    scoring?.avg_match_score !== undefined && Number(scoring.avg_match_score) > 0
      ? `${Number(scoring.avg_match_score).toFixed(0)}%`
      : "—";

  return (
    <div className="space-y-8 pb-20 lg:pb-0">
      {/* Hero */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className={`relative overflow-hidden rounded-2xl border border-border/60 p-8 md:p-10 ${twGradients.surfaceBrandBr}`}
      >
        <div className="relative z-10 max-w-2xl">
          <Badge variant="ai" className="mb-4">
            <Sparkles className="mr-1 h-3 w-3" />
            AI Candidate Intelligence
          </Badge>
          <h1 className="text-3xl font-bold tracking-tight md:text-4xl">
            Screen smarter with{" "}
            <span className={twGradients.textBrand}>
              semantic matching
            </span>
          </h1>
          <p className="mt-4 text-muted-foreground md:text-lg">
            Index resumes, pick screening roles from 2,000+ company templates, rank candidates
            with ontology-powered fit scores and skill gap analytics.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Button variant="gradient" asChild>
              <Link to="/resumes">
                Index candidate <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/screening">Run screening</Link>
            </Button>
          </div>
        </div>
        <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-violet-500/20 blur-3xl" />
      </motion.section>

      <PageHeader
        title="Recruiter overview"
        description="Live platform metrics and intelligence signals"
      />

      {/* KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {loading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-32 rounded-xl" />
          ))
        ) : (
          <>
            <KpiCard
              label="Candidates indexed"
              value={resumeCount}
              icon={Users}
              delay={0}
            />
            <KpiCard
              label="Role templates"
              value={templateStats?.job_roles.toLocaleString() ?? "—"}
              sub={`${templateStats?.companies.toLocaleString() ?? "—"} companies`}
              icon={Building2}
              delay={1}
            />
            <KpiCard
              label="Active screening roles"
              value={totalJobsCount}
              icon={Target}
              delay={2}
            />
            <KpiCard
              label="Avg match score"
              value={avgScore}
              sub="Across screenings"
              icon={TrendingUp}
              delay={3}
            />
          </>
        )}
      </div>

      {/* Workflow + charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="text-base">Recruiter workflow</CardTitle>
            <CardDescription>End-to-end AI screening pipeline</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { step: "1", label: "Index resumes", to: "/resumes", icon: FileUser },
              { step: "2", label: "Select screening role", to: "/jobs", icon: Target },
              { step: "3", label: "AI semantic match", to: "/screening", icon: Brain },
              { step: "4", label: "Rank & shortlist", to: "/screening", icon: ScanSearch },
            ].map((item) => (
              <Link
                key={item.step}
                to={item.to}
                className="flex items-center gap-3 rounded-lg border border-border/60 p-3 transition-colors hover:bg-muted/50"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 text-sm font-bold text-primary">
                  {item.step}
                </span>
                <item.icon className="h-4 w-4 text-muted-foreground" />
                <span className="flex-1 text-sm font-medium">{item.label}</span>
                <ArrowRight className="h-4 w-4 text-muted-foreground" />
              </Link>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Domain distribution</CardTitle>
            <CardDescription>Candidate pool by detected domain</CardDescription>
          </CardHeader>
          <CardContent>
            {domainData.length > 0 ? (
              <DomainBarChart data={domainData} />
            ) : (
              <p className="py-12 text-center text-sm text-muted-foreground">
                Upload resumes to populate domain analytics
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent roles + system */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent screening roles</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {jobs.length === 0 ? (
              <p className="text-sm text-muted-foreground">No active roles yet</p>
            ) : (
              jobs.map((j) => (
                <Link
                  key={j.id}
                  to={`/screening?job=${j.id}`}
                  className="flex items-center justify-between rounded-lg px-3 py-2 hover:bg-muted/50"
                >
                  <span className="truncate text-sm font-medium">{j.title}</span>
                  <Badge variant="secondary">{j.required_skills.length} skills</Badge>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Intelligence engine</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex justify-between">
              <span className="text-muted-foreground">API status</span>
              <Badge variant={backendOk ? "success" : "destructive"}>
                {backendOk ? "Online" : "Offline"}
              </Badge>
            </div>
            {intel?.ontology_usage && (
              <>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Skills mapped</span>
                  <span className="font-medium tabular-nums">
                    {String(intel.ontology_usage.canonical_mapped ?? "—")}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Inferred skills</span>
                  <span className="font-medium tabular-nums">
                    {String(intel.ontology_usage.inferred_skills ?? "—")}
                  </span>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
