"""LangGraph runs a bounded verify/validate loop before releasing any score."""

import logging
import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from .checker import checked_explanation, offline, prepare, summarize, validate
from .models import CheckError, Finding, Report, Request
from .provider import Retry

log = logging.getLogger("grounded")


class State(TypedDict, total=False):
    request: Request
    claims: list[str]
    policy: list[str]
    attempt: int
    findings: list[Finding]
    report: Report
    explanation: str


def check(
    request: Request,
    judge=offline,
    *,
    sleep=time.sleep,
    max_attempts=3,
    require_explanation=False,
) -> Report:
    claims, policy = prepare(request)

    def verify(state: State):
        attempt = state["attempt"] + 1
        try:
            batch = judge(state["claims"], state["policy"])
            findings = validate(batch, state["claims"], state["policy"])
            explanation = checked_explanation(batch, claims, policy)
            if require_explanation and not explanation:
                raise Retry("invalid model output")
            return {
                "attempt": attempt,
                "findings": findings,
                "explanation": explanation,
            }
        except Retry as err:
            reason, delay = err.reason, err.delay
        except ValueError as exc:
            # Only log known validation categories, never provider content.
            if str(exc) in {
                "Missing citation",
                "Unrelated citation",
                "Conflicting evidence",
                "Identical evidence",
                "Unexpected citation",
                "Missing, reordered or duplicate claims",
            }:
                log.warning("validation=%s", str(exc))
            reason, delay = "inconsistent evidence", 0
        log.warning("attempt=%d status=%s", attempt, reason)
        if attempt >= max_attempts or judge is offline:
            raise CheckError(f"Cannot verify claims ({reason}). No score issued.")
        sleep(max(2 ** (attempt - 1), delay))
        return {"attempt": attempt}

    def report(state: State):
        return {
            "report": summarize(
                state["request"], state["findings"], state["explanation"]
            )
        }

    graph = StateGraph(State)
    graph.add_node("verify", verify)
    graph.add_node("report", report)
    graph.add_edge(START, "verify")
    graph.add_conditional_edges(
        "verify",
        lambda s: "report" if s.get("findings") else "verify",
        ["report", "verify"],
    )
    graph.add_edge("report", END)
    try:
        with tracing_context(enabled=False):
            result = graph.compile().invoke(
                {"request": request, "claims": claims, "policy": policy, "attempt": 0}
            )
        log.info("completed claims=%d attempts=%d", len(claims), result["attempt"])
        return result["report"]
    except CheckError:
        raise
    except Exception:
        raise CheckError("Unexpected verification failure. No score issued.") from None
