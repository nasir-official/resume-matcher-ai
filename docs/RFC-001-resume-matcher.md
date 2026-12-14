# RFC-001: Explainable Resume-to-Job Matching Assistant

**Author:** Muhammad Nasir | **Status:** Draft | **Scale:** 50,000 candidates, 5,000 active jobs | **Target:** p95 < 150 ms per request on CPU, no paid APIs

**Problem.** A bare "64% Match" is a black box. Every score must show matched skills, missing skills and a next-step tip.

## 1. Two-Stage Architecture

**Stage 1, Recall (< 25 ms).** Normalize the candidate's skills and look them up in an in-memory skill → job inverted index with IDF weighting (required skills weigh more than preferred). Also run brute-force cosine similarity over 5,000 × 384-dim job embeddings (~8 MB, ~1 ms with NumPy, no vector DB). Merge both lists and keep the top-100 jobs.

**Stage 2, Explainable re-ranker (< 125 ms).** For those 100 jobs compute:

`raw_score = 100 × (0.55·required_coverage + 0.20·preferred_coverage + 0.15·semantic_sim + 0.10·experience_fit)`

- **Weights.** These are starting weights. Fit them on the Jan-Apr training window with logistic regression so each term stays a visible contribution.
- **Calibration.** Platt-scale on the May validation window so a score approximates shortlist probability. Report calibration error on June.
- **Mandatory-skill cap.** If a candidate is missing 50% or more of a job's required skills, `score = min(raw_score, 49)` and `cap_applied = true`. This stops resume-prose similarity from lifting a poor match. Both `raw_score` and `score` are returned.
- **Output.** Matched and missing skills, a score breakdown and an upskilling tip.
- **Latency budget.** ~100 jobs × ~1 ms features + ~25 ms JSON building. Stage 1 (25 ms) + Stage 2 (125 ms) = 150 ms p95.
- **Cold start.** Fresh graduates also get skills extracted from `resume_text`, and 0 years of experience is not heavily penalized.

## 2. Canonical Skill Taxonomy

Normalization: lowercase, trim, collapse spaces and punctuation, alias lookup, canonical ID. Unknown strings go to a review queue and are never silently dropped.

| Raw variants | Canonical |
|---|---|
| Vue3, Vue.js, vuejs | `vue` |
| scikit-learn, sklearn, Scikit Learn | `scikit-learn` |
| Postgres, PostgreSQL | `postgresql` |
| Node.js, NodeJS, node js | `nodejs` |
| React, ReactJS, react.js | `react` |
| C++, Cpp | `cpp` |
| JS, JavaScript | `javascript` |
| TensorFlow, TF | `tensorflow` |
| PowerBI, Power BI | `power-bi` |
| AWS, Amazon Web Services | `aws` |

**Mandatory vs. nice-to-have.** Jobs keep separate `required_skills` and `preferred_skills`. Required carries 55% of the score and drives `missing_required`. Preferred carries 20% and can never lift a job with low required coverage. Each canonical skill has a `family` (for example `vue` → `frontend`) for future partial credit.

## 3. API JSON Contract

`GET /v1/candidates/{candidate_id}/matches?top_k=10`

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

The four `score_breakdown` values sum to `raw_score` within rounding (±0.5). When `cap_applied` is true, `score = min(raw_score, 49)`. Unknown candidate → 404. Empty skill list → 200 with a message, not a crash.

## 4. Anti-Leakage Split, Fairness & Fallback

**Chronological split.** Train Jan-Apr, validate May, test Jun (2026). A random split leaks the future: later applicants to the same job, seasonal shortlisting trends and repeat patterns end up in the test set. A time split mirrors real use, scoring tomorrow from yesterday. Taxonomy statistics, IDF weights and embedding fits use the training window only.

**Excluded proxy features.** Never used in scoring: city, gender or name, age or date of birth, university name, photo, marital status. `years_exp` is used only as a capped fit against the job's range. Fairness audit on the test split: compare shortlist rates by city with the four-fifths rule (min group rate ÷ max group rate ≥ 0.8). It is reported but never fed into the score.

**Fallback if the embedding model fails.** Load with a 5-second timeout. On failure, use TF-IDF cosine for `semantic_similarity` (or 0 if unavailable), move the 15% weight to required coverage, and return `"fallback_used": "lexical_only"`. Log a warning and mark `/health` as degraded. If the taxonomy file fails to load, refuse to start.

**Deterministic rule fallback.** If fitted weights or calibration fail to load, use fixed rule weights 0.55 / 0.20 / 0.15 / 0.10 (move 0.15 to required coverage if embeddings are also down) with the same 50% cap, and return `"fallback_used": "rules_only"`. Degradation order: full model → `lexical_only` → `rules_only`. No path returns a score without a breakdown. No LLM is ever in the scoring path.

**Success metrics.** Stage 1 recall@100 ≥ 95% of shortlisted jobs, p95 latency < 150 ms, 100% of responses with a breakdown that sums to `raw_score`, and zero excluded features used (unit test on the feature list).