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

## Run on Windows (PowerShell)

```powershell
git clone <your-repo-url>
cd pilldecode
.\run.ps1
```

Open http://localhost:8000. Put your key in `.env`, then restart `.\run.ps1`:

```
GEMINI_API_KEY=your-key
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| GEMINI_API_KEY | empty | Free key from Google AI Studio. Empty means demo mode |
| GEMINI_MODELS | three Gemini Flash models | Comma-separated models tried in order |
| RATE_LIMIT_PER_MIN | 10 | AI requests per IP per minute |
| GLOBAL_RATE_LIMIT_PER_MIN | 12 | AI requests per minute across all users |

## Deploy for free on Hugging Face Spaces

1. Create a new Space, choose the Docker SDK and the blank template.
2. Push this repository to the Space. The front matter at the top of this README (sdk: docker and app_port: 7860) tells Hugging Face to build the Dockerfile.
3. In the Space settings, add a secret named GEMINI_API_KEY.

## Run the tests

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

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

## Project layout

```
app/        FastAPI backend, Gemini client, schemas, demo data
static/     Single-page frontend
tests/      Pytest suite
evaluation/ Accuracy test harness and labelled-photo format
```

## Accuracy evaluation

The app can measure how well it reads real packaging. The harness runs labelled photos through the same code path as the website and scores each field against the answer you wrote down.

How to build the test set:

- Photograph 15 to 30 packs you own: strips, boxes and bottles, in good and poor light, flat and curved foil, English and regional-language packs.
- Photograph only the packaging. Do not include prescriptions, names, or addresses.
- Copy `evaluation/labels.example.json` to `evaluation/labels.json`, put the photos in `evaluation/images/`, and write what each pack actually says (name, strength, expiry, active ingredients, and the schedule only if it is printed).

Run it (needs `GEMINI_API_KEY` in `.env`; one photo every 6 seconds to stay inside the free quota):

```powershell
python -m evaluation.run_eval
```

What is scored: a labelled medicine counts as found when its name or an active ingredient matches. Strength ignores spacing and case, expiry is compared as month and year, and ingredients and schedule are compared as sets. A medicine is fully correct only when every labelled field is correct. The confidence table shows whether the model's own confidence rating can be trusted: high-confidence readings should be right more often than low-confidence ones.

The block below is overwritten automatically each time the harness runs, and the raw per-photo output is saved to `evaluation/results.json`.

<!-- ACCURACY:START -->
Not measured yet. Run the evaluation above and this table is filled in automatically.
<!-- ACCURACY:END -->

Limits of this test: the sample is small and chosen by the developer, so it shows how the app behaves on these packs, not a guarantee for every pack in the market.

## Privacy and limits

- On the free Gemini tier, Google may use submitted content to improve its products. Photograph only the medicine packaging, never prescriptions or labels showing personal details.
- Accuracy depends on photo quality. The app reports low confidence or unreadable images instead of guessing.
- The free quota is small. When it is used up the app shows a clear message and the demo and offline checks keep working.
- Not a substitute for a pharmacist or doctor.
