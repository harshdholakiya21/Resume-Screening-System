import { Link, useLocation } from "react-router-dom";
import "./Navbar.css";

const links = [
  { to: "/",          label: "Dashboard"    },
  { to: "/resumes",   label: "Resumes"      },
  { to: "/jobs",      label: "Screening Roles" },
  { to: "/screening", label: "Screening"    },
];

export default function Navbar() {
  const { pathname } = useLocation();
  const title = import.meta.env.VITE_APP_TITLE ?? "CandidateAI";

  return (
    <header className="navbar">
      <Link to="/" className="navbar-brand">
        <span className="navbar-logo">⚡</span>
        {title}
      </Link>
      <nav className="navbar-links" aria-label="Main navigation">
        {links.map((link) => (
          <Link
            key={link.to}
            to={link.to}
            className={pathname === link.to ? "active" : undefined}
          >
            {link.label}
          </Link>
        ))}
      </nav>
      <a
        className="navbar-api"
        href="http://localhost:8000/docs"
        target="_blank"
        rel="noreferrer"
      >
        API Docs
      </a>
    </header>
  );
}
