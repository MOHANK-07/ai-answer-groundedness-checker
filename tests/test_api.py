import pytest
from fastapi.testclient import TestClient

from grounded import CheckError, Request, check
from grounded.checker import offline
from grounded.models import ModelBatch
from grounded_api import service
from grounded_api.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    def judge(claims, policy):
        return ModelBatch(
            decisions=offline(claims, policy).decisions,
            explanation="Simulated model explanation.",
        )

    monkeypatch.setattr(service.OpenRouter, "configured", lambda **kwargs: judge)
    return judge


def test_policy_and_report(fake_provider):
    assert client.get("/api/policy").json()["rules"] == service.policy().splitlines()
    answer = "Refunds take 2 business days."
    result = client.post(
        "/api/evaluate", json={"question": "When?", "answer": answer}
    ).json()
    assert result.pop("mode") == "live"
    assert result.pop("overall") == "Contradicted"
    assert (
        result
        == check(
            Request(reference=service.policy(), answer=answer), fake_provider
        ).model_dump()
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
    def fail(*_, **kwargs):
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
def test_no_score_on_model_failure(monkeypatch, cause):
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
    for path in ("/api/evaluate", "/api/test-cases/supported/run"):
        response = client.post(path, json=data)
        assert response.status_code == 502
        assert set(response.json()) == {"detail"}
    assert len(attempts) == 2
    assert client.post("/api/evaluate", json={**data, "local": True}).status_code == 422


def test_missing_config(monkeypatch):
    def missing(**kwargs):
        raise CheckError("Set OPENROUTER_MODEL and OPENROUTER_API_KEY.")

    monkeypatch.setattr(service.OpenRouter, "configured", missing)
    assert client.get("/api/health").json()["mode"] == "unavailable"
    assert (
        client.post(
            "/api/evaluate", json={"question": "When?", "answer": "Today."}
        ).status_code
        == 502
    )


def test_day_in_window(monkeypatch):
    def judge(claims, policy):
        assert len(claims) == 3
        return ModelBatch(
            decisions=[
                {"claim_id": i, "evidence_id": 0, "verdict": v}
                for i, v in enumerate(["SUPPORTED", "SUPPORTED", "CONTRADICTED"])
            ],
            explanation="The timing is correct but only unused lamps qualify.",
        )

    monkeypatch.setattr(service.OpenRouter, "configured", lambda **kwargs: judge)
    response = client.post(
        "/api/evaluate",
        json={
            "question": "Can I return my product, its day 29?",
            "answer": "yeah u can return the product in 29 days, we give 30 days return, with used product.",
        },
    )
    assert response.json()["groundedness_percent"] == 66.67


def test_render_quota_and_content_type(monkeypatch):
    import importlib

    module = importlib.import_module("grounded_api.main")
    monkeypatch.setattr(module, "hostname", "example.onrender.com")
    from collections import deque

    monkeypatch.setattr(module, "requests", deque())
    url = "/api/test-cases/supported/run"
    assert client.post(url).status_code == 415
    for _ in range(10):
        assert client.post(url, json={}).status_code == 200
    assert client.post(url, json={}).status_code == 429
    assert client.get("/api/health").status_code == 200
