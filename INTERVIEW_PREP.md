# CyberShield-EDU — Technical Interview Preparation Pack

> **Ground Rule:** Every file path, function name, threshold, boost, and benchmark number in this pack is directly verified against the codebase and reproducible test/benchmark runs on branch `interview-ready`. Never state unverified claims in an interview.

---

## 1. Project Pitches

### 2-Minute Pitch (Elevator / HR + Hiring Manager Screen)
> "CyberShield-EDU is a full-stack cybersecurity platform I built for my final-year project to protect students from internship scams, fake scholarship offers, and phishing links. It analyzes four types of inputs—text messages (in English and Roman Hindi/Urdu), URLs, PDF offer letters, and screenshots—through a FastAPI backend backed by MySQL with SQLite fallback, Redis + Celery for async document processing, JWT/PBKDF2 authentication, and a Chrome Manifest V3 browser extension.
>
> Under the hood, it combines rule-based and ML heuristics: dynamic keyword and regex matching stored in the database so admins can hot-reload rules without restarting the server, a multi-layer URL scanner checking typosquatting, Shannon entropy, homoglyphs, IP masking, and SSRF-guarded redirects, plus an image/PDF forensic pipeline using Tesseract OCR, OpenCV Laplacian texture variance, and a 5-rule `CorrelationService` that boosts risk scores when weak signals combine—like academic context plus upfront payment demands. It also includes a gamified security academy with XP, ranks, badges, and quizzes so students learn to recognize attacks instead of just seeing a red warning.
>
> When I audited the project before interviews, I added an evaluation harness (`scripts/evaluate.py`), fixed SSRF, upload validation, and RBAC gaps, containerized the stack with Docker Compose, and wrote 68 automated pytest tests. That benchmark also showed me transparently that without fine-tuned DistilBERT weights loaded, the heuristic baseline gets 97.2% precision but only 13.8% recall on general SMS/URL datasets—so my top next engineering milestone is restoring fine-tuned weights and calibrating thresholds to boost recall."

### 5-Minute Pitch (Technical Round Opener)
> "Let me walk you through CyberShield-EDU—both what it does, how it's architected, and the real trade-offs I discovered when benchmarking and hardening it.
>
> **Problem:** College students in India and Pakistan frequently receive fraudulent internship letters, scholarship fees, or phishing links over WhatsApp and Telegram, often written in mixed English and Roman Hindi/Urdu like *'fees jama karwaein'* or *'mubarak ho'*. Standard English-only spam filters miss this context, and students rarely know *why* a document is suspicious.
>
> **Architecture:** The backend is built with **FastAPI** (13 route modules, 11 service modules) and **SQLAlchemy** over **MySQL 8.0** (with automatic fallback to SQLite if MySQL is unreachable within 2 seconds). The frontend is 18 vanilla HTML/JS/CSS pages plus a Chrome Manifest V3 popup extension whose API base URL is configurable via `chrome.storage.sync`. Heavy PDF jobs are offloaded to a **Celery worker** via **Redis**.
>
> **Detection Pipeline:**
> 1. **Text (`TextDetectorService`):** Sanitizes input, optionally runs a local `scam_detector_v1` HuggingFace pipeline (or falls back deterministically to tiered heuristic scoring + dynamic `PatternService` keywords/regex), checks brand impersonation against embedded domains (`TrustService`), and flags role/action conflicts like a professor asking for an OTP (`_check_context_conflicts`).
> 2. **URL (`URLDetectorService`):** Evaluates verified domain whitelist offsets (`-0.50` via `VerifiedProvider`), dynamic pattern matches, insecure HTTP, shorteners, Levenshtein typosquatting against `POPULAR_DOMAINS`, Shannon entropy > 4.0, Cyrillic/Greek homoglyphs, IP/hex masking, and >4-part subdomain nesting, followed by URLScan.io intel, `ip-api.com` Geo/ASN lookup, and an `aiohttp` deep content scan guarded by `is_safe_url()` on the initial URL and every redirect hop to mitigate SSRF.
> 3. **PDF & Image (`PDFAnalyzerService`, `ImageDetectorService`):** Extracts PDF text, metadata author, `/Sig` markers, and hidden annotation 'ghost' URLs with `pdfplumber`; extracts screenshot text and QR codes with Tesseract and OpenCV, checks EXIF AI tags and Laplacian noise variance (`< 120.0`), and passes multi-modal traits into `CorrelationService` (5 rules with boosts from `+0.25` to `+0.40`).
>
> **Hardening & Measurement:** During self-audit, I fixed an admin auth 500 crash when `current_user` is `None` (`401`/`403` RBAC), added `is_safe_url()` SSRF blocking, enforced `.pdf/.png/.jpg/.jpeg` extension whitelists and 5 MB / 10 MB size ceilings with UUID filename sanitization, added SlowAPI rate limiting on auth routes, wrote 68 passing `pytest` tests using in-memory SQLite with `StaticPool`, added `Dockerfile` + `docker-compose.yml`, and built `scripts/evaluate.py`. Running the benchmark against 500 SMS Spam Collection samples and 500 PhiUSIIL phishing URLs gave **56.7% composite accuracy, 97.2% precision, and 13.8% recall** in heuristic-only mode—teaching me first-hand why precision alone is misleading and why fine-tuned model weights and recall-focused evaluation are critical."

---

## 2. 20-Minute Code Walkthrough Script (With Timings & Real Symbols)

Use this order if sharing your screen in a live technical walkthrough:

| Time | Topic | Exact Files & Functions to Show | Talking Points |
|---|---|---|---|
| **0:00 – 2:00** | **Entry Point & Topology** | `backend/app/main.py` (`app`, `startup_event`, router mounts lines 54–68), `docker-compose.yml` | Show FastAPI lifecycle, SlowAPI rate limiter attachment (`app.state.limiter`), CORS config from `settings.ALLOWED_ORIGINS`, startup `text_detector.load_model()`, and DB `Base.metadata.create_all()`. |
| **2:00 – 5:00** | **Text Engine & Bilingual Rules** | `backend/app/routes/detect_text.py` (`detect_text`), `backend/app/services/text_detector.py` (`load_model`, `analyze`, `_check_context_conflicts`), `backend/app/services/pattern_service.py` (`load_from_db`, `analyze_text`) | Trace input sanitization (`sanitizer.clean_text`), lazy HF pipeline loading with heuristic baseline fallback when `.safetensors`/`.bin` weights are absent, Roman Urdu/Hindi keyword matching (`fees jama`, `paise bhejein`, `jaldi karein`), DB-cached tri-state thresholds (`0.3` / `0.7` via `config_helper.get_thresholds()`), ScanRecord persistence, and `+10 XP` award. |
| **5:00 – 8:30** | **URL Engine & SSRF Guard** | `backend/app/services/url_detector.py` (`analyze`, `check_typosquatting`, `calculate_entropy`, `check_homoglyphs`, `check_ip_masking`, `check_subdomain_abuse`, `is_safe_url`, `fetch_web_content`), `backend/app/services/trust_service.py` (`check_domain`) | Show `-0.50` whitelist offset from `VerifiedProvider`, Levenshtein ≤ 2 fallback implementation, Shannon entropy > 4.0 DGA check, Cyrillic/Greek homoglyph map, and SSRF validation (`is_safe_url()` blocking loopback, RFC1918, link-local, metadata `169.254.169.254` both pre-flight and across `response.history` redirect hops). Point out `TESTING=true` flag skipping network during tests. |
| **8:30 – 11:30** | **PDF, Image OCR & Correlation** | `backend/app/services/pdf_analyzer.py` (`analyze`), `backend/app/services/image_detector_service.py` (`analyze`, `_get_exif_metadata`, `_calculate_noise_integrity`), `backend/app/services/correlation_service.py` (`CorrelationService.evaluate`) | Show PDF encryption flag check, `/Sig`/`/ByteRange` stream scan, visible vs. annotation ghost URLs, OpenCV Laplacian variance (`< 120.0`), and the 5 exact correlation rules in `correlation_service.patterns` (`+0.40`, `+0.35`, `+0.30`, `+0.30`, `+0.25`). Be honest that `CorrelationService` runs in PDF/Image pipelines, not standalone text/URL routes. |
| **11:30 – 13:30** | **Async Celery Pipeline** | `backend/app/routes/detect_pdf.py` (`detect_pdf`), `backend/app/celery_app.py`, `backend/app/tasks.py` (`process_pdf_task`), `backend/app/routes/tasks.py` (`get_task_status`) | Explain why PDF parsing (`pdfplumber` + recursive URL analysis) is queued via `process_pdf_task.delay(...)` returning `task_id`, using JSON serialization on Redis broker/backend and `asyncio.run(...)` inside the Celery worker, polled via `GET /api/v1/tasks/status/{task_id}`. |
| **13:30 – 15:30** | **Auth, RBAC, Admin & Uploads** | `backend/app/utils/auth.py` (`get_password_hash`, `create_access_token`, `get_current_user`, `get_current_admin`), `backend/app/routes/admin.py` (`get_stats`, `create_pattern`, `update_thresholds`), `backend/app/routes/scam_report.py` (`report_scam`) | Walk through PBKDF2-SHA256 / bcrypt verification, HS256 JWT with 30-min expiry, router-level `Depends(get_current_admin)` (`401` vs `403`), admin hot-reload calling `pattern_service.load_from_db(db)`, and upload whitelist + 5 MB (`413`) + UUID path-traversal protection. |
| **15:30 – 17:30** | **Gamification & Chrome Extension** | `backend/app/utils/gamification.py` (`award_xp`, `get_rank_title`, `check_milestones`), `extension/popup.js` | Show `(user.xp // 100) + 1`, 4 rank tiers, the 2 implemented badges (`First Response`, `Phishing Hunter`), and `popup.js` configurable backend URL via `chrome.storage.sync`. |
| **17:30 – 20:00** | **Evaluation, Tests & Honest Gaps** | `scripts/evaluate.py`, `results/evaluation_metrics.json`, `tests/` (show a test run or describe `conftest.py` `StaticPool` fix) | Present real confusion matrix numbers (`56.7%` acc / `97.18%` prec / `13.8%` recall), explain why heuristic-only recall is low, and outline next steps (fine-tuned weights, DNS-pinning for SSRF, Celery retries). |

---

## 3. One-Page Whiteboard Architecture Diagram

Draw this left-to-right on a whiteboard:

```
┌──────────────────────────────────┐
│           CLIENTS                │
│ 1. Web UI (18 HTML + 4 JS)       │
│ 2. Chrome MV3 Extension          │
│    (chrome.storage.sync API URL) │
└────────────────┬─────────────────┘
                 │ HTTP / JSON / Multipart (JWT Bearer + SlowAPI Rate Limits)
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    FASTAPI APPLICATION (:8000)                          │
│  main.py: CORS + Request Logger + RateLimitExceeded + Auth/RBAC (401/403)│
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │/detect/text  │  │/detect/url   │  │/detect/pdf   │  │/detect/image│  │
│  │ (Sync,10 XP) │  │ (Sync,15 XP) │  │ (Async Queue)│  │ (Sync, OCR) │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘  │
│         │                 │                 │                 │         │
│         ▼                 ▼                 │                 ▼         │
│  TextDetectorSvc    URLDetectorSvc          │          ImageDetectorSvc │
│  - HF / Heuristics  - Trust (-0.50)         │          - Tesseract OCR  │
│  - PatternService   - 9 Heuristic Layers    │          - EXIF + OpenCV  │
│  - TrustImpersonat. - is_safe_url() SSRF    │          - CorrelationSvc │
│  - Role Conflicts   - URLScan + ip-api.com  │            (5 Boost Rules)│
└─────────┬─────────────────┬─────────────────┼─────────────────┬─────────┘
          │                 │                 │                 │
          │                 │                 ▼                 │
          │                 │       ┌───────────────────┐       │
          │                 │       │ REDIS BROKER/BACK │       │
          │                 │       │ (:6379)           │       │
          │                 │       └─────────┬─────────┘       │
          │                 │                 ▼                 │
          │                 │       ┌───────────────────┐       │
          │                 │       │ CELERY WORKER     │       │
          │                 │       │ process_pdf_task  │       │
          │                 │       │ PDFAnalyzerSvc +  │       │
          │                 │       │ CorrelationSvc    │       │
          │                 │       └─────────┬─────────┘       │
          ▼                 ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│             SQLAlchemy ORM (9 Tables) + TTL Config Cache                │
│   Primary: MySQL 8.0 (:3306)  ──(2s timeout fallback)──▶  SQLite        │
│   Tables: users, scan_records, scam_keywords, threat_patterns,          │
│           verified_providers, awareness_content, quiz_questions,        │
│           scam_reports, system_config                                   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. 25 Likely Interview Questions & Code-Grounded Answers

### A. ML & Evaluation (5 Questions)

**Q1. How does your NLP model work, and what happens if the fine-tuned model file isn't available?**  
*Answer:* `TextDetectorService.load_model()` (`backend/app/services/text_detector.py:15-58`) checks `backend/app/ai_models/scam_detector_v1/` for `model.safetensors` or `pytorch_model.bin`. Because model weights are omitted from Git, `has_weights` is `False` on a fresh clone. Unless `ENABLE_REMOTE_HF_MODEL=true` (which downloads `distilbert-base-multilingual-cased`), `self._classifier` stays `None` and `analyze()` runs a deterministic three-tier heuristic baseline (`0.92`, `0.72`, `0.15`) combined with DB-backed `PatternService` scores, brand-impersonation checks, and role-action context conflicts.

**Q2. How is the final text risk score calculated and mapped to a label?**  
*Answer:* In `TextDetectorService.analyze()` (`backend/app/services/text_detector.py:103-163`), `score_details` accumulates weights: `ai_score * 40` (if `ai_score > 0.6`), `pattern_data["risk_score"] * 100` for keyword/regex matches, `40.0` for brand impersonation (`trust_service.check_company_impersonation`), and `20.0` for role-action conflicts (`_check_context_conflicts`, which also raises `ai_score` to `>= 0.95`). Then `total_score = sum(score_details.values()) / 100.0`, and `confidence = max(ai_score if ai_label == "LABEL_1" else 0.0, total_score)`. Finally, `config_helper.get_thresholds()` fetches DB thresholds (default `low=0.3`, `high=0.7`): `>= 0.7` is `"scam"`, `>= 0.3` is `"suspicious"`, else `"safe"`.

**Q3. Why did you implement a multi-modal `CorrelationService` instead of relying on individual keyword scores?**  
*Answer:* Words like `"internship"`, `"scholarship"`, or `"offer"` appear in both legitimate opportunities and scams, so `PatternService.analyze_text()` halves the weight of context words (`risk * 0.5`) and caps context-only matches at `0.2`. `CorrelationService.evaluate()` (`backend/app/services/correlation_service.py:44-99`) checks *combinations*—for instance, `FINANCIAL` + `ACADEMIC` adds `+0.40`, or `URGENCY` + `WhatsApp/Telegram` adds `+0.35`. That prevents false positives on benign academic emails while catching multi-signal scams.

**Q4. Explain your evaluation numbers. Why is accuracy 56.7% and recall 13.8%, and why does recall matter most here?**  
*Answer:* Running `scripts/evaluate.py` on 500 balanced samples from `SMSSpamCollection.csv` and 500 from `PhiUSIIL_Phishing_URL_Dataset.csv` in heuristic-only mode yielded **56.70% accuracy, 97.18% precision (only 2 FP out of 500 negatives), and 13.80% recall (431 FN)**. Accuracy is misleading on domain-mismatched heuristics because precision looks huge while missing 86% of attacks. Recall (`TP / (TP + FN)`) measures how many real scams we actually catch—in fraud detection, a false negative costs a student money or credentials, whereas a false positive only triggers a warning.

**Q5. How would you improve recall from 13.8% without destroying your 97.2% precision?**  
*Answer:* Three concrete steps: (1) fine-tune `distilbert-base-multilingual-cased` on a combined dataset of SMS spam, PhishTank/PhiUSIIL URLs, and labeled student/Roman-Hindi scam messages, saving `.safetensors` in a model registry or Git LFS; (2) perform threshold tuning (`low` / `high` in `SystemConfig`) using precision-recall curves on a stratified 70/15/15 train/val/test split; and (3) expand `POPULAR_DOMAINS` (currently 8 domains in `config.py:66`) and URL lexical/path features instead of relying on live web fetches alone.

---

### B. Backend & API Design (5 Questions)

**Q6. Why did you choose FastAPI over Flask or Django?**  
*Answer:* CyberShield-EDU does asynchronous I/O in URL deep-scanning (`aiohttp`, `httpx` to URLScan.io and `ip-api.com`) alongside Pydantic request/response validation (`TextRequest`, `UserCreate`, `ThresholdUpdate`, `RewardRequest`). FastAPI gives native `async/await` support, automatic OpenAPI docs at `/api/v1/openapi.json`, and dependency injection (`Depends(get_db)`, `Depends(get_current_admin)`).

**Q7. How does admin hot-reloading of keywords and thresholds work without restarting the server?**  
*Answer:* In `backend/app/routes/admin.py`, `POST /api/v1/admin/patterns` (`create_pattern`, lines 136–149) and `POST /api/v1/admin/keywords` (`add_keyword`, lines 156–166) persist the new rule to MySQL/SQLite and immediately invoke `pattern_service.load_from_db(db)` to refresh `PatternService`'s in-memory cache. Meanwhile, `PUT /api/v1/admin/config/thresholds` updates the `SystemConfig` JSON row, which `ConfigHelper.get_thresholds()` (`backend/app/utils/config_helper.py:7-34`) refreshes automatically via a 60-second TTL cache.

**Q8. How does your browser extension talk to the backend, and how did you make it environment-agnostic?**  
*Answer:* The Chrome MV3 popup (`extension/popup.js`) sends `POST` requests to `${baseUrl}/api/v1/detect/text`. Instead of hardcoding `localhost`, `getApiUrl()` and `setApiUrl()` persist the user's configured URL in `chrome.storage.sync` (with `localStorage` fallback) via the ⚙️ settings panel in `extension/popup.html`, and `manifest.json` declares `host_permissions` for `http://*/*` and `https://*/*`.

**Q9. How does image forensic detection combine OCR and deepfake/synthetic checks?**  
*Answer:* `ImageDetectorService.analyze()` (`backend/app/services/image_detector_service.py:36-162`) runs Tesseract OCR (`pytesseract.image_to_string`) on the uploaded image, feeds extracted text to `text_detector.analyze()`, scans extracted URLs via `url_detector.analyze()`, detects platform clues (`WhatsApp`, `Telegram`, `Email`), parses EXIF tags (`Make`, `Model`, `Software`) for generative AI tool names (`stable diffusion`, `midjourney`, `dalle`), and computes OpenCV Laplacian variance (`cv2.Laplacian(...).var() < 120.0`) as a smoothness heuristic, folding both into `integrity_score` and `CorrelationService`.

**Q10. How does your backend degrade gracefully when MySQL or external APIs are offline?**  
*Answer:* In `backend/app/database.py:11-29`, `_init_engine_and_session()` attempts a test connection to `DATABASE_URL` with a 2-second `connect_timeout` and automatically falls back to `sqlite:///./cybershield_fallback.db` if MySQL is unreachable. Similarly, `URLDetectorService._get_geo_and_asn()` uses 2-second timeouts and returns safe `"Unknown"` defaults on errors, and `url_detector.analyze()` checks `TESTING=true` to bypass external network calls during test runs.

---

### C. Async Processing & Celery (4 Questions)

**Q11. Why do PDF scans use Celery + Redis while text scans run synchronously?**  
*Answer:* Text classification and regex scanning complete in milliseconds, so `POST /api/v1/detect/text` returns immediately. PDF analysis (`pdf_analyzer.py`) parses multi-page PDFs with `pdfplumber`, inspects signatures, and recursively scans up to 10 extracted URLs (potentially fetching live pages). Offloading `process_pdf_task.delay(...)` in `backend/app/routes/detect_pdf.py:28` prevents blocking FastAPI's event loop or hitting HTTP request timeouts. The client receives a `task_id` and polls `GET /api/v1/tasks/status/{task_id}` (`backend/app/routes/tasks.py:7-22`).

**Q12. How do you run `async` service methods inside a synchronous Celery worker?**  
*Answer:* Celery 5 tasks in `backend/app/tasks.py` (`process_image_task` and `process_pdf_task`) are standard synchronous functions (`def`), whereas `pdf_analyzer.analyze()` and `image_ocr.analyze()` are `async def` coroutines. Inside the task, I invoke `asyncio.run(pdf_analyzer.analyze(file_content, filename))` (`tasks.py:43`), which spins up a fresh event loop per task execution, and then opens a fresh `SessionLocal()` inside a `try/finally: db.close()` block to persist the `ScanRecord`.

**Q13. Why is `-P solo` used in your Celery command and `docker-compose.yml`?**  
*Answer:* On Windows development environments, Celery's default `prefork` pool fails because `fork()` semantics are unsupported. Using `-P solo -c 2` (or `threads` on Linux) avoids Windows process-pool crashes and prevents memory multiplication when PyTorch/Transformers or OpenCV are imported inside worker processes.

**Q14. Notice anything inconsistent between your PDF route and Image route regarding async tasks?**  
*Answer:* Yes—`process_image_task` is defined in `backend/app/tasks.py:10`, and `detect_pdf.py` uses `process_pdf_task.delay(...)`, but `detect_image.py:29` still awaits `image_detector.analyze(...)` synchronously in the API process, and neither Celery task awards XP (`gamification_service` is imported in `tasks.py:8` but never called) nor configures `max_retries`. Aligning `/detect/image` to Celery, passing `file_content` via shared disk/object storage instead of raw JSON bytes, and adding XP + retries are clear improvements.

---

### D. Database & Schema Design (4 Questions)

**Q15. Walk me through your database schema (`backend/app/models/schema.py`). How many tables do you have?**  
*Answer:* There are **9 SQLAlchemy tables** in `backend/app/models/schema.py`: `users`, `scan_records`, `scam_keywords`, `threat_patterns`, `awareness_content`, `verified_providers`, `quiz_questions`, `scam_reports`, and `system_config`. Both `scan_records.user_id` and `scam_reports.user_id` (plus `scam_keywords.added_by` / `threat_patterns.added_by`) are nullable `ForeignKey("users.id")` columns so anonymous scans/reports and authenticated tracking use the same schema.

**Q16. Why store `badges`, `reasoning`, and `system_config.value` as `JSON` columns instead of normalized join tables?**  
*Answer:* For `SystemConfig`, thresholds (`{"low": 0.3, "high": 0.7}`) vary in structure per config key, so a `JSON` column avoids schema migrations for every new setting. For `ScanRecord.reasoning` and `User.badges`, each scan produces a short list of human-readable explanation strings and each user holds a small array of earned badge names. The trade-off is that SQL queries cannot easily aggregate or index individual badge names across users—if badges grew beyond a few milestones, I would normalize to a `user_badges` join table.

**Q17. What testing bug did SQLite in-memory databases expose when you added FastAPI integration tests?**  
*Answer:* In `conftest.py`, setting `DATABASE_URL="sqlite:///:memory:"` initially failed with `OperationalError: no such table: scan_records` during `TestClient` calls. FastAPI executes sync route handlers in AnyIO worker threads, and SQLAlchemy's default pool opens a separate connection—and thus an empty in-memory DB—per thread. Adding `poolclass=StaticPool` in `backend/app/database.py:15-17` when `":memory:" in db_url` forces all threads to share the single in-memory SQLite connection.

**Q18. How is your XP and leveling math calculated in the database?**  
*Answer:* `GamificationService.award_xp()` (`backend/app/utils/gamification.py:6-41`) increments `user.xp`, computes `new_level = (user.xp // 100) + 1`, commits, and checks badge milestones (`count_all >= 1` for `"First Response"`, `count_url >= 10` for `"Phishing Hunter"`). Ranks map via `get_rank_title()` (`<=2`: Cyber Scout, `<=5`: Forensic Guardian, `<=10`: Cyber Sentinel, `11+`: Grand Protector).

---

### E. Security (4 Questions)

**Q19. How did you protect the URL deep-scanner from Server-Side Request Forgery (SSRF)?**  
*Answer:* User-supplied URLs in `URLDetectorService.fetch_web_content()` (`backend/app/services/url_detector.py:137-180`) pass through `is_safe_url()` (`lines 99-135`), which allows only `http`/`https`, explicitly blocks `localhost`, `127.0.0.1`, `::1`, `0.0.0.0`, and `169.254.169.254`, resolves DNS via `socket.gethostbyname()`, and rejects loopback, RFC1918 private, reserved, link-local, and multicast IPs via Python's `ipaddress` module. Crucially, `fetch_web_content()` also re-validates **every intermediate hop in `response.history` and the final `response.url`** so an attacker's public URL cannot `302` redirect to internal metadata endpoints.

**Q20. How are file uploads secured in `scam_report.py`, `detect_pdf.py`, and `detect_image.py`?**  
*Answer:* In `backend/app/routes/scam_report.py:20-58`: (1) extensions are whitelisted to `{.pdf, .png, .jpg, .jpeg}` returning HTTP `400`; (2) files are read bounded to `MAX_EVIDENCE_SIZE + 1` (`5 MB + 1 byte`) and return HTTP `413` if exceeded, preventing unbounded memory exhaustion; and (3) `Path(evidence.filename).name` strips any `../../../` directory traversal and prepends a timestamp + `uuid.uuid4().hex[:8]` before saving under `uploads/reports/`. (`detect_pdf.py` and `detect_image.py` similarly enforce `10 MB` ceilings and extension checks.)

**Q21. How do authentication, password storage, and admin RBAC work?**  
*Answer:* `backend/app/utils/auth.py` hashes passwords with Passlib `CryptContext(schemes=["pbkdf2_sha256", "bcrypt"])`—never plaintext—and issues HS256 JWTs via `python-jose` with a 30-minute `exp` claim (`settings.ACCESS_TOKEN_EXPIRE_MINUTES`). Admin endpoints mount `dependencies=[Depends(get_current_admin)]` at router level (`admin.py:14`), which raises `401 Unauthorized` if no valid Bearer token is present (`auth.py:48-53`) and `403 Forbidden` if `current_user.get("role") != "admin"` (`auth.py:54-58`).

**Q22. Are there any remaining security risks you are aware of?**  
*Answer:* Yes, three specific ones: (1) `is_safe_url()` is vulnerable to **TOCTOU DNS rebinding** because `socket.gethostbyname()` runs before `aiohttp` resolves DNS again to connect—fixing it requires a custom `aiohttp.TCPConnector` resolver pinning the validated IP; (2) `detect_pdf.py:34` and `detect_image.py:31` wrap `HTTPException(413)` inside a broad `except Exception` block, which turns an oversized-file `413` into a `500` unless `except HTTPException: raise` is added above it; and (3) `scam_report.py` validates file extensions rather than magic-byte file headers (`python-magic`).

---

### F. "What Would You Improve?" (3 Questions)

**Q23. What would you change first if preparing CyberShield-EDU for real student traffic?**  
*Answer:* First, restore fine-tuned DistilBERT weights (or a lightweight ONNX-quantized classifier) and re-run `scripts/evaluate.py` to move recall from `13.8%` to `>85%`. Second, wire `CorrelationService` into `detect_text.py` and `detect_url.py` as well—right now only PDF and Image pipelines use cross-modal boosts.

**Q24. How would you harden the Celery/Redis async pipeline for production?**  
*Answer:* Instead of passing raw `file_content` bytes into Celery's JSON task payload (`process_pdf_task.delay(content, ...)`—which bloats Redis memory and fails if non-UTF8 bytes aren't handled carefully), I would store uploads in object storage (S3/GCS) or a shared volume and pass only the object key, configure `autoretry_for`, `max_retries=3`, and dead-letter handling, and wire XP awarding into task completion.

**Q25. How would you improve operational observability and CI/CD?**  
*Answer:* Add a GitHub Actions workflow running `pytest -v tests/` and `python scripts/evaluate.py` on every PR, replace `Base.metadata.create_all()` in `main.py` with strict Alembic migrations on startup, expose a structured `/health` endpoint checking MySQL and Redis connectivity, and add `GET`/`PATCH` admin endpoints to update `ScamReport.status` (`pending` → `reviewed` → `resolved`).

---

## 5. 5 Tough Questions Designed to Expose Weak Spots (With Honest Answers)

**Tough Q1: "Your resume/old README said ~75% accuracy, yet your repo has no model weights and `evaluate.py` shows 56.7% accuracy and 13.8% recall. Were those numbers made up?"**  
> **Honest Answer:** "In the original submission, fine-tuned weights weren't committed to Git and there was no reproducible evaluation script, so the ~75% figure couldn't be verified from code. When I audited the repo for production/interview readiness, I built `scripts/evaluate.py`, ran it against `SMSSpamCollection.csv` and `PhiUSIIL_Phishing_URL_Dataset.csv` in heuristic-only mode, published the real `56.70%` accuracy / `97.18%` precision / `13.80%` recall numbers in `README.md` and `results/evaluation_metrics.json`, and removed the unverified 75% claim."

**Tough Q2: "Where is your training notebook or dataset preprocessing code for `scam_detector_v1`?"**  
> **Honest Answer:** "There is no training script or notebook committed in this repository—`backend/app/ai_models/scam_detector_v1/` only contains `config.json`, `tokenizer.json`, and `tokenizer_config.json`. That's a reproducibility gap I've documented explicitly in the Limitations table; adding a clean training script using HuggingFace `Trainer` with a stratified split is my next step to regenerate and version the weights."

**Tough Q3: "Isn't `detect_pdf.py` sending raw binary PDF bytes over Celery's JSON serializer (`task_serializer='json'`)?"**  
> **Honest Answer:** "Yes—`celery_app.py:12` sets `task_serializer='json'` and `detect_pdf.py:28` passes raw `content` bytes directly to `process_pdf_task.delay(content, ...)`. With non-UTF-8 PDF binary streams, JSON serialization fails (`TypeError: Object of type bytes is not JSON serializable`) unless written to shared storage or base64-encoded. I spotted that during code review; passing a temp file path or S3 key is the proper fix."

**Tough Q4: "What if a user submits an admin JWT with `role: admin`—does `get_current_admin` check if that user still exists or wasn't revoked in MySQL?"**  
> **Honest Answer:** "No, `get_current_admin()` (`backend/app/utils/auth.py:47-59`) decodes the stateless JWT and checks `current_user.get('role') != 'admin'` without querying the database. That avoids a DB round-trip per admin call and relies on the 30-minute expiry (`ACCESS_TOKEN_EXPIRE_MINUTES = 30`), which means an admin token cannot be revoked mid-window without adding a Redis token denylist or DB role lookup."

**Tough Q5: "Your `tests/test_uploads.py` tests `413` on `scam_report.py`, but do `detect_pdf.py` and `detect_image.py` actually return `413` on oversized uploads?"**  
> **Honest Answer:** "Good catch—in `detect_pdf.py:25-36` and `detect_image.py:26-33`, the `HTTPException(status_code=413)` is raised *inside* the `try` block, and the broad `except Exception as e:` right below catches it and converts it to a `500`. `scam_report.py` avoids that because its validation happens outside the DB `try/except`. Adding `except HTTPException: raise` fixes it in both routes."

---

## 6. Numbers to Memorize

| Category | Exact Verified Value | Where in Repo |
|---|---|---|
| **Benchmark Sample Size** | `500` Text + `500` URL = `1,000` total (`seed=42`, balanced 250/250 each) | `scripts/evaluate.py`, `results/evaluation_metrics.json` |
| **Composite Accuracy** | `56.70%` (`TP=69, TN=498, FP=2, FN=431`) | `results/evaluation_metrics.json` |
| **Composite Precision** | `97.18%` (Text `100.00%`, URL `94.74%`) | `results/evaluation_metrics.json` |
| **Composite Recall** | `13.80%` (Text `13.20%`, URL `14.40%`) | `results/evaluation_metrics.json` |
| **Composite F1 / FPR** | F1 `24.17%`, FPR `0.40%` (`0.00%` Text, `0.80%` URL) | `results/evaluation_metrics.json` |
| **Classification Thresholds** | `low = 0.3` (`safe` → `suspicious`), `high = 0.7` (`suspicious` → `scam`), `60s` TTL cache | `backend/app/utils/config_helper.py` |
| **Whitelist Offset** | `-0.50` (URL `VerifiedProvider`), `-0.30` (PDF author) | `url_detector.py:206`, `pdf_analyzer.py:57` |
| **Correlation Boosts (5 Rules)** | `+0.40` (Academic Financial), `+0.35` (Social Redirection), `+0.30` (Unverified Official), `+0.30` (Data Harvesting), `+0.25` (High-Risk Infra) | `correlation_service.py:6-42` |
| **URL Heuristic Weights** | HTTP `+0.10`, Shortener `+0.20`, Entropy >4.0 `+0.25`, >4 Subdomains `+0.30`, Typosquatting (Levenshtein ≤2 across 8 popular domains) `+0.40`, IP/Hex Mask `+0.50`, Homoglyph `+0.60`, URLScan `+0.60`, RedirectEduJump `+0.35`, DeepScanAI `+0.50` | `url_detector.py:219-309`, `config.py:66` |
| **Image Noise Threshold** | Laplacian variance `< 120.0` flagged smooth | `image_detector_service.py:199` |
| **XP & Level Formula** | Text `10 XP`, URL `15 XP`, Quiz `50 XP`, Awareness cap `150 XP`; `level = (xp // 100) + 1` | `detect_text.py`, `detect_url.py`, `quiz.py`, `awareness.py`, `gamification.py:20` |
| **Badges Implemented** | `2` (`First Response` at 1 scan, `Phishing Hunter` at 10 URL scans) | `gamification.py:56-66` |
| **Rate Limits** | `5/minute` (`/auth/register`, `/auth/login`, `/detect/*`), `3/minute` (`/report/reports`) | `auth.py`, `detect_*.py`, `scam_report.py` |
| **Upload Limits** | `5 MB` (`413`) + `.pdf/.png/.jpg/.jpeg` (`scam_report.py`); `10 MB` (`detect_pdf.py`, `detect_image.py`) | `scam_report.py:20-21`, `detect_pdf.py:11`, `detect_image.py:10` |
| **JWT Expiry** | `30` minutes (`HS256`) | `config.py:15-16` |
| **Codebase Inventory** | `9` DB tables, `13` route files (`12` active + `explainer` paused), `11` service files, `18` HTML pages, `68` passing `pytest` tests | `schema.py`, `routes/`, `services/`, `frontend/`, `tests/` |

---

## 7. Do-NOT-Claim List (Unsupported by Current Code)

Never claim any of the following in an interview or on your resume:

1. **Do NOT claim "~75% accuracy"** — There is no code or artifact proving 75%; the measured heuristic baseline is **56.70% accuracy / 97.18% precision / 13.80% recall** (`results/evaluation_metrics.json`).
2. **Do NOT claim a fine-tuned DistilBERT model is running in deployment** — `scam_detector_v1` weights (`.safetensors`/`.bin`) are absent from the repo; the app defaults to heuristic-first mode unless weights are added or `ENABLE_REMOTE_HF_MODEL=true` downloads untuned `distilbert-base-multilingual-cased`.
3. **Do NOT claim you have model training notebooks or custom dataset pipelines committed** — No training script exists in the repo.
4. **Do NOT claim audio vishing detection works** — Dead audio stubs were removed; no speech/audio analyzer exists.
5. **Do NOT claim an active AI/LLM cyber-tutor** — `explainer.py` is commented out in `backend/app/main.py:67`.
6. **Do NOT claim `CorrelationService` boosts standalone `/detect/text` or `/detect/url` calls** — It is currently wired only inside `pdf_analyzer.py` and `image_detector_service.py`.
7. **Do NOT claim image scans run via Celery background workers** — Only `/detect/pdf` enqueues `process_pdf_task`; `/detect/image` executes synchronously.
8. **Do NOT claim Celery tasks award XP or auto-retry on failure** — `tasks.py` imports `gamification_service` without calling `award_xp`, and has no retry config.
9. **Do NOT claim 100% SSRF immunity** — `is_safe_url()` blocks private/loopback/metadata IPs on initial URLs and redirect hops, but does not pin DNS resolution against TOCTOU DNS rebinding.
10. **Do NOT claim full badge progression or admin report triage** — Only 2 badges exist (`First Response`, `Phishing Hunter`), and there is no admin endpoint to update `ScamReport.status`.
