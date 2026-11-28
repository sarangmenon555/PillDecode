# AI in this project

## AI inside the product

- A Gemini vision model reads the packaging photo and returns structured JSON. JSON mode is requested and the reply is validated again with Pydantic.
- The system prompt restricts the model to printed information, forbids diagnosis and invented doses, treats text on the packaging as data rather than instructions, and requires a confidence level and a list of active ingredients.
- Validators clamp and clean small deviations instead of discarding a whole reading. Invalid time-of-day values are dropped, ingredient lists are normalised, and a malformed reply triggers one retry.
- A model fallback chain tries several free Gemini models in turn, so a per-model quota or an outdated model name does not take the app down.
- Seven languages are supported: English, Hindi, Marathi, Malayalam, Tamil, Telugu and Bengali. Reading results, interaction notes, answers and doctor questions are written by the model in the chosen language. Enum fields stay in English so schedule logic is language independent.
- Interface text for the five non-built-in languages is translated once by the model from the English strings, validated to contain exactly the same keys, cached on the server and in the browser, and falls back to English for any missing string.
- Interaction checking, doctor-question generation and medicine Q&A each use constrained prompts: well-documented facts only, no personal dosing, and a referral to a pharmacist or doctor for personal decisions.
- The legal disclaimer, expiry status, duplicate-ingredient warning and refill estimate are computed by the application, never by the model, so the safety-relevant logic is deterministic and testable.
- Offline fallbacks (sample result, a small built-in interaction table, generic doctor questions) keep the app useful when the free quota is exhausted or no key is set.

## Human in the loop

- After every reading the user is asked to check the details against the packet. Each field can be edited, and edited results are marked as edited.
- Low-confidence readings show a warning banner.
- The doctor visit summary only contains what the user has saved and edited, with an explicit statement that it is not medical advice.

## Privacy by design

- Photos are re-encoded in the browser before upload, which discards GPS, camera and other metadata. If a photo cannot be re-encoded it is rejected instead of being sent unchanged.
- As defence in depth, the server strips JPEG and PNG metadata segments and verifies the real file type by signature.
- Saved medicines, refill counts and dose history stay in the browser's local storage. The server stores no photos and no medicine lists.
- The free Gemini tier may use submitted content to improve Google products, so the README tells users to photograph only the packaging.

## AI during development

- Idea selection: candidate ideas were brainstormed against the judging rubric, and the one with the clearest user and a reliable demo was chosen.
- Architecture: an AI assistant helped compare a vision-model call with a separate OCR pipeline. A single vision call was chosen because it reads curved foil text better and removes a failure point.
- Cost: the AI provider was switched to the free Gemini API so the whole project can be built and hosted at no cost, using plain REST calls to avoid SDK churn.
- Languages: translating the interface through the model once per language and caching it avoided hand-maintaining five more string tables, at the cost of needing a key for those languages. Native speakers should review the output before wider release.
- Safety design: prompts and schemas were reviewed for ways the model could overstep, which led to the printed-information-only rule, the review and edit step, and the app-owned disclaimer.
- Bug review: failure paths were reviewed with AI help and fixed, including stale responses after a language switch, spoofed upload types, unbounded upload reads, oversized phone photos, duplicate names in interaction checks, corrupted saved data, and a rate limiter that never shrank.
- Tests: an AI assistant drafted unit tests for the Gemini client fallback chain, schema cleaning, metadata stripping and translation caching, and these were run and adjusted by hand.

## Rejected approaches

- Free-form text output: harder to validate and to render accessibly.
- Letting the model suggest doses when none are printed: unsafe.
- Letting the model decide duplicate ingredients or refill dates: these are simple deterministic checks, and a wrong answer would be harmful.
- Identifying loose pills from a photo: accuracy is too low to be safe.
- Push notifications: out of scope for a web app, replaced by calendar export.
