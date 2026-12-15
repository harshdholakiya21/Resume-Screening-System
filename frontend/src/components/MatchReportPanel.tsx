import type { CandidateRankEntry } from "../types";
import "./MatchReportPanel.css";

interface Props {
  candidate: CandidateRankEntry;
  jobTitle: string;
  onClose: () => void;
}

function ScoreBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="mrp-score-row">
      <span className="mrp-score-label">{label}</span>
      <div className="mrp-bar-track">
        <div
          className="mrp-bar-fill"
          style={{ width: `${Math.min(value, 100)}%`, background: color }}
        />
      </div>
      <span className="mrp-score-value">{Math.round(value)}%</span>
    </div>
  );
}

function TagList({ tags, variant }: { tags: string[]; variant: "match" | "miss" | "infer" }) {
  if (!tags.length) return null;
  return (
    <div className="mrp-tag-list">
      {tags.map((t) => (
        <span key={t} className={`mrp-tag mrp-tag-${variant}`}>{t}</span>
      ))}
    </div>
  );
}

export function MatchReportPanel({ candidate, jobTitle, onClose }: Props) {
  const bd = candidate.score_breakdown;

  const scoreColors: Record<string, string> = {
    overall: "#6366f1",
    required_skills: "#10b981",
    preferred_skills: "#3b82f6",
    inferred_capabilities: "#8b5cf6",
    experience: "#f59e0b",
    education: "#ec4899",
    domain_alignment: "#06b6d4",
    certifications: "#14b8a6",
  };

  const scoreLabels: Record<string, string> = {
    required_skills: "Required Skills",
    preferred_skills: "Preferred Skills",
    inferred_capabilities: "Inferred Capabilities",
    experience: "Experience",
    education: "Education",
    domain_alignment: "Domain Alignment",
    certifications: "Certifications",
  };

  const overallColor =
    candidate.match_score >= 80
      ? "#10b981"
      : candidate.match_score >= 60
      ? "#f59e0b"
      : "#ef4444";

  return (
    <div className="mrp-overlay" onClick={onClose}>
      <div className="mrp-panel" onClick={(e) => e.stopPropagation()}>
        <div className="mrp-header">
          <div>
            <h2 className="mrp-candidate-name">
              {candidate.candidate_name || `Resume #${candidate.resume_id}`}
            </h2>
            <p className="mrp-job-title">Screening fit: {jobTitle}</p>
          </div>
          <div className="mrp-overall-badge" style={{ background: overallColor }}>
            {Math.round(candidate.match_score)}%
          </div>
          <button className="mrp-close" onClick={onClose}>✕</button>
        </div>

        <div className="mrp-body">
          {/* Score breakdown */}
          <section className="mrp-section">
            <h3 className="mrp-section-title">Score Breakdown</h3>
            {Object.entries(scoreLabels).map(([key, label]) => {
              const val = bd[key as keyof typeof bd];
              if (val === undefined) return null;
              return (
                <ScoreBar
                  key={key}
                  label={label}
                  value={val}
                  color={scoreColors[key] || "#94a3b8"}
                />
              );
            })}
          </section>

          <div className="mrp-two-col">
            {/* Matched skills */}
            <section className="mrp-section">
              <h3 className="mrp-section-title">
                ✅ Matched Skills ({candidate.matched_skills.length})
              </h3>
              <TagList tags={candidate.matched_skills} variant="match" />
            </section>

            {/* Missing skills */}
            <section className="mrp-section">
              <h3 className="mrp-section-title">
                ❌ Missing Skills ({candidate.missing_skills.length})
              </h3>
              <TagList tags={candidate.missing_skills} variant="miss" />
            </section>
          </div>

          {/* Inferred strengths */}
          {candidate.inferred_strengths.length > 0 && (
            <section className="mrp-section">
              <h3 className="mrp-section-title">
                💡 AI-Inferred Capabilities ({candidate.inferred_strengths.length})
              </h3>
              <TagList tags={candidate.inferred_strengths} variant="infer" />
            </section>
          )}

          {/* Recommendations */}
          {candidate.recommendations.length > 0 && (
            <section className="mrp-section">
              <h3 className="mrp-section-title">📋 Recruiter Recommendations</h3>
              <ul className="mrp-recs">
                {candidate.recommendations.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </section>
          )}

          {/* Coverage rings */}
          <section className="mrp-section">
            <h3 className="mrp-section-title">📊 Candidate Fit Overview</h3>
            <div className="mrp-coverage-grid">
              {[
                { label: "Skill Coverage", value: candidate.skill_coverage },
                { label: "Domain Alignment", value: candidate.domain_alignment },
                { label: "Experience Depth", value: candidate.experience_score },
              ].map(({ label, value }) => (
                <div key={label} className="mrp-coverage-card">
                  <div
                    className="mrp-coverage-ring"
                    style={{
                      background: `conic-gradient(${overallColor} ${value * 3.6}deg, #e2e8f0 0deg)`,
                    }}
                  >
                    <span className="mrp-coverage-inner">{Math.round(value)}%</span>
                  </div>
                  <p className="mrp-coverage-label">{label}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
