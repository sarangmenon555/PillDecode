import os

import httpx


class AnalysisError(Exception):
    pass


BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.5-flash"
QUOTA_MESSAGE = "The free AI quota is used up for now. Please try again in a minute."


def api_key():
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""


def models():
    raw = os.getenv("GEMINI_MODELS") or os.getenv("GEMINI_MODEL") or DEFAULT_MODELS
    return [m.strip() for m in raw.split(",") if m.strip()]


def error_message(response):
    try:
        return str(response.json().get("error", {}).get("message", ""))
    except ValueError:
        return ""


def extract_text(data):
    candidates = data.get("candidates") or []
    if not candidates:
        raise AnalysisError("The AI service returned no answer. Please try again.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    return "".join(p.get("text") or "" for p in parts).strip()


def generate(system, parts, max_tokens=2048, json_mode=False):
    config = {"maxOutputTokens": max_tokens, "temperature": 0.2}
    if json_mode:
        config["responseMimeType"] = "application/json"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": config,
    }
    headers = {"x-goog-api-key": api_key()}
    failure = "The AI service is unavailable. Please try again."
    for model in models():
        try:
            response = httpx.post(BASE_URL + model + ":generateContent", json=body, headers=headers, timeout=45.0)
        except httpx.HTTPError:
            failure = "The AI service could not be reached. Please try again."
            continue
        status = response.status_code
        if status == 200:
            return extract_text(response.json())
        if status in (401, 403) or (status == 400 and "api key" in error_message(response).lower()):
            raise AnalysisError("The Gemini API key was rejected. Check GEMINI_API_KEY.")
        if status == 400:
            raise AnalysisError("The AI service could not process this request.")
        if status == 429:
            failure = QUOTA_MESSAGE
    raise AnalysisError(failure)
