"""Print facts from YOUR generated data to ground the RFC in real numbers.
Run:  python -m matcher.data_gen --seed 42 --out data/synthetic
      python scripts/rfc_stats.py
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from matcher.data_gen import SKILLS


def _canon(skill: str) -> str:
    text = " ".join(skill.split()).casefold()
    compact = "".join(ch for ch in text if ch.isalnum())
    for canonical, aliases in SKILLS.items():
        for alias in aliases:
            alias_text = " ".join(alias.split()).casefold()
            alias_compact = "".join(ch for ch in alias_text if ch.isalnum())
            if text == alias_text or compact == alias_compact:
                return canonical
    return skill.strip()

D = Path("data/synthetic")
load = lambda n: [json.loads(l) for l in (D / n).read_text(encoding="utf-8").splitlines()]
cands, jobs, outs = load("candidates.jsonl"), load("jobs.jsonl"), load("outcomes.jsonl")
cmap = {c["candidate_id"]: c for c in cands}
jmap = {j["job_id"]: j for j in jobs}

print("== Top 10 required skills across jobs ==")
req = Counter(_canon(s) for j in jobs for s in j["required_skills"])
print(req.most_common(10))

print("\n== Raw variants per canonical skill (taxonomy evidence) ==")
var = defaultdict(set)
for c in cands:
    for s in c["raw_skills"]:
        var[_canon(s)].add(s)
for k, v in sorted(var.items(), key=lambda x: -len(x[1]))[:8]:
    print(k, "<-", sorted(v))

print("\n== Applications and shortlist rate per month ==")
m = defaultdict(lambda: [0, 0])
for o in outs:
    mo = o["applied_at"][:7]; m[mo][0] += 1; m[mo][1] += o["shortlisted"]
for mo in sorted(m):
    n, s = m[mo]; print(mo, n, f"{s/n:.1%}")

print("\n== Shortlist rate by required-skill coverage (why a cap makes sense) ==")
b = defaultdict(lambda: [0, 0])
for o in outs:
    have = {_canon(s) for s in cmap[o["candidate_id"]]["raw_skills"]}
    need = [_canon(s) for s in jmap[o["job_id"]]["required_skills"]]
    cov = sum(s in have for s in need) / len(need)
    k = "missing >=50%" if cov <= 0.5 else "covers >50%"
    b[k][0] += 1; b[k][1] += o["shortlisted"]
for k, (n, s) in b.items():
    print(k, n, f"{s/n:.1%}")

print("\n== Shortlist rate by city (fairness check) ==")
cy = defaultdict(lambda: [0, 0])
for o in outs:
    c = cmap[o["candidate_id"]]["city"]; cy[c][0] += 1; cy[c][1] += o["shortlisted"]
rates = {c: s / n for c, (n, s) in cy.items()}
for c, r in sorted(rates.items()): print(c, f"{r:.1%}")
print("min/max ratio:", round(min(rates.values()) / max(rates.values()), 2))
