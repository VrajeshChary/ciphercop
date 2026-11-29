"""
Reproducible Ablation & Efficiency Benchmark for GarudaSense.

Measures across the first 150 frames of VisDrone-val-uav0000086_00000_v.avi
and VisDrone-val-uav0000339_00001_v.avi:
  1. Quality-Gate FRT suppression rate vs. passed crops.
  2. Average CPU FPS with show_flow_overlay=False vs. show_flow_overlay=True (3rd-frame caching).
  3. Exact bandwidth reduction (Full Video JPEG+Telemetry kB/s vs. 4G Low-BW Telemetry-Only kB/s).
"""

import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import cv2

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.edge_pipeline import RealVideoCVPipeline, evaluate_face_quality_gate  # noqa: E402

CLIPS = [
    ROOT / "backend" / "media" / "VisDrone-val-uav0000086_00000_v.avi",
    ROOT / "backend" / "media" / "VisDrone-val-uav0000339_00001_v.avi",
]
NUM_FRAMES = 150
PITCH_DEG = -35.0


def _benchmark_clip(clip_path: Path) -> Dict[str, Any]:
    if not clip_path.is_file():
        raise FileNotFoundError(f"Missing VisDrone clip: {clip_path}")

    # Pass 1: show_flow_overlay=False + Quality-Gate crop audit + bandwidth measurement
    pipe_no_flow = RealVideoCVPipeline()
    pipe_no_flow.open_video(str(clip_path))
    telemetry = {"pitch_deg": PITCH_DEG, "alt_m": 52.0}

    total_crops = 0
    suppressed_crops = 0
    passed_crops = 0
    reason_counts = {"small_crop": 0, "motion_blur": 0, "steep_pitch": 0, "other": 0}
    full_payload_bytes = 0
    low_bw_payload_bytes = 0

    t0 = time.perf_counter()
    for i in range(NUM_FRAMES):
        annotated, _, crowd, _ = pipe_no_flow.process_next_frame(
            telemetry=telemetry,
            watchlist={},
            show_flow_overlay=False,
        )
        # Evaluate every detected aerial person crop through the real Quality Gate
        for crop in pipe_no_flow._last_crops.values():
            total_crops += 1
            qg = evaluate_face_quality_gate(crop, pitch_deg=PITCH_DEG)
            if qg.crop_quality_passed:
                passed_crops += 1
            else:
                suppressed_crops += 1
                r = qg.reason.lower()
                if "40x40" in r or "threshold" in r:
                    reason_counts["small_crop"] += 1
                elif "blur" in r:
                    reason_counts["motion_blur"] += 1
                elif "pitch" in r:
                    reason_counts["steep_pitch"] += 1
                else:
                    reason_counts["other"] += 1

        # Measure serialized payload size (Full Video vs. 4G Low-BW Telemetry-Only)
        ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 72])
        b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""
        base_pkt = {
            "mission_id": "M-HYD-2026-01",
            "frame_seq": i + 1,
            "crowd": crowd,
            "drone": {"lat": 17.4239, "lon": 78.4738, "alt_m": 52.0, "pitch_deg": PITCH_DEG},
        }
        low_bw_payload_bytes += len(json.dumps({**base_pkt, "low_bw_mode": True}).encode("utf-8"))
        full_payload_bytes += len(json.dumps({**base_pkt, "low_bw_mode": False, "frame_base64": b64}).encode("utf-8"))

    elapsed_no_flow = max(1e-6, time.perf_counter() - t0)
    fps_no_flow = NUM_FRAMES / elapsed_no_flow
    pipe_no_flow._stop_reader()
    if pipe_no_flow.cap is not None:
        pipe_no_flow.cap.release()

    # Pass 2: show_flow_overlay=True (with 3rd-frame caching)
    pipe_flow = RealVideoCVPipeline()
    pipe_flow.open_video(str(clip_path))
    t1 = time.perf_counter()
    for _ in range(NUM_FRAMES):
        pipe_flow.process_next_frame(telemetry=telemetry, watchlist={}, show_flow_overlay=True)
    elapsed_flow = max(1e-6, time.perf_counter() - t1)
    fps_flow = NUM_FRAMES / elapsed_flow
    pipe_flow._stop_reader()
    if pipe_flow.cap is not None:
        pipe_flow.cap.release()

    full_kbps = (full_payload_bytes / elapsed_no_flow) / 1024.0
    low_bw_kbps = (low_bw_payload_bytes / elapsed_no_flow) / 1024.0
    bw_reduction_pct = (1.0 - (low_bw_payload_bytes / max(1, full_payload_bytes))) * 100.0
    suppression_pct = (suppressed_crops / max(1, total_crops)) * 100.0
    passed_pct = (passed_crops / max(1, total_crops)) * 100.0

    return {
        "clip": clip_path.name,
        "frames": NUM_FRAMES,
        "total_crops": total_crops,
        "suppressed_crops": suppressed_crops,
        "passed_crops": passed_crops,
        "suppression_pct": round(suppression_pct, 2),
        "passed_pct": round(passed_pct, 2),
        "reason_counts": reason_counts,
        "fps_no_flow": round(fps_no_flow, 2),
        "fps_with_flow": round(fps_flow, 2),
        "full_hd_kbps": round(full_kbps, 2),
        "low_bw_kbps": round(low_bw_kbps, 2),
        "bw_reduction_pct": round(bw_reduction_pct, 2),
    }


def main() -> None:
    results: List[Dict[str, Any]] = []
    print(f"Running GarudaSense Ablation ({NUM_FRAMES} frames/clip)...")
    for clip in CLIPS:
        res = _benchmark_clip(clip)
        results.append(res)
        print(
            f"[{res['clip']}] "
            f"Crops={res['total_crops']} (Suppressed={res['suppressed_crops']} [{res['suppression_pct']}%], "
            f"Passed={res['passed_crops']} [{res['passed_pct']}%]) | "
            f"FPS no_flow={res['fps_no_flow']} vs flow={res['fps_with_flow']} | "
            f"BW Full={res['full_hd_kbps']} kB/s vs 4G-LowBW={res['low_bw_kbps']} kB/s (-{res['bw_reduction_pct']}%)"
        )
    print("\nJSON_SUMMARY:")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
