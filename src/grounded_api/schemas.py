from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class Submission(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    answer: Annotated[str, StringConstraints(min_length=1, max_length=4000)]

    local: bool = False
    additions: list[
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
        ]
    ] = Field(default_factory=list, max_length=20)

    @field_validator("additions")
    @classmethod
    def valid_rules(cls, rules):
        if len({r.casefold() for r in rules}) != len(rules):
            raise ValueError("Duplicate rules")
        if any(not any(c.isalnum() for c in r) or not r.isprintable() for r in rules):
            raise ValueError("Enter one readable rule per line")
        return rules
