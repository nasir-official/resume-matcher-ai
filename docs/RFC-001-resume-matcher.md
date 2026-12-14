Title: RFC-001: Explainable Resume-to-Job Matching Assistant

Author: Muhammad Nasir | Status: Draft | Scale: 50,000 candidates, 5,000 active jobs | Target: p95 < 150 ms per request on CPU, no paid APIs

Problem: A bare "64% Match" is a black box. Every score must show matched skills, missing skills and a next-step tip.

## 1. Two-Stage Architecture

Stage 1, Recall (<25 ms): normalize candidate skills and look them up in an in-memory skill -> job inverted index with IDF weighting (required skills weigh more than preferred). Also run brute-force cosine similarity over 5,000 x 384-dim job embeddings (~8 MB, ~1 ms with NumPy, no vector DB). Merge both lists and keep top-100 jobs.

Stage 2, Explainable re-ranker (<125 ms): for the 100 jobs compute:

`score = 100 * (0.55*required_coverage + 0.20*preferred_coverage + 0.15*semantic_sim + 0.10*experience_fit)`

These are starting weights; fit them on the Jan-Apr training window so each term stays a visible contribution. Calibration: Platt-scale on May validation so score ~ shortlist probability, then report calibration error on June. Mandatory-skill cap: if a candidate is missing 50% or more of a job's required skills, `score = min(raw_score, 49)` and `cap_applied = true`, so resume-prose similarity cannot lift a poor match. Output matched/missing skills, breakdown and a tip. Latency budget: ~100 jobs x ~1 ms features + ~25 ms JSON. Cold start: fresh grads also get skills extracted from `resume_text` and are not heavily penalized at 0 years experience.

## 2. Canonical Skill Taxonomy

Normalization: lowercase, trim, collapse spaces/punctuation, alias lookup, canonical ID; unknown strings go to a review queue, never silently dropped.

| Raw variants | Canonical |
| --- | --- |
| Vue3, Vue.js, vuejs | vue |
| scikit-learn, sklearn, Scikit Learn | scikit-learn |
| Postgres, PostgreSQL | postgresql |
| Node.js, NodeJS, node js | nodejs |
| React, ReactJS, react.js | react |
| C++, Cpp | cpp |
| JS, JavaScript | javascript |
| TensorFlow, TF | tensorflow |
| PowerBI, Power BI | power-bi |
| AWS, Amazon Web Services | aws |

Mandatory vs nice-to-have: jobs keep separate `required_skills` and `preferred_skills`; required = 55% of score and drives `missing_required`; preferred = 20% and can never lift a job with low required coverage. Each canonical skill has a `family` (e.g. vue -> frontend) for future partial credit.

## 3. API JSON Contract

Endpoint: `GET /v1/candidates/{candidate_id}/matches?top_k=10`

```json
{
  "candidate_id": "C0042",
  "model_version": "hybrid-v0.1.0+taxonomy-2026.12",
  "fallback_used": null,
  "latency_ms": 87,
  "matches": [
    {
      "job_id": "J017",
      "title": "AI/ML Engineer",
      "rank": 1,
      "score": 71,
      "raw_score": 71.3,
      "cap_applied": false,
      "matched_required": ["python", "scikit-learn", "pandas"],
      "missing_required": ["pytorch"],
      "matched_preferred": ["docker"],
      "missing_preferred": ["nlp"],
      "score_breakdown": {
        "required_coverage": 41.3,
        "preferred_coverage": 10.0,
        "semantic_similarity": 12.0,
        "experience_fit": 8.0
      },
      "upskilling_tip": "Learning PyTorch would cover your only missing required skill for this role."
    }
  ]
}
```

Notes: the four breakdown values sum to `raw_score` within rounding (+/-0.5); `score = min(raw_score, 49)` when `cap_applied` is true. Unknown candidate -> 404; empty skill list -> 200 with a message, not a crash.

## 4. Anti-Leakage Split, Fairness & Fallback

Chronological split: train Jan-Apr, validate May, test Jun (2026). A random split leaks the future (later applicants to the same job, seasonal shortlisting trends, repeat patterns); a time split mirrors real use: scoring tomorrow from yesterday. Taxonomy stats, IDF weights and embedding fits use the training window only.

Excluded proxy features: city, gender/name, age/date of birth, university name, photo, marital status. `years_exp` is used only as a capped fit against the job's range. Fairness audit on the test split: compare shortlist rates by city with the four-fifths rule (min group rate / max group rate >= 0.8); reported, never fed into the score.

Fallback if the embedding model fails: load with a 5 s timeout; on failure use TF-IDF cosine for `semantic_similarity` (or 0 if unavailable), move the 15% weight to required coverage, return `"fallback_used": "lexical_only"` in every response, log a warning, mark `/health` degraded. If the taxonomy file fails to load, refuse to start.

Deterministic rule fallback: if fitted weights or calibration fail to load, use fixed rule weights 0.55/0.20/0.15/0.10 (move 0.15 to required coverage if embeddings are also down) with the same 50% cap, and return `"fallback_used": "rules_only"`. Degradation order: full model -> lexical_only -> rules_only. No path returns a score without a breakdown. No LLM is ever in the scoring path.

Success metrics: Stage 1 recall@100 >= 95% of shortlisted jobs; p95 latency < 150 ms; 100% of responses have a breakdown that sums to the score; zero excluded features used (unit test on the feature list).
