from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class Submission(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    answer: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
