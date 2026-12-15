/**
 * Tailwind CSS v4 canonical gradient utilities (bg-linear-to-*).
 * Use these constants so IntelliSense and refactors stay consistent.
 */
export const twGradients = {
  textBrand: "bg-linear-to-r from-indigo-500 to-violet-600 bg-clip-text text-transparent",
  surfaceBrandR: "bg-linear-to-r from-indigo-500/10 to-violet-500/10",
  surfaceBrandBr: "bg-linear-to-br from-indigo-500/10 via-violet-500/5 to-transparent",
  surfaceBrandBrSoft: "bg-linear-to-br from-indigo-500/10 via-transparent to-violet-500/10",
  iconBrandBr: "bg-linear-to-br from-indigo-500 to-violet-600",
  fillBrandR: "bg-linear-to-r from-indigo-500 to-violet-600",
  progressBrandR: "bg-linear-to-r from-indigo-500 to-violet-500",
  navActiveR: "bg-linear-to-r from-indigo-500/30 to-violet-500/20",
  surfaceIconMuted: "bg-linear-to-br from-indigo-500/20 to-violet-500/20",
} as const;
