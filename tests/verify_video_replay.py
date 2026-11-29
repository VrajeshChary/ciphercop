"""Verify a running GarudaSense API on bundled clips and optional uploaded footage."""
import argparse
import base64
import hashlib
import json
import time
import uuid
from pathlib import Path

import cv2
import httpx
import numpy as np
from websockets.sync.client import connect


def measure_stream(url, name, count, low_bandwidth):
    sizes, timestamps, detections, frames = [], [], [], []
    with connect(url, max_size=16 * 1024 * 1024) as socket:
        for _ in range(count):
            raw = socket.recv(timeout=30)
            timestamps.append(time.perf_counter())
            sizes.append(len(raw.encode("utf-8")))
            packet = json.loads(raw)
            assert packet["source_video"] == name and packet["low_bw_mode"] == low_bandwidth, (
                f"Expected source={name}, low_bw={low_bandwidth}; got source={packet.get('source_video')}, low_bw={packet.get('low_bw_mode')}"
            )
            assert packet["drone"] is None and not packet["targets"]
            assert packet["crowd"]["density_ppm2"] is None
            assert packet["quality_gate"]["allow_frt"] is False
            detections.append(packet["crowd"]["person_count"])
            frames.append(packet["crowd"]["source_frame"])
            if low_bandwidth:
                assert packet["frame_base64"] is None
            else:
                jpeg = base64.b64decode(packet["frame_base64"].split(",", 1)[1], validate=True)
                assert cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR) is not None
    elapsed = timestamps[-1] - timestamps[0]
    return dict(messages=count, first_frame=frames[0], last_frame=frames[-1],
                person_boxes=sum(detections), fps=round((count-1)/elapsed, 2),
                payload_kB_s=round(sum(sizes[1:])/elapsed/1000, 2))


def verify(base, extra=None):
    ws = base.replace("http", "ws", 1) + "/ws/v1/missions/M-HYD-2026-01/live"
    with httpx.Client(base_url=base, timeout=60) as client:
        def post(path, **kwargs):
            return client.post(path, **kwargs).raise_for_status().json()

        token = post("/api/v1/auth/login", json={"username": "operator", "password": "operator123"})["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        sources = [s["filename"] for s in client.get("/api/v1/media/sources").raise_for_status().json() if s["type"] == "preloaded"]
        assert sources, "No bundled replay sources available"
        for source in sources + ([extra] if extra else []):
            if isinstance(source, Path):
                with source.open("rb") as file:
                    name = post("/api/v1/media/upload", files={"file": (source.name, file)})["filename"]
            else:
                name = source
                post("/api/v1/media/select", data={"filename": name})
            if client.get("/api/v1/telemetry/latest").raise_for_status().json()["low_bw_mode"]:
                post("/api/v1/demo/toggle_congestion")
            normal = measure_stream(ws, name, 24, False)
            post("/api/v1/demo/toggle_congestion")
            try:
                low = measure_stream(ws, name, 12, True)
            finally:
                post("/api/v1/demo/toggle_congestion")
            eid = "EV-CHECK-" + uuid.uuid4().hex
            cert = post(f"/api/v1/evidence/seal/M-HYD-2026-01/{eid}")
            bundle = client.get(f"/api/v1/evidence/{eid}/bundle").raise_for_status().content
            assert client.get(f"/api/v1/evidence/{eid}/pdf").raise_for_status().content.startswith(b"%PDF")
            for candidate, expected in [(bundle, True), (bundle[:-1] + bytes([bundle[-1] ^ 1]), False)]:
                result = post("/api/v1/evidence/verify", data={"evidence_id": eid},
                              files={"file": ("candidate.bin", candidate)})
                assert result["match"] is expected
                assert result["computed_sha256"] == hashlib.sha256(candidate).hexdigest()
            print(json.dumps(dict(source=str(source), video=normal, telemetry_only=low,
                                  bundle_bytes=len(bundle), verified_sha256=cert["raw_file_sha256"])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--upload", type=Path)
    args = parser.parse_args()
    verify(args.base.rstrip("/"), args.upload)
