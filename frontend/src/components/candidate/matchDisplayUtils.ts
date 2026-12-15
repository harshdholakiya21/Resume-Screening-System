import type { AutoScreenMatch } from "@/types";

const EMPLOYMENT_LABELS: Record<string, string> = {
  intern: "Internship",
  full_time_fresher: "Fresher",
  professional: "Professional",
  misc: "Other",
};

export function tierBadgeClass(tier?: string): string {
  switch (tier) {
    case "strong":
      return "border-emerald-500/40 bg-emerald-500/15 text-emerald-600 dark:text-emerald-400";
    case "good":
      return "border-primary/40 bg-primary/10 text-primary";
    case "weak":
      return "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-400";
    default:
      return "border-border bg-muted/50 text-muted-foreground";
  }
}

export function formatEmploymentType(m: AutoScreenMatch): string {
  if (m.employment_type_label) return m.employment_type_label;
  const key = m.employment_type ?? "";
  return EMPLOYMENT_LABELS[key] ?? (key ? key.replace(/_/g, " ") : "");
}

export function formatPercent(value: number | undefined | null, digits = 0): string {
  if (value == null || Number.isNaN(value)) return "—";
  return `${value.toFixed(digits)}%`;
}

/** e.g. "72% skills" — returns null when value missing */
export function formatStatLine(
  value: number | undefined | null,
  label: string,
): string | null {
  if (value == null || Number.isNaN(value)) return null;
  return `${Math.round(value)}% ${label}`;
}
