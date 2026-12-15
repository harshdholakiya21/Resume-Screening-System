import { Link } from "react-router-dom";
import { Moon, Sun, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTheme } from "@/components/theme/ThemeProvider";
import { API_ROOT } from "@/api/client";
import { twGradients } from "@/styles/tailwind-gradients";

export function TopBar() {
  const { theme, toggleTheme } = useTheme();
  const docsUrl = API_ROOT.replace("/api/v1", "") + "/docs";

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border/60 bg-card/60 px-4 backdrop-blur-xl md:px-8">
      <div className="lg:hidden">
        <Link to="/" className="flex items-center gap-2 font-bold text-foreground">
          <span className={twGradients.textBrand}>
            CandidateAI
          </span>
        </Link>
      </div>

      <div className="hidden flex-1 lg:block">
        <p className="text-sm text-muted-foreground">
          AI-powered resume screening &amp; candidate intelligence
        </p>
      </div>

      <div className="flex items-center gap-2">
        <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label="Toggle theme">
          {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </Button>
        <Button variant="outline" size="sm" asChild>
          <a href={docsUrl} target="_blank" rel="noreferrer">
            API <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </Button>
      </div>
    </header>
  );
}
