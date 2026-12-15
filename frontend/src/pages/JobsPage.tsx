import { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import type { Job, JobUpdate, ScreeningTemplateMeta } from "@/types";
import { fetchJobs, createJob, updateJob, deleteJob } from "@/api/jobs";
import { JobFormModal } from "@/components/JobFormModal";
import { ScreeningTemplateBrowser } from "@/components/ScreeningTemplateBrowser";
import { PageHeader } from "@/components/design/PageHeader";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

function templateMeta(job: Job): ScreeningTemplateMeta | null {
  const tpl = (job.jd_parsed as { screening_template?: ScreeningTemplateMeta } | undefined)
    ?.screening_template;
  return tpl ?? null;
}

export function JobsPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState("templates");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editJob, setEditJob] = useState<Job | null>(null);
  const [search, setSearch] = useState("");

  const loadCustom = useCallback(async () => {
    setLoading(true);
    try {
      setJobs(await fetchJobs(false));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (tab === "custom") loadCustom();
  }, [tab, loadCustom]);

  const customOnly = jobs.filter((j) => !templateMeta(j));
  const filtered = customOnly.filter(
    (j) =>
      j.title.toLowerCase().includes(search.toLowerCase()) ||
      j.required_skills.some((s) => s.toLowerCase().includes(search.toLowerCase())),
  );

  return (
    <div className="space-y-6 pb-24 lg:pb-0">
      <PageHeader
        badge="Screening intelligence"
        title="Screening roles"
        description="Powered by 2,000+ company role templates from the hiring dataset — activate a template or define a custom requirement."
        action={
          tab === "custom" ? (
            <Button variant="outline" onClick={() => { setEditJob(null); setShowForm(true); }}>
              + Custom requirement
            </Button>
          ) : undefined
        }
      />

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="templates">Dataset templates</TabsTrigger>
          <TabsTrigger value="custom">Custom requirements</TabsTrigger>
        </TabsList>

        <TabsContent value="templates" className="mt-6">
          <ScreeningTemplateBrowser onActivated={() => loadCustom()} />
        </TabsContent>

        <TabsContent value="custom" className="mt-6 space-y-4">
          <p className="text-sm text-muted-foreground">
            Optional one-off requirements when no dataset template fits.
          </p>
          <Input
            placeholder="Search custom roles…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="max-w-md"
          />
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : filtered.length === 0 ? (
            <Card className="border-dashed">
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                No custom roles — use dataset templates for most screenings.
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {filtered.map((job) => (
                <Card key={job.id}>
                  <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
                    <div>
                      <p className="font-semibold">{job.title}</p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {job.required_skills.slice(0, 5).map((s) => (
                          <Badge key={s} variant="success">
                            {s}
                          </Badge>
                        ))}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <Button variant="gradient" size="sm" onClick={() => navigate(`/screening?job=${job.id}`)}>
                        Screen
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => { setEditJob(job); setShowForm(true); }}>
                        Edit
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={async () => {
                          if (confirm("Remove role?")) {
                            await deleteJob(job.id);
                            loadCustom();
                          }
                        }}
                      >
                        Delete
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>

      {showForm && (
        <JobFormModal
          job={editJob}
          onSave={async (p) => {
            if (editJob) await updateJob(editJob.id, p as JobUpdate);
            else await createJob(p);
            setShowForm(false);
            setEditJob(null);
            loadCustom();
            setTab("custom");
          }}
          onClose={() => { setShowForm(false); setEditJob(null); }}
        />
      )}
    </div>
  );
}
