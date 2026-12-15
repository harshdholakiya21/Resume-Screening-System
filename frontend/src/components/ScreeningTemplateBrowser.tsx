import { useCallback, useEffect, useState } from "react";
import { twGradients } from "@/styles/tailwind-gradients";
import { useNavigate } from "react-router-dom";
import { fetchCompanies } from "../api/companies";
import {
  activateScreeningTemplate,
  fetchTemplateStats,
  searchScreeningTemplates,
} from "../api/screeningTemplates";
import type {
  Company,
  ScreeningTemplatePreview,
  ScreeningTemplateStats,
} from "../types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

const EMPLOYMENT_TYPES = [
  { value: "", label: "All levels" },
  { value: "intern", label: "Internship" },
  { value: "full_time_fresher", label: "Full-time (Fresher)" },
  { value: "professional", label: "Professional" },
  { value: "misc", label: "Other" },
];

interface Props {
  onActivated?: (jobId: number) => void;
}

export function ScreeningTemplateBrowser({ onActivated }: Props) {
  const navigate = useNavigate();
  const [stats, setStats] = useState<ScreeningTemplateStats | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [templates, setTemplates] = useState<ScreeningTemplatePreview[]>([]);
  const [total, setTotal] = useState(0);

  const [q, setQ] = useState("");
  const [companyId, setCompanyId] = useState<number | "">("");
  const [employmentType, setEmploymentType] = useState("");
  const [domain, setDomain] = useState("");
  const [companySearch, setCompanySearch] = useState("");

  const [loading, setLoading] = useState(false);
  const [activatingId, setActivatingId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  useEffect(() => {
    fetchTemplateStats().then(setStats).catch(() => {});
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      fetchCompanies({ q: companySearch || undefined, limit: 80 })
        .then((r) => setCompanies(r.items))
        .catch(() => setCompanies([]));
    }, 300);
    return () => clearTimeout(t);
  }, [companySearch]);

  const loadTemplates = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await searchScreeningTemplates({
        q: q || undefined,
        companyId: companyId === "" ? undefined : companyId,
        employmentType: employmentType || undefined,
        domain: domain || undefined,
        limit: 50,
      });
      setTemplates(res.items);
      setTotal(res.total);
    } catch {
      setError("Failed to load screening templates from dataset.");
      setTemplates([]);
    } finally {
      setLoading(false);
    }
  }, [q, companyId, employmentType, domain]);

  useEffect(() => {
    const t = setTimeout(loadTemplates, 350);
    return () => clearTimeout(t);
  }, [loadTemplates]);

  const handleActivate = async (tpl: ScreeningTemplatePreview) => {
    setActivatingId(tpl.job_role_id);
    try {
      const res = await activateScreeningTemplate(tpl.job_role_id);
      showToast(
        res.created
          ? `Screening role ready · ${tpl.company_name}`
          : `Using existing screening role · ${tpl.company_name}`,
      );
      onActivated?.(res.job.id);
      navigate(`/screening?job=${res.job.id}`);
    } catch {
      showToast("Failed to activate screening template.");
    } finally {
      setActivatingId(null);
    }
  };

  return (
    <div className="space-y-4">
      {toast && (
        <div className="fixed top-20 right-4 z-50 rounded-lg bg-foreground px-4 py-2 text-sm text-background shadow-lg">
          {toast}
        </div>
      )}

      {stats && (
        <Card className={`border-primary/20 ${twGradients.surfaceBrandR}`}>
          <CardContent className="grid gap-4 p-6 sm:grid-cols-3">
            {[
              { n: stats.companies, l: "Companies" },
              { n: stats.job_roles, l: "Role templates" },
              { n: stats.active_job_roles, l: "Active" },
            ].map((s) => (
              <div key={s.l}>
                <p className="text-2xl font-bold text-primary">{s.n.toLocaleString()}</p>
                <p className="text-xs text-muted-foreground">{s.l}</p>
              </div>
            ))}
            <p className="col-span-full text-sm text-muted-foreground">
              Preloaded hiring intelligence — ontology-normalised skills on activation.
            </p>
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap gap-2 rounded-lg border border-border/60 bg-muted/30 p-3 text-xs font-medium text-muted-foreground">
        <span className="text-primary">① Select role</span>
        <span>→</span>
        <span>② Index resumes</span>
        <span>→</span>
        <span>③ AI match</span>
        <span>→</span>
        <span>④ Rank</span>
      </div>

      <div className="flex flex-wrap gap-2">
        <Input
          className="min-w-[200px] flex-1"
          placeholder="Search role, company, location…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <Input
          className="w-40"
          placeholder="Company filter"
          value={companySearch}
          onChange={(e) => setCompanySearch(e.target.value)}
        />
        <select
          className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
          value={companyId}
          onChange={(e) => setCompanyId(e.target.value ? Number(e.target.value) : "")}
        >
          <option value="">All companies</option>
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
          value={employmentType}
          onChange={(e) => setEmploymentType(e.target.value)}
        >
          {EMPLOYMENT_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
        <Input
          className="w-36"
          placeholder="Domain"
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
        />
        <span className="self-center text-sm text-muted-foreground">
          {total.toLocaleString()} results
        </span>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}
      {loading && (
        <div className="space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" />
          ))}
        </div>
      )}

      {!loading && templates.length === 0 && !error && (
        <p className="rounded-lg border border-dashed py-12 text-center text-sm text-muted-foreground">
          No templates match filters
        </p>
      )}

      <div className="space-y-3">
        {templates.map((tpl) => (
          <Card
            key={tpl.job_role_id}
            className={cn(
              "transition-shadow hover:shadow-md",
              expandedId === tpl.job_role_id && "ring-2 ring-primary/30",
            )}
          >
            <CardContent className="p-5">
              <div className="flex flex-col gap-4 sm:flex-row sm:justify-between">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-primary">
                    {tpl.company_name}
                  </p>
                  <h3 className="mt-1 text-lg font-semibold">{tpl.title}</h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge variant="secondary">
                      {tpl.employment_type_label || tpl.employment_type}
                    </Badge>
                    {tpl.domain_profile && <Badge variant="ai">{tpl.domain_profile}</Badge>}
                    {tpl.experience && <Badge variant="outline">{tpl.experience}</Badge>}
                  </div>
                </div>
                <div className="flex shrink-0 gap-2">
                  <Button
                    variant="gradient"
                    disabled={activatingId === tpl.job_role_id}
                    onClick={() => handleActivate(tpl)}
                  >
                    {activatingId === tpl.job_role_id ? "Activating…" : "Use for screening"}
                  </Button>
                  <Button
                    variant="outline"
                    size="icon"
                    onClick={() =>
                      setExpandedId(expandedId === tpl.job_role_id ? null : tpl.job_role_id)
                    }
                  >
                    {expandedId === tpl.job_role_id ? "▲" : "▼"}
                  </Button>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {(tpl.normalized_skills.length ? tpl.normalized_skills : tpl.required_skills)
                  .slice(0, 8)
                  .map((s) => (
                    <Badge key={s} variant="success">
                      {s}
                    </Badge>
                  ))}
              </div>
              {expandedId === tpl.job_role_id && (
                <div className="mt-4 grid gap-4 border-t pt-4 md:grid-cols-2">
                  <div>
                    <p className="mb-2 text-xs font-semibold text-muted-foreground">
                      Dataset skills
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {tpl.required_skills.map((s) => (
                        <Badge key={s} variant="outline">
                          {s}
                        </Badge>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="mb-2 text-xs font-semibold text-muted-foreground">
                      Normalised ({tpl.ontology_version})
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {tpl.normalized_skills.map((s) => (
                        <Badge key={s} variant="ai">
                          {s}
                        </Badge>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
