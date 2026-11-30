"""
TGICCC 5-Second Pre-Flight Verification Script for GarudaSense.

Checks:
  1. Python environment & required packages (fastapi, uvicorn, cv2, numpy, reportlab, pydantic).
  2. Built frontend assets present in frontend/dist/index.html.
  3. All 4 bundled demo videos present and readable by cv2.VideoCapture.
  4. SQLite DB (backend/garudasense.db) and backend/evidence_storage/ writable.
  5. Live server HTTP 200 check (GET /healthz, /api/v1/system/metrics, /, /docs).
  6. Zero external network dependency check on built frontend & offline config.
"""

import importlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import tempfile
import uuid
import urllib.error
import urllib.request
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REQUIRED_PACKAGES = ["fastapi", "uvicorn", "cv2", "numpy", "reportlab", "pydantic"]
BUNDLED_VIDEOS = [
    "surveillance_sample_1.mp4",
    "surveillance_sample_2.mp4",
    "VisDrone-val-uav0000086_00000_v.avi",
    "VisDrone-val-uav0000339_00001_v.avi",
]


def _check_packages() -> Tuple[bool, str]:
    missing = []
    for pkg in REQUIRED_PACKAGES:
        try:
            importlib.import_module(pkg)
        except Exception:
            missing.append(pkg)
    if missing:
        return False, f"Missing packages: {', '.join(missing)}"
    return True, f"Python {sys.version.split()[0]} ({', '.join(REQUIRED_PACKAGES)})"


def _check_frontend_dist() -> Tuple[bool, str]:
    index_path = ROOT / "frontend" / "dist" / "index.html"
    if not index_path.is_file():
        return False, f"Missing {index_path}"
    refs = re.findall(r'(?:src|href)=["\'](/assets/[^"\']+)["\']', index_path.read_text(encoding="utf-8"))
    missing = [ref for ref in refs if not (index_path.parent / ref.lstrip("/")).is_file()]
    if missing or not any(ref.endswith(".js") for ref in refs):
        return False, f"Missing frontend entrypoint or assets: {missing}"
    return True, f"index.html and {len(refs)} referenced assets ready"


def _check_bundled_videos() -> Tuple[bool, str]:
    import cv2

    media_dir = ROOT / "backend" / "media"
    failed = []
    for name in BUNDLED_VIDEOS:
        vp = media_dir / name
        if not vp.is_file():
            failed.append(f"{name} (missing)")
            continue
        cap = cv2.VideoCapture(str(vp))
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            failed.append(f"{name} (unreadable)")
    if failed:
        return False, f"Failed clips: {', '.join(failed)}"
    return True, f"All {len(BUNDLED_VIDEOS)}/4 clips readable via OpenCV"


def _check_storage_writable() -> Tuple[bool, str]:
    db_path = Path(os.environ.get("GARUDASENSE_DB_PATH") or (ROOT / "backend" / "garudasense.db"))
    ev_dir = Path(os.environ.get("GARUDASENSE_EVIDENCE_DIR") or (ROOT / "backend" / "evidence_storage"))
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=5.0)
        try:
            conn.execute("BEGIN")
            conn.execute(f"CREATE TABLE _preflight_{uuid.uuid4().hex} (id INTEGER PRIMARY KEY)")
            conn.rollback()
        finally:
            conn.close()

        ev_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=ev_dir) as probe:
            probe.write(b"ok")
            probe.flush()
        return True, f"DB ({db_path.name}) & {ev_dir.name}/ writable"
    except Exception as exc:
        return False, f"Storage error: {exc}"


def _http_get_status(url: str, timeout: float = 1.5) -> int:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except Exception:
        return 0


def _check_live_server() -> Tuple[bool, str]:
    base_url = "http://127.0.0.1:8000"
    endpoints = ["/healthz", "/api/v1/system/metrics", "/", "/docs"]
    started_proc = None

    if _http_get_status(base_url + "/healthz", timeout=0.6) != 200:
        started_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 40.0
        while time.monotonic() < deadline:
            if _http_get_status(base_url + "/healthz", timeout=0.5) == 200:
                break
            if started_proc.poll() is not None:
                break
            time.sleep(0.25)

    try:
        statuses = {ep: _http_get_status(base_url + ep, timeout=2.0) for ep in endpoints}
        all_ok = all(code == 200 for code in statuses.values())
        summary = ", ".join(f"{ep}={code}" for ep, code in statuses.items())
        if all_ok:
            try:
                with urllib.request.urlopen(base_url + "/healthz", timeout=2) as response:
                    health = json.load(response)
                all_ok = health.get("service") == "GarudaSense Command Gateway" and health.get("status") == "ok"
            except (OSError, ValueError, AttributeError):
                all_ok = False
            if not all_ok:
                summary += ", gateway identity or database health failed"
        return all_ok, summary
    finally:
        if started_proc is not None:
            started_proc.terminate()
            try:
                started_proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                started_proc.kill()
                started_proc.wait()


def running_gateway() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=2) as response:
            health = json.load(response)
        return health.get("service") == "GarudaSense Command Gateway" and health.get("status") == "ok"
    except (OSError, ValueError, AttributeError):
        return False


def _check_zero_external_network() -> Tuple[bool, str]:
    index_path = ROOT / "frontend" / "dist" / "index.html"
    if not index_path.is_file():
        return False, "frontend/dist/index.html missing"
    html = index_path.read_text(encoding="utf-8", errors="ignore")
    ext_refs = re.findall(r'(?:src|href)=["\'](https?://[^"\']+)["\']', html, flags=re.IGNORECASE)
    if ext_refs:
        return False, f"External CDN refs in index.html: {', '.join(ext_refs)}"
    return True, "No external script/style URLs in the dashboard entry HTML"


def main(include_live_server: bool = True) -> int:
    t0 = time.perf_counter()
    checks = [
        ("1. Python Env & Packages", _check_packages),
        ("2. Frontend Dist Assets", _check_frontend_dist),
        ("3. 4x Bundled Demo Videos", _check_bundled_videos),
        ("4. SQLite & Evidence Dir", _check_storage_writable),
    ]
    if include_live_server:
        checks.append(("5. Live Server HTTP 200", _check_live_server))
    checks.append(("6. Local dashboard assets", _check_zero_external_network))

    rows: List[Tuple[str, bool, str]] = []
    for label, fn in checks:
        ok, detail = fn()
        rows.append((label, ok, detail))

    elapsed = time.perf_counter() - t0
    print("\n=== GarudaSense TGICCC Pre-Flight Check ===")
    print(f"{'Check':<28} | {'Status':<6} | Details")
    print("-" * 92)
    for label, ok, detail in rows:
        status = "PASS" if ok else "FAIL"
        print(f"{label:<28} | {status:<6} | {detail}")
    print("-" * 92)
    passed = sum(1 for _, ok, _ in rows if ok)
    print(f"Result: {passed}/{len(rows)} checks PASSED in {elapsed:.2f}s\n")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--running"]:
        raise SystemExit(0 if running_gateway() else 1)
    if sys.argv[1:] == ["--no-server"]:
        raise SystemExit(main(include_live_server=False))
    raise SystemExit(main())
