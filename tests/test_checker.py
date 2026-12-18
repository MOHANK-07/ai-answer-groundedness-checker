import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from grounded.__main__ import run
from grounded.graph import check
from grounded.models import CheckError, Request

DATA = Path(__file__).parents[1] / "data"
POLICY = (DATA / "policies/returns.txt").read_text()
CASES = json.loads((DATA / "examples/cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_examples(case):
    report = check(
        Request(
            reference=POLICY, answer=case["answer"], required=case.get("required", [])
        )
    )
    assert [c.verdict for c in report.claims] == case["expected"]
    assert report.groundedness == case["expected"].count("SUPPORTED") / len(
        case["expected"]
    )
    assert report.missing_facts == case.get("required", [])
    for c in report.claims:
        assert c.evidence is None or c.evidence in POLICY


@pytest.mark.parametrize(
    "bad",
    [
        {"answer": None},
        {"answer": " "},
        {"answer": 123},
        {"answer": "x" * 4001},
        {"reference": "x" * 20001},
        {"reference": "!"},
        {"required": ["made up"]},
        {"required": "incorrect type"},
        {"unknown": True},
        {"answer": "bad\x00text"},
    ],
)
def test_validation(bad):
    with pytest.raises(ValidationError):
        Request.model_validate({"reference": POLICY, "answer": "ok", **bad})


def test_required_field():
    with pytest.raises(ValidationError):
        Request.model_validate({"answer": "ok"})


def test_coverage_and_scope():
    line = POLICY.splitlines()[0]
    result = check(
        Request(
            reference=POLICY,
            answer=line + " All lamps may be returned.",
            required=[line],
        )
    )
    assert not result.missing_facts
    assert result.groundedness == 0.5


def test_claim_limit_before_call():
    with pytest.raises(CheckError, match="40 claims"):
        check(
            Request(reference=POLICY, answer="Claim. " * 41), lambda *_: pytest.fail()
        )


def test_cli_redaction(monkeypatch, tmp_path, capsys):
    path = tmp_path / "answer"
    path.write_text("PRIVATE" * 1000)
    monkeypatch.setattr(
        sys, "argv", ["grounded", "--reference", str(path), "--answer", str(path)]
    )
    assert run() == 2
    captured = capsys.readouterr()
    assert not captured.out and "PRIVATE" not in captured.err


@pytest.mark.parametrize(
    "answer", sorted((DATA / "answers").glob("*.txt")), ids=lambda p: p.stem
)
def test_question_report(answer, monkeypatch, capsys):
    question = "What is the return policy?"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "grounded",
            "--reference",
            str(DATA / "policies/returns.txt"),
            "--answer",
            str(answer),
            "--question",
            question,
        ],
    )
    assert run() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["question"] == question
    assert report["answer"] == answer.read_text().strip()
    assert report["groundedness_percent"] == round(report["groundedness"] * 100, 2)
    if answer.stem == "12_combined":
        assert report["groundedness_percent"] == 25


def test_informal_refund_answer():
    r = check(
        Request(
            reference=POLICY,
            answer="yes u can get refund in 3 days, we give 10 days refund",
        )
    )
    assert [c.claim for c in r.claims] == [
        "yes u can get refund in 3 days",
        "we give 10 days refund",
    ]
    assert r.groundedness_percent == 0
    assert "0 of 2 claims" in r.score_explanation


def test_keep_condition():
    s = "If the product is unused, you can return it."
    assert check(Request(reference=s, answer=s)).groundedness_percent == 100


def test_score_counts_claims_instead_of_rules():
    answer = "The customer pays return postage. Refunds take 2 business days. Lamp returns earn store credit. Saturn has rings."
    assert (
        check(
            Request(reference=POLICY + "Another rule.", answer=answer)
        ).groundedness_percent
        == 25
    )


@pytest.mark.parametrize(
    "text",
    [
        "return on day 31",
        "return within 29 days",
        "return window is 29 days",
        "refund in 29 days",
        "return in 29 business days",
    ],
)
def test_wrong_time_is_not_a_day_in_the_window(text):
    from grounded.checker import timing_matches

    assert not timing_matches(text, POLICY.splitlines()[0].lower())
