# GarudaSense Security & AppSec Audit Report

**Scope:** `backend/` (`app.py`, `security.py`, `routers/auth.py`, `routers/missions.py`, `routers/media.py`, `routers/forensics.py`)  
**Target Environment:** CipherCop 2026 — TGICCC Offline Command Gateway  
**Verification Baseline:** `python -m pytest -v` (**49 passed** in 15.08s)

---

## 1. Executive Summary of Findings & Remediations

| # | Risk Area | Finding Before Hardening | Remediation Implemented | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Unvalidated File Uploads** | Watchlist image uploads and custom MP4 uploads lacked magic-byte checks and size limits, risking spoofed MIME payloads or disk exhaustion. | Added `validate_image_bytes` (JPEG/PNG magic bytes, 10 MB cap) and `save_validated_video_upload` (MP4/MOV `ftyp`, AVI `RIFF..AVI `, MKV EBML magic bytes, 200 MB streaming cap) returning HTTP `413` / `415`. | **Fixed** |
| 2 | **Path-Traversal via IDs** | `mission_id`, `alert_id`, and `evidence_id` path/form parameters were not validated against an allowlist before touching `evidence_storage`. | Added `validate_safe_id` (`^[A-Za-z0-9_-]{3,64}$`) across all mission, alert, and forensic endpoints, returning HTTP `400` on invalid IDs. | **Fixed** |
| 3 | **Hardcoded JWT Secret** | `JWT_SECRET` was hardcoded directly in `backend/routers/auth.py`. | Loaded signing key from `GARUDASENSE_JWT_SECRET` env var with an explicit startup warning logged to `audit_logger` when using the dev fallback. | **Fixed** |
| 4 | **Invalid Bearer Token Fallback** | `get_current_user` silently fell back to the default `operator` profile even when an invalid/tampered `Authorization: Bearer ...` header was sent. | Rejected malformed schemes, unknown subjects, and invalid/expired JWTs with HTTP `401`; retained headerless offline demo fallback unless `GARUDASENSE_REQUIRE_AUTH=1`. | **Fixed** |
| 5 | **Permissive CORS Policy** | `CORSMiddleware` allowed `allow_origins=["*"]`. | Restricted `allow_origins` to `["http://127.0.0.1:8000", "http://localhost:5173", "http://localhost:8000"]`. | **Fixed** |
| 6 | **Missing Brute-Force / Seal Throttling** | `/api/v1/auth/login` and `/api/v1/evidence/seal` had no request rate limits. | Added thread-safe sliding-window `InMemoryRateLimiter` (20 req/60s per client IP) returning HTTP `429` on `/api/v1/auth/login` and `/api/v1/evidence/seal`. | **Fixed** |

---

## 2. Implemented Controls

### 2.1 Centralized Security Helpers (`backend/security.py`)
- **`validate_safe_id(value, field_name)`**: Enforces `^[A-Za-z0-9_-]{3,64}$` on `mission_id`, `alert_id`, `target_id`, and `evidence_id` (path and form inputs).
- **`validate_image_bytes(data)`**: Enforces `<= 10 MB` (`413`) and JPEG (`FF D8 FF`) or PNG (`89 50 4E 47 0D 0A 1A 0A`) magic bytes (`415`).
- **`save_validated_video_upload(upload_file, dest_path)`**: Streams uploads in 1 MB chunks, checks MP4/MOV (`ftyp`), AVI (`RIFF...AVI `), or MKV (`1A 45 DF A3`) header signatures (`415`), and aborts + deletes partial files if `> 200 MB` (`413`).
- **`enforce_upload_stream_size(upload_file)`**: Caps `/api/v1/evidence/verify` uploads at `200 MB` (`413`) without restricting byte signatures so arbitrary tampered files can still be SHA-256 audited.
- **`InMemoryRateLimiter`**: Per-IP sliding-window limiter (`20 requests / 60s`) applied to `/api/v1/auth/login` and `/api/v1/evidence/seal/{mission_id}/{evidence_id}`.

### 2.2 Auth & CORS Hardening
- **`GARUDASENSE_JWT_SECRET`**: Configured via environment variable in `backend/routers/auth.py`. When unset, a clear `SECURITY_CONFIG` warning is emitted to both Python logging and `backend/logs/garudasense.log`.
- **CORS**: Locked down in `backend/app.py` to local TGICCC / Vite origins (`http://127.0.0.1:8000`, `http://localhost:5173`, `http://localhost:8000`).

---

## 3. Automated Security Verification (`tests/test_garudasense.py`)
- `test_security_path_traversal_and_id_sanitization`: Verifies rejection (`400`/`404`) of traversal strings (`..%2Fetc%2Fpasswd`, `../etc/passwd`, `bad$id!`, single-char IDs) across evidence and mission routes.
- `test_security_magic_bytes_and_oversized_upload_rejection`: Verifies `415` on spoofed JPEG/MP4 headers and `413` on `> 10 MB` watchlist image uploads.
- `test_security_unauthorized_token_and_rate_limiting`: Verifies `401` on invalid Bearer JWTs and `429` after 20 requests/min on `/api/v1/auth/login`.
- Full regression suite: `python -m pytest -v` → **49 passed** in 15.08s.
