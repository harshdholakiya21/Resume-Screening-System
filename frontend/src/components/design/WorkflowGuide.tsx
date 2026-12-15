import { FileUser, ScanSearch, Target } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

const steps = [
  {
    icon: FileUser,
    title: "Candidates",
    body: "Upload a resume. AI extracts skills and auto-matches against 2,000+ company roles in the database.",
  },
  {
    icon: Target,
    title: "Screening Roles",
    body: "Browse or activate company + role templates from the hiring dataset (your screening requirements).",
  },
  {
    icon: ScanSearch,
    title: "AI Screening",
    body: "Deep report for one candidate on one role, plus leaderboard ranking across your whole candidate pool.",
  },
];

export function WorkflowGuide() {
  return (
    <Card className="mb-8 border-border/60 bg-muted/20">
      <CardContent className="grid gap-4 p-6 md:grid-cols-3">
        {steps.map((s) => (
          <div key={s.title} className="flex gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10">
              <s.icon className="h-5 w-5 text-primary" />
            </div>
            <div>
              <p className="font-semibold">{s.title}</p>
              <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{s.body}</p>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
