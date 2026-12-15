/**
 * App root — dashboard shell routes under AppShell (sidebar + top bar).
 * All pages preserve existing API integrations.
 */
import { Route, Routes } from "react-router-dom";
import { ThemeProvider } from "@/components/theme/ThemeProvider";
import { AppShell } from "@/components/layout/AppShell";
import DashboardPage from "@/pages/DashboardPage";
import ResumesPage from "@/pages/ResumesPage";
import { JobsPage } from "@/pages/JobsPage";
import { ScreeningPage } from "@/pages/ScreeningPage";

export default function App() {
  return (
    <ThemeProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/resumes" element={<ResumesPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/screening" element={<ScreeningPage />} />
        </Route>
      </Routes>
    </ThemeProvider>
  );
}
