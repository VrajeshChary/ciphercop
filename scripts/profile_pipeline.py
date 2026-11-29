"""
Stage-by-Stage Hot-Path Profiler for GarudaSense RealVideoCVPipeline.

Profiles 150 frames of VisDrone-val-uav0000086_00000_v.avi with:
  - show_flow_overlay=True (3rd-frame Farneback optical flow)
  - privacy_blur=True (Gaussian head/torso blur)
  - active 1-target HSV Re-ID watchlist + IoU tracking + Quality Gate
  - JPEG encode at production quality=70

Run:
    python scripts/profile_pipeline.py
"""

import sys
import time
from pathlib import Path
from typing import Dict

import cv2

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.edge_pipeline import RealVideoCVPipeline  # noqa: E402

CLIP_PATH = ROOT / "backend" / "media" / "VisDrone-val-uav0000086_00000_v.avi"
NUM_FRAMES = 150
TELEMETRY = {"pitch_deg": -35.0, "alt_m": 52.0}
JPEG_PARAMS = [cv2.IMWRITE_JPEG_QUALITY, 70]


def _measure_raw_decode_ms(clip: Path, num_frames: int) -> float:
    cap = cv2.VideoCapture(str(clip))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video for decode check: {clip}")
    t0 = time.perf_counter()
    count = 0
    for _ in range(num_frames):
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        count += 1
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    cap.release()
    return elapsed_ms / max(1, count)


def main() -> None:
    if not CLIP_PATH.is_file():
        raise FileNotFoundError(f"Missing VisDrone clip: {CLIP_PATH}")

    raw_decode_ms = _measure_raw_decode_ms(CLIP_PATH, NUM_FRAMES)

    pipe = RealVideoCVPipeline()
    pipe.open_video(str(CLIP_PATH))

    # Warmup (3 frames: compile/warm OpenVINO & populate a real person appearance profile)
    for _ in range(3):
        pipe.process_next_frame(
            telemetry=TELEMETRY,
            watchlist={},
            privacy_blur=True,
            show_flow_overlay=True,
        )
    profile = pipe.get_track_appearance()
    watchlist: Dict[str, Dict] = (
        {"TRG-PROFILE-01": {"target_id": "TRG-PROFILE-01", "target_name": "Reference Pedestrian", "appearance_profile": profile}}
        if profile is not None
        else {}
    )

    pipe.open_video(str(CLIP_PATH))
    # Give background reader thread a brief moment to prefetch frame 1 into queue
    time.sleep(0.05)

    totals = {
        "decode_ms": 0.0,
        "inference_ms": 0.0,
        "tracking_qg_reid_ms": 0.0,
        "farneback_flow_ms": 0.0,
        "preview_resize_ms": 0.0,
        "preview_wait_ms": 0.0,
        "privacy_blur_ms": 0.0,
        "hud_overlay_ms": 0.0,
        "jpeg_encode_ms": 0.0,
        "wall_ms": 0.0,
    }
    people_sum = 0
    flow_recompute_count = 0

    for _ in range(NUM_FRAMES):
        stage: Dict[str, float] = {}
        wt0 = time.perf_counter()
        annotated, _, crowd, _ = pipe.process_next_frame(
            telemetry=TELEMETRY,
            watchlist=watchlist,
            privacy_blur=True,
            show_flow_overlay=True,
            stage_timings=stage,
        )
        tj0 = time.perf_counter()
        ok, jpeg = cv2.imencode(".jpg", annotated, JPEG_PARAMS)
        if not ok or jpeg is None:
            raise RuntimeError("JPEG encode failed")
        wt1 = time.perf_counter()

        stage["jpeg_encode_ms"] = (wt1 - tj0) * 1000.0
        stage["wall_ms"] = (wt1 - wt0) * 1000.0

        for k in totals:
            totals[k] += stage.get(k, 0.0)
        people_sum += int(crowd.get("person_count", 0))
        if stage.get("farneback_flow_ms", 0.0) > 0.0:
            flow_recompute_count += 1

    backend_name = pipe.detector_backend
    avg_fps_meta = pipe.fps
    async_worker = pipe.motion_worker is not None and pipe.aerial_person_detector is not None
    pipe.close(shutdown_workers=True)

    avgs = {k: v / NUM_FRAMES for k, v in totals.items()}
    total_ms = avgs["wall_ms"]
    cpu_fps = 1000.0 / max(1e-6, total_ms)

    blur_hud_jpeg_ms = avgs["privacy_blur_ms"] + avgs["hud_overlay_ms"] + avgs["jpeg_encode_ms"]

    print(f"Clip            : {CLIP_PATH.name} ({NUM_FRAMES} frames, native {avg_fps_meta:.1f} FPS)")
    print(f"Detector        : {backend_name} | Async motion worker: {async_worker} | Watchlist targets: {len(watchlist)}")
    print(f"Avg detections  : {people_sum / NUM_FRAMES:.1f} persons/frame | Farneback flow updates: {flow_recompute_count}/{NUM_FRAMES} frames")
    print()
    print("| Pipeline Stage                                    | Avg ms/frame | % Wall Budget | Notes |")
    print("|---------------------------------------------------|-------------:|--------------:|-------|")
    print(
        f"| Frame decode/read (main-thread wait)            | {avgs['decode_ms']:12.3f} | {avgs['decode_ms']/total_ms*100:12.1f}% | "
        f"Async reader active (standalone cv2.read: {raw_decode_ms:.3f} ms) |"
    )
    print(
        f"| OpenVINO INT8 YOLOv8s inference                   | {avgs['inference_ms']:12.3f} | {avgs['inference_ms']/total_ms*100:12.1f}% | "
        f"Keyframe detector + LK/patch motion propagation |"
    )
    print(
        f"| IoU tracking + Quality Gate + HSV Re-ID           | {avgs['tracking_qg_reid_ms']:12.3f} | {avgs['tracking_qg_reid_ms']/total_ms*100:12.1f}% | "
        f"Crowd stats + track IDs + cached crop gate & Re-ID |"
    )
    flow_note = (
        f"3rd-frame worker CPU: {avgs['farneback_flow_ms']:.3f} ms flow + {avgs['preview_resize_ms']:.3f} ms resize; overlaps inference"
        if async_worker
        else f"Synchronous flow + {avgs['preview_resize_ms']:.3f} ms preview resize"
    )
    flow_wall = avgs["preview_wait_ms"] if async_worker else (avgs["farneback_flow_ms"] + avgs["preview_resize_ms"])
    print(
        f"| 3rd-frame Farneback optical flow (wall stall)     | {flow_wall:12.3f} | {flow_wall/total_ms*100:12.1f}% | {flow_note} |"
    )
    print(
        f"| Privacy blur + HUD overlay + JPEG encode (q=70)   | {blur_hud_jpeg_ms:12.3f} | {blur_hud_jpeg_ms/total_ms*100:12.1f}% | "
        f"Blur {avgs['privacy_blur_ms']:.3f} ms + HUD {avgs['hud_overlay_ms']:.3f} ms + JPEG {avgs['jpeg_encode_ms']:.3f} ms |"
    )
    print("|---------------------------------------------------|-------------:|--------------:|-------|")
    print(f"| Total hot-path budget (incl. JPEG encode)         | {total_ms:12.3f} |        100.0% | Sustained CPU Throughput: {cpu_fps:.2f} FPS |")


if __name__ == "__main__":
    main()
