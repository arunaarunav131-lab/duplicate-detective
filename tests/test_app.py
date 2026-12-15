from pathlib import Path

import pytest
import requests

from duplicate_detective import explain as explain_module
from duplicate_detective.app import create_app

SHOP = Path(__file__).resolve().parent.parent / "samples" / "shop"


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return create_app({"shop": SHOP}).test_client()


def test_report(client):
    report = client.get("/api/report?workspace=shop").get_json()
    assert len(report["endpoints"]) == 34 and len(report["groups"]) == 10
    assert len(client.get("/api/report?threshold=0.8").get_json()["groups"]) < 10


def test_search_finds_the_refund_endpoint(client):
    results = client.post("/api/search", json={"query": "refund a payment"}).get_json()["results"]
    assert "refund" in results[0]["endpoint"]["path"]


@pytest.mark.parametrize("url", ["/api/report?workspace=../../etc", "/api/report?threshold=abc", "/api/report?threshold=nan"])
def test_bad_report_requests(client, url):
    assert client.get(url).status_code in (400, 404)


@pytest.mark.parametrize("body", [[], {"a": 0}, {"a": -1, "b": 2}, {"a": 0, "b": 9999}, {"a": True, "b": 1}, {"workspace": ["x"]}])
def test_bad_explain_requests(client, body):
    assert client.post("/api/explain", json=body).status_code in (400, 404)


def test_explains_without_a_language_model(client):
    answer = client.post("/api/explain", json={"a": 0, "b": 1}).get_json()
    assert answer["source"] == "rules" and answer["reason"]


class FakeReply:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self.content}}]}


@pytest.mark.parametrize("content, source", [
    ('```json\n{"verdict": "duplicate", "reason": "Same.", "suggestion": "Merge."}\n```', "llm"),
    ("I think they match", "rules"),
    (None, "rules"),
])
def test_language_model_reply_or_fallback(client, monkeypatch, content, source):
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "http://llm.invalid")
    monkeypatch.setattr(explain_module.requests, "post", lambda *a, **k: FakeReply(content))
    assert client.post("/api/explain", json={"a": 0, "b": 1}).get_json()["source"] == source


def test_language_model_outage_falls_back(client, monkeypatch):
    def down(*args, **kwargs):
        raise requests.ConnectionError
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "http://llm.invalid")
    monkeypatch.setattr(explain_module.requests, "post", down)
    assert "ConnectionError" in client.post("/api/explain", json={"a": 0, "b": 1}).get_json()["note"]
