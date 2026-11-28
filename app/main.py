import os
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles

from .ai import (
    LANGUAGES,
    AnalysisError,
    analyze,
    ask_question,
    check_interactions,
    demo_answer,
    demo_interactions,
    demo_questions,
    demo_result,
    suggest_questions,
    translate_ui,
)
from .gemini import api_key, models
from .privacy import strip_metadata
from .schemas import (
    Analysis,
    AskRequest,
    AskResult,
    InteractionRequest,
    InteractionResult,
    QuestionsRequest,
    QuestionsResult,
    UiRequest,
    UiResult,
)

load_dotenv()

MAX_BYTES = 8 * 1024 * 1024

app = FastAPI(title="PillDecode")

HITS = defaultdict(deque)


def allow(key, limit, now):
    hits = HITS[key]
    while hits and now - hits[0] > 60:
        hits.popleft()
    if len(hits) >= limit:
        return False
    hits.append(now)
    return True


def rate_limit(request: Request):
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    ip = forwarded or (request.client.host if request.client else "unknown")
    now = time.monotonic()
    if len(HITS) > 1000:
        for key in [k for k, v in HITS.items() if k != "*" and (not v or now - v[-1] > 60)]:
            del HITS[key]
    per_ip = int(os.getenv("RATE_LIMIT_PER_MIN", "10"))
    overall = int(os.getenv("GLOBAL_RATE_LIMIT_PER_MIN", "12"))
    if not allow(ip, per_ip, now) or not allow("*", overall, now):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute.")


def has_key():
    return bool(api_key())


def normalize(language):
    return language if language in LANGUAGES else "en"


def sniff_type(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


async def guarded(func, *args):
    try:
        return await run_in_threadpool(func, *args)
    except AnalysisError as error:
        raise HTTPException(status_code=502, detail=str(error))


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_enabled": has_key(), "model": models()[0]}


@app.get("/api/demo", response_model=Analysis)
def demo(language: str = "en"):
    return demo_result(normalize(language))


@app.post("/api/analyze", response_model=Analysis, dependencies=[Depends(rate_limit)])
async def analyze_image(image: UploadFile = File(...), language: str = Form("en")):
    lang = normalize(language)
    data = await image.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The image is empty.")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The image is larger than 8 MB.")
    media_type = sniff_type(data)
    if not media_type:
        raise HTTPException(status_code=415, detail="Please upload a JPEG, PNG or WebP image.")
    data = strip_metadata(data, media_type)
    if not has_key():
        return demo_result(lang)
    return await guarded(analyze, data, media_type, lang)


@app.post("/api/interactions", response_model=InteractionResult, dependencies=[Depends(rate_limit)])
async def interactions(payload: InteractionRequest):
    lang = normalize(payload.language)
    if not has_key():
        return demo_interactions(payload.names, lang)
    return await guarded(check_interactions, payload.names, lang)


@app.post("/api/ask", response_model=AskResult, dependencies=[Depends(rate_limit)])
async def ask(payload: AskRequest):
    lang = normalize(payload.language)
    if not has_key():
        return demo_answer(lang)
    return await guarded(ask_question, payload.medicine, payload.question, lang, payload.context)


@app.post("/api/questions", response_model=QuestionsResult, dependencies=[Depends(rate_limit)])
async def questions(payload: QuestionsRequest):
    lang = normalize(payload.language)
    if not has_key():
        return demo_questions(lang)
    return await guarded(suggest_questions, payload.names, lang)


@app.post("/api/ui", response_model=UiResult, dependencies=[Depends(rate_limit)])
async def ui_strings(payload: UiRequest):
    lang = normalize(payload.language)
    if lang == "en":
        return UiResult(strings=payload.strings, source="builtin")
    if not has_key():
        raise HTTPException(status_code=503, detail="Interface translation needs the AI service. Showing English for now.")
    return UiResult(strings=await guarded(translate_ui, payload.strings, lang), source="ai")


if not os.getenv("VERCEL"):
    app.mount(
        "/",
        StaticFiles(directory=Path(__file__).resolve().parent.parent / "public", html=True),
        name="static",
    )
