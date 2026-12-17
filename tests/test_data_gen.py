import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from matcher.data_gen import (JOB_WINDOW_END, N_APPLICATIONS, N_CANDIDATES, N_JOBS, SKILLS,
                              WINDOW_END, WINDOW_START,
                              generate_dataset, to_jsonl, write_dataset)

FMT = "%Y-%m-%dT%H:%M:%SZ"


def _digest(ds):
    return {k: hashlib.sha256(to_jsonl(v).encode()).hexdigest() for k, v in ds.items()}


def test_two_runs_seed_42_identical():
    assert _digest(generate_dataset(42)) == _digest(generate_dataset(42))


def test_different_seed_differs():
    assert _digest(generate_dataset(42)) != _digest(generate_dataset(7))


def test_written_files_byte_identical(tmp_path):
    a = write_dataset(tmp_path / "a", 42)
    b = write_dataset(tmp_path / "b", 42)
    for name in a:
        assert a[name].read_bytes() == b[name].read_bytes()


def test_counts_and_schema():
    ds = generate_dataset(42)
    assert len(ds["candidates"]) == N_CANDIDATES == 300
    assert len(ds["jobs"]) == N_JOBS == 60
    assert len(ds["outcomes"]) == N_APPLICATIONS == 1200
    assert set(ds["candidates"][0]) == {"candidate_id", "city", "years_exp", "raw_skills", "resume_text"}
    assert set(ds["jobs"][0]) == {"job_id", "title", "required_skills", "preferred_skills", "created_at"}
    assert set(ds["outcomes"][0]) == {"candidate_id", "job_id", "applied_at", "shortlisted"}


def test_referential_integrity_and_unique_pairs():
    ds = generate_dataset(42)
    cids = {c["candidate_id"] for c in ds["candidates"]}
    jids = {j["job_id"] for j in ds["jobs"]}
    pairs = [(a["candidate_id"], a["job_id"]) for a in ds["outcomes"]]
    assert all(c in cids and j in jids for c, j in pairs)
    assert len(set(pairs)) == len(pairs)
    assert {a["shortlisted"] for a in ds["outcomes"]} == {0, 1}


def test_timestamps_span_six_months_and_follow_job_creation():
    ds = generate_dataset(42)
    created = {j["job_id"]: datetime.strptime(j["created_at"], FMT) for j in ds["jobs"]}
    times = [datetime.strptime(a["applied_at"], FMT) for a in ds["outcomes"]]
    assert (max(times) - min(times)).days >= 150
    assert all(datetime.strptime(a["applied_at"], FMT) >= created[a["job_id"]] for a in ds["outcomes"])


def test_timestamps_are_inside_requested_window():
    ds = generate_dataset(42)
    created = {j["job_id"]: datetime.strptime(j["created_at"], FMT) for j in ds["jobs"]}
    assert all(WINDOW_START <= dt <= JOB_WINDOW_END for dt in created.values())
    for application in ds["outcomes"]:
        applied = datetime.strptime(application["applied_at"], FMT)
        assert WINDOW_START <= applied <= WINDOW_END
        assert applied >= created[application["job_id"]]


def test_golden_hashes():
    golden_path = Path(__file__).with_name("golden_hashes.json")
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    ds = generate_dataset(42)
    actual = {name: hashlib.sha256(to_jsonl(records).encode()).hexdigest()
              for name, records in ds.items()}
    assert actual == golden


def test_messiness_present():
    ds = generate_dataset(42)
    raw = [s for c in ds["candidates"] for s in c["raw_skills"]] + \
          [s for j in ds["jobs"] for s in j["required_skills"]]
    assert any(s != s.strip() for s in raw), "expected stray whitespace"
    assert any(s.islower() for s in raw) and any(s.isupper() for s in raw)
    assert {"Node.js", "NodeJS"} <= set(raw), "expected Node.js aliases"
    assert all(re.sub(r"\s", "", s) for s in raw)  # never blank


def test_sparse_fresh_grad_profiles():
    cands = generate_dataset(42)["candidates"]
    fresh = [c for c in cands if c["years_exp"] == 0]
    assert len(fresh) >= 30
    assert all(len(c["raw_skills"]) <= 3 for c in fresh)
    assert any(len(c["raw_skills"]) == 0 for c in fresh)


def test_alias_table_sane():
    assert all(v[0] == k for k, v in SKILLS.items())
