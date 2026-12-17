"""Seeded synthetic data generator: candidates, jobs, application outcomes.

Determinism rules (so two runs are byte-identical):
  * a private ``random.Random(seed)`` is used (no global state);
  * no wall-clock time: all timestamps derive from a fixed anchor date;
  * only ordered containers (lists / tuples) are iterated;
  * JSON is written with sorted keys, compact separators, ``\\n`` newlines, UTF-8.

Usage:
    python -m matcher.data_gen --seed 42 --out data/synthetic
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

N_CANDIDATES = 300
N_JOBS = 60
N_APPLICATIONS = 1200

# Six-month window (184 days). Fixed so output never depends on "today".
WINDOW_START = datetime(2026, 1, 1, 0, 0, 0)
WINDOW_END = datetime(2026, 6, 30, 23, 59, 59)
JOB_WINDOW_END = datetime(2026, 6, 15, 23, 59, 59)

CITIES = ("Lahore", "Karachi", "Islamabad", "Rawalpindi", "Peshawar",
          "Faisalabad", "Multan", "Gilgit", "Quetta", "Remote")

# canonical skill -> aliases seen in the wild (first entry is the canonical form)
SKILLS: dict[str, tuple[str, ...]] = {
    "Python": ("Python", "python3", "Py"),
    "JavaScript": ("JavaScript", "JS", "Java Script"),
    "TypeScript": ("TypeScript", "TS"),
    "Node.js": ("Node.js", "NodeJS", "Node JS", "node"),
    "React": ("React", "ReactJS", "React.js"),
    "SQL": ("SQL", "T-SQL", "Structured Query Language"),
    "PostgreSQL": ("PostgreSQL", "Postgres", "psql"),
    "Docker": ("Docker", "docker containers"),
    "Kubernetes": ("Kubernetes", "K8s", "kube"),
    "AWS": ("AWS", "Amazon Web Services"),
    "Machine Learning": ("Machine Learning", "ML", "machine-learning"),
    "scikit-learn": ("scikit-learn", "sklearn", "Scikit Learn"),
    "FastAPI": ("FastAPI", "Fast API"),
    "Django": ("Django", "django rest framework"),
    "Git": ("Git", "GitHub", "git version control"),
    "Java": ("Java", "Java SE"),
    "C++": ("C++", "cpp"),
    "Pandas": ("Pandas", "pandas dataframe"),
    "Data Analysis": ("Data Analysis", "Data Analytics"),
    "Communication": ("Communication", "communication skills"),
}
SKILL_NAMES = tuple(SKILLS)  # fixed order

ROLES = (
    ("Backend Engineer", ("Python", "SQL", "Git"), ("FastAPI", "Django", "PostgreSQL", "Docker", "AWS")),
    ("Frontend Engineer", ("JavaScript", "React", "Git"), ("TypeScript", "Node.js", "Communication")),
    ("Full Stack Developer", ("JavaScript", "Node.js", "SQL"), ("React", "TypeScript", "Docker", "PostgreSQL")),
    ("Data Analyst", ("SQL", "Data Analysis", "Pandas"), ("Python", "Communication", "Machine Learning")),
    ("ML Engineer", ("Python", "Machine Learning", "scikit-learn"), ("Pandas", "Docker", "AWS", "Kubernetes")),
    ("DevOps Engineer", ("Docker", "Kubernetes", "AWS"), ("Git", "Python", "PostgreSQL")),
    ("Software Engineer", ("Java", "SQL", "Git"), ("C++", "Docker", "Communication")),
)
SENIORITY = (("Junior ", 0), ("", 1), ("Senior ", 2))

FIRST_NAMES = ("Ali", "Sana", "Hamza", "Ayesha", "Usman", "Fatima", "Bilal", "Zara",
               "Imran", "Hina", "Omar", "Noor", "Tariq", "Mehwish", "Saad")
UNIVERSITIES = ("NUST", "LUMS", "FAST-NU", "COMSATS", "UET Lahore", "Karakoram International University")


def _noisy_skill(rng: random.Random, canonical: str) -> str:
    """Return an alias of ``canonical`` with messy casing / whitespace."""
    s = rng.choice(SKILLS[canonical])
    style = rng.randrange(6)
    if style == 0:
        s = s.lower()
    elif style == 1:
        s = s.upper()
    elif style == 2:
        s = s + " "            # trailing space, e.g. "python "
    elif style == 3:
        s = " " + s.lower()    # leading space
    # styles 4-5: leave as-is
    return s


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_candidates(rng: random.Random, n: int = N_CANDIDATES) -> tuple[list[dict], dict[str, list[str]]]:
    """Return (candidate records, canonical-skills-by-id ground truth)."""
    records, truth = [], {}
    for i in range(1, n + 1):
        cid = f"C{i:04d}"
        profile = rng.random()
        if profile < 0.20:            # fresh grad: sparse profile
            years, k = 0, rng.randint(0, 3)
        elif profile < 0.35:          # junior
            years, k = rng.randint(1, 2), rng.randint(2, 5)
        else:
            years, k = rng.randint(2, 15), rng.randint(4, 10)
        canon = rng.sample(SKILL_NAMES, k)
        raw = [_noisy_skill(rng, c) for c in canon]
        city = rng.choice(CITIES)
        name = rng.choice(FIRST_NAMES)
        uni = rng.choice(UNIVERSITIES)

        if years == 0:
            text = f"Recent graduate from {uni}. " + (
                f"Coursework and projects using {', '.join(raw)}." if raw else "Looking for a first role.")
            if rng.random() < 0.3:
                text = text.lower()   # sloppy, unformatted resume
        else:
            title = rng.choice(ROLES)[0]
            text = (f"{name} - {title} with {years} years of experience based in {city}. "
                    f"Hands-on with {', '.join(raw)}. Graduated from {uni}.")
        records.append({"candidate_id": cid, "city": city, "years_exp": years,
                        "raw_skills": raw, "resume_text": text})
        truth[cid] = canon
    return records, truth


def generate_jobs(rng: random.Random, n: int = N_JOBS) -> list[dict]:
    jobs = []
    for i in range(1, n + 1):
        base_title, req, pref = rng.choice(ROLES)
        prefix, _ = rng.choice(SENIORITY)
        req_l = list(req)
        if rng.random() < 0.4:  # sometimes one extra required skill
            extra = rng.choice(SKILL_NAMES)
            if extra not in req_l and extra not in pref:
                req_l.append(extra)
        pref_l = [p for p in pref if rng.random() < 0.8]
        job_window_seconds = int((JOB_WINDOW_END - WINDOW_START).total_seconds())
        created = WINDOW_START + timedelta(seconds=rng.randrange(0, job_window_seconds + 1))
        jobs.append({
            "job_id": f"J{i:03d}",
            "title": prefix + base_title,
            "required_skills": [_noisy_skill(rng, s) for s in req_l],
            "preferred_skills": [_noisy_skill(rng, s) for s in pref_l],
            "created_at": _iso(created),
            "_canon_required": req_l,   # stripped before writing
            "_canon_preferred": pref_l,
        })
    return jobs


def generate_applications(rng: random.Random, candidates: list[dict], jobs: list[dict],
                          truth: dict[str, list[str]], n: int = N_APPLICATIONS) -> list[dict]:
    """Unique (candidate, job) pairs; shortlist odds rise with skill overlap + experience."""
    pairs: set[tuple[str, str]] = set()
    apps = []
    while len(apps) < n:
        c = rng.choice(candidates)
        j = rng.choice(jobs)
        key = (c["candidate_id"], j["job_id"])
        if key in pairs:
            continue
        pairs.add(key)
        have = set(truth[c["candidate_id"]])
        req, pref = j["_canon_required"], j["_canon_preferred"]
        req_cov = sum(s in have for s in req) / len(req)
        pref_cov = (sum(s in have for s in pref) / len(pref)) if pref else 0.0
        p = 0.05 + 0.55 * req_cov + 0.15 * pref_cov + min(c["years_exp"], 8) * 0.01
        shortlisted = int(rng.random() < min(p, 0.95))
        created = datetime.strptime(j["created_at"], "%Y-%m-%dT%H:%M:%SZ")
        span = int((WINDOW_END - created).total_seconds())
        applied = created + timedelta(seconds=rng.randrange(0, span + 1))
        apps.append({"candidate_id": c["candidate_id"], "job_id": j["job_id"],
                     "applied_at": _iso(applied), "shortlisted": shortlisted})
    apps.sort(key=lambda a: (a["applied_at"], a["candidate_id"], a["job_id"]))
    return apps


def generate_dataset(seed: int = 42) -> dict[str, list[dict]]:
    """Pure function: same seed -> identical dataset."""
    rng = random.Random(seed)
    candidates, truth = generate_candidates(rng)
    jobs = generate_jobs(rng)
    outcomes = generate_applications(rng, candidates, jobs, truth)
    public_jobs = [{k: v for k, v in j.items() if not k.startswith("_")} for j in jobs]
    ds = {"candidates": candidates, "jobs": public_jobs, "outcomes": outcomes}
    validate(ds)
    return ds


def to_jsonl(records: list[dict]) -> str:
    return "".join(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
                   for r in records)


def validate(ds: dict[str, list[dict]]) -> None:
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    created_by_job = {}
    for job in ds["jobs"]:
        created = datetime.strptime(job["created_at"], fmt)
        if not (WINDOW_START <= created <= JOB_WINDOW_END):
            raise ValueError(f"job created_at outside window: {job['created_at']}")
        created_by_job[job["job_id"]] = created
    for application in ds["outcomes"]:
        applied = datetime.strptime(application["applied_at"], fmt)
        if not (WINDOW_START <= applied <= WINDOW_END):
            raise ValueError(f"applied_at outside window: {application['applied_at']}")
        if applied < created_by_job[application["job_id"]]:
            raise ValueError(
                f"applied_at precedes job creation: "
                f"{application['candidate_id']}/{application['job_id']}"
            )


def write_dataset(out_dir: str | Path, seed: int = 42) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, records in generate_dataset(seed).items():
        p = out / f"{name}.jsonl"
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(to_jsonl(records))
        paths[name] = p
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate seeded synthetic matcher data.")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/synthetic")
    args = ap.parse_args()
    for name, p in write_dataset(args.out, args.seed).items():
        print(f"wrote {p}")


if __name__ == "__main__":
    main()
