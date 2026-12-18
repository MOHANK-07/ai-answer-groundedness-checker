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


def test_custom_rule_is_request_local():
    rule = "A receipt is required for a lamp return."
    data = {"question": "Do I need a receipt?", "answer": rule}
    actual = client.post("/api/evaluate", json={**data, "additions": [rule]}).json()
    assert actual["groundedness_percent"] == 100
    assert actual["claims"][0]["evidence"] == rule
    assert client.post("/api/evaluate", json=data).json()["groundedness_percent"] == 0
    assert rule not in client.get("/api/policy").json()["rules"]
    assert client.delete("/api/policy").status_code == 405


def test_custom_cannot_replace_refund_period():
    claim = "Refunds take 2 business days."
    result = client.post(
        "/api/evaluate",
        json={"question": "When?", "answer": claim, "additions": [claim]},
    )
    assert result.json()["claims"][0]["verdict"] == "CONTRADICTED"


@pytest.mark.parametrize(
    "rules", [[""], ["a\nb"], ["a", "A"], ["x" * 501], [str(i) for i in range(21)]]
)
def test_invalid_additions(rules):
    assert (
        client.post(
            "/api/evaluate",
            json={"question": "When?", "answer": "Today.", "additions": rules},
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "cause", ["timeout", "rate limit", "network failure", "inconsistent evidence"]
)
def test_manual_fallback_is_distinct_from_live_test(monkeypatch, cause):
    attempts = []

    def rejected(*args):
        from grounded.provider import Retry

        attempts.append(1)
        if cause == "inconsistent evidence":
            raise ValueError("Unrelated citation")
        raise Retry(cause)

    monkeypatch.setattr(service, "mode", lambda: "live")
    monkeypatch.setattr(service.OpenRouter, "configured", lambda **kwargs: rejected)
    data = {"question": "When?", "answer": "Refunds take 7 business days."}
    result = client.post("/api/evaluate", json=data).json()
    assert len(attempts) == 1
    assert result["mode"] == "offline" and result["notice"]
    assert result["groundedness_percent"] == 100
    assert client.post("/api/test-cases/supported/run").status_code == 502
    assert len(attempts) == 2
    local = client.post("/api/evaluate", json={**data, "local": True}).json()
    assert local["mode"] == "offline" and "notice" not in local and len(attempts) == 2
