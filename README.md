# CyberShield-EDU 🛡️

**An AI-assisted cybersecurity protection and awareness platform designed to help students detect online scams, phishing links, and fraudulent documents.**

![Status](https://img.shields.io/badge/Status-v2.0.0--Interview--Ready-brightgreen)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![ML](https://img.shields.io/badge/AI-NLP--%2B--Heuristics-FF9900)
![License](https://img.shields.io/badge/License-MIT-blue)

---

## 📌 Executive Summary

Students are frequently targeted by scams involving fake internships, fraudulent scholarships, and phishing links. **CyberShield-EDU** provides a unified digital safety dashboard that analyzes suspicious content across four media types — text, URLs, PDFs, and images — using layered heuristic pattern matching, domain trust lookups, computer vision/OCR forensics, optional HuggingFace transformer inference, external threat intelligence, and multi-modal correlation logic. Beyond detection, the platform includes a gamified security academy, quizzes, community scam reporting, and an admin dashboard.

---

## ✨ Core Capabilities & Verified Behavior (v2.0.0)

### 1. 🧠 Multi-Modal Scam Detection
Four detection engines exposed via FastAPI routes:
- **Text Engine (`/api/v1/detect/text`)** — Runs `TextDetectorService` with dynamic keyword/regex patterns (`PatternService`), brand-impersonation checks (`TrustService`), and social-engineering role/action conflict rules. Looks for local fine-tuned weights in `backend/app/ai_models/scam_detector_v1/` (config/tokenizer shipped; weights omitted from Git to keep the repo lightweight) and defaults to a **deterministic heuristic-first baseline** unless local weights are provided or `ENABLE_REMOTE_HF_MODEL=true` (which loads `distilbert-base-multilingual-cased`).
- **URL Engine (`/api/v1/detect/url`)** — Multi-layer URL analyzer (`URLDetectorService`):
  1. **Shield of Trust (`VerifiedProvider` DB lookup)**: `-0.50` risk offset for verified institutions.
  2. **Dynamic Pattern Engine**: TLD, domain, and keyword rules (`PatternService`).
  3. **Insecure Protocol Check**: HTTP adds `+0.10`.
  4. **Link Shortener Check**: Known shorteners (`bit.ly`, `tinyurl.com`, `t.co`, etc.) add `+0.20`.
  5. **Typosquatting (Levenshtein ≤ 2)**: Compares root label against 8 configured `POPULAR_DOMAINS` (`+0.40`).
  6. **Shannon Entropy (DGA)**: Flags domains with entropy > 4.0 (`+0.25`).
  7. **Unicode Homoglyph Detection**: Flags deceptive non-ASCII lookalikes (`+0.60`).
  8. **IP / Hex Masking**: Flags raw IPv4 or `0x...` hostnames (`+0.50`).
  9. **Excessive Subdomains**: Flags domains with > 4 dot-separated parts (`+0.30`).
  - *Enrichment & Deep Scan*: Optional URLScan.io reputation lookup, `ip-api.com` Geo/ASN lookup, and SSRF-guarded (`is_safe_url()`) deep HTML fetch + redirect chain tracking.
- **PDF Engine (`/api/v1/detect/pdf`)** — Queued asynchronously via Celery (`process_pdf_task`). Audits encryption flags, PDF author metadata (`TrustService`), `/Sig` / `/ByteRange` signature markers, extracted text (passed to `TextDetectorService`), visible and hidden annotation ("ghost") URLs, and multi-modal correlation (`CorrelationService`). Enforces a **10 MB** upload limit and `.pdf` extension check.
- **Image Engine (`/api/v1/detect/image`)** — Runs `ImageDetectorService` (OpenCV + Tesseract OCR + Pillow): extracts QR/text URLs, detects chat platform artifacts (`WhatsApp`, `Telegram`, `Email`), inspects EXIF headers for AI generator tags, computes Laplacian variance texture smoothness (`< 120.0`), and runs `CorrelationService`. Enforces a **10 MB** limit and `.jpg/.jpeg/.png/.bmp` extensions. *(A Celery `process_image_task` also exists in `backend/app/tasks.py`.)*

### 2. 🌍 Bilingual Detection (English + Roman Urdu/Hindi)
Configured threat keywords (`backend/app/config.py`) cover both English and Roman Urdu/Hindi transliterations:
- English: `"registration fee"`, `"security deposit"`, `"send money"`, `"pay for internship"`
- Roman Urdu/Hindi: `"fees jama"`, `"jama karwaein"`, `"paise bhejein"`, `"jaldi karein"`, `"mubarak ho"`, `"select ho gaye"`, `"inam mila"`

### 3. 🔗 Multi-Modal Correlation Engine
`CorrelationService` (`backend/app/services/correlation_service.py`) runs inside the **PDF** and **Image** pipelines to combine intent, category, platform, metadata trust, and URL status into composite boosts:
- **Academic Financial Fraud** — `FINANCIAL` intent + `ACADEMIC` category → `+0.40` boost
- **Social Redirection Scam** — `URGENCY` intent + `WhatsApp`/`Telegram` platform → `+0.35` boost
- **Unverified Official Document** — `low` metadata trust + `OFFICIAL` intent → `+0.30` boost
- **Data Harvesting Bait** — `DATA_HARVESTING` intent → `+0.30` boost
- **High-Risk Link Infrastructure** — `suspicious` URL status + `ACADEMIC` intent → `+0.25` boost

### 4. 🛡️ Shield of Trust (Whitelist & Impersonation Engine)
- **Domain Trust Registry (`VerifiedProvider`)** — Verified database entries grant a `-0.50` risk offset on URL scans and `-0.30` on PDF author checks.
- **Company Impersonation Detection** — Cross-checks brand mentions (`Amazon`, `PayPal`, `Google`, `Microsoft`, etc.) in text against the domain of embedded links.

### 5. 🎓 Gamified Security Academy
- **XP & Leveling** — Authenticated users earn **10 XP** (text scan), **15 XP** (URL scan), **50 XP** (quiz completion via `/api/v1/awareness/submit`), and up to **150 XP** per educational simulation (`/api/v1/awareness/reward`). Level formula: `(xp // 100) + 1`.
- **Rank Hierarchy** — Cyber Scout (Lv ≤ 2) → Forensic Guardian (Lv ≤ 5) → Cyber Sentinel (Lv ≤ 10) → Grand Protector (Lv 11+).
- **Badges** — Currently awards **2** milestones: `First Response` (1st scan) and `Phishing Hunter` (10 URL scans).

### 6. 📊 Admin Command Center & Security Controls
- Role-based access control (`get_current_admin` rejects unauthenticated calls with `401` and non-admin JWTs with `403`).
- Real-time platform analytics (`/api/v1/admin/system/stats`), scan logs, dynamic keyword/pattern hot-reload (`pattern_service.load_from_db(db)`), and DB-stored `safe`/`suspicious`/`scam` thresholds (`0.3` / `0.7` defaults, 60s TTL cache).
- Rate limiting via SlowAPI (`5/minute` on `/auth/register`, `/auth/login`, and `/detect/*`; `3/minute` on `/report/reports`).

### 7. 🌐 Community Scam Reporting
- Anonymous or identified scam reports (`/api/v1/report/reports`) with evidence upload validation (`.pdf`, `.png`, `.jpg`, `.jpeg` whitelist; `5 MB` max size returning HTTP `413`; UUID filename prefixing against path traversal).
- Live recent-reports ticker (`GET /api/v1/report/recent`).

### 8. 🔌 Browser Extension (Chrome MV3)
- Popup UI (`extension/popup.html`, `extension/popup.js`) calls `/api/v1/detect/text` and includes a ⚙️ Settings panel backed by `chrome.storage.sync` (with `localStorage` fallback) so the backend URL can be changed without editing code (defaults to `http://localhost:8000`).

---

## 📊 Evaluation & Benchmark Results

All metrics below were measured reproducibly using [`scripts/evaluate.py`](./scripts/evaluate.py) and saved to [`results/evaluation_metrics.json`](./results/evaluation_metrics.json):

```bash
python scripts/evaluate.py --samples 500 --seed 42
```

**Important Condition:** Because fine-tuned neural weights (`scam_detector_v1` `.safetensors`/`.bin`) are **not** committed to this repository, these benchmarks measure the **heuristic-first baseline** offline (`TESTING=true`, `deep_scan=False`, balanced 250 positive / 250 negative per engine).

| Benchmark | Samples | Accuracy | Precision | Recall | Specificity | FPR | F1-Score | Matrix (TN / FP / FN / TP) |
|---|---|---|---|---|---|---|---|---|
| **Text Engine** (`data/SMSSpamCollection.csv`) | 500 | 56.60% | **100.00%** | 13.20% | 100.00% | 0.00% | 23.32% | 250 / 0 / 217 / 33 |
| **URL Engine** (`data/PhiUSIIL_Phishing_URL_Dataset.csv`) | 500 | 56.80% | **94.74%** | 14.40% | 99.20% | 0.80% | 25.00% | 248 / 2 / 214 / 36 |
| **Composite System** | 1000 | 56.70% | **97.18%** | 13.80% | 99.60% | 0.40% | 24.17% | 498 / 2 / 431 / 69 |

### Key Takeaways from Honest Evaluation
- **Why Precision is ~97.2%:** The heuristic rules are intentionally conservative and rarely misclassify safe content (`FP = 2` out of 500 negatives, `0.40%` FPR).
- **Why Recall is 13.8%:** In heuristic-only mode (without fine-tuned DistilBERT weights), the text detector targets student-internship/scholarship scam phrasing (including Roman Urdu/Hindi), which differs from generic UK commercial SMS spam in `SMSSpamCollection.csv`, and offline URL testing disables live HTML fetching and external threat-intel lookups.
- **Why Recall Matters More Than Accuracy for Scam Detection:** In security screening, a false negative exposes a student to financial loss or credential theft, while a false positive only prompts extra caution — which is why restoring fine-tuned neural weights and expanding phishing URL coverage is the #1 ML improvement priority.

---

## 🏗️ System Architecture

```
Frontend (18 HTML Pages / 4 JS Modules)  ──┐
Chrome MV3 Extension (Configurable URL)  ──┼──▶  FastAPI Backend (:8000)
                                                 │
                 ┌───────────────────────────────┼───────────────────────────────┐
                 ▼                               ▼                               ▼
     SQLAlchemy ORM (9 Tables)         Detection & Support Services        Celery + Redis
     MySQL 8.0 / SQLite Fallback       (Text, URL, PDF, OCR, Correlation)  (Async PDF Tasks)
```

For a full deep-dive, see [Architecture Overview](./docs/architecture.md).

---

## 🚀 Quick Start

### Option A: Docker Compose (Recommended)
Starts **MySQL 8.0**, **Redis 7**, **FastAPI API (`:8000`)**, and **Celery Worker** together:

```bash
cp .env.example .env
# Edit SECRET_KEY and passwords in .env before non-local use
docker compose up --build
```

### Option B: Local Python Setup
**Prerequisites:** Python 3.10+, Tesseract OCR (for image OCR), optional MySQL (falls back automatically to local SQLite `cybershield_fallback.db` if MySQL is unreachable within 2s), optional Redis (for async `/detect/pdf` background jobs).

```bash
# 1. Configure environment
cp .env.example .env

# 2. Install backend dependencies
cd backend
python -m venv venv
venv\Scripts\activate          # Windows (or: source venv/bin/activate on Linux/macOS)
pip install -r requirements.txt

# 3. Start API server
python -m uvicorn app.main:app --reload --port 8000

# 4. (Optional) Start Celery worker for async PDF processing
celery -A app.celery_app worker --loglevel=info -P solo

# 5. Serve static frontend (from repo root)
cd ../frontend
python -m http.server 5500
```

### Running Tests & Evaluation
```bash
# Run automated pytest suite (68 tests, uses in-memory SQLite via conftest.py)
pytest -v tests/

# Run quantitative benchmark against data/ datasets
python scripts/evaluate.py --samples 500 --seed 42
```

---

## 📁 Project Structure

```
CyberShield-EDU/
├── backend/
│   ├── app/
│   │   ├── ai_models/scam_detector_v1/   # Model config & tokenizer (weights excluded from Git)
│   │   ├── models/schema.py              # 9 SQLAlchemy table definitions
│   │   ├── routes/                       # 13 FastAPI route modules (12 active + 1 paused)
│   │   ├── services/                     # 11 detection & support service modules
│   │   ├── utils/                        # Auth, gamification, limiter, sanitizer, logger
│   │   ├── config.py                     # Settings loaded from .env + safe defaults
│   │   ├── database.py                   # SQLAlchemy engine (MySQL + SQLite fallback)
│   │   ├── main.py                       # FastAPI app entry point
│   │   ├── celery_app.py                 # Celery + Redis configuration
│   │   └── tasks.py                      # Background PDF/Image task definitions
│   ├── requirements.txt                  # Pinned dependencies
│   └── setup_xampp.sql                   # Optional XAMPP/MySQL bootstrap & seed script
├── frontend/
│   ├── *.html                            # 18 application pages
│   ├── js/                               # 4 JS modules (app.js, api.js, admin.js, gamification.js)
│   └── css/                              # 2 stylesheets (main.css, gamification.css)
├── extension/                            # Chrome Manifest V3 popup extension
├── scripts/                              # Evaluation (evaluate.py), seeding, diagnostic scripts
├── results/evaluation_metrics.json       # Reproducible benchmark output
├── docs/                                 # 16 documentation files + docs/screenshots/
├── alembic/                              # Database migrations
├── tests/                                # Automated pytest suites
├── Dockerfile                            # Backend + Tesseract container image
├── docker-compose.yml                    # Full stack: MySQL, Redis, API, Celery worker
├── .env.example                          # Environment variable template
└── INTERVIEW_PREP.md                     # Technical walkthrough & Q&A preparation pack
```

---

## 🛠️ Technology Stack

| Category | Technology |
|---|---|
| Backend Framework | FastAPI + Uvicorn (ASGI) |
| AI/NLP | Heuristic baseline + optional HuggingFace Transformers / PyTorch |
| OCR & Vision | Tesseract (`pytesseract`), OpenCV (`cv2`), Pillow |
| PDF Processing | `pdfplumber` |
| Database | MySQL + SQLAlchemy ORM + Alembic (with SQLite fallback/test mode) |
| Background Tasks | Celery + Redis |
| Authentication | JWT (`python-jose`, HS256, 30m expiry) + PBKDF2-SHA256 / bcrypt (`passlib`) |
| Rate Limiting | SlowAPI |
| External Intel & Geo | URLScan.io (`httpx`), `ip-api.com` (`aiohttp`), `BeautifulSoup4` |
| Frontend & Extension | Vanilla HTML5 / CSS3 / JavaScript (ES6+), Chrome MV3 |
| Containers | Docker + Docker Compose |

---

## 📚 Documentation

| Document | Description |
|---|---|
| [Interview Prep Pack](./INTERVIEW_PREP.md) | Pitches, 20-min code walkthrough, whiteboard diagram, Q&A, numbers & limits |
| [Setup Guide](./docs/setup_guide.md) | Installation, environment variables, and troubleshooting |
| [Architecture](./docs/architecture.md) | System design, data flow, and deployment topology |
| [API Documentation](./docs/api_documentation.md) | REST API reference |
| [Detection Engines](./docs/detection_engines.md) | Deep-dive into detection algorithms |
| [Database Schema](./docs/database_schema.md) | Schema tables, columns, and relationships |
| [Security Whitepaper](./docs/security_whitepaper.md) | Security architecture and threat model |
| [Testing Guide](./docs/testing_guide.md) | Running tests and validation scripts |

---

## ⚠️ Known Limitations

| Area | Current State |
|---|---|
| **ML Model Weights & Recall** | `scam_detector_v1` weights (`.safetensors`/`.bin`) are absent from Git; default evaluation runs heuristic-only (`56.70%` accuracy, `13.80%` recall on generic datasets). |
| **Typosquatting Brand List** | `POPULAR_DOMAINS` checks Levenshtein distance ≤ 2 against 8 hardcoded domains (`google.com`, `facebook.com`, `amazon.com`, `apple.com`, `microsoft.com`, `netflix.com`, `github.com`, `linkedin.com`). |
| **Correlation Engine Scope** | `CorrelationService` is invoked in PDF and Image engines, not standalone `/detect/text` or `/detect/url` endpoints. |
| **LLM Cyber-Tutor (`explainer.py`)** | Paused — commented out in `backend/app/main.py` pending local/API LLM hosting. |
| **Celery Worker Tasks** | `process_pdf_task` and `process_image_task` do not award user XP or configure automatic retries (`max_retries`). `/detect/image` runs synchronously rather than queuing `process_image_task`. |
| **SSRF DNS Rebinding** | `url_detector.is_safe_url()` blocks private/loopback/metadata IPs on initial URL and redirect hops, though TOCTOU DNS rebinding between validation and HTTP connect is not pinned at the socket level. |
| **Badges & Report Workflow** | Only 2 badge milestones implemented (`First Response`, `Phishing Hunter`); no admin endpoint to transition `ScamReport.status` (`pending` → `reviewed`/`resolved`). |
| **Training Notebook / Dataset Provenance** | No model training script or notebook is committed in this repository. |

---

## 📄 License & Disclaimer

Distributed under the [MIT License](LICENSE).

**Disclaimer:** *CyberShield-EDU is developed for educational purposes to enhance cybersecurity awareness among students. It does not replace professional antivirus or endpoint protection software.*
