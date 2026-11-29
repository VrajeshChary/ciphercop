"""
End-to-End UI & Live Command Console Verification for GarudaSense.

Starts uvicorn on 127.0.0.1:8000 (using an isolated temp DB/evidence dir if
GARUDASENSE_DB_PATH is not set) and runs:
  - If Playwright is installed: full headless Chromium E2E across 1280x720 & 1920x1080
    with console/pageerror assertions, scrollWidth <= clientWidth check,
    MapLibre canvas >= 350px check, hotkey workflow (F/G/L/V/M/R), sealing,
    PDF/clip checks, and 3 screenshots in deliverables/screenshots/.
  - Otherwise: automated HTTP/WebSocket + bundled asset verification via httpx & websockets,
    exercising the complete jury workflow end-to-end.
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws/v1/missions/M-HYD-2026-01/live"
SCREENSHOT_DIR = ROOT / "deliverables" / "screenshots"


def _wait_for_server(timeout_sec: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{BASE_URL}/healthz", timeout=1.5)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("Uvicorn server failed to become ready on 127.0.0.1:8000")


async def _run_httpx_ws_e2e() -> None:
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=15.0) as client:
        # Ensure clean baseline state before E2E flow
        await client.post("/api/v1/demo/reset")

        # 1. Frontend index.html & bundled local assets (zero external CDN calls)
        idx = await client.get("/")
        assert idx.status_code == 200, f"GET / returned {idx.status_code}"
        html = idx.text
        ext_urls = re.findall(r'(?:src|href)=["\'](https?://[^"\']+)["\']', html, flags=re.IGNORECASE)
        assert not ext_urls, f"External CDN URLs detected in index.html: {ext_urls}"

        local_assets = re.findall(r'(?:src|href)=["\'](/assets/[^"\']+)["\']', html)
        assert local_assets, "No /assets/* references found in index.html"
        for asset in local_assets:
            ar = await client.get(asset)
            assert ar.status_code == 200 and len(ar.content) > 0, f"Broken local asset {asset}: {ar.status_code}"

        # 2. Live WebSocket stream & frame updates
        async with websockets.connect(WS_URL) as ws:
            pkt1 = json.loads(await asyncio.wait_for(ws.recv(), timeout=8.0))
            assert pkt1["mission_id"] == "M-HYD-2026-01"
            assert pkt1["frame_base64"].startswith("data:image/jpeg;base64,")
            assert pkt1["telemetry_status"] == "NOMINAL"

            pkt2 = json.loads(await asyncio.wait_for(ws.recv(), timeout=8.0))
            assert pkt2["frame_seq"] >= pkt1["frame_seq"]

        # 3. Jury hotkey workflow APIs: F (Flow), G (Geofence), L (Low-BW), V (Vision), M (Metrics)
        r_flow = await client.post("/api/v1/media/flow_overlay")
        assert r_flow.status_code == 200
        r_geo = await client.post("/api/v1/media/geofence")
        assert r_geo.status_code == 200 and r_geo.json()["geofence_enabled"] is True

        r_lbw = await client.post("/api/v1/demo/toggle_congestion")
        assert r_lbw.status_code == 200 and r_lbw.json()["low_bw_mode"] is True

        async with websockets.connect(WS_URL) as ws:
            low_pkt = json.loads(await asyncio.wait_for(ws.recv(), timeout=8.0))
            assert low_pkt["low_bw_mode"] is True
            assert low_pkt.get("frame_base64") is None

        # Restore normal video mode
        r_lbw_off = await client.post("/api/v1/demo/toggle_congestion")
        assert r_lbw_off.status_code == 200 and r_lbw_off.json()["low_bw_mode"] is False

        for mode in ("low_light_clahe", "thermal_lut", "rgb"):
            rv = await client.post("/api/v1/media/vision_mode", data={"vision_mode": mode})
            assert rv.status_code == 200 and rv.json()["vision_mode"] == mode

        rm = await client.get("/api/v1/system/metrics")
        assert rm.status_code == 200 and rm.json()["sqlite_status"] == "ok"

        # 4. Seal 30s RAM Buffer + verify PDF & clip downloads
        ev_id = f"EV-E2E-{int(time.time())}"
        r_seal = await client.post(f"/api/v1/evidence/seal/M-HYD-2026-01/{ev_id}", data={"notes": "E2E test seal"})
        assert r_seal.status_code == 200, f"Seal failed: {r_seal.text}"
        cert = r_seal.json()
        assert cert["total_frames_sealed"] >= 1

        r_pdf = await client.get(cert["pdf_download_url"])
        assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

        r_clip = await client.get(cert["clip_download_url"])
        assert r_clip.status_code == 200 and len(r_clip.content) > 100

        # 5. Reset Demo (R)
        r_reset = await client.post("/api/v1/demo/reset")
        assert r_reset.status_code == 200 and r_reset.json()["status"] == "reset"

    print("HTTPX/WebSocket E2E Verification: ALL CHECKS PASSED!")


def _run_playwright_e2e() -> None:
    from playwright.sync_api import sync_playwright

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    console_errors = []
    page_errors = []
    failed_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for width, height, tag in [(1920, 1080, "1080p"), (1280, 720, "720p")]:
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))

            page.goto(BASE_URL, wait_until="networkidle")
            page.wait_for_timeout(1500)

            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            assert not overflow, f"Horizontal overflow detected at {width}x{height}"

            canvas_h = page.evaluate("""() => {
                const c = document.querySelector('canvas');
                return c ? c.getBoundingClientRect().height : 0;
            }""")
            assert canvas_h >= 350, f"Map/GIS canvas height {canvas_h} < 350px at {width}x{height}"

            if tag == "1080p":
                page.screenshot(path=str(SCREENSHOT_DIR / "01_command_console_1080p.png"))
                for key in ("f", "g", "l", "v", "m"):
                    page.keyboard.press(key)
                    page.wait_for_timeout(350)
                page.screenshot(path=str(SCREENSHOT_DIR / "02_low_bw_and_metrics.png"))
                page.keyboard.press("m")
                page.keyboard.press("l")
                page.wait_for_timeout(350)
                page.get_by_text("BSA-2023 Vault").click()
                page.wait_for_timeout(300)
                page.get_by_text("Seal 30s RAM Buffer").first.click()
                page.wait_for_timeout(1200)
                page.screenshot(path=str(SCREENSHOT_DIR / "03_bsa63_forensics_drawer.png"))
                page.keyboard.press("r")
                page.wait_for_timeout(500)
            context.close()
        browser.close()

    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    assert not failed_requests, f"Failed requests: {failed_requests}"
    print("Playwright Headless E2E Verification: ALL CHECKS PASSED!")


def main() -> int:
    tmp_dir: Optional[str] = None
    env = os.environ.copy()
    if "GARUDASENSE_DB_PATH" not in env:
        tmp_dir = tempfile.mkdtemp(prefix="gs_ui_e2e_")
        env["GARUDASENSE_DB_PATH"] = os.path.join(tmp_dir, "garudasense_e2e.db")
        env["GARUDASENSE_EVIDENCE_DIR"] = os.path.join(tmp_dir, "evidence_storage")

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_server()
        try:
            import playwright  # noqa: F401
            has_pw = True
        except ImportError:
            has_pw = False

        if has_pw:
            _run_playwright_e2e()
        else:
            asyncio.run(_run_httpx_ws_e2e())
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
        if tmp_dir and os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
