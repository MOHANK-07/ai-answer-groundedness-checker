"""Adapt the existing CLI's inputs to web requests. Run from the repository root."""

import json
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
    try:
        OpenRouter.configured()
    except CheckError:
        return "unavailable"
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


def issue(error):
    message = str(error).lower()
    for token, detail in [
        (
            "openrouter_model",
            "AI evaluation requires a configured OpenRouter model and key.",
        ),
        ("inconsistent evidence", "The model’s citations did not pass verification."),
        ("rate limit", "The live model is busy. Wait a minute before retrying."),
        ("timeout", "The live model took too long to respond."),
        ("network failure", "The server could not connect to OpenRouter."),
        (
            "invalid explanation",
            "The AI explanation could not be verified. Try shorter, separate claims.",
        ),
        ("empty report", "The AI returned no report. Please retry."),
        (
            "malformed report",
            "The AI report did not match the required format. Please retry.",
        ),
        ("truncated report", "The AI response was cut off. Try a shorter answer."),
        (
            "interrupted response",
            "The AI stopped before finishing the evaluation. Please retry.",
        ),
        (
            "invalid provider response",
            "OpenRouter did not return a readable response. Please retry.",
        ),
        ("http 401", "OpenRouter rejected the configured API key."),
        ("http 402", "OpenRouter reported insufficient credits."),
        ("http 404", "No compatible model route is available."),
        ("provider unavailable", "OpenRouter is temporarily unavailable."),
        ("openrouter rejected", "OpenRouter declined this request."),
    ]:
        if token in message:
            return detail
    return None


def evaluate(submission: Submission, required=None):
    request = Request(
        reference="\n".join([policy().rstrip(), *submission.additions]),
        answer=submission.answer,
        required=required or [],
    )
    judge = OpenRouter.configured(timeout=20)
    report = check(
        request, judge, max_attempts=2, require_explanation=True, repair_report=True
    )
    return {
        **report.model_dump(),
        "overall": label([f.verdict for f in report.claims]),
        "mode": "live",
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
