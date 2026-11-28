---
title: PillDecode
sdk: docker
app_port: 7860
---

# PillDecode

A web app that lets a person photograph a medicine strip, blister pack or box and get a plain-language explanation in English, Hindi, Marathi, Malayalam, Tamil, Telugu or Bengali: what the medicine is commonly used for, how it is printed to be taken, cautions, expiry status, and a reminder schedule.

Intended users: elderly people, caregivers, and anyone who struggles with small print on packaging. The tool only explains what is printed on the packaging. It does not diagnose or give medical advice.

## Features

- Photo reading in English, Hindi, Marathi, Malayalam, Tamil, Telugu and Bengali with structured, validated AI output
- Review and edit step: correct the name, strength, expiry, instructions and schedule before saving
- Duplicate ingredient warning across saved medicines, including combination tablets
- Refill tracker: tablets left, estimated days remaining, and automatic counting as doses are ticked off
- Doctor visit summary: a one-page printout (save as PDF) with medicines, schedule and questions to ask
- Confidence rating on every reading, with a warning banner when text was hard to read
- Expiry status badge (in date, expires soon, expired)
- My medicines: save results in the browser
- Interaction check across saved medicines, with an offline fallback for well-known pairs
- Questions to ask your doctor, generated for the saved medicines
- Ask a question about a medicine, with voice input where the browser supports it
- Read aloud in English or Hindi using the browser speech engine
- Today view with dose check-off and progress, WhatsApp share and copy of the schedule
- Reminder calendar file, printable summary, adjustable text size, light and dark themes
- Photos are re-encoded in the browser, which removes location and camera data; the server also strips JPEG and PNG metadata and verifies uploads by file signature
- Per-IP and global rate limits that protect the free AI quota

## Free to build and run

- AI: Google Gemini API free tier. Create a key at https://aistudio.google.com/apikey, no billing needed.
- Hosting: Hugging Face Spaces (Docker, free CPU) or your own PC.
- Everything else is open source: FastAPI, plain HTML and JavaScript.

Free-tier limits and model names change without notice. The app tries each model listed in GEMINI_MODELS in order and moves on when one is out of quota or unavailable. Check https://aistudio.google.com/rate-limit and update the list if a model name stops working.

Without a key the app runs in demo mode with a sample result in English and Hindi. The other languages need a key, because their interface text is translated by the AI once per language and then cached in the browser.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/health | Status, whether AI is enabled, first model |
| GET | /api/demo?language=en or hi | Sample result |
| POST | /api/analyze | Multipart fields: image, language |
| POST | /api/interactions | JSON: names (2 to 10), language |
| POST | /api/ask | JSON: medicine, question, context, language |
| POST | /api/questions | JSON: names, language |
| POST | /api/ui | JSON: language, strings. Translates the interface for non-built-in languages and caches the result |