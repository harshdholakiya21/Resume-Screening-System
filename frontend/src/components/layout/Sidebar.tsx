import { NavLink } from "react-router-dom";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  FileUser,
  Target,
  ScanSearch,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { twGradients } from "@/styles/tailwind-gradients";

const nav = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/resumes", icon: FileUser, label: "Candidates" },
  { to: "/jobs", icon: Target, label: "Screening Roles" },
  { to: "/screening", icon: ScanSearch, label: "AI Screening" },
];

export function Sidebar() {
  return (
    <>
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-border/60 bg-[hsl(var(--sidebar))] text-[hsl(var(--sidebar-foreground))] lg:flex">
        <div className="flex h-16 items-center gap-2 border-b border-white/10 px-6">
          <div
            className={`flex h-9 w-9 items-center justify-center rounded-lg shadow-lg shadow-indigo-500/40 ${twGradients.iconBrandBr}`}
          >
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight">CandidateAI</p>
            <p className="text-[10px] uppercase tracking-wider text-white/50">
              Intelligence Platform
            </p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-4">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-white/10 text-white"
                    : "text-white/70 hover:bg-white/5 hover:text-white",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <motion.span
                      layoutId="sidebar-active"
                      className={`absolute inset-0 rounded-lg ${twGradients.navActiveR}`}
                      transition={{ type: "spring", bounce: 0.2, duration: 0.5 }}
                    />
                  )}
                  <item.icon className="relative h-5 w-5 shrink-0" />
                  <span className="relative">{item.label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-white/10 p-4">
          <p className="rounded-lg bg-white/5 px-3 py-2 text-xs text-white/60">
            Semantic matching · MIND ontology · Recruiter audit
          </p>
        </div>
      </aside>

      {/* Mobile bottom nav */}
      <nav className="fixed bottom-0 left-0 right-0 z-40 flex border-t border-border bg-card/95 backdrop-blur-lg lg:hidden">
        {nav.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              cn(
                "flex flex-1 flex-col items-center gap-1 py-2 text-[10px] font-medium",
                isActive ? "text-primary" : "text-muted-foreground",
              )
            }
          >
            <item.icon className="h-5 w-5" />
            {item.label.split(" ")[0]}
          </NavLink>
        ))}
      </nav>
    </>
  );
}
