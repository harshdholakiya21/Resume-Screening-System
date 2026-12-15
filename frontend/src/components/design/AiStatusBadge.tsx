import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { fetchHealth } from "@/api/health";
import { Badge } from "@/components/ui/badge";

export function AiStatusBadge() {
  const [openai, setOpenai] = useState<boolean | null>(null);
  const [grounded, setGrounded] = useState(true);

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setOpenai(!!h.openai_configured);
        setGrounded(h.openai_grounded_only !== false);
      })
      .catch(() => setOpenai(null));
  }, []);

  if (openai === null) return null;

  return (
    <Badge variant={openai ? "success" : "warning"} className="gap-1" title="LLM uses only PostgreSQL + hiring dataset + matcher output">
      <Sparkles className="h-3 w-3" />
      {openai
        ? grounded
          ? "OpenAI · dataset-grounded"
          : "OpenAI active"
        : "OpenAI not configured"}
    </Badge>
  );
}
