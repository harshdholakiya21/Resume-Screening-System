import { Shield, Filter, Ban, CheckCircle2 } from "lucide-react";
import type { DomainRoutingAudit } from "@/types";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { twGradients } from "@/styles/tailwind-gradients";

interface Props {
  audit?: DomainRoutingAudit | null;
}

/**
 * Recruiter explainability for domain-first job filtering (Part 6).
 */
export function DomainRoutingAuditPanel({ audit }: Props) {
  if (!audit?.candidate_context?.primary_family) {
    return null;
  }

  const ctx = audit.candidate_context;
  const primary = ctx.primary_label || ctx.primary_family;
  const confidence = ctx.primary_confidence;

  const compatibleFamilies = ctx.compatible_families ?? [];
  const gatedSamples = audit.gated_samples ?? [];

  return (
    <Card className={cn("border-border/80", twGradients.surfaceBrandBrSoft)}>
      <CardHeader className="pb-3">
        <div className="flex items-center gap-2">
          <Shield className="h-5 w-5 text-primary" />
          <CardTitle className="text-base">Domain routing audit</CardTitle>
        </div>
        <CardDescription>
          Jobs filtered by domain family before skill scoring — prevents aerospace ↔ web false positives.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted-foreground">Primary domain:</span>
          <Badge variant="ai">{primary}</Badge>
          {confidence != null && (
            <Badge variant="outline">{confidence}% confidence</Badge>
          )}
        </div>

        {compatibleFamilies.length > 0 && (
          <div>
            <p className="mb-1 flex items-center gap-1 font-medium text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Compatible role families
            </p>
            <div className="flex flex-wrap gap-1">
              {audit.compatible_role_families.slice(0, 10).map((f) => (
                <Badge key={f} variant="secondary" className="text-xs">
                  {f.replace(/_/g, " ")}
                </Badge>
              ))}
            </div>
          </div>
        )}

        {audit.rejected_role_families?.length > 0 && (
          <div>
            <p className="mb-1 flex items-center gap-1 font-medium text-amber-600 dark:text-amber-400">
              <Ban className="h-3.5 w-3.5" />
              Rejected / gated families
            </p>
            <div className="flex flex-wrap gap-1">
              {audit.rejected_role_families.slice(0, 8).map((f) => (
                <Badge key={f} variant="outline" className="text-xs opacity-80">
                  {f.replace(/_/g, " ")}
                </Badge>
              ))}
            </div>
          </div>
        )}

        <p className="flex items-center gap-1 text-xs text-muted-foreground">
          <Filter className="h-3 w-3" />
          Considered {audit.roles_considered} roles · gated out {audit.roles_gated_out} incompatible
        </p>

        {gatedSamples.length > 0 && (
          <div className="rounded-lg border border-dashed border-amber-500/30 bg-amber-500/5 p-3">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Why some roles were excluded
            </p>
            <ul className="space-y-2 text-xs">
              {gatedSamples.map((g, i) => (
                <li key={i}>
                  <span className="font-medium">{g.company_name}</span> — {g.role_title}
                  <span className="block text-muted-foreground">{g.reason}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
