import { useState } from "react";
import type {
  CategorizedSkills,
  ExtractedResumeDetails,
  OntologyIntelligence,
  OntologyMatch,
  ReconstructionQuality,
} from "../types";
import "./ExtractionResultsPanel.css";

interface Props {
  details: ExtractedResumeDetails;
  minConfidence?: number;
}

// ── Skill categories shown in the panel ────────────────────────────────────
const SKILL_GROUPS: { key: keyof CategorizedSkills; label: string; color: string }[] = [
  { key: "programming_languages", label: "Languages",       color: "#6366f1" },
  { key: "frontend",              label: "Frontend",        color: "#0ea5e9" },
  { key: "backend",               label: "Backend",         color: "#10b981" },
  { key: "databases",             label: "Databases",       color: "#f59e0b" },
  { key: "cloud",                 label: "Cloud",           color: "#3b82f6" },
  { key: "devops",                label: "DevOps",          color: "#8b5cf6" },
  { key: "ai_ml",                 label: "AI / ML",         color: "#ec4899" },
  { key: "cybersecurity",         label: "Security",        color: "#ef4444" },
  { key: "engineering",           label: "Engineering",     color: "#14b8a6" },
  { key: "tools",                 label: "Tools",           color: "#64748b" },
  { key: "methodologies",         label: "Methodologies",   color: "#a78bfa" },
  { key: "soft_skills",           label: "Soft Skills",     color: "#94a3b8" },
];

// ── Helpers ─────────────────────────────────────────────────────────────────
function titleCase(s: string): string {
  if (!s) return s;
  // All-caps acronyms / short tokens stay as-is
  if (s.length <= 6 && s === s.toUpperCase()) return s;
  if (/^[A-Z][a-z]+(\.[a-z]+)+$/.test(s)) return s; // URLs like "React.js"
  return s
    .split(/\s+/)
    .map((w) => (w.length <= 4 && w === w.toUpperCase() ? w : w[0].toUpperCase() + w.slice(1)))
    .join(" ");
}

function ConfBar({ value, label }: { value?: number; label?: string }) {
  if (value == null) return null;
  const pct = Math.round(value * 100);
  const color = pct >= 75 ? "#10b981" : pct >= 50 ? "#f59e0b" : "#ef4444";
  return (
    <div className="conf-bar-wrap" title={label ? `${label}: ${pct}%` : `${pct}%`}>
      <div className="conf-bar-track">
        <div className="conf-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="conf-bar-label">{pct}%</span>
    </div>
  );
}

function Badge({
  children,
  variant = "default",
}: {
  children: React.ReactNode;
  variant?: "default" | "success" | "warn" | "info" | "infer";
}) {
  return <span className={`ui-badge ${variant}`}>{children}</span>;
}

function Section({
  title,
  confidence,
  children,
  defaultOpen = true,
}: {
  title: string;
  confidence?: number;
  children: React.ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="ip-section">
      <button className="ip-section-header" onClick={() => setOpen(!open)}>
        <span className="ip-section-title">{title}</span>
        {confidence != null && <ConfBar value={confidence} />}
        <span className="ip-chevron">{open ? "▾" : "▸"}</span>
      </button>
      {open && <div className="ip-section-body">{children}</div>}
    </div>
  );
}

// ── Skill chip ───────────────────────────────────────────────────────────────
function SkillChip({ name, color }: { name: string; color: string }) {
  return (
    <span
      className="skill-chip"
      style={{ "--chip-color": color } as React.CSSProperties}
      title={name}
    >
      {titleCase(name)}
    </span>
  );
}

// ── Ontology match list ──────────────────────────────────────────────────────
function OntologyMatchList({
  title,
  matches,
  variant,
}: {
  title: string;
  matches: OntologyMatch[];
  variant: "direct" | "inferred";
}) {
  const [expanded, setExpanded] = useState(false);
  if (!matches.length) return null;
  const shown = expanded ? matches : matches.slice(0, 8);
  return (
    <div className="ont-match-block">
      <p className="ont-match-title">
        <Badge variant={variant === "direct" ? "success" : "infer"}>
          {variant === "direct" ? "direct" : "inferred"}
        </Badge>{" "}
        {title} <span className="ont-count">({matches.length})</span>
      </p>
      <div className="ont-match-grid">
        {shown.map((m) => (
          <div key={`${variant}-${m.canonical_name}`} className="ont-match-item">
            <span className="ont-name">{m.canonical_name}</span>
            {m.confidence != null && (
              <span className="ont-conf">{Math.round(m.confidence * 100)}%</span>
            )}
            {m.implied_from && (
              <span className="ont-via">via {m.implied_from}</span>
            )}
          </div>
        ))}
      </div>
      {matches.length > 8 && (
        <button className="show-more-btn" onClick={() => setExpanded(!expanded)}>
          {expanded ? "Show less" : `+${matches.length - 8} more`}
        </button>
      )}
    </div>
  );
}

// ── Quality metrics chip row ─────────────────────────────────────────────────
function QualityRow({ q }: { q: ReconstructionQuality }) {
  const chips: { label: string; variant: "success" | "info" | "warn" }[] = [];
  if (q.email_valid)    chips.push({ label: "email ✓", variant: "success" });
  if (q.email_repaired) chips.push({ label: "email repaired", variant: "info" });
  if (q.cid_artifacts_removed)
    chips.push({ label: `${q.cid_artifacts_removed} CID stripped`, variant: "warn" });
  if (q.separator_lines_removed)
    chips.push({ label: `${q.separator_lines_removed} separators removed`, variant: "info" });
  if (q.urls_reconstructed?.length)
    chips.push({ label: `${q.urls_reconstructed.length} URL(s) fixed`, variant: "info" });
  if (!chips.length) return null;
  return (
    <div className="quality-chips">
      {chips.map((c) => (
        <Badge key={c.label} variant={c.variant}>{c.label}</Badge>
      ))}
      {q.reconstruction_confidence != null && (
        <span className="quality-score">
          Reconstruction: <strong>{Math.round(q.reconstruction_confidence * 100)}%</strong>
        </span>
      )}
    </div>
  );
}

// ── Main component ───────────────────────────────────────────────────────────
export default function ExtractionResultsPanel({ details, minConfidence = 0.3 }: Props) {
  const meta    = details.extraction_meta;
  const ont: OntologyIntelligence | undefined = details.ontology_intelligence;
  const pre     = ont?.preprocessing;
  const docStr  = ont?.document_structure;
  const [auditOpen, setAuditOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);

  const p       = details.personal_info;
  const name    = p?.full_name    ?? details.full_name;
  const email   = (p?.email       ?? details.email ?? "").replace(/\s+/g, "").toLowerCase();
  const phone   = p?.phone        ?? details.phone;
  const location = p?.location    ?? details.location;
  const headline = p?.headline    ?? details.headline;
  const linkedin = p?.linkedin;
  const github   = p?.github;

  const skillGroups = SKILL_GROUPS
    .map(({ key, label, color }) => ({
      key, label, color,
      items: ((details.skills?.[key] as string[] | undefined) ?? []).filter(Boolean),
    }))
    .filter((g) => g.items.length > 0);

  const flatCount = skillGroups.reduce((n, g) => n + g.items.length, 0);
  const showSkills = (meta?.skills_confidence    ?? 1) >= minConfidence && flatCount > 0;
  const showExp    = (meta?.experience_confidence ?? 1) >= minConfidence;
  const showEdu    = (meta?.education_confidence  ?? 1) >= minConfidence;
  const showProj   = (meta?.projects_confidence   ?? 1) >= minConfidence;

  const textPreview = pre ? (
    pre.text_preview_after || pre.text_preview_before || ""
  ) : "";

  return (
    <div className="ip-root">
      {/* ── Header bar ── */}
      <div className="ip-topbar">
        <div className="ip-topbar-left">
          <h3 className="ip-title">Extracted Intelligence</h3>
          {meta?.engine_version && (
            <Badge variant="info">Engine v{meta.engine_version}</Badge>
          )}
        </div>
        <div className="ip-topbar-right">
          {meta?.overall_confidence != null && (
            <div className="ip-conf-block">
              <span className="ip-conf-label">Overall</span>
              <ConfBar value={meta.overall_confidence} />
            </div>
          )}
          {meta?.ontology_enabled && (
            <Badge variant="success">
              Ontology · {meta.canonical_skill_count ?? 0} canonical
              {meta.inferred_skill_count ? ` + ${meta.inferred_skill_count} inferred` : ""}
            </Badge>
          )}
        </div>
      </div>

      {/* ── Personal ── */}
      <Section title="Personal" defaultOpen>
        <div className="ip-personal-grid">
          {name && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">👤</span>
              <span className="ip-personal-value">{name}</span>
            </div>
          )}
          {email && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">✉️</span>
              <a href={`mailto:${email}`} className="ip-personal-link">{email}</a>
            </div>
          )}
          {phone && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">📞</span>
              <span className="ip-personal-value">{phone}</span>
            </div>
          )}
          {location && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">📍</span>
              <span className="ip-personal-value">{location}</span>
            </div>
          )}
          {linkedin && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">🔗</span>
              <a href={linkedin.startsWith("http") ? linkedin : `https://${linkedin}`}
                 className="ip-personal-link" target="_blank" rel="noreferrer">
                LinkedIn
              </a>
            </div>
          )}
          {github && (
            <div className="ip-personal-item">
              <span className="ip-personal-icon">💻</span>
              <a href={github.startsWith("http") ? github : `https://${github}`}
                 className="ip-personal-link" target="_blank" rel="noreferrer">
                GitHub
              </a>
            </div>
          )}
          {headline && (
            <div className="ip-personal-item full-width">
              <span className="ip-personal-icon">🏷️</span>
              <span className="ip-personal-value ip-headline">{headline}</span>
            </div>
          )}
        </div>
      </Section>

      {/* ── Summary ── */}
      {details.summary && (
        <Section title="Summary" defaultOpen={false}>
          <p className="ip-summary">{details.summary}</p>
        </Section>
      )}

      {/* ── Domains ── */}
      {(details.domains?.length ?? 0) > 0 && (
        <Section title="Domains" defaultOpen>
          <div className="ip-domain-row">
            {details.domains!.map((d) => (
              <span key={d} className="domain-chip">{d}</span>
            ))}
          </div>
        </Section>
      )}

      {/* ── Skills ── */}
      {showSkills && (
        <Section title={`Skills (${flatCount})`} confidence={meta?.skills_confidence} defaultOpen>
          <div className="ip-skills-grid">
            {skillGroups.map((g) => (
              <div key={g.key} className="ip-skill-group">
                <p className="ip-skill-group-label" style={{ color: g.color }}>
                  {g.label}
                </p>
                <div className="ip-chip-row">
                  {g.items.map((s) => (
                    <SkillChip key={`${g.key}-${s}`} name={s} color={g.color} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}

      {/* ── Experience ── */}
      {showExp && (details.experience?.length ?? 0) > 0 && (
        <Section title="Experience" confidence={meta?.experience_confidence} defaultOpen>
          <div className="ip-timeline">
            {details.experience!.map((exp, i) => (
              <div key={i} className="ip-timeline-item">
                <div className="ip-timeline-dot" />
                <div className="ip-timeline-content">
                  <div className="ip-record-header">
                    <strong className="ip-record-role">{exp.role ?? "Role"}</strong>
                    {exp.company_name && (
                      <span className="ip-record-company">{exp.company_name}</span>
                    )}
                  </div>
                  {exp.duration && (
                    <p className="ip-record-date">{exp.duration}</p>
                  )}
                  {exp.responsibilities && exp.responsibilities.length > 0 && (
                    <ul className="ip-bullets">
                      {exp.responsibilities.slice(0, 4).map((r, j) => (
                        <li key={j}>{r}</li>
                      ))}
                    </ul>
                  )}
                  {exp.technologies && exp.technologies.length > 0 && (
                    <div className="ip-tech-row">
                      {exp.technologies.slice(0, 8).map((t) => (
                        <span key={t} className="tech-chip">{t}</span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}

      {/* ── Education ── */}
      {showEdu && (details.education?.length ?? 0) > 0 && (
        <Section title="Education" confidence={meta?.education_confidence} defaultOpen>
          {details.education!.map((edu, i) => (
            <div key={i} className="ip-edu-card">
              <div className="ip-edu-icon">🎓</div>
              <div>
                <p className="ip-edu-degree">{edu.degree ?? "Degree"}</p>
                <p className="ip-edu-meta">
                  {[edu.university ?? edu.college, edu.graduation_year]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                {edu.cgpa && <Badge variant="info">CGPA {edu.cgpa}</Badge>}
              </div>
            </div>
          ))}
        </Section>
      )}

      {/* ── Projects ── */}
      {showProj && (details.projects?.length ?? 0) > 0 && (
        <Section title="Projects" confidence={meta?.projects_confidence} defaultOpen={false}>
          <div className="ip-projects-grid">
            {details.projects!.map((proj, i) => (
              <div key={i} className="ip-project-card">
                <p className="ip-project-name">{proj.project_name ?? "Project"}</p>
                {proj.duration && <p className="ip-project-date">{proj.duration}</p>}
                {proj.description && (
                  <p className="ip-project-desc">{proj.description.slice(0, 260)}{proj.description.length > 260 ? "…" : ""}</p>
                )}
                {proj.technologies && proj.technologies.length > 0 && (
                  <div className="ip-tech-row">
                    {proj.technologies.slice(0, 8).map((t) => (
                      <span key={t} className="tech-chip">{t}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </Section>
      )}

      {/* ── Text Preview ── */}
      {textPreview && (
        <div className="ip-preview-wrap">
          <button className="ip-preview-toggle" onClick={() => setPreviewOpen(!previewOpen)}>
            📄 Text preview {previewOpen ? "▾" : "▸"}
          </button>
          {previewOpen && (
            <pre className="ip-preview-body">{textPreview}</pre>
          )}
        </div>
      )}

      {/* ── Recruiter Audit ── */}
      {(pre || ont || docStr) && (
        <div className="ip-audit-wrap">
          <button
            className={`ip-audit-toggle ${auditOpen ? "open" : ""}`}
            onClick={() => setAuditOpen(!auditOpen)}
          >
            🔍 Recruiter audit {auditOpen ? "▾" : "▸"}
          </button>
          {auditOpen && (
            <div className="ip-audit-body">

              {/* Preprocessing */}
              {pre && (
                <div className="ip-audit-card">
                  <h6 className="ip-audit-card-title">Preprocessing</h6>
                  <div className="ip-audit-kv">
                    {pre.domain_primary && (
                      <><span>Domain</span><strong>{pre.domain_primary}
                        {pre.domain_confidence != null && ` (${Math.round(pre.domain_confidence * 100)}%)`}
                      </strong></>
                    )}
                    {pre.repaired_email && (
                      <><span>Email</span>
                        <span>
                          {pre.repaired_email}
                          {pre.quality?.email_repaired && <Badge variant="success"> repaired</Badge>}
                        </span>
                      </>
                    )}
                    {pre.chars_before != null && (
                      <><span>Text size</span><strong>{pre.chars_before} → {pre.chars_after} chars</strong></>
                    )}
                  </div>
                  {pre.quality && <QualityRow q={pre.quality} />}
                  {pre.rejected_tokens && pre.rejected_tokens.length > 0 && (
                    <p className="ip-audit-rejected">
                      Filtered: {pre.rejected_tokens.slice(0, 12).join(", ")}
                      {pre.rejected_tokens.length > 12 ? "…" : ""}
                    </p>
                  )}
                </div>
              )}

              {/* Document structure */}
              {docStr && (
                <div className="ip-audit-card">
                  <h6 className="ip-audit-card-title">Document structure</h6>
                  {docStr.section_confidence &&
                    Object.keys(docStr.section_confidence).length > 0 && (
                      <div className="ip-section-conf-grid">
                        {Object.entries(docStr.section_confidence).map(([k, v]) => (
                          <div key={k} className="ip-section-conf-item">
                            <span>{k}</span>
                            <ConfBar value={v ?? 0} />
                          </div>
                        ))}
                      </div>
                    )}
                  {docStr.contact && Object.values(docStr.contact).some(Boolean) && (
                    <div className="ip-audit-kv">
                      {Object.entries(docStr.contact)
                        .filter(([, v]) => v)
                        .map(([k, v]) => (
                          <><span key={`k-${k}`}>{k}</span><span key={`v-${k}`}>{String(v)}</span></>
                        ))}
                    </div>
                  )}
                  {docStr.rejected_section_candidates &&
                    docStr.rejected_section_candidates.length > 0 && (
                      <p className="ip-audit-rejected">
                        Rejected labels: {docStr.rejected_section_candidates.slice(0, 6).join(", ")}
                      </p>
                    )}
                </div>
              )}

              {/* Ontology */}
              {ont && (
                <div className="ip-audit-card">
                  <h6 className="ip-audit-card-title">Ontology</h6>
                  <OntologyMatchList title="Direct matches" matches={ont.direct_matches ?? []} variant="direct" />
                  <OntologyMatchList title="Inferred skills" matches={ont.inferred_matches ?? []} variant="inferred" />
                  {ont.rejected_tokens && ont.rejected_tokens.length > 0 && (
                    <p className="ip-audit-rejected">
                      Rejected: {ont.rejected_tokens.slice(0, 12).join(", ")}
                      {ont.rejected_tokens.length > 12 ? "…" : ""}
                    </p>
                  )}
                  {ont.suppressed_inferences && ont.suppressed_inferences.length > 0 && (
                    <p className="ip-audit-suppressed">
                      🛡 Domain-suppressed: {ont.suppressed_inferences.slice(0, 10).join(", ")}
                      {ont.suppressed_inferences.length > 10 ? "…" : ""}
                    </p>
                  )}
                </div>
              )}

              {/* Section detection */}
              {meta?.section_coverage && (
                <div className="ip-audit-card">
                  <h6 className="ip-audit-card-title">Section detection</h6>
                  <div className="ip-section-detected-grid">
                    {Object.entries(meta.section_coverage).map(([k, v]) => (
                      <span key={k} className={`ip-section-pill ${v ? "found" : "missing"}`}>
                        {v ? "✓" : "—"} {k}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
