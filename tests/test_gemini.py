import json

import pytest

from app import ai, gemini


class Fake:
    def __init__(self, status, body):
        self.status_code = status
        self.body = body

    def json(self):
        return self.body


def ok(text):
    return Fake(200, {"candidates": [{"content": {"parts": [{"text": text}]}}]})


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODELS", "a,b")


def recorder(monkeypatch, responses):
    seen = []

    def fake_post(url, **kwargs):
        seen.append(url.rsplit("/", 1)[1].split(":")[0])
        return responses[len(seen) - 1]

    monkeypatch.setattr(gemini.httpx, "post", fake_post)
    return seen


def test_falls_back_to_next_model_on_quota(configured, monkeypatch):
    seen = recorder(monkeypatch, [Fake(429, {}), ok("hello")])
    assert gemini.generate("s", [{"text": "x"}]) == "hello"
    assert seen == ["a", "b"]


def test_all_models_quota_exhausted(configured, monkeypatch):
    recorder(monkeypatch, [Fake(429, {}), Fake(429, {})])
    with pytest.raises(gemini.AnalysisError, match="quota"):
        gemini.generate("s", [{"text": "x"}])


def test_invalid_key_stops_immediately(configured, monkeypatch):
    seen = recorder(monkeypatch, [Fake(403, {})])
    with pytest.raises(gemini.AnalysisError, match="API key"):
        gemini.generate("s", [{"text": "x"}])
    assert seen == ["a"]


def test_bad_key_reported_as_400(configured, monkeypatch):
    recorder(monkeypatch, [Fake(400, {"error": {"message": "API key not valid"}})])
    with pytest.raises(gemini.AnalysisError, match="API key"):
        gemini.generate("s", [{"text": "x"}])


def test_empty_candidates(configured, monkeypatch):
    recorder(monkeypatch, [Fake(200, {"candidates": []})])
    with pytest.raises(gemini.AnalysisError):
        gemini.generate("s", [{"text": "x"}])


def test_model_list_default_and_override(monkeypatch):
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert len(gemini.models()) >= 2
    monkeypatch.setenv("GEMINI_MODELS", " x , y ")
    assert gemini.models() == ["x", "y"]


def test_analyze_retries_after_malformed_reply(monkeypatch):
    good = json.dumps({"readable": True, "medicines": [{"name": "X"}]})
    replies = iter(["not json", good])
    monkeypatch.setattr(ai, "generate", lambda *args, **kwargs: next(replies))
    assert ai.analyze(b"img", "image/png", "en").medicines[0].name == "X"


def test_analyze_gives_up_after_two_bad_replies(monkeypatch):
    monkeypatch.setattr(ai, "generate", lambda *args, **kwargs: "nope")
    with pytest.raises(gemini.AnalysisError):
        ai.analyze(b"img", "image/png", "en")


def test_api_error_becomes_502(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai, "generate", lambda *args, **kwargs: (_ for _ in ()).throw(gemini.AnalysisError("down")))
    response = TestClient(app).post("/api/questions", json={"names": ["X"], "language": "en"})
    assert response.status_code == 502


def test_translate_ui_fills_missing_keys_and_caches(monkeypatch, tmp_path):
    monkeypatch.setattr(ai, "CACHE_DIR", tmp_path)
    ai.UI_CACHE.clear()
    calls = []

    def fake_model(*args, **kwargs):
        calls.append(1)
        return json.dumps({"a": "translated"})

    monkeypatch.setattr(ai, "call_model", fake_model)
    first = ai.translate_ui({"a": "Hello", "b": "Bye"}, "ml")
    assert first == {"a": "translated", "b": "Bye"}
    ai.UI_CACHE.clear()
    assert ai.translate_ui({"a": "Hello", "b": "Bye"}, "ml") == first
    assert len(calls) == 1


def test_translate_ui_rejects_garbage(monkeypatch, tmp_path):
    monkeypatch.setattr(ai, "CACHE_DIR", tmp_path)
    ai.UI_CACHE.clear()
    monkeypatch.setattr(ai, "call_model", lambda *a, **k: "nope")
    with pytest.raises(gemini.AnalysisError):
        ai.translate_ui({"a": "Hello"}, "ta")


def test_ingredients_are_cleaned():
    payload = {"readable": True, "medicines": [{"name": "X", "ingredients": ["Paracetamol ", " paracetamol", "Cetirizine"]}]}
    assert ai.parse_analysis(json.dumps(payload), "en").medicines[0].ingredients == ["paracetamol", "cetirizine"]
