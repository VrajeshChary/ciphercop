"""Verify the isolated local demo over HTTP, WebSocket, and (when installed) Chromium."""

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = Path(os.environ.get("GARUDASENSE_UI_SCREENSHOTS", ROOT / "deliverables" / "screenshots"))


def _server_url(proc, log, timeout_sec=90):
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline and proc.poll() is None:
        output = log.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"Uvicorn running on (http://127[.]0[.]0[.]1:[0-9]+)", output)
        if match:
            return match.group(1)
        time.sleep(0.1)
    raise RuntimeError(f"Test server failed to start: {log.read_text(errors='replace')[-3000:]}")


async def _run_httpx_ws_e2e(base_url: str) -> None:
    ws_url = base_url.replace("http://", "ws://") + "/ws/v1/missions/M-HYD-2026-01/live"
    async with httpx.AsyncClient(base_url=base_url, timeout=15.0) as client:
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
        async with websockets.connect(ws_url) as ws:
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

        async with websockets.connect(ws_url) as ws:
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


def _run_playwright_e2e(base_url: str) -> None:
    from playwright.sync_api import expect, sync_playwright

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    errors = []
    benchmark = json.loads((ROOT / "deliverables/verification/visdrone-replay-recovery/metrics.json").read_text())

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("GARUDASENSE_CHROMIUM_PATH"),
            args=["--enable-unsafe-swiftshader"],
        )
        for width, height, tag in [(1920, 1080, "1080p"), (1280, 720, "720p")]:
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.set_default_timeout(20000)
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on("requestfailed", lambda req: errors.append(f"{req.url}: {req.failure}"))
            context.on("request", lambda req: errors.append(f"External request: {req.url}")
                       if urlsplit(req.url).scheme in ("https", "http") and urlsplit(req.url).netloc != urlsplit(base_url).netloc else None)

            # Forward real backend frames; drop delivery temporarily to exercise stream recovery.
            drop_delivery = False
            def proxy(socket):
                server = socket.connect_to_server()
                server.on_message(lambda data: None if drop_delivery else socket.send(data))
            if tag == "1080p":
                page.route_web_socket("**/ws/**", proxy)
            page.goto(base_url)
            feed = page.locator('[role="status"]').filter(has_text=re.compile('^LIVE$'))
            expect(feed).to_be_attached(timeout=45000)
            expect(page.get_by_alt_text("Processed video frame")).to_be_visible()
            assert not page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), f"Horizontal overflow at {width}x{height}"
            canvas = page.locator("canvas.maplibregl-canvas")
            expect(canvas).to_be_visible()
            assert canvas.bounding_box()["height"] >= 350
            expect(page.get_by_text("Offline Vector Renderer Fallback")).to_have_count(0)
            expect(page.get_by_text("Demo responder units", exact=True)).to_have_count(1)
            expect(page.get_by_text("Watchlist comparison uses clothing color.", exact=False)).to_be_visible()
            print(f"{tag}: live video and offline map rendered without horizontal overflow")

            if tag == "1080p":
                court = "VisDrone-val-uav0000086_00000_v.avi"
                with page.expect_response(lambda r: r.url.endswith("/api/v1/media/select")) as selected:
                    page.locator("header select").first.select_option(court)
                assert selected.value.ok, selected.value.text()
                expect(page.locator("header select").first).to_have_value(court)
                expect(page.get_by_alt_text("Processed video frame")).to_be_visible()
                page.screenshot(path=SCREENSHOT_DIR / "01_command_console_1080p.png")
                drop_delivery = True
                expect(page.locator('[role="status"]').filter(has_text="DELAYED")).to_be_attached()
                expect(page.get_by_alt_text("Last received video frame")).to_be_visible()
                expect(page.get_by_text("Signal Interrupted", exact=False)).to_be_visible()
                drop_delivery = False
                expect(feed).to_be_attached()
                print("Heartbeat: real frame -> delayed -> stale with retained frame -> reconnected")

                dialog_upload = page.get_by_role("dialog", name="Upload Custom Aerial Video")
                page.get_by_role("button", name="Upload", exact=True).click()
                file_input = dialog_upload.locator('input[type=file]')
                submit = dialog_upload.get_by_role("button", name="Upload & Activate Feed")
                file_input.set_input_files({"name": "empty.mp4", "mimeType": "video/mp4", "buffer": b""})
                expect(submit).to_be_disabled()
                clip = ROOT / "backend/media/surveillance_sample_2.mp4"
                file_input.set_input_files({"name": "audit-replay.mp4", "mimeType": "video/mp4", "buffer": clip.read_bytes()})
                with page.expect_response(lambda r: "/api/v1/media/upload" in r.url) as upload:
                    submit.click()
                assert upload.value.ok, upload.value.text()
                expect(dialog_upload).to_have_count(0)
                uploaded_name = upload.value.json()["filename"]
                assert uploaded_name.endswith("audit-replay.mp4")
                expect(page.locator("header select").first).to_have_value(uploaded_name)
                expect(page.get_by_alt_text("Processed video frame")).to_be_visible()

                for key, path in [("f", "flow_overlay"), ("g", "geofence"), ("v", "vision_mode"), ("l", "toggle_congestion")]:
                    with page.expect_response(lambda r: r.url.endswith("/" + path)) as response:
                        page.keyboard.press(key)
                    assert response.value.ok, response.value.text()
                expect(page.get_by_text("Video paused in low-bandwidth mode")).to_be_visible()
                page.keyboard.press("m")
                dialog = page.get_by_role("dialog", name=re.compile("Metrics"))
                expect(dialog).to_be_visible()
                rows = dialog.locator("tbody tr")
                expect(rows).to_have_count(len(benchmark))
                for row in rows.all():
                    cells = row.locator("td")
                    data = benchmark[cells.first.get_attribute("title")]["after"]
                    assert cells.all_inner_texts()[1:] == [f"{data['precision']:.2%}", f"{data['recall']:.2%}", f"{data['fps']:.2f}"]
                page.screenshot(path=SCREENSHOT_DIR / "02_low_bw_and_metrics.png")
                page.keyboard.press("Escape")
                page.keyboard.press("l")
                expect(feed).to_be_attached()
                for tab, title in [("Incident Alerts", "Incident Review & Suspect Verification"), ("Lookout Watchlist", "Active Lookout & Suspect Watchlist"), ("BSA-63 Evidence Vault", "Evidence vault")]:
                    page.get_by_role("navigation").get_by_role("button", name=re.compile(tab)).click()
                    expect(page.get_by_role("heading", name=title)).to_be_visible()

                with page.expect_response(lambda r: "/api/v1/evidence/seal/" in r.url) as seal:
                    page.get_by_role("button", name="Seal", exact=True).click()
                assert seal.value.ok, seal.value.text()
                bundle_link = page.get_by_role("link", name="Download sealed bundle")
                pdf_link = page.get_by_role("link", name="Download integrity report")
                bundle = page.request.get(bundle_link.get_attribute("href") if bundle_link.get_attribute("href").startswith("http") else base_url + bundle_link.get_attribute("href"))
                pdf = page.request.get(base_url + pdf_link.get_attribute("href"))
                assert bundle.ok and bundle.body() and pdf.ok and pdf.body().startswith(b"%PDF")
                original = bundle.body()
                altered = original[:-1] + bytes([original[-1] ^ 1])
                for candidate, outcome in [(original, "Digest matches sealed bundle"), (altered, "Digest differs from sealed bundle")]:
                    page.locator('main input[type=file]').set_input_files({"name": "candidate.bin", "mimeType": "application/octet-stream", "buffer": candidate})
                    with page.expect_response(lambda r: r.url.endswith("/api/v1/evidence/verify")) as verification:
                        page.get_by_role("button", name="Upload & Verify").click()
                    result = verification.value.json()
                    assert result["match"] is (candidate == original)
                    assert result["computed_sha256"] == hashlib.sha256(candidate).hexdigest()
                    if candidate == altered:
                        assert result["tamper_details"]["first_altered_byte_offset"] == len(original) - 1
                        expect(page.get_by_text(f"First differing byte at offset {len(original) - 1}", exact=False)).to_be_visible()
                    expect(page.get_by_text(outcome, exact=True)).to_be_visible()
                page.screenshot(path=SCREENSHOT_DIR / "03_evidence_verification.png")
                with page.expect_response(lambda r: "/api/v1/demo/reset" in r.url) as reset:
                    page.keyboard.press("r")
                assert reset.value.ok, reset.value.text()
                expect(page.locator("header select").first).to_have_value("surveillance_sample_1.mp4")
                expect(page.locator("header select").nth(1)).to_have_value("rgb")
                expect(page.get_by_role("button", name="Flow (F)")).to_have_attribute("aria-pressed", "true")
                expect(page.get_by_role("link", name="Download sealed bundle")).to_be_visible()
                print("Verified real video upload, hotkeys, low-bandwidth mode, all views, eleven benchmark rows, sealing, PDF, intact and altered uploads, and reset")
            context.close()
        browser.close()
    assert not errors, errors
    print("Playwright Headless E2E Verification: ALL CHECKS PASSED!")


def main() -> int:
    # Reset deletes uploads. Always create our own data directories and use the port
    # announced by this child, never an operator's running presentation instance.
    with tempfile.TemporaryDirectory(prefix="gs_ui_e2e_") as tmp:
        root = Path(tmp)
        env = os.environ.copy()
        for key, name in (("DB_PATH", "demo.sqlite"), ("EVIDENCE_DIR", "evidence"), ("UPLOADS_DIR", "uploads"), ("LOGS_DIR", "logs")):
            env["GARUDASENSE_" + key] = str(root / name)
        env["GARUDASENSE_REQUIRE_AUTH"] = "0"
        log = root / "server.log"
        with log.open("w", encoding="utf-8") as stream:
            proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "0"],
                                    cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            try:
                base_url = _server_url(proc, log)
                asyncio.run(_run_httpx_ws_e2e(base_url))
                try:
                    import playwright  # noqa: F401
                except ImportError:
                    print("Browser checks skipped: Playwright is unavailable")
                else:
                    _run_playwright_e2e(base_url)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
