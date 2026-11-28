import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.ai import extract_json, parse_analysis
from app import main as main_module
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_limiter(monkeypatch):
    main_module.HITS.clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    yield
    main_module.HITS.clear()


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_demo_languages(lang):
    body = client.get("/api/demo", params={"language": lang}).json()
    assert body["language"] == lang
    assert body["source"] == "demo"
    assert len(body["medicines"]) == 2


def test_unknown_language_falls_back_to_english():
    assert client.get("/api/demo", params={"language": "xx"}).json()["language"] == "en"


def test_extract_json_strips_fences():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_parse_filters_invalid_timing():
    payload = {"readable": True, "medicines": [{"name": "X", "timing": ["noon", "Morning", "morning"]}]}
    assert parse_analysis(json.dumps(payload), "en").medicines[0].timing == ["morning"]


def test_parse_requires_name():
    with pytest.raises(ValidationError):
        parse_analysis(json.dumps({"readable": True, "medicines": [{"timing": []}]}), "en")


def test_parse_clamps_and_defaults():
    payload = {"readable": True, "medicines": [{"name": "X", "times_per_day": 99, "strength": None, "confidence": "??"}]}
    medicine = parse_analysis(json.dumps(payload), "en").medicines[0]
    assert (medicine.times_per_day, medicine.strength, medicine.confidence) == (6, "", "medium")


def test_extract_json_rejects_non_object():
    with pytest.raises(ValueError):
        extract_json("[1, 2]")


def test_parse_accepts_valid_payload():
    payload = {"readable": True, "medicines": [{"name": "X", "timing": ["morning"]}]}
    assert parse_analysis(json.dumps(payload), "hi").language == "hi"


def test_analyze_without_key_uses_demo(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    response = client.post(
        "/api/analyze",
        files={"image": ("strip.png", b"\x89PNG\r\n\x1a\n" + b"0" * 16, "image/png")},
        data={"language": "hi"},
    )
    assert response.status_code == 200
    assert response.json()["source"] == "demo"


def test_rejects_non_image():
    response = client.post(
        "/api/analyze",
        files={"image": ("a.txt", b"hello", "text/plain")},
        data={"language": "en"},
    )
    assert response.status_code == 415


def test_rejects_empty_file():
    response = client.post(
        "/api/analyze",
        files={"image": ("a.png", b"", "image/png")},
        data={"language": "en"},
    )
    assert response.status_code == 400


def test_interactions_known_pair():
    body = client.post("/api/interactions", json={"names": ["Aspirin", "Ibuprofen"], "language": "en"}).json()
    assert body["interactions"][0]["severity"] == "moderate"
    assert body["source"] == "demo"


def test_interactions_no_pair_hindi():
    body = client.post("/api/interactions", json={"names": ["Paracetamol", "Cetirizine"], "language": "hi"}).json()
    assert body["interactions"] == []
    assert body["note"]


def test_interactions_need_two_names():
    assert client.post("/api/interactions", json={"names": ["Aspirin"]}).status_code == 422


def test_ask_demo():
    body = client.post("/api/ask", json={"medicine": "Paracetamol", "question": "Can I take it after food?", "language": "hi"}).json()
    assert body["source"] == "demo"


def test_ask_rejects_short_question():
    assert client.post("/api/ask", json={"medicine": "X", "question": "a"}).status_code == 422


def test_rate_limit(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "2")
    payload = {"medicine": "Paracetamol", "question": "Is it safe daily?"}
    codes = [client.post("/api/ask", json=payload).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_spoofed_content_type_rejected():
    response = client.post(
        "/api/analyze",
        files={"image": ("a.png", b"not really an image", "image/png")},
        data={"language": "en"},
    )
    assert response.status_code == 415


def test_interactions_reject_duplicate_names():
    assert client.post("/api/interactions", json={"names": ["Aspirin", "aspirin"]}).status_code == 422


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_questions_demo(lang):
    body = client.post("/api/questions", json={"names": ["Paracetamol"], "language": lang}).json()
    assert body["source"] == "demo"
    assert len(body["questions"]) >= 4


def test_demo_confidence_is_high():
    assert client.get("/api/demo").json()["medicines"][0]["confidence"] == "high"


@pytest.mark.parametrize("lang", ["ml", "ta", "te", "bn", "mr"])
def test_new_languages_accepted_with_english_demo_fallback(lang):
    body = client.get("/api/demo", params={"language": lang}).json()
    assert body["language"] == lang
    assert body["medicines"][0]["name"] == "Paracetamol"
    assert client.post("/api/questions", json={"names": ["X"], "language": lang}).json()["questions"]


def test_ui_needs_key_for_translation():
    assert client.post("/api/ui", json={"language": "ml", "strings": {"a": "Hello"}}).status_code == 503


def test_ui_english_passthrough():
    assert client.post("/api/ui", json={"language": "en", "strings": {"a": "Hello"}}).json()["strings"] == {"a": "Hello"}


def test_ui_rejects_huge_payload():
    assert client.post("/api/ui", json={"language": "ml", "strings": {"a": "x" * 13000}}).status_code == 422


def test_ui_translation_with_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(main_module, "translate_ui", lambda strings, lang: {k: "t-" + v for k, v in strings.items()})
    body = client.post("/api/ui", json={"language": "ta", "strings": {"a": "Hello"}}).json()
    assert body["strings"] == {"a": "t-Hello"}
