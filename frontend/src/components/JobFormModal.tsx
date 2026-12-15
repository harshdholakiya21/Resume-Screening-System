import { useState, useCallback } from "react";
import type { Job, JobCreate, JobIntelligence } from "../types";
import { parseJobDescription } from "../api/jobs";
import "./JobFormModal.css";

interface Props {
  job?: Job | null;
  onSave: (data: JobCreate) => Promise<void>;
  onClose: () => void;
}

const DOMAIN_OPTIONS = [
  "software", "aerospace", "mechanical", "electrical", "finance", "healthcare", "general",
];

function SkillEditor({
  label,
  skills,
  onChange,
  color,
}: {
  label: string;
  skills: string[];
  onChange: (skills: string[]) => void;
  color: string;
}) {
  const [input, setInput] = useState("");

  const add = () => {
    const val = input.trim();
    if (val && !skills.includes(val)) {
      onChange([...skills, val]);
    }
    setInput("");
  };

  const remove = (skill: string) => onChange(skills.filter((s) => s !== skill));

  return (
    <div className="jfm-skill-editor">
      <label className="jfm-label">{label}</label>
      <div className="jfm-skill-tags">
        {skills.map((s) => (
          <span key={s} className="jfm-skill-tag" style={{ borderColor: color }}>
            {s}
            <button onClick={() => remove(s)} className="jfm-tag-remove">×</button>
          </span>
        ))}
        <input
          className="jfm-skill-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); }
          }}
          placeholder="Type skill + Enter"
        />
      </div>
    </div>
  );
}

export function JobFormModal({ job, onSave, onClose }: Props) {
  const [title, setTitle] = useState(job?.title ?? "");
  const [description, setDescription] = useState(job?.description ?? "");
  const [jdText, setJdText] = useState(job?.jd_parsed ? "" : "");
  const [requiredSkills, setRequiredSkills] = useState<string[]>(job?.required_skills ?? []);
  const [preferredSkills, setPreferredSkills] = useState<string[]>(job?.preferred_skills ?? []);
  const [optionalSkills, setOptionalSkills] = useState<string[]>(job?.optional_skills ?? []);
  const [domains, setDomains] = useState<string[]>(job?.domains ?? []);
  const [domainProfile, setDomainProfile] = useState(job?.domain_profile ?? "software");
  const [minExp, setMinExp] = useState<string>(
    job?.min_experience_years != null ? String(job.min_experience_years) : ""
  );
  const [eduReqs, setEduReqs] = useState<string[]>(job?.education_requirements ?? []);
  const [certReqs, setCertReqs] = useState<string[]>(job?.certification_requirements ?? []);
  const [responsibilities, setResponsibilities] = useState<string[]>(
    job?.responsibilities ?? []
  );

  const [parsing, setParsing] = useState(false);
  const [parseError, setParseError] = useState("");
  const [saving, setSaving] = useState(false);
  const [activeTab, setActiveTab] = useState<"manual" | "jd">("manual");

  const handleParseJD = useCallback(async () => {
    if (!jdText.trim()) return;
    setParsing(true);
    setParseError("");
    try {
      const intel: JobIntelligence = await parseJobDescription(jdText);
      setRequiredSkills(intel.required_skills);
      setPreferredSkills(intel.preferred_skills);
      setOptionalSkills(intel.optional_skills);
      setDomains(intel.domains);
      setDomainProfile(intel.domain_profile);
      if (intel.min_experience_years != null)
        setMinExp(String(intel.min_experience_years));
      if (intel.education_requirements.length) setEduReqs(intel.education_requirements);
      if (intel.certification_requirements.length) setCertReqs(intel.certification_requirements);
      if (intel.responsibilities.length) setResponsibilities(intel.responsibilities);
      setActiveTab("manual");
    } catch {
      setParseError("JD parsing failed. Check backend connection.");
    } finally {
      setParsing(false);
    }
  }, [jdText]);

  const handleSave = async () => {
    if (!title.trim()) return;
    setSaving(true);
    try {
      await onSave({
        title: title.trim(),
        description: description.trim() || undefined,
        required_skills: requiredSkills,
        preferred_skills: preferredSkills,
        optional_skills: optionalSkills,
        domains,
        responsibilities,
        education_requirements: eduReqs,
        certification_requirements: certReqs,
        min_experience_years: minExp ? parseFloat(minExp) : undefined,
        domain_profile: domainProfile,
        jd_raw_text: jdText || undefined,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="jfm-overlay" onClick={onClose}>
      <div className="jfm-modal" onClick={(e) => e.stopPropagation()}>
        <div className="jfm-header">
          <h2>{job ? "Edit Screening Role" : "Create Screening Requirement"}</h2>
          <button className="jfm-close" onClick={onClose}>✕</button>
        </div>

        {/* Tabs */}
        <div className="jfm-tabs">
          <button
            className={`jfm-tab ${activeTab === "manual" ? "active" : ""}`}
            onClick={() => setActiveTab("manual")}
          >
            ✏️ Manual
          </button>
          <button
            className={`jfm-tab ${activeTab === "jd" ? "active" : ""}`}
            onClick={() => setActiveTab("jd")}
          >
            🤖 AI Parse JD
          </button>
        </div>

        <div className="jfm-body">
          {activeTab === "jd" ? (
            <div className="jfm-jd-tab">
              <p className="jfm-hint">
                Paste the raw job description text. The AI will extract required skills,
                preferred skills, domains, experience requirements, and responsibilities —
                so you can run semantic candidate screening immediately.
              </p>
              <textarea
                className="jfm-textarea jfm-jd-area"
                value={jdText}
                onChange={(e) => setJdText(e.target.value)}
                placeholder="Paste job description here…"
                rows={14}
              />
              {parseError && <p className="jfm-error">{parseError}</p>}
              <button
                className="jfm-btn jfm-btn-primary"
                onClick={handleParseJD}
                disabled={parsing || !jdText.trim()}
              >
                {parsing ? "⏳ Analysing JD…" : "🤖 Extract Screening Requirements"}
              </button>
            </div>
          ) : (
            <div className="jfm-manual-tab">
              {/* Title */}
              <div className="jfm-field">
                <label className="jfm-label">Role Title *</label>
                <input
                  className="jfm-input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Senior Full Stack Developer"
                />
              </div>

              {/* Description */}
              <div className="jfm-field">
                <label className="jfm-label">Role Overview</label>
                <textarea
                  className="jfm-textarea"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Short description of what this role involves…"
                  rows={3}
                />
              </div>

              {/* Domain profile + experience */}
              <div className="jfm-row">
                <div className="jfm-field jfm-field-half">
                  <label className="jfm-label">Domain Profile</label>
                  <select
                    className="jfm-input"
                    value={domainProfile}
                    onChange={(e) => setDomainProfile(e.target.value)}
                  >
                    {DOMAIN_OPTIONS.map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </div>
                <div className="jfm-field jfm-field-half">
                  <label className="jfm-label">Min Experience (years)</label>
                  <input
                    className="jfm-input"
                    type="number"
                    min={0}
                    max={30}
                    step={0.5}
                    value={minExp}
                    onChange={(e) => setMinExp(e.target.value)}
                    placeholder="e.g. 2"
                  />
                </div>
              </div>

              {/* Skills */}
              <SkillEditor
                label="Required Skills *"
                skills={requiredSkills}
                onChange={setRequiredSkills}
                color="#10b981"
              />
              <SkillEditor
                label="Preferred Skills"
                skills={preferredSkills}
                onChange={setPreferredSkills}
                color="#3b82f6"
              />
              <SkillEditor
                label="Optional / Nice-to-have Skills"
                skills={optionalSkills}
                onChange={setOptionalSkills}
                color="#8b5cf6"
              />
              <SkillEditor
                label="Domains"
                skills={domains}
                onChange={setDomains}
                color="#f59e0b"
              />
              <SkillEditor
                label="Education Requirements"
                skills={eduReqs}
                onChange={setEduReqs}
                color="#ec4899"
              />
              <SkillEditor
                label="Certification Requirements"
                skills={certReqs}
                onChange={setCertReqs}
                color="#14b8a6"
              />
            </div>
          )}
        </div>

        <div className="jfm-footer">
          <button className="jfm-btn jfm-btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button
            className="jfm-btn jfm-btn-primary"
            onClick={handleSave}
            disabled={saving || !title.trim()}
          >
            {saving ? "Saving…" : job ? "Save Changes" : "Create Screening Role"}
          </button>
        </div>
      </div>
    </div>
  );
}
