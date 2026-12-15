import { motion } from "framer-motion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreRing } from "@/components/design/ScoreRing";
import { Badge } from "@/components/ui/badge";
import type { CandidateRankEntry } from "@/types";

interface Props {
  candidates: [CandidateRankEntry, CandidateRankEntry];
}

/** Side-by-side comparison for two shortlisted candidates */
export function CandidateComparePanel({ candidates }: Props) {
  const [a, b] = candidates;

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: "auto" }}
      className="grid gap-4 md:grid-cols-2"
    >
      {[a, b].map((c, i) => (
        <Card key={c.resume_id} className={i === 0 ? "border-indigo-500/30" : "border-violet-500/30"}>
          <CardHeader className="flex flex-row items-center gap-4 pb-2">
            <ScoreRing score={c.match_score} size={64} />
            <div>
              <CardTitle className="text-base">
                {c.candidate_name || `Resume #${c.resume_id}`}
              </CardTitle>
              <p className="text-xs text-muted-foreground">Rank #{c.rank}</p>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap gap-1">
              {c.matched_skills.slice(0, 6).map((s) => (
                <Badge key={s} variant="success">
                  {s}
                </Badge>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              Missing: {c.missing_skills.slice(0, 4).join(", ") || "—"}
            </p>
          </CardContent>
        </Card>
      ))}
    </motion.div>
  );
}
