"""Download offline dark-mode Hyderabad raster map tiles for GarudaSense.

Fetches public Esri World_Dark_Gray_Base + World_Dark_Gray_Reference tiles for
Central Hyderabad (lat 17.395..17.455, lon 78.425..78.505; TGICCC Banjara Hills,
Hussain Sagar, Tank Bund, Necklace Road, Secretariat, Khairatabad) across zoom
levels 12..15, applies a tactical navy balance matching the console palette,
and writes compact 256x256 palette PNGs to frontend/public/map-tiles/{z}/{x}/{y}.png.
"""

from __future__ import annotations

import concurrent.futures
import io
import math
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image
from PIL.Image import open as pil_open

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "frontend" / "public" / "map-tiles"

LAT_MIN, LAT_MAX = 17.395, 17.455
LON_MIN, LON_MAX = 78.425, 78.505
ZOOMS = (12, 13, 14, 15)

BASE_URL = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
REF_URL = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
HEADERS = {"User-Agent": "Mozilla/5.0 (GarudaSense-OfflineMapBundler/1.0)"}


def deg2num(lat_deg: float, lon_deg: float, zoom: int) -> Tuple[int, int]:
    """Convert WGS84 lat/lon to Web Mercator slippy-map tile (x, y)."""
    lat_rad = math.radians(lat_deg)
    n = 1 << zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def _fetch_bytes(url: str, allow_missing: bool = False) -> bytes | None:
    req = urllib.request.Request(url, headers=HEADERS)
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if allow_missing and exc.code in (400, 404):
                return None
            last_exc = exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last_exc = exc
        time.sleep(0.35 * (attempt + 1))
    if allow_missing:
        return None
    raise RuntimeError(f"Failed fetching tile URL {url}: {last_exc}")


def build_tile(task: Tuple[int, int, int]) -> Tuple[int, int, int, int]:
    z, x, y = task
    dest = OUT_ROOT / str(z) / str(x) / f"{y}.png"
    base_bytes = _fetch_bytes(BASE_URL.format(z=z, x=x, y=y))
    if base_bytes is None:
        raise RuntimeError(f"Empty base tile for z={z} x={x} y={y}")
    base_im = pil_open(io.BytesIO(base_bytes)).convert("RGBA")

    ref_bytes = _fetch_bytes(REF_URL.format(z=z, x=x, y=y), allow_missing=True)
    if ref_bytes:
        try:
            ref_im = pil_open(io.BytesIO(ref_bytes)).convert("RGBA")
            if ref_im.size == base_im.size:
                base_im = Image.alpha_composite(base_im, ref_im)
        except OSError:
            pass

    arr = np.array(base_im.convert("RGB"), dtype=np.float32)
    arr[:, :, 0] *= 0.72
    arr[:, :, 1] *= 0.84
    arr[:, :, 2] *= 1.15
    arr = np.clip(arr, 0, 255).astype(np.uint8)

    quantized = Image.fromarray(arr).quantize(
        colors=64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    quantized.save(dest, optimize=True)
    return z, x, y, dest.stat().st_size


def main() -> int:
    if OUT_ROOT.exists():
        shutil.rmtree(OUT_ROOT)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    tasks = []
    for z in ZOOMS:
        x_min, y_max = deg2num(LAT_MIN, LON_MIN, z)
        x_max, y_min = deg2num(LAT_MAX, LON_MAX, z)
        n = 1 << z
        xs = range(max(0, x_min - 1), min(n, x_max + 2))
        ys = range(max(0, y_min - 1), min(n, y_max + 2))
        z_tasks = [(z, x, y) for x in xs for y in ys]
        tasks.extend(z_tasks)
        print(f"Zoom {z}: x=[{min(xs)}..{max(xs)}], y=[{min(ys)}..{max(ys)}] -> {len(z_tasks)} tiles")

    total_bytes = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for _, _, _, sz in pool.map(build_tile, tasks):
            total_bytes += sz

    mb = total_bytes / (1024.0 * 1024.0)
    print(f"Complete: {len(tasks)} PNG tiles written to {OUT_ROOT} ({total_bytes:,} bytes / {mb:.2f} MB)")
    if mb >= 5.0:
        raise RuntimeError(f"Tile bundle exceeded 5 MB budget ({mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
