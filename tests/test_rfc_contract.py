import json
import re
from pathlib import Path


RFC_PATH = Path(__file__).resolve().parents[1] / "docs" / "RFC-001-resume-matcher.md"
RFC = RFC_PATH.read_text(encoding="utf-8")


def _contract():
    match = re.search(r"```json\s*(.*?)\s*```", RFC, re.DOTALL)
    assert match, "RFC must contain a JSON contract block"
    return json.loads(match.group(1))


def test_json_contract_keys():
    contract = _contract()
    assert set(contract) == {
        "candidate_id",
        "model_version",
        "fallback_used",
        "latency_ms",
        "matches",
    }
    match_keys = {
        "job_id",
        "title",
        "rank",
        "score",
        "raw_score",
        "cap_applied",
        "matched_required",
        "missing_required",
        "matched_preferred",
        "missing_preferred",
        "score_breakdown",
        "upskilling_tip",
    }
    assert all(set(match) == match_keys for match in contract["matches"])


def test_breakdown_sums_to_score():
    for match in _contract()["matches"]:
        assert abs(sum(match["score_breakdown"].values()) - match["raw_score"]) <= 0.5
        if match["cap_applied"]:
            assert match["score"] == min(match["raw_score"], 49)
        else:
            assert match["score"] == round(match["raw_score"])
        assert 0 <= match["score"] <= 100


def test_cap_rule_documented():
    assert "50%" in RFC
    assert "49" in RFC
    assert "cap_applied" in RFC


def test_fallback_order_documented():
    assert "lexical_only" in RFC
    assert "rules_only" in RFC


def test_alias_table_has_at_least_8_rows():
    section = RFC.split("## 2.", 1)[1].split("## 3.", 1)[0]
    rows = [
        line
        for line in section.splitlines()
        if line.startswith("|")
        and not re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", line)
        and "Raw variants" not in line
    ]
    assert len(rows) >= 8


def test_four_sections_present():
    for heading in ("## 1.", "## 2.", "## 3.", "## 4."):
        assert heading in RFC
