import type { AutoScreenMatch } from "@/types";
import { cn } from "@/lib/utils";
import { formatPercent } from "@/components/candidate/matchDisplayUtils";

/** Stable order — matches backend `score_components` keys */
const DIMENSION_ORDER = [
  "required_skills",
  "role_fit",
  "project_alignment",
  "experience",
  "preferred_skills",
  "inferred_capabilities",
  "domain_alignment",
  "education",
  "certifications",
] as const;

const LABELS: Record<string, string> = {
  required_skills: "Required skills",
  role_fit: "Role title fit",
  project_alignment: "Projects & stack",
  experience: "Experience",
  preferred_skills: "Preferred skills",
  inferred_capabilities: "Inferred skills",
  domain_alignment: "Domain",
  education: "Education",
  certifications: "Certifications",
};

const HINTS: Record<string, string> = {
  required_skills: "Overlap with role required skills",
  role_fit: "Resume titles vs job role",
  project_alignment: "Projects & experience tech",
  experience: "Years vs role minimum",
};

type DimensionKey = (typeof DIMENSION_ORDER)[number];

export interface ScoreDimension {
  key: string;
  label: string;
  value: number;
  hint?: string;
}

/** Coerce API / legacy payloads to 0–100 dimension scores. */
export function normalizeScoreValue(raw: unknown): number | null {
  if (raw == null) return null;
  const n = typeof raw === "number" ? raw : Number(raw);
  if (!Number.isFinite(n)) return null;
  // Weighted breakdown points are usually < 50; raw components are 0–100
  if (n < 0) return 0;
  if (n > 100) return 100;
  return n;
}

/**
 * Prefer `score_components` (0–100 per dimension).
 * Fall back to fields on the match when screening ran before the API update.
 */
export function resolveScoreDimensions(match?: AutoScreenMatch): ScoreDimension[] {
  if (!match) return [];

  const raw = match.score_components;
  const merged: Record<string, number> = {};

  if (raw && typeof raw === "object") {
    for (const [key, val] of Object.entries(raw)) {
      if (key === "overall") continue;
      const n = normalizeScoreValue(val);
      if (n != null) merged[key] = n;
    }
  }

  // Legacy / partial API: fill gaps from top-level scores
  if (merged.required_skills == null && match.skill_coverage != null) {
    merged.required_skills = match.skill_coverage;
  }
  if (merged.role_fit == null && match.role_fit_score != null) {
    merged.role_fit = match.role_fit_score;
  }
  if (merged.project_alignment == null && match.project_alignment_score != null) {
    merged.project_alignment = match.project_alignment_score;
  }
  if (merged.domain_alignment == null && match.domain_alignment != null) {
    merged.domain_alignment = match.domain_alignment;
  }

  const ordered: ScoreDimension[] = [];
  for (const key of DIMENSION_ORDER) {
    const value = merged[key];
    if (value == null) continue;
    ordered.push({
      key,
      label: LABELS[key] ?? key,
      value,
      hint: HINTS[key],
    });
  }

  // Any extra keys from API (future dimensions)
  for (const [key, value] of Object.entries(merged)) {
    if (DIMENSION_ORDER.includes(key as DimensionKey)) continue;
    ordered.push({
      key,
      label: LABELS[key] ?? key.replace(/_/g, " "),
      value,
    });
  }

  return ordered;
}

function barColor(value: number): string {
  if (value >= 75) return "bg-emerald-500";
  if (value >= 55) return "bg-primary";
  if (value >= 35) return "bg-amber-500";
  return "bg-muted-foreground/60";
}

interface Props {
  /** Full match row — recommended (handles missing score_components). */
  match?: AutoScreenMatch;
  /** Raw components only (optional if `match` is set). */
  components?: Record<string, number>;
  className?: string;
  maxItems?: number;
}

export function MatchScoreBreakdown({
  match,
  components,
  className,
  maxItems = 7,
}: Props) {
  const dimensions = match
    ? resolveScoreDimensions(match)
    : resolveScoreDimensions({
        score_components: components,
        skill_coverage: components?.required_skills,
        role_fit_score: components?.role_fit,
        project_alignment_score: components?.project_alignment,
        domain_alignment: components?.domain_alignment,
      } as AutoScreenMatch);

  const visible = dimensions.slice(0, maxItems);

  if (visible.length === 0) {
    return (
      <div
        className={cn(
          "rounded-lg border border-dashed border-border/80 bg-muted/20 px-3 py-4 text-center",
          className,
        )}
      >
        <p className="text-xs font-medium text-muted-foreground">No breakdown yet</p>
        <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground/80">
          Re-run <span className="font-medium">Extract &amp; auto-screen</span> to load dimension
          scores (skills, role fit, projects).
        </p>
      </div>
    );
  }

  return (
    <div className={cn("space-y-2.5", className)}>
      <p className="text-[10px] text-muted-foreground">
        Each bar is a 0–100% fit on that dimension (not share of total score).
      </p>
      {visible.map(({ key, label, value, hint }) => {
        const pct = Math.round(value);
        const width = Math.max(pct > 0 ? 4 : 0, Math.min(100, value));
        return (
          <div key={key}>
            <div className="mb-0.5 flex items-baseline justify-between gap-2">
              <span className="text-[11px] font-medium text-foreground" title={hint}>
                {label}
              </span>
              <span className="shrink-0 text-[11px] font-semibold tabular-nums text-foreground">
                {formatPercent(value, 0)}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-muted">
              <div
                className={cn("h-full rounded-full transition-all", barColor(value))}
                style={{ width: `${width}%` }}
                role="progressbar"
                aria-valuenow={pct}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label={`${label} ${pct}%`}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
