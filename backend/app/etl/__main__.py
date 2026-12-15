"""Entry point for: python -m app.etl (delegates to seed_jobs)."""

from app.etl.seed_jobs import main

raise SystemExit(main())
