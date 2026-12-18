"""Local LangSmith Studio entry point. Run from the repository root."""

from enum import Enum
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import Field

from grounded import OpenRouter, Request, check
from grounded.models import Strict

DATA = Path("data")
POLICY = (DATA / "policies/returns.txt").read_text(encoding="utf-8").strip()
ANSWERS = {
    p.stem: p.read_text(encoding="utf-8").strip()
    for p in sorted((DATA / "answers").glob("*.txt"))
}
Sample = Enum("Sample", {name.upper(): name for name in ANSWERS}, type=str)


class Inputs(Strict):
    sample: Sample = Field(default=Sample("03_mixed"), strict=False)
    answer: str = Field(
        default="",
        max_length=4000,
        description="Optional custom answer overrides the sample.",
    )
    reference: str = Field(
        default=POLICY, max_length=20000, description="Policy to check against."
    )
    required: list[str] = Field(default_factory=list, max_length=20)
    live: bool = Field(
        default=False, description="Send policy and answer to OpenRouter."
    )


class Output(TypedDict):
    result: dict


class State(TypedDict, total=False):
    request: dict
    live: bool
    result: dict


def load_example(inputs: Inputs):
    answer = inputs.answer or ANSWERS[inputs.sample.value]
    required = inputs.required
    if (
        not inputs.answer
        and inputs.sample.value == "10_missing_postage"
        and inputs.reference == POLICY
        and not required
    ):
        required = [POLICY.splitlines()[1]]
    request = Request(reference=inputs.reference, answer=answer, required=required)
    return {"request": request.model_dump(), "live": inputs.live}


def evaluate(state: State):
    request = Request.model_validate(state["request"])
    report = (
        check(request, OpenRouter.configured()) if state["live"] else check(request)
    )
    return {"result": report.model_dump()}


builder = StateGraph(State, input_schema=Inputs, output_schema=Output)
builder.add_node("load_example", load_example)
builder.add_node("evaluate", evaluate)
builder.add_edge(START, "load_example")
builder.add_edge("load_example", "evaluate")
builder.add_edge("evaluate", END)
graph = builder.compile(name="AI Answer Groundedness Checker")
