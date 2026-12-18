"""Adapt the existing CLI's inputs to web requests. Run from the repository root."""

import json
import os
from pathlib import Path

from grounded import CheckError, OpenRouter, Request, check

from .schemas import Submission

DATA = Path("data")
QUESTIONS = {
    "supported": "Who pays the return postage?",
    "unsupported": "Will I receive store credit for returning my lamp?",
    "mixed": "How long does a refund take, and will I receive store credit?",
}


def policy():
    return (DATA / "policies/returns.txt").read_text(encoding="utf-8")


def mode():
    if os.getenv("GROUNDCHECK_OFFLINE") == "1":
        return "offline"
    try:
        OpenRouter.configured()
    except CheckError:
        return "offline"
    return "live"


def label(verdicts):
    kinds = set(verdicts)
    if kinds == {"SUPPORTED"}:
        return "Fully Supported"
    if "SUPPORTED" in kinds:
        return "Partially Supported"
    if "CONTRADICTED" in kinds:
        return "Contradicted"
    if kinds == {"OFF_TOPIC"}:
        return "Off Topic"
    return "Unsupported"


def cases():
    fixtures = json.loads((DATA / "examples/cases.json").read_text(encoding="utf-8"))
    return [
        {
            **c,
            "question": QUESTIONS[c["name"]],
            "title": label(c["expected"]),
            "expected_percent": 100
            * c["expected"].count("SUPPORTED")
            / len(c["expected"]),
        }
        for c in fixtures
        if c["name"] in QUESTIONS
    ]


def evaluate(submission: Submission, required=None):
    request = Request(
        reference="\n".join([policy().rstrip(), *submission.additions]),
        answer=submission.answer,
        required=required or [],
    )
    engine = mode()
    report = (
        check(request, OpenRouter.configured()) if engine == "live" else check(request)
    )
    return {
        **report.model_dump(),
        "overall": label([f.verdict for f in report.claims]),
        "mode": engine,
    }


def run_case(case):
    result = evaluate(
        Submission(question=case["question"], answer=case["answer"]),
        case.get("required"),
    )
    passed = [item["verdict"] for item in result["claims"]] == case[
        "expected"
    ] and result["groundedness_percent"] == case["expected_percent"]
    return {**result, "passed": passed}
