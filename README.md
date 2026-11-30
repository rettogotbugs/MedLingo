# MedLingo — Healthcare without language barriers.

> **India-first, voice-first multilingual healthcare communication platform built for the Scaler School × Wispr Voice AI Hackathon (Build for Bharat).**

> **Disclaimer**: MedLingo assists with multilingual communication and patient information organisation. It does not diagnose conditions or replace professional medical judgement.

---

## 1. Wispr Flow First Architecture (Final Round 2)

MedLingo uses **Wispr Flow** as the primary speech input layer across Patient Intake (`Tell us what brought you here`) and After-Visit Care (`Dictate the instructions given to the patient`) without pretending direct SDK integration or altering patient-dictated words:

- **Primary Input (`wispr_flow_text_field`) + Manual Keyboard Fallback**:
  - Wispr Flow inserts speech-recognized text directly into focused accessible `<textarea>` fields (supporting Assamese, Bengali, Hindi, Hinglish, and English).
  - React collects and validates dictated text cleanly; FastAPI preserves original scripts/dosages verbatim while running local **Python NLLB-200 (`facebook/nllb-200-distilled-600M`)** translation and non-diagnostic structured extraction.
  - Missing or unstated clinical facts remain explicitly marked `Unknown / Not Documented`.
  - After-Visit Care requires explicit clinician approval before releasing patient-facing instructions or generating the printable visit card, preserving drug names, dosages, units, and dates verbatim.
- **Secondary Optional Local Audio Route (`optional_local_asr`)**:
  - Preserves browser `MediaRecorder` / audio upload + `ffmpeg` normalization + `Systran/faster-whisper-small` transcription with honest quality statuses (`Ready for review`, `Needs correction`, `Unable to transcribe reliably`) and mandatory patient review before translation.
- **Demo Mode (`demo_scenario`)**:
  - Clearly labelled preloaded synthetic scenarios completely separated from Wispr-dictated or uploaded audio inputs.
- **Translation Limitations & Docker Note**:
  - `facebook/nllb-200-distilled-600M` is a general-domain neural model (not clinically fine-tuned) and may require clinician verification on mixed Hinglish or unit conversions (e.g. `°F`).
  - The base `docker-compose.yml` image bundles FastAPI + SQLite + React/Nginx (`zero-key` startup, `~100 MB` Python footprint) for Demo Mode & structured workflows; install `backend/requirements-ml.txt` + `python backend/scripts/install_models.py` locally to enable offline NLLB-200 / optional Whisper inference.

### Why `faster-whisper` + `NLLB-200` alongside AI4Bharat adapters?
We evaluated `ai4bharat/indic-conformer-600m-multilingual` and `ai4bharat/indictrans2-indic-en-dist-200M` on HuggingFace. Both repositories are currently `gated: auto` (requiring an authenticated HuggingFace account, license approval, and token). To guarantee **zero-key out-of-the-box execution** on Apple Silicon (`arm64`) while preserving clean provider abstractions for IndicConformer/IndicTrans2, MedLingo integrates `Systran/faster-whisper-small` and `facebook/nllb-200-distilled-600M` as verified zero-key local engines.

---

## 2. Language Support & Honest Test Status

| Tier | Languages | Testing & Runtime Status |
|---|---|---|
| **Tested Live (Local Models)** | **English, Hindi, Bengali** (ASR + Translation); **Assamese** (NLLB-200 Assamese↔English translation verified; Whisper ASR tested on Hindi/Bengali/English real speech + Assamese text/demo flow) | Executed via `pytest` against real WAV speech fixtures & `NLLB-200` |
| **NLLB-200 Translation Mapped (Untested in Audio)** | Gujarati, Kannada, Kashmiri, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, Urdu, Arabic, French, Spanish, German, Japanese, Mandarin Chinese, Portuguese, Russian | Mapped in `NLLB_LANG_MAP`; marked experimental until audio-tested |
| **Manual Assist** | Bodo (`brx`), Dogri (`doi`), Konkani (`kok`) | Not in NLLB-200 base map; requires manual entry or custom `IndicConformer` / `IndicTrans2` weights |

---

## 3. Setup & Running Locally

### Base Backend (Zero-Key, No Large Weights Required)

```bash
cd backend
python3 -m venv .venv        # or: uv venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Enable Local Voice AI Models (Apple Silicon / CPU, Zero API Keys)

Requires `ffmpeg` installed (`brew install ffmpeg` on macOS):

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-ml.txt
python scripts/install_models.py
```

Run all automated tests (core workflows, audio validation, live ASR & NLLB-200 translation):

```bash
cd backend
source .venv/bin/activate
pytest -v
```

### Frontend (React + TypeScript + Vite)

```bash
cd frontend
bun install                  # or: npm install
bun run dev                  # dev server on http://localhost:5173 (proxies /api -> :8000)
bun run build                # TypeScript check + production bundle
```

### Docker Compose (Default Zero-Key vs Optional NLLB-200 ML Profile)

#### 1. Default Lightweight Deployment (Zero API Keys, ~363 MB total)
Runs FastAPI + SQLite + React/Nginx (`http://localhost:3000`) with Wispr Flow text input, deterministic Hinglish normalization, structured clinical extraction, and synthetic Demo Mode:

```bash
cp .env.example .env         # optional; runs out-of-the-box with no API keys
docker compose up --build
```

- Frontend UI: `http://localhost:3000`
- Backend Health & Runtime Status: `http://localhost:8000/api/health`

#### 2. Optional Local NLLB-200 Translation Profile (`--profile ml`, Zero API Keys)
Adds CPU-only PyTorch + HuggingFace `transformers` (`backend/Dockerfile.ml`, ~1.66 GB image) and caches `facebook/nllb-200-distilled-600M` in the persistent `medlingo_hf_cache` Docker volume without bloating the default 363 MB base stack. `DISABLE_SAFETENSORS_CONVERSION=1` prevents downloading a duplicate `model.safetensors` conversion (~4.9 GB down to **~2.5 GB** download/cache; if your volume was initialized before this setting, prune or recreate `medlingo_hf_cache` once). Local Whisper (`faster-whisper`) remains excluded by default because Wispr Flow handles desktop dictation with zero container overhead:

```bash
# 1. Build the optional ML services
docker compose --profile ml build

# 2. Download NLLB-200 weights (~2.5 GB) once into the persistent medlingo_hf_cache volume
docker compose --profile ml run --rm backend-ml python scripts/install_models.py --nllb-only

# 3. Start the ML-enabled stack
docker compose --profile ml up -d
```

- ML-Enabled Frontend UI: `http://localhost:3001`
- ML-Enabled Backend Health & Runtime Status: `http://localhost:8001/api/health`
- First cold NLLB-200 translation takes ~6–7s on CPU to load weights into RAM; subsequent translations take ~2.5–4.5s.
- **Evaluator Security & Clinical Scope Note**: The Docker deployment is an unauthenticated local/hackathon sandbox using **strictly synthetic records**. Do not expose ports `3000`/`3001`/`8000`/`8001` directly to untrusted public networks or submit real PHI/PII. Configure `MEDLINGO_CORS_ORIGINS` if running behind a custom domain.

To also include optional `faster-whisper` local audio ASR inside the `ml` Docker image (adds `ffmpeg`, `ctranslate2`, and `faster-whisper`):

```bash
INSTALL_WHISPER=true docker compose --profile ml build
docker compose --profile ml run --rm backend-ml python scripts/install_models.py
```

---

## 4. Wispr Flow Manual Walkthrough & Synthetic Demo Dataset

1. **Preloaded Demo Scenarios** (zero setup, runs on both `:3000` base and `:3001` ML):
   - Open **New Patient Intake** -> Steps 1–3 (confirm consent) -> Step 4 **Demo Mode** -> test all scenarios (`Hinglish → English`, `Assamese → English`, `Bengali → Hindi`, `Hindi → English`) through Step 5 & Step 6, **Language Bridge**, and **After-Visit Care**.
   - Diverse synthetic test strings (including temperatures, drug dosages, dates, negations, and ambiguity cases) are documented in `docs/synthetic_demo_dataset.json`.
2. **Wispr Flow Dictation Walkthrough** (requires desktop Wispr Flow app on the presenter machine; test against `http://localhost:3001/` for live NLLB-200):
   - Open **New Patient Intake** -> complete Steps 1–3 (`Consent`).
   - On Step 4 (**Wispr Flow text field**), click **Focus dictation field** (or click inside the `<textarea>`), hold your Wispr Flow hotkey, speak a synthetic Hindi/Bengali/Assamese/Hinglish/English statement, and release so Wispr Flow inserts text into the field.
   - Click **Continue to review & translate** -> verify/correct any ASR misrecognitions in **Verify & correct statement** -> click **Translate & extract clinical details** -> confirm on Step 6.
   - Open **Language Bridge** -> review original vs `Neural ML · Local NLLB-200` output -> approve -> open **After-Visit Care** -> click **Focus field** -> dictate care instructions via Wispr Flow -> click **Approve & translate** -> test patient acknowledgement & Print/Download visit card.
