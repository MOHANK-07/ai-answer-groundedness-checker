"""Boundary types shared by the CLI, graph and provider."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Verdict = Literal["SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "OFF_TOPIC"]
Fact = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class Request(Strict):
    reference: str = Field(min_length=1, max_length=20000)
    answer: str = Field(min_length=1, max_length=4000)
    required: list[Fact] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def check_text(self):
        for text in (self.reference, self.answer):
            if not any(c.isalnum() for c in text) or "\0" in text:
                raise ValueError("Expected readable text")
        if any(f not in self.reference.splitlines() for f in self.required):
            raise ValueError("Required facts must be complete policy lines")
        if len(set(self.required)) != len(self.required):
            raise ValueError("Duplicate facts")
        return self


class Decision(Strict):
    claim_id: int
    verdict: Verdict
    evidence_id: int | None


class Batch(Strict):
    decisions: list[Decision]


class ModelBatch(Batch):
    explanation: str


class Finding(Strict):
    claim: str
    verdict: Verdict
    evidence: str | None


class Report(Strict):
    claims: list[Finding]
    missing_facts: list[str]
    groundedness: float
    groundedness_percent: float
    score_explanation: str


class CheckError(Exception):
    """Only fixed messages are safe to display."""
