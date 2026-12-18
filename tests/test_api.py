import pytest
from fastapi.testclient import TestClient

from grounded import CheckError, Request, check
from grounded_api import service
from grounded_api.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("GROUNDCHECK_OFFLINE", "1")


def test_policy_and_report():
    assert client.get("/api/policy").json()["rules"] == service.policy().splitlines()
    answer = "Refunds take 2 business days."
    result = client.post(
        "/api/evaluate", json={"question": "When?", "answer": answer}
    ).json()
    assert result.pop("mode") == "offline"
    assert result.pop("overall") == "Contradicted"
    assert (
        result == check(Request(reference=service.policy(), answer=answer)).model_dump()
    )


def test_example_runs():
    fixtures = client.get("/api/test-cases").json()
    assert [c["name"] for c in fixtures] == ["supported", "unsupported", "mixed"]
    for c in fixtures:
        r = client.post(f"/api/test-cases/{c['name']}/run").json()
        assert r["passed"] and r["overall"] == c["title"]
    assert client.post("/api/test-cases/unknown/run").status_code == 404


def test_failure_comparison(monkeypatch):
    case = service.cases()[0]
    case["answer"] = "Refunds take 2 business days."
    monkeypatch.setattr(service, "cases", lambda: [case])
    assert client.post("/api/test-cases/supported/run").json()["passed"] is False


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"answer": "x", "question": " "},
        {"answer": "x", "question": "x", "reference": "override"},
        {"answer": "x" * 4001, "question": "x"},
        {"answer": "!!", "question": "x"},
    ],
)
def test_invalid(data):
    assert client.post("/api/evaluate", json=data).status_code == 422


@pytest.mark.parametrize(
    "error,status", [(CheckError("private"), 502), (RuntimeError("private"), 500)]
)
def test_errors(monkeypatch, error, status):
    def fail(*_):
        raise error

    monkeypatch.setattr(service, "check", fail)
    r = client.post("/api/test-cases/mixed/run")
    assert r.status_code == status and "private" not in r.text
