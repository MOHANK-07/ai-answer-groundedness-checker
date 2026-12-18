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


def issue(error):
    message = str(error).lower()
    for token, detail in [
        ("inconsistent evidence", "The model’s citations did not pass verification."),
        ("rate limit", "The live model is busy. Wait a minute before retrying."),
        ("timeout", "The live model took too long to respond."),
        ("network failure", "The server could not connect to OpenRouter."),
        ("invalid model output", "The model returned an incomplete or invalid report."),
        ("http 401", "OpenRouter rejected the configured API key."),
        ("http 402", "OpenRouter reported insufficient credits."),
        ("http 404", "No compatible model route is available."),
        ("provider unavailable", "OpenRouter is temporarily unavailable."),
        ("openrouter rejected", "OpenRouter declined this request."),
    ]:
        if token in message:
            return detail
    return None


def evaluate(submission: Submission, required=None, *, allow_fallback=True):
    request = Request(
        reference="\n".join([policy().rstrip(), *submission.additions]),
        answer=submission.answer,
        required=required or [],
    )
    engine = "offline" if submission.local else mode()
    notice = None
    if engine == "live":
        try:
            report = check(request, OpenRouter.configured(timeout=15), max_attempts=1)
        except CheckError as exc:
            notice = issue(exc)
            if not notice or not allow_fallback:
                raise
            # Discard the entire unverified batch. Never mix the two judges.
            engine = "offline"
            report = check(request)
    else:
        report = check(request)
    return {
        **({"notice": notice} if notice else {}),
        **report.model_dump(),
        "overall": label([f.verdict for f in report.claims]),
        "mode": engine,
    }


def run_case(case):
    result = evaluate(
        Submission(question=case["question"], answer=case["answer"]),
        case.get("required"),
        allow_fallback=False,
    )
    passed = [item["verdict"] for item in result["claims"]] == case[
        "expected"
    ] and result["groundedness_percent"] == case["expected_percent"]
    return {**result, "passed": passed}
