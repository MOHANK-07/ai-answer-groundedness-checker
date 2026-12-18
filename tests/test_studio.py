import pytest
from pydantic import ValidationError

from grounded.studio import ANSWERS, graph


@pytest.mark.parametrize("name", ANSWERS)
def test_studio_samples(name):
    result = graph.invoke({"sample": name})["result"]
    assert result["claims"]
    if name == "12_combined":
        assert result["groundedness"] == 0.25
    if name == "10_missing_postage":
        assert result["missing_facts"] == ["The customer pays return postage."]


def test_custom():
    data = {"reference": "Dogs are welcome.", "answer": "Dogs are welcome."}
    assert graph.invoke(data)["result"]["groundedness"] == 1


def test_restrict_sample_names():
    with pytest.raises(ValidationError):
        graph.invoke({"sample": "../../.env"})
