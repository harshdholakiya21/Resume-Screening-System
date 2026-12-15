import { useEffect, useState, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ScanSearch, Users } from "lucide-react";
import type { Resume, CandidateRankEntry, JobRanking } from "@/types";
import { fetchResumes } from "@/api/resumes";
import { bulkScreening, fetchJobRanking, fetchCandidateScreening } from "@/api/screening";
import {
  fetchScreeningRoleOptions,
  activateScreeningRole,
} from "@/api/autoScreening";
import type { ScreeningRoleOption } from "@/types";
import { PageHeader } from "@/components/design/PageHeader";
import { ScoreRing } from "@/components/design/ScoreRing";
import { MatchReportDialog } from "@/components/screening/MatchReportDialog";
import { CandidateFocusPanel } from "@/components/screening/CandidateFocusPanel";
import { AiStatusBadge } from "@/components/design/AiStatusBadge";
import { CandidateComparePanel } from "@/components/screening/CandidateComparePanel";
import { SkillGapChart } from "@/components/charts/SkillGapChart";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export function ScreeningPage() {
  const [searchParams] = useSearchParams();
  const [roleOptions, setRoleOptions] = useState<ScreeningRoleOption[]>([]);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [selectedOptionKey, setSelectedOptionKey] = useState<string>("");
  const [activatingRole, setActivatingRole] = useState(false);
  const [ranking, setRanking] = useState<JobRanking | null>(null);
  const [reportCandidate, setReportCandidate] = useState<CandidateRankEntry | null>(null);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [selectedResumeIds, setSelectedResumeIds] = useState<Set<number>>(new Set());
  const [minScore, setMinScore] = useState(0);
  const [loading, setLoading] = useState(false);
  const [screening, setScreening] = useState(false);
  const [focusCandidate, setFocusCandidate] = useState<CandidateRankEntry | null>(null);
  const [focusLoading, setFocusLoading] = useState(false);
  const focusResumeId = (() => {
    const p = searchParams.get("resume");
    if (!p) return null;
    const id = Number(p);
    return Number.isNaN(id) || id <= 0 ? null : id;
  })();

  const loadRanking = useCallback(async (jobId: number) => {
    setLoading(true);
    try {
      setRanking(await fetchJobRanking(jobId, { minScore, limit: 100 }));
    } catch {
      setRanking(null);
    } finally {
      setLoading(false);
    }
  }, [minScore]);

  useEffect(() => {
    Promise.all([fetchScreeningRoleOptions(100), fetchResumes()]).then(([opts, r]) => {
      setRoleOptions(opts);
      setResumes(r);
    });
  }, []);

  const resolveAndSelectRole = async (optionKey: string) => {
    const opt = roleOptions.find(
      (o) => `${o.job_id}-${o.job_role_id ?? 0}` === optionKey,
    );
    if (!opt) return;
    setSelectedOptionKey(optionKey);
    if (opt.job_id > 0) {
      setSelectedJobId(opt.job_id);
      return;
    }
    if (opt.job_role_id) {
      setActivatingRole(true);
      try {
        const res = await activateScreeningRole(opt.job_role_id);
        setSelectedJobId(res.job_id);
        const refreshed = await fetchScreeningRoleOptions(100);
        setRoleOptions(refreshed);
        setSelectedOptionKey(`${res.job_id}-${opt.job_role_id}`);
      } finally {
        setActivatingRole(false);
      }
    }
  };

  useEffect(() => {
    const jobParam = searchParams.get("job");
    if (!jobParam || roleOptions.length === 0) return;
    const id = Number(jobParam);
    if (Number.isNaN(id) || id <= 0) return;
    const opt = roleOptions.find((o) => o.job_id === id);
    setSelectedJobId(id);
    if (opt) {
      setSelectedOptionKey(`${opt.job_id}-${opt.job_role_id ?? 0}`);
    }
  }, [searchParams, roleOptions]);

  useEffect(() => {
    if (selectedJobId) loadRanking(selectedJobId);
  }, [selectedJobId, loadRanking]);

  /** Deep link from Candidates: /screening?job=5&resume=29 */
  useEffect(() => {
    if (!selectedJobId || !focusResumeId) {
      setFocusCandidate(null);
      return;
    }

    let cancelled = false;
    (async () => {
      setFocusLoading(true);
      try {
        const entry = await fetchCandidateScreening(selectedJobId, focusResumeId);
        if (cancelled) return;
        setFocusCandidate(entry);
        setReportCandidate(entry);
        setRanking(await fetchJobRanking(selectedJobId, { minScore, limit: 100 }));
      } catch {
        if (!cancelled) setFocusCandidate(null);
      } finally {
        if (!cancelled) setFocusLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [selectedJobId, focusResumeId, minScore]);

  const selectedOption = roleOptions.find(
    (o) => `${o.job_id}-${o.job_role_id ?? 0}` === selectedOptionKey,
  );

  const handleBulk = async (all: boolean) => {
    if (!selectedJobId) return;
    setScreening(true);
    try {
      const ids = all ? resumes.map((r) => r.id) : Array.from(selectedResumeIds);
      await bulkScreening({ job_id: selectedJobId, resume_ids: ids });
      setSelectedResumeIds(new Set());
      loadRanking(selectedJobId);
    } finally {
      setScreening(false);
    }
  };

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  const comparePair = compareIds
    .map((id) => ranking?.candidates.find((c) => c.resume_id === id))
    .filter(Boolean) as CandidateRankEntry[];

  const gapData = (() => {
    if (!ranking?.candidates.length) return [];
    const map: Record<string, number> = {};
    ranking.candidates.forEach((c) => {
      c.missing_skills.forEach((s) => {
        map[s] = (map[s] || 0) + 1;
      });
    });
    return Object.entries(map)
      .map(([skill, count]) => ({ skill, count }))
      .sort((a, b) => b.count - a.count);
  })();

  return (
    <div className="space-y-6 pb-24 lg:pb-0">
      <PageHeader
        badge="AI Screening"
        title={focusResumeId ? "Role-specific screening report" : "Candidate ranking"}
        description={
          focusResumeId
            ? "Full semantic match for one candidate on the selected company role — plus pool leaderboard below."
            : "Compare your whole candidate pool on one role — leaderboard, gaps, and side-by-side analysis."
        }
        action={
          <div className="flex flex-wrap items-center gap-2">
            <AiStatusBadge />
            {selectedJobId ? (
              <Button variant="gradient" disabled={screening} onClick={() => handleBulk(true)}>
                {screening ? "Screening…" : "Screen all candidates"}
              </Button>
            ) : null}
          </div>
        }
      />

      {focusResumeId && selectedJobId && (
        <>
          {focusLoading && !focusCandidate ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                Loading full screening report…
              </CardContent>
            </Card>
          ) : focusCandidate ? (
            <CandidateFocusPanel
              candidate={focusCandidate}
              jobTitle={selectedOption?.label ?? ranking?.job_title ?? ""}
              companyName={selectedOption?.company_name}
              loading={focusLoading}
              onOpenFullDialog={() => setReportCandidate(focusCandidate)}
            />
          ) : (
            <Card className="border-destructive/30">
              <CardContent className="py-8 text-center text-sm text-muted-foreground">
                Could not load screening report. Check that the resume and role exist.
              </CardContent>
            </Card>
          )}
        </>
      )}

      <Card>
        <CardContent className="flex flex-col gap-4 p-6 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              Company role (from dataset — {roleOptions.length} available)
            </label>
            <Select
              value={selectedOptionKey}
              onValueChange={resolveAndSelectRole}
              disabled={activatingRole || roleOptions.length === 0}
            >
              <SelectTrigger className="w-full">
                <SelectValue
                  placeholder={
                    roleOptions.length
                      ? "Select company + role…"
                      : "Loading roles…"
                  }
                />
              </SelectTrigger>
              <SelectContent position="popper" className="max-h-72">
                {roleOptions.map((o) => (
                  <SelectItem
                    key={`${o.job_id}-${o.job_role_id ?? 0}`}
                    value={`${o.job_id}-${o.job_role_id ?? 0}`}
                  >
                    {o.label}
                    {o.from_dataset && o.job_id === 0 ? " · dataset" : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {activatingRole && (
              <p className="text-xs text-primary">Activating role for screening…</p>
            )}
            {selectedOption?.company_name && (
              <Badge variant="ai">{selectedOption.company_name}</Badge>
            )}
          </div>
          <div className="w-full sm:w-48 space-y-2">
            <label className="text-xs font-medium text-muted-foreground">
              Min score ({minScore}%)
            </label>
            <Input
              type="range"
              min={0}
              max={100}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
            />
          </div>
        </CardContent>
      </Card>

      {!selectedJobId && (
        <Card className="border-dashed">
          <CardContent className="flex flex-col items-center py-16 text-center">
            <ScanSearch className="mb-4 h-12 w-12 text-muted-foreground/50" />
            <p className="font-medium">Select a screening role to begin</p>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Pick a role from Screening Roles, or open a report from Candidates after upload.
            </p>
          </CardContent>
        </Card>
      )}

      {selectedJobId && (
        <>
          {ranking && (
            <div className="grid gap-4 sm:grid-cols-4">
              {[
                { label: "Candidates", val: ranking.total_candidates },
                { label: "Shortlisted", val: ranking.shortlisted_count },
                { label: "Top score", val: `${Math.round(ranking.candidates[0]?.match_score ?? 0)}%` },
                {
                  label: "Avg score",
                  val: ranking.candidates.length
                    ? `${Math.round(
                        ranking.candidates.reduce((a, c) => a + c.match_score, 0) /
                          ranking.candidates.length,
                      )}%`
                    : "—",
                },
              ].map((s) => (
                <Card key={s.label}>
                  <CardContent className="p-4">
                    <p className="text-xs text-muted-foreground">{s.label}</p>
                    <p className="text-2xl font-bold">{s.val}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          <Tabs defaultValue="leaderboard">
            <TabsList>
              <TabsTrigger value="leaderboard">Leaderboard</TabsTrigger>
              <TabsTrigger value="gap">Skill gap</TabsTrigger>
              <TabsTrigger value="pool">Candidate pool</TabsTrigger>
            </TabsList>

            <TabsContent value="leaderboard" className="space-y-4">
              {comparePair.length === 2 && (
                <CandidateComparePanel
                  candidates={[comparePair[0], comparePair[1]]}
                />
              )}

              {loading ? (
                <div className="space-y-2">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <Skeleton key={i} className="h-16 rounded-xl" />
                  ))}
                </div>
              ) : (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Ranking leaderboard</CardTitle>
                    <CardDescription>
                      Select up to 2 candidates to compare side-by-side
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="p-0">
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm">
                        <thead>
                          <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wider text-muted-foreground">
                            <th className="p-4">#</th>
                            <th className="p-4">Candidate</th>
                            <th className="p-4">Score</th>
                            <th className="p-4">Coverage</th>
                            <th className="p-4">Domain</th>
                            <th className="p-4">Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ranking?.candidates.map((c) => (
                            <motion.tr
                              key={c.resume_id}
                              layout
                              className={cn(
                                "border-b transition-colors hover:bg-muted/30",
                                c.shortlisted && "bg-emerald-500/5",
                                compareIds.includes(c.resume_id) && "bg-primary/5",
                                focusResumeId === c.resume_id && "bg-primary/10 ring-1 ring-primary/30",
                              )}
                            >
                              <td className="p-4 font-medium">
                                {c.rank === 1 ? "🥇" : c.rank === 2 ? "🥈" : c.rank === 3 ? "🥉" : c.rank}
                              </td>
                              <td className="p-4">
                                <p className="font-medium">
                                  {c.candidate_name || `Resume #${c.resume_id}`}
                                </p>
                                {c.shortlisted && (
                                  <Badge variant="success" className="mt-1">
                                    Shortlisted
                                  </Badge>
                                )}
                              </td>
                              <td className="p-4">
                                <ScoreRing score={c.match_score} size={56} />
                              </td>
                              <td className="p-4">
                                <div className="w-24">
                                  <Progress value={c.skill_coverage} className="h-2" />
                                  <span className="text-xs text-muted-foreground">
                                    {Math.round(c.skill_coverage)}%
                                  </span>
                                </div>
                              </td>
                              <td className="p-4 tabular-nums">
                                {Math.round(c.domain_alignment)}%
                              </td>
                              <td className="p-4">
                                <div className="flex gap-2">
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    onClick={() => setReportCandidate(c)}
                                  >
                                    Report
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant={compareIds.includes(c.resume_id) ? "default" : "ghost"}
                                    onClick={() => toggleCompare(c.resume_id)}
                                  >
                                    Compare
                                  </Button>
                                </div>
                              </td>
                            </motion.tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </CardContent>
                </Card>
              )}
            </TabsContent>

            <TabsContent value="gap">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Skill gap analysis</CardTitle>
                  <CardDescription>Most common missing skills across evaluated candidates</CardDescription>
                </CardHeader>
                <CardContent>
                  {gapData.length > 0 ? (
                    <SkillGapChart missing={gapData} />
                  ) : (
                    <p className="py-8 text-center text-sm text-muted-foreground">
                      Run screening to generate gap analytics
                    </p>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="pool">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-base flex items-center gap-2">
                      <Users className="h-4 w-4" />
                      Candidate pool ({resumes.length})
                    </CardTitle>
                  </div>
                  <Button
                    size="sm"
                    disabled={screening || selectedResumeIds.size === 0}
                    onClick={() => handleBulk(false)}
                  >
                    Screen {selectedResumeIds.size} selected
                  </Button>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  {resumes.map((r) => (
                    <label
                      key={r.id}
                      className={cn(
                        "flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors",
                        selectedResumeIds.has(r.id)
                          ? "border-primary bg-primary/5"
                          : "hover:bg-muted/50",
                      )}
                    >
                      <input
                        type="checkbox"
                        checked={selectedResumeIds.has(r.id)}
                        onChange={() => {
                          const s = new Set(selectedResumeIds);
                          if (s.has(r.id)) s.delete(r.id);
                          else s.add(r.id);
                          setSelectedResumeIds(s);
                        }}
                      />
                      {r.candidate_name || r.original_filename}
                    </label>
                  ))}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </>
      )}

      <MatchReportDialog
        candidate={reportCandidate}
        jobTitle={selectedOption?.label ?? ""}
        open={!!reportCandidate}
        onOpenChange={(o) => !o && setReportCandidate(null)}
      />
    </div>
  );
}
