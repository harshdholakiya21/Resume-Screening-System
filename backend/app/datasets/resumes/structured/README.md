# Structured Resume Benchmark Dataset

Place the 54k resume CSV export here:

- `people.csv`
- `education.csv`
- `experience.csv`
- `person_skills.csv`
- `skills.csv`
- `abilities.csv`

## Run benchmark

```bash
POST /api/v1/evaluation/benchmark/run
{"max_samples": 500, "write_report": true}
```

Or CLI:

```python
from pathlib import Path
from app.evaluation import ResumeBenchmarkRunner

runner = ResumeBenchmarkRunner(Path("app/datasets/resumes/structured"))
report = runner.run(max_samples=100)
```

Test fixtures live in `tests/fixtures/structured/` for CI.
