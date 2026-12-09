# resume-matcher-ai

Explainable resume/job matching, built offline: CPU-only, deterministic, **no paid API keys**.
Week 1 delivers a seeded synthetic dataset (300 candidates, 60 jobs, 1,200 application outcomes over 6 months)
with realistic mess: mixed casing, trailing spaces, aliases (`Node.js` / `NodeJS`), sparse fresh-grad profiles.

## Setup (3 steps)

```bash
# 1. Create an environment and install pinned deps (Python 3.10+)
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
# 2. Copy config (placeholders only)
cp .env.example .env
# 3. Generate data + run tests in one command
make            # = data + pytest
```

Or manually: `PYTHONPATH=src python -m matcher.data_gen --seed 42 --out data/synthetic && pytest -q`

## Reproducibility
`tests/test_data_gen.py` proves two runs with `seed=42` are byte-identical (in-memory and on-disk).
Generator uses a private `random.Random(seed)`, a fixed date window (2025-07-01 → 2025-12-31), sorted-key JSON.

## Layout
`src/matcher/data_gen.py` (Week 1) · `taxonomy/` (W2) · `ranking/` (W3) · `api/` (W3) · `safety/` (W4)
Outputs: `data/synthetic/{candidates,jobs,applications}.jsonl`

## Status
Week 1 bootstrap complete: seeded generator + 9 passing tests.
