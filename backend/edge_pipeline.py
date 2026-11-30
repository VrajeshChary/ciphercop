import os
import hashlib
import logging
import queue
import time
import cv2
import threading
import numpy as np
from collections import deque
from concurrent.futures import ThreadPoolExecutor

cv2.setUseOptimized(True)
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from backend.aerial_support import AerialSupport
from backend.aerial_detector import AerialPersonDetector, box_iou
from typing import Tuple, Dict, List, Optional, Any, Union

@dataclass
class QualityGateResult:
    crop_quality_passed: bool
    reason: str
    active_modality: str
    blur_score: Optional[float]
    crop_w: int = 0
    crop_h: int = 0

    def to_dict(self) -> Dict:
        if self.crop_quality_passed:
            status = "Face Quality Gate Passed (Gimbal Pitch <= 45°)"
            modality = "Face Quality Gate Passed -> HSV Torso Re-ID"
            allow = True
        else:
            status = f"Face Quality Gate Suppressed FRT: {self.reason}"
            modality = "FRT Suppressed -> HSV Torso Re-ID"
            allow = False
        return {
            "allow_frt": allow,
            "crop_quality_passed": self.crop_quality_passed,
            "reason": self.reason,
            "active_modality": modality,
            "blur_score": round(self.blur_score, 2) if self.blur_score is not None else None,
            "crop_dimensions": [self.crop_w, self.crop_h],
            "status_pill": status
        }

def evaluate_face_quality_gate(
    face_crop: Optional[np.ndarray],
    pitch_deg: Optional[float],
    min_size_px: int = 40,
    min_laplacian_var: float = 65.0,
    blur_score: Optional[float] = None,
) -> QualityGateResult:
    """Check a detected person crop for usable detail. This does not identify a face."""
    modality = "Person detection"
    if face_crop is None or face_crop.size == 0:
        return QualityGateResult(False, "No pedestrian crop detected", modality, None)
    h, w = face_crop.shape[:2]
    if blur_score is not None:
        blur_var = float(blur_score)
    else:
        gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY) if face_crop.ndim == 3 else face_crop
        blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if pitch_deg is None or not np.isfinite(pitch_deg):
        reason = "Camera pitch unavailable"
    elif abs(pitch_deg) > 45.0:
        reason = f"Steep aerial pitch ({abs(pitch_deg):.1f}° > 45.0°)"
    elif min(w, h) < min_size_px:
        reason = f"Crop resolution ({w}x{h}px) below {min_size_px}px quality threshold"
    elif blur_var < min_laplacian_var:
        reason = f"Motion blur detected (Laplacian variance {blur_var:.1f} < {min_laplacian_var:.1f})"
    else:
        return QualityGateResult(True, "Quality Gate Passed for person crop", modality, blur_var, w, h)
    return QualityGateResult(False, reason, modality, blur_var, w, h)


def _compute_flow_and_motion(prev_gray, curr_gray):
    angular_std = None
    mean_speed = None
    flow = None
    mag = None
    ang = None
    if prev_gray is not None and prev_gray.size > 0 and curr_gray.size > 0:
        # Downscale for consistent real-time optical flow computation
        p_small = cv2.resize(prev_gray, (320, 180), interpolation=cv2.INTER_AREA) if prev_gray.shape[:2] != (180, 320) else prev_gray
        c_small = cv2.resize(curr_gray, (320, 180), interpolation=cv2.INTER_AREA) if curr_gray.shape[:2] != (180, 320) else curr_gray

        flow = cv2.calcOpticalFlowFarneback(
            p_small, c_small, None, 0.5, 3, 15, 3, 5, 1.2, 0
        )
        mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        active_mask = mag > 0.8
        angular_std = float(np.std(ang[active_mask])) if np.any(active_mask) else 0.0
        mean_speed = float(np.mean(mag[active_mask])) if np.any(active_mask) else 0.0
    return angular_std, mean_speed, flow, mag, ang


def _image_motion(prev_gray, curr_gray):
    angular_std, mean_speed, _, _, _ = _compute_flow_and_motion(prev_gray, curr_gray)
    return angular_std, mean_speed


def _tracking_image(frame):
    scale = min(.5, 960.0 / max(frame.shape[:2]))
    return cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


def _prepare_preview(frame, previous_gray, refresh_flow, tracking_frame=None, timing: Optional[Dict[str, float]] = None):
    """Prepare the display and crowd-motion input independently of detection."""
    t0 = time.perf_counter() if timing is not None else 0.0
    h, w = frame.shape[:2]
    scale = min(854.0 / w, 480.0 / h, 1.0)
    # Reuse an anti-aliased intermediate for the preview and dense motion.
    display_source = frame
    if scale <= .5:
        display_source = tracking_frame if tracking_frame is not None else cv2.resize(
            frame, ((w + 1) // 2, (h + 1) // 2), interpolation=cv2.INTER_AREA
        )
    if scale == 1.0:
        disp_base = frame
    else:
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        disp_base = cv2.resize(display_source, size, interpolation=cv2.INTER_LINEAR)
    gray_source = disp_base if (disp_base.shape[1] >= 320 and disp_base.shape[0] >= 180) else display_source
    gray = cv2.cvtColor(cv2.resize(gray_source, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    t1 = time.perf_counter() if timing is not None else 0.0
    motion = _compute_flow_and_motion(previous_gray, gray) if refresh_flow else None
    if timing is not None:
        t2 = time.perf_counter()
        timing["preview_resize_ms"] = (t1 - t0) * 1000.0
        timing["farneback_flow_ms"] = (t2 - t1) * 1000.0 if refresh_flow else 0.0
    return gray, motion, disp_base


def analyze_crowd_turbulence(
    prev_gray: Optional[np.ndarray],
    curr_gray: np.ndarray,
    person_count: int,
    ground_area_m2: Optional[float],
    measured_motion=None,
) -> Dict:
    """Describe image motion and estimate density only with a known ground area."""
    density_ppm2 = None
    if ground_area_m2 is not None and np.isfinite(ground_area_m2) and ground_area_m2 > 0:
        density_ppm2 = person_count / ground_area_m2
    angular_std, mean_speed = measured_motion if measured_motion is not None else _image_motion(prev_gray, curr_gray)

    # High angular variance + high density signals opposing crowd streams / crush hazard
    if density_ppm2 is None:
        alert_level = "UNAVAILABLE"
    elif density_ppm2 >= 4.5 or (density_ppm2 >= 3.8 and angular_std is not None and angular_std > 1.4):
        alert_level = "RED_CRUSH_WARNING"
    elif density_ppm2 >= 3.2 or (angular_std is not None and angular_std > 1.6):
        alert_level = "AMBER_CONGESTION"
    else:
        alert_level = "NORMAL"

    return {
        "person_count": person_count,
        "density_ppm2": round(density_ppm2, 2) if density_ppm2 is not None else None,
        "flow_angular_turbulence": round(angular_std, 3) if angular_std is not None else None,
        "mean_motion_speed": round(mean_speed, 2) if mean_speed is not None else None,
        "alert_level": alert_level
    }

@lru_cache(maxsize=16)
def _privacy_kernel(size: int):
    return cv2.getGaussianKernel(size, 12, cv2.CV_32F)


def blur_non_target_bystanders(
    frame: np.ndarray,
    bboxes_with_flag: List[Tuple[int, int, int, int, bool]],
    *,
    inplace: bool = False,
) -> np.ndarray:
    """
    Privacy-by-Design: Applies Gaussian blur in RAM directly to civilian faces/heads
    prior to dashboard streaming or forensic export.
    bboxes_with_flag: list of (x1, y1, x2, y2, is_watchlist_target)
    """
    out = frame if inplace else frame.copy()
    h, w = out.shape[:2]
    for (x1, y1, x2, y2, is_watchlist_target) in bboxes_with_flag:
        if not is_watchlist_target:
            cx1 = max(0, min(w - 1, int(x1)))
            cy1 = max(0, min(h - 1, int(y1)))
            cx2 = max(0, min(w, int(x2)))
            # Focus blur on upper body / head region for privacy
            head_y2 = cy1 + max(15, int((y2 - y1) * 0.45))
            cy2 = max(0, min(h, head_y2))

            if cx2 > cx1 and cy2 > cy1:
                roi = out[cy1:cy2, cx1:cx2]
                if roi.size > 0:
                    kw = max(3, (roi.shape[1] // 2) * 2 + 1)
                    kh = max(3, (roi.shape[0] // 2) * 2 + 1)
                    cv2.sepFilter2D(
                        roi, -1, _privacy_kernel(min(31, kw)), _privacy_kernel(min(31, kh)), dst=roi
                    )
    return out

# OpenCV HSV anchors (H: 0..179, S: 0..255, V: 0..255) for text-only watchlist priors.
_COLOR_HSV_ANCHORS: Dict[str, Tuple[int, int, int]] = {
    "red": (2, 200, 190),
    "maroon": (175, 180, 120),
    "orange": (14, 210, 210),
    "yellow": (28, 200, 220),
    "green": (58, 170, 150),
    "cyan": (92, 180, 190),
    "navy": (115, 190, 100),
    "blue": (110, 180, 180),
    "purple": (138, 160, 150),
    "pink": (162, 130, 210),
    "brown": (15, 140, 100),
    "beige": (20, 60, 200),
    "khaki": (25, 80, 175),
    "white": (0, 15, 235),
    "gray": (0, 20, 130),
    "grey": (0, 20, 130),
    "black": (0, 25, 30),
}


def _color_name_to_hs_hist(color_name: str) -> np.ndarray:
    """Build a normalized 16x8 H-S histogram prior from a color name."""
    hist = np.full((16, 8), 1e-4, dtype=np.float32)
    tokens = (color_name or "").lower().split()
    matched = [ _COLOR_HSV_ANCHORS[t] for t in tokens if t in _COLOR_HSV_ANCHORS ]
    if not matched:
        for key, hsv in _COLOR_HSV_ANCHORS.items():
            if key in (color_name or "").lower():
                matched.append(hsv)
    if matched:
        for h_val, s_val, _ in matched:
            hb = min(15, int(h_val * 16 / 180))
            sb = min(7, int(s_val * 8 / 256))
            for dh in (-1, 0, 1):
                for ds in (-1, 0, 1):
                    weight = 1.0 if (dh == 0 and ds == 0) else 0.35
                    hist[(hb + dh) % 16, max(0, min(7, sb + ds))] += weight
    else:
        hist[:] = 1.0
    hist /= float(hist.sum())
    return hist


def _hs_hist_from_hsv(hsv_region: np.ndarray) -> np.ndarray:
    hist = cv2.calcHist([hsv_region], [0, 1], None, [16, 8], [0, 180, 0, 256]).astype(np.float32)
    total = float(hist.sum())
    if total > 0:
        hist /= total
    else:
        hist.fill(1.0 / hist.size)
    return hist


def _hs_hist(bgr_region: np.ndarray) -> np.ndarray:
    return _hs_hist_from_hsv(cv2.cvtColor(bgr_region, cv2.COLOR_BGR2HSV))


def _crop_appearance_arrays(person_crop: np.ndarray):
    hsv = cv2.cvtColor(person_crop, cv2.COLOR_BGR2HSV)
    h = hsv.shape[0]
    mid = max(1, h // 2)
    u_crop = _hs_hist_from_hsv(hsv[:mid, :])
    l_crop = _hs_hist_from_hsv(hsv[mid:, :] if h >= 4 else hsv)
    crop_vec = np.concatenate([u_crop.ravel(), l_crop.ravel()]).astype(np.float32)
    crop_norm = float(np.linalg.norm(crop_vec))
    crop_unit = (crop_vec / crop_norm) if crop_norm > 0 else None
    return u_crop, l_crop, crop_vec.shape, crop_unit


def _target_profile_arrays(target_profile: Dict[str, Any]):
    u_tgt = np.asarray(target_profile.get("upper_hist"), dtype=np.float32)
    l_tgt = np.asarray(target_profile.get("lower_hist"), dtype=np.float32)
    if u_tgt.shape != (16, 8) or l_tgt.shape != (16, 8):
        return None
    tgt_vec = np.asarray(target_profile.get("feature_vector", []), dtype=np.float32)
    return u_tgt, l_tgt, tgt_vec


def _compare_prepared_appearance(crop_arrays, target_arrays) -> float:
    u_crop, l_crop, crop_shape, crop_unit = crop_arrays
    u_tgt, l_tgt, tgt_vec = target_arrays
    bhatt_u = 1.0 - float(cv2.compareHist(u_crop, u_tgt, cv2.HISTCMP_BHATTACHARYYA))
    bhatt_l = 1.0 - float(cv2.compareHist(l_crop, l_tgt, cv2.HISTCMP_BHATTACHARYYA))
    bhatt_sim = max(0.0, min(1.0, 0.5 * (bhatt_u + bhatt_l)))
    if crop_unit is not None and tgt_vec.shape == crop_shape:
        cos_sim = float(np.dot(crop_unit, tgt_vec))
        cos_sim = max(0.0, min(1.0, cos_sim))
    else:
        cos_sim = bhatt_sim
    return round(0.6 * bhatt_sim + 0.4 * cos_sim, 4)


def extract_color_descriptor(img: np.ndarray) -> Dict[str, float]:
    """Extracts HSV summary statistics for a person crop."""
    if img is None or img.size == 0:
        return {}
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return {
        "hue_mean": round(float(np.mean(hsv[..., 0])), 1),
        "sat_mean": round(float(np.mean(hsv[..., 1])), 1),
        "val_mean": round(float(np.mean(hsv[..., 2])), 1)
    }


def extract_appearance_profile(
    img: Optional[np.ndarray] = None,
    upper_color: str = "",
    lower_color: str = "",
) -> Dict[str, Any]:
    """Extract normalized upper/lower HSV histograms and an L2-normalized feature vector."""
    if img is not None and img.size > 0:
        h, w = img.shape[:2]
        mid = max(1, h // 2)
        upper_img = img[:mid, :]
        lower_img = img[mid:, :] if h >= 4 else img
        upper_hist = _hs_hist(upper_img)
        lower_hist = _hs_hist(lower_img)
        summary = extract_color_descriptor(img)
        aspect = round(w / max(1.0, float(h)), 3)
        source = "image_crop"
    else:
        upper_hist = _color_name_to_hs_hist(upper_color)
        lower_hist = _color_name_to_hs_hist(lower_color)
        summary = {}
        aspect = 0.45
        source = "color_descriptor"

    vec = np.concatenate([upper_hist.ravel(), lower_hist.ravel()]).astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return {
        "source": source,
        "upper_hist": upper_hist.tolist(),
        "lower_hist": lower_hist.tolist(),
        "feature_vector": vec.tolist(),
        "aspect_ratio": aspect,
        **summary,
    }


def compare_appearance(person_crop: np.ndarray, target_profile: Dict[str, Any]) -> float:
    """Compute real Bhattacharyya + cosine appearance similarity in [0.0, 1.0]."""
    if person_crop is None or person_crop.size == 0 or not target_profile:
        return 0.0
    target_arrays = _target_profile_arrays(target_profile)
    if target_arrays is None:
        return 0.0
    crop_arrays = _crop_appearance_arrays(person_crop)
    return _compare_prepared_appearance(crop_arrays, target_arrays)


_CLAHE = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))


def apply_vision_mode(frame: np.ndarray, vision_mode: str = "rgb") -> np.ndarray:
    """Apply night/low-light enhancement or thermal LUT to a BGR frame."""
    if frame is None or frame.size == 0 or vision_mode == "rgb":
        return frame
    if vision_mode == "low_light_clahe":
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        l_eq = _CLAHE.apply(l_ch)
        return cv2.cvtColor(cv2.merge((l_eq, a_ch, b_ch)), cv2.COLOR_LAB2BGR)
    if vision_mode == "thermal_lut":
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO)
    return frame


def compute_crush_countdown(
    density_window: List[Tuple[float, float]],
    current_density: Optional[float],
) -> Tuple[Optional[float], Optional[float]]:
    """Compute d(density)/dt (persons/m2/min) and ETA to 4.5 p/m2 crush threshold."""
    if current_density is None or len(density_window) < 2:
        return None, None
    times = np.asarray([t for t, _ in density_window], dtype=np.float64)
    densities = np.asarray([d for _, d in density_window], dtype=np.float64)
    dt = times - times[0]
    if float(dt[-1]) <= 1e-6:
        return 0.0, None
    dt_mean = float(dt.mean())
    d_mean = float(densities.mean())
    denom = float(np.sum((dt - dt_mean) ** 2))
    if denom <= 1e-12:
        return 0.0, None
    slope_per_sec = float(np.sum((dt - dt_mean) * (densities - d_mean)) / denom)
    rate_per_min = round(slope_per_sec * 60.0, 2)
    eta_sec = None
    if current_density < 4.5 and rate_per_min > 0.3:
        eta_sec = min(300.0, round((4.5 - current_density) / (rate_per_min / 60.0), 1))
    return rate_per_min, eta_sec


def _crowd_flow_cells(flow, mag, ang):
    """Summarize the flow grid once for all frames that reuse this flow field."""
    fh, fw = flow.shape[:2]
    cw, ch = fw // 8, fh // 6
    result = []
    for r in range(6):
        y = slice(r * ch, (r + 1) * ch if r < 5 else fh)
        for c in range(8):
            x = slice(c * cw, (c + 1) * cw if c < 7 else fw)
            cell_mag = mag[y, x]
            active = cell_mag > 0.8
            n_active = int(np.count_nonzero(active))
            turbulence = float(np.std(ang[y, x][active])) if n_active >= 4 else 0.0
            speed = float(np.mean(cell_mag[active])) if n_active else 0.0
            dx = float(np.mean(flow[y, x, 0]))
            dy = float(np.mean(flow[y, x, 1]))
            result.append((n_active, turbulence, speed, dx, dy))
    return result


def render_crowd_flow_overlay(
    frame: np.ndarray,
    flow: Optional[np.ndarray],
    person_boxes: List[Tuple[int, int, int, int]],
    density_ppm2: Optional[float],
    angular_std: Optional[float],
    mag: Optional[np.ndarray] = None,
    ang: Optional[np.ndarray] = None,
    cell_motion=None,
) -> np.ndarray:
    """Render a semi-transparent optical-flow/density grid and turbulence arrows onto frame."""
    if flow is None or frame is None or frame.size == 0:
        return frame
    h, w = frame.shape[:2]
    fh, fw = flow.shape[:2]  # (180, 320)
    cols, rows = 8, 6
    cw, ch = fw // cols, fh // rows

    if cell_motion is None:
        if mag is None or ang is None:
            mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        cell_motion = _crowd_flow_cells(flow, mag, ang)
    sx, sy = fw / max(1.0, float(w)), fh / max(1.0, float(h))
    cell_counts = np.zeros((rows, cols), dtype=np.int32)
    for x1, y1, x2, y2 in person_boxes:
        cx = min(cols - 1, max(0, int(((x1 + x2) * 0.5 * sx) // cw)))
        cy = min(rows - 1, max(0, int(((y1 + y2) * 0.5 * sy) // ch)))
        cell_counts[cy, cx] += 1

    arrow_cells: List[Tuple[int, int, float, float, Tuple[int, int, int]]] = []
    cell_w = w / cols
    cell_h = h / rows
    for r in range(rows):
        py0, py1 = int(round(r * cell_h)), int(round((r + 1) * cell_h))
        for c in range(cols):
            px0, px1 = int(round(c * cell_w)), int(round((c + 1) * cell_w))
            n_active, cell_turb, cell_speed, dx, dy = cell_motion[r * cols + c]
            local_count = int(cell_counts[r, c])
            if n_active == 0 and local_count == 0:
                continue

            is_crimson = (
                (density_ppm2 is not None and density_ppm2 >= 4.5 and (local_count > 0 or cell_turb > 1.0))
                or (cell_turb > 1.4 and cell_speed > 1.0)
            )
            is_amber = not is_crimson and (
                (density_ppm2 is not None and density_ppm2 >= 3.5 and local_count > 0)
                or (cell_turb > 1.05 and cell_speed > 0.8)
            )
            if is_crimson:
                tint = (9, 9, 52)       # 0.22 * (40, 40, 235)
                arrow_col = (40, 40, 235)
            elif is_amber:
                tint = (0, 40, 56)      # 0.22 * (0, 180, 255)
                arrow_col = (0, 180, 255)
            else:
                tint = (48, 42, 9)      # 0.22 * (220, 190, 40)
                arrow_col = (220, 190, 40)

            if is_crimson or is_amber or local_count > 0 or cell_speed > 0.8:
                roi = frame[py0:py1, px0:px1]
                cv2.add(roi, tint, dst=roi)
            if is_crimson or is_amber or cell_speed > 1.2:
                arrow_cells.append((c * cw + cw // 2, r * ch + ch // 2, dx, dy, arrow_col))

    inv_sx, inv_sy = w / float(fw), h / float(fh)
    for cx, cy, dx, dy, color in arrow_cells:
        px, py = int(cx * inv_sx), int(cy * inv_sy)
        ex = int(px + np.clip(dx * 5.0 * inv_sx, -36, 36))
        ey = int(py + np.clip(dy * 5.0 * inv_sy, -36, 36))
        if abs(ex - px) + abs(ey - py) >= 4:
            cv2.arrowedLine(frame, (px, py), (ex, ey), color, 2, cv2.LINE_AA, tipLength=0.35)
    return frame


_LABEL_INSET = 4
_LABEL_FONT = cv2.FONT_HERSHEY_SIMPLEX


@lru_cache(maxsize=2048)
def _label_metrics(parts, scale):
    sizes = [cv2.getTextSize(part, _LABEL_FONT, scale, 1) for part in parts]
    widths = tuple(size[0][0] for size in sizes)
    ascent = max(size[0][1] for size in sizes)
    descent = max(size[1] for size in sizes)
    return sum(widths) + 10 + 10 * (len(parts) - 1), ascent + descent + 4, widths, ascent


@lru_cache(maxsize=128)
def _pill_blend_template(width, height):
    mask = np.zeros((height, width), dtype=np.uint8)
    radius = (height - 1) // 2
    left, right = radius, width - radius - 1
    cv2.rectangle(mask, (left, 0), (right, height - 1), 255, cv2.FILLED, cv2.LINE_AA)
    cv2.circle(mask, (left, radius), radius, 255, cv2.FILLED, cv2.LINE_AA)
    cv2.circle(mask, (right, radius), radius, 255, cv2.FILLED, cv2.LINE_AA)
    backing = np.full((height, width, 3), (13, 16, 22), dtype=np.uint8)
    alpha = mask.astype(np.float32) * (.86 / 255)
    return backing, 1 - alpha, alpha


class _FrameLabels:
    """Lay out readable pills on the display buffer before painting them."""

    def __init__(self, shape):
        self.h, self.w = shape[:2]
        scale = min(self.w / 854, self.h / 480)
        self.font_scale = round(max(.32, min(.46, .46 * scale)), 2)
        # Two-pixel row bitmasks avoid 100K-bit shifts while preserving exact layout spacing.
        self.row_masks = [0] * ((self.h + 3) // 2)
        self.labels = []
        self.leaders = []

    def place(self, parts, box, color=(247, 249, 252), *, inside=False):
        width, height, widths, ascent = _label_metrics(parts, self.font_scale)
        max_x = self.w - _LABEL_INSET - width
        max_y = self.h - _LABEL_INSET - height
        if max_x < _LABEL_INSET or max_y < _LABEL_INSET:
            return None
        x1, y1, x2, y2 = box
        above, below = y1 - height - 3, y2 + 3
        y_choices = (y1 + 3, above, below) if inside else (above, below, y1 + 3)
        if not inside and above < _LABEL_INSET:
            y_choices = (below, y1 + 3, above)
        step = height + 4
        xs = tuple(dict.fromkeys(
            max(_LABEL_INSET, min(max_x, int(x)))
            for x in (x1, x2 - width, (x1 + x2 - width) // 2, x1 - width - 3, x2 + 3)
        ))
        columns = [
            (x, ((1 << ((x + width + 2) // 2 - (col := (x - 1) // 2))) - 1) << col)
            for x in xs
        ]
        row_masks = self.row_masks
        tested_rows = set()
        for offset in (0, -step, step, -2 * step, 2 * step):
            for base_y in y_choices:
                y = max(_LABEL_INSET, min(max_y, int(base_y + offset)))
                if y in tested_rows:
                    continue
                tested_rows.add(y)
                row = (y - 1) // 2
                end_row = (y + height + 2) // 2
                for x, span in columns:
                    conflict = False
                    for r in range(row, end_row):
                        if row_masks[r] & span:
                            conflict = True
                            break
                    if conflict:
                        continue
                    for r in range(row, end_row):
                        row_masks[r] |= span
                    self.labels.append((x, y, width, height, parts, widths, ascent, color))
                    center_x, center_y = x + width // 2, y + height // 2
                    anchor = (int(max(x1, min(x2, center_x))), int(max(y1, min(y2, center_y))))
                    edge = (max(x, min(x + width - 1, anchor[0])), max(y, min(y + height - 1, anchor[1])))
                    if abs(edge[0] - anchor[0]) + abs(edge[1] - anchor[1]) >= 10:
                        self.leaders.append((anchor, edge))
                    return x, y, x + width, y + height
        return None

    def draw(self, frame):
        for anchor, edge in self.leaders:
            cv2.line(frame, anchor, edge, (160, 177, 194), 1, cv2.LINE_AA)
        for x, y, width, height, parts, widths, ascent, color in self.labels:
            roi = frame[y:y + height, x:x + width]
            backing, retain, alpha = _pill_blend_template(width, height)
            cv2.blendLinear(roi, backing, retain, alpha, dst=roi)
            pen = x + 5
            baseline = y + 2 + ascent
            for i, (part, text_width) in enumerate(zip(parts, widths)):
                if i:
                    # Hershey fonts cannot render the Unicode bullet.
                    cv2.circle(frame, (pen + 5, baseline - ascent // 2), 1, color, cv2.FILLED, cv2.LINE_AA)
                    pen += 10
                cv2.putText(frame, part, (pen, baseline), _LABEL_FONT, self.font_scale, color, 1, cv2.LINE_AA)
                pen += text_width


RESTRICTED_ZONE_NORM: List[Tuple[float, float]] = [
    (0.55, 0.45),
    (0.92, 0.45),
    (0.92, 0.90),
    (0.55, 0.90),
]


class RealVideoCVPipeline:
    """Decode footage, measure motion and detect people without assigning identities."""

    def __init__(self, video_source: Union[str, int] = "backend/media/surveillance_sample_1.mp4",
                 weights_path: str = str(Path(__file__).resolve().parent.parent / "models" / "yolov8n.pt"),
                 inference_size: Optional[int] = None):
        self.lock = threading.RLock()
        self._rtsp_retry_at: Optional[float] = None
        self.video_source = video_source
        self.weights_path = weights_path
        self.inference_size = inference_size
        self.yolo_model = None
        self.aerial_cpu_model = None
        self.aerial_specialist = None
        self.aerial_person_detector = None
        self.motion_worker = None
        self.aerial_support = AerialSupport()
        self.hog_detector = None
        self.detector_backend = "none"
        self.cap = None
        self.prev_gray = None
        self.frame_index = 0
        self.total_frames = 0
        self.fps = 0.0
        self._tracks: List[Tuple[str, Tuple[int, int, int, int]]] = []
        self._next_track_num = 1
        self._trails: Dict[str, deque] = {}
        self._trail_scale = (1.0, 1.0)
        self._last_crops: Dict[str, np.ndarray] = {}
        self._zone_entry_time: Dict[str, float] = {}
        self._density_window: deque = deque(maxlen=30)
        self._cached_flow: Optional[np.ndarray] = None
        self._cached_mag: Optional[np.ndarray] = None
        self._cached_ang: Optional[np.ndarray] = None
        self._cached_overlay_cells = None
        self._cached_motion: Tuple[Optional[float], Optional[float]] = (None, None)
        self._frame_queue: Optional[queue.Queue] = None
        self._reader_stop: Optional[threading.Event] = None
        self._reader_thread: Optional[threading.Thread] = None

        # 1. Attempt YOLOv8 load
        if os.path.exists(weights_path):
            try:
                from ultralytics import YOLO
                self.yolo_model = YOLO(weights_path)
                self.detector_backend = "yolov8"
            except Exception as e:
                logging.getLogger(__name__).warning("[CVPipeline] Ultralytics load error: %s", e)

        # Use the quantized export only with its exact source weights. Custom
        # weights and explicit benchmark sizes keep their normal PyTorch path.
        weights = Path(weights_path).resolve()
        models_dir = weights.parent if weights.parent.name == "models" else weights.parent / "models"
        optimized = models_dir / "yolov8n_int8_openvino_model"
        manifest = optimized / "source-sha256.txt"
        if self.yolo_model is not None and inference_size is None and manifest.is_file():
            try:
                import openvino as ov
                compatible = hashlib.sha256(weights.read_bytes()).hexdigest() == manifest.read_text(encoding="utf-8").strip()
                if compatible and "CPU" in ov.Core().available_devices:
                    self.aerial_cpu_model = YOLO(str(optimized), task="detect")
                    specialist = optimized.parent / "visdrone11n_int8_openvino_model"
                    if (specialist / "visdrone11n.xml").is_file():
                        self.aerial_specialist = YOLO(str(specialist), task="detect")
                    model_path = optimized.parent / "edgefirst_yolov8s_int8" / "detector.xml"
                    if model_path.is_file():
                        self.aerial_person_detector = AerialPersonDetector(model_path)
                        self.motion_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="crowd-motion")
            except (ImportError, RuntimeError, OSError, ValueError) as exc:
                logging.getLogger(__name__).warning("Using PyTorch detector: %s", exc)

        # 2. If YOLO not loaded, initialize OpenCV HOG pedestrian detector as genuine fallback
        if self.yolo_model is None:
            try:
                self.hog_detector = cv2.HOGDescriptor()
                self.hog_detector.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
                self.detector_backend = "opencv_hog"
            except Exception as e:
                logging.getLogger(__name__).warning("[CVPipeline] OpenCV HOG fallback error: %s", e)

        try:
            self.open_video(video_source)
        except ValueError as exc:
            logging.getLogger(__name__).warning("[CVPipeline] %s", exc)

    def _stop_reader(self):
        stop = self._reader_stop
        q = self._frame_queue
        t = self._reader_thread
        if stop is not None:
            stop.set()
        if q is not None:
            while not q.empty():
                try:
                    q.get_nowait()
                except queue.Empty:
                    break
        if t is not None and t.is_alive():
            t.join(timeout=5.0)
        if q is not None:
            while not q.empty():
                try:
                    q.get_nowait()
                except queue.Empty:
                    break
        self._reader_thread = None
        self._reader_stop = None
        self._frame_queue = None

    def stop(self, shutdown_workers: bool = False) -> None:
        """Signal the reader stop event, join the daemon thread, and release VideoCapture."""
        with self.lock:
            self._stop_reader()
            if self.cap is not None:
                self.cap.release()
                self.cap = None
            self.pending_frame = None
            self._rtsp_retry_at = None
            if shutdown_workers and self.motion_worker is not None:
                self.motion_worker.shutdown(wait=False, cancel_futures=True)
                self.motion_worker = None

    def close(self, shutdown_workers: bool = False) -> None:
        """Stop background reader thread before releasing VideoCapture."""
        self.stop(shutdown_workers=shutdown_workers)

    def _start_reader(self):
        self._stop_reader()
        if self.cap is None or not self.cap.isOpened():
            return
        live_rtsp = self._is_rtsp(self.video_source)
        q: queue.Queue = queue.Queue(maxsize=1 if live_rtsp else 2)
        stop = threading.Event()
        cap = self.cap

        def _loop():
            while not stop.is_set() and cap.isOpened():
                try:
                    ok, frame = cap.read()
                except cv2.error:
                    if stop.is_set():
                        break
                    raise
                tracking_frame = None
                if ok and frame is not None and not live_rtsp and self.aerial_person_detector is not None:
                    height, width = frame.shape[:2]
                    if max(height, width) >= 3200 and min(height, width) >= 1600:
                        # The detector and preview need exactly this raster.
                        # Prepare it while the previous frame is being processed.
                        tracking_frame = _tracking_image(frame)
                while not stop.is_set():
                    try:
                        q.put((ok, frame, tracking_frame), timeout=0 if live_rtsp else 0.05)
                        break
                    except queue.Full:
                        if live_rtsp:
                            # A fresh live image is more useful than a backlog.
                            # File replay still delivers every decoded frame.
                            try:
                                q.get_nowait()
                            except queue.Empty:
                                pass
                if not ok:
                    break

        t = threading.Thread(target=_loop, name="video-reader", daemon=True)
        self._frame_queue = q
        self._reader_stop = stop
        self._reader_thread = t
        t.start()

    def get_track_appearance(self, track_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Extract appearance profile from the latest cached crop for a track (or first active track)."""
        with self.lock:
            crop = self._last_crops.get(track_id) if track_id else None
            if crop is None and self._last_crops:
                crop = next(iter(self._last_crops.values()))
            if crop is None or crop.size == 0:
                return None
            return extract_appearance_profile(crop)

    def open_video(self, source: Union[str, int], timeout_sec: Optional[float] = None):
        capture_source = int(source) if isinstance(source, str) and source.isdigit() else source

        def _try_open():
            if self._is_rtsp(capture_source):
                os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
                cap_cand = cv2.VideoCapture(capture_source, cv2.CAP_FFMPEG, [
                    cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 2000,
                    cv2.CAP_PROP_READ_TIMEOUT_MSEC, 2000,
                ])
            else:
                cap_cand = cv2.VideoCapture(capture_source)
            ok_read, frame0 = cap_cand.read()
            if not ok_read or frame0 is None:
                cap_cand.release()
                raise ValueError("Video source could not be decoded or returned no frames")
            return cap_cand, frame0

        with self.lock:
            if timeout_sec is not None:
                result_box: Dict[str, Any] = {}
                abandoned = threading.Event()

                def _worker():
                    try:
                        cap_cand, frame0 = _try_open()
                        if abandoned.is_set():
                            cap_cand.release()
                            return
                        result_box["value"] = (cap_cand, frame0)
                    except Exception as exc:
                        if not abandoned.is_set():
                            result_box["error"] = exc

                t = threading.Thread(target=_worker, daemon=True)
                t.start()
                t.join(timeout=timeout_sec)
                if t.is_alive():
                    abandoned.set()
                    raise TimeoutError(f"Live source timed out after {timeout_sec:.1f}s")
                if "error" in result_box:
                    raise result_box["error"]
                candidate, first_frame = result_box["value"]
            else:
                candidate, first_frame = _try_open()

            self._stop_reader()
            if self.cap is not None:
                self.cap.release()
            if self.motion_worker is None and self.aerial_person_detector is not None:
                self.motion_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="crowd-motion")
            self.cap = candidate
            self._rtsp_retry_at = None
            self.video_source = source
            self.pending_frame = first_frame
            self.prev_gray = None
            self.aerial_support.reset()
            if self.aerial_person_detector is not None:
                self.aerial_person_detector.reset()
            self.frame_index = 0
            self._tracks = []
            self._next_track_num = 1
            self._trails = {}
            self._last_crops = {}
            self._zone_entry_time = {}
            self._density_window = deque(maxlen=30)
            self._cached_flow = None
            self._cached_overlay_cells = None
            self._cached_mag = None
            self._cached_ang = None
            self._cached_motion = (None, None)
            self.total_frames = int(candidate.get(cv2.CAP_PROP_FRAME_COUNT))
            self.fps = float(candidate.get(cv2.CAP_PROP_FPS))

    @staticmethod
    def _is_rtsp(source):
        return isinstance(source, str) and source.lower().startswith(("rtsp://", "rtsps://"))

    def _mark_rtsp_disconnected(self):
        self._stop_reader()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self._rtsp_retry_at = time.monotonic() + 1.0

    def detect_pedestrians(self, frame: np.ndarray, *, measure_sharpness=True, tracking_frame=None) -> List[Dict[str, Any]]:
        """
        Runs real computer vision object detection on an actual image frame.
        Uses YOLOv8 if loaded; otherwise uses OpenCV HOG default people detector.
        Returns genuine bounding boxes, crops, dimensions, and sharpness metrics.
        """
        h, w = frame.shape[:2]
        detections = []

        if self.yolo_model is not None:
            try:
                high_resolution = max(h, w) >= 960
                optimized = high_resolution and self.aerial_cpu_model is not None
                specialist_active = optimized and self.aerial_specialist is not None
                motion_active = optimized and self.aerial_person_detector is not None
                if motion_active:
                    try:
                        rows = self.aerial_person_detector.detect(frame, tracking_frame=tracking_frame,
                                                                 motion_worker=self.motion_worker)
                    except Exception as exc:
                        logging.getLogger(__name__).warning("Disabling EdgeFirst aerial detector: %s", exc)
                        self.aerial_person_detector = None
                        motion_active = False
                if specialist_active and not motion_active:
                    try:
                        size = self.aerial_support.input_size(frame)
                        result = self.aerial_specialist(frame, imgsz=size, classes=[0, 1, 3],
                                                        conf=.075, agnostic_nms=True, device="intel:cpu", verbose=False)
                        rows = self.aerial_support.select(result[0].boxes.data.cpu().numpy())
                    except Exception as exc:
                        logging.getLogger(__name__).warning("Disabling VisDrone detector: %s", exc)
                        self.aerial_specialist = None
                        self.aerial_support.reset()
                        specialist_active = False
                if optimized and not (motion_active or specialist_active):
                    try:
                        results = self.aerial_cpu_model(frame, imgsz=1536, classes=[0, 2],
                                                        conf=0.12, device="intel:cpu", verbose=False)
                    except Exception as exc:
                        # The CPU plugin compiles on first use. Retry this same
                        # frame on PyTorch if the local runtime cannot execute it.
                        logging.getLogger(__name__).warning("Disabling OpenVINO detector: %s", exc)
                        self.aerial_cpu_model = None
                        optimized = False
                if not optimized:
                    size = self.inference_size or (960 if high_resolution else 480)
                    results = self.yolo_model(frame, imgsz=size, classes=[0, 2], conf=0.25, verbose=False)
                if motion_active:
                    self.detector_backend = self.aerial_person_detector.backend
                elif specialist_active:
                    self.detector_backend = "visdrone-yolo11n-openvino-int8-cpu"
                else:
                    self.detector_backend = "yolov8-openvino-int8-cpu" if optimized else "yolov8"
                    rows = results[0].boxes.data.cpu().numpy() if results else ()
                if len(rows):
                    distant_people = False
                    wide_distant_people = False
                    street_riders = None
                    if motion_active:
                        people_rows = rows[rows[:, 5] == 0]
                        heights = people_rows[:, 3] - people_rows[:, 1]
                        widths = people_rows[:, 2] - people_rows[:, 0]
                        distant_people = len(heights) >= 6 and np.count_nonzero(heights < 24) >= .6 * len(heights)
                        if distant_people:
                            tiny = heights < 26
                            wide_distant_people = np.count_nonzero(tiny & (widths > heights)) > .5 * np.count_nonzero(tiny)
                        if (len(heights) >= 5 and len(rows) - len(heights) >= 12
                                and 2 * np.count_nonzero(heights <= 34) >= len(heights)
                                and 3 * np.count_nonzero(widths > heights) <= len(heights)):
                            # Person rows precede car rows in both detector and tracking output.
                            detector = self.aerial_person_detector
                            street_riders = detector.rider_matches[detector.accepted]
                    for row_index, row in enumerate(rows):
                        coords = row[:4]
                        conf, cls_id = float(row[4]), int(row[5])
                        # Apply the lower cutoff only to small person boxes in source pixels.
                        if optimized and not (specialist_active or motion_active) and conf < 0.25 and (cls_id != 0 or coords[3] - coords[1] >= 40):
                            continue
                        x1, y1 = max(0, int(coords[0])), max(0, int(coords[1]))
                        x2, y2 = min(w, int(coords[2])), min(h, int(coords[3]))
                        if distant_people and cls_id == 0 and y2 - y1 < 26:
                            # Limit shape rejection to scenes with consistent wide,
                            # distant proposals. Upright views can have narrow people.
                            if wide_distant_people and x2 - x1 <= y2 - y1:
                                continue
                            if y2 - y1 < 20 and round(conf, 3) < .36:
                                continue
                            # Very small boxes tend to be too wide after the
                            # general small-person calibration.
                            dx, dy = .09 * (x2 - x1), .20 * (y2 - y1)
                            x1, x2 = round(x1 + dx), round(x2 - dx)
                            y1, y2 = max(0, round(y1 - dy)), min(h, round(y2 + dy))
                        box_w = x2 - x1
                        box_h = y2 - y1
                        if motion_active and self.aerial_person_detector.tiled and cls_id == 0 and box_w < 12:
                            continue
                        if street_riders is not None and cls_id == 0 and 0 < box_h < 45:
                            if box_w >= .94 * box_h or (box_w >= .85 * box_h and street_riders[row_index]):
                                continue
                        if box_w > 5 and box_h > 5:
                            crop = frame[y1:y2, x1:x2]
                            detection = {
                                "cls_id": cls_id,
                                "cls_name": "person" if cls_id == 0 else "vehicle",
                                "conf": round(conf, 3),
                                "bbox": (x1, y1, x2, y2),
                                "w": box_w,
                                "h": box_h,
                                "norm_center": ((x1 + x2) / (2.0 * w), y2 / float(h)),
                                "crop": crop
                            }
                            if measure_sharpness and cls_id == 0:
                                gray_crop = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
                                _, stddev = cv2.meanStdDev(cv2.Laplacian(gray_crop, cv2.CV_16S))
                                detection["laplacian_var"] = round(float(stddev[0, 0]) ** 2, 2)
                            detections.append(detection)
                if motion_active:
                    # Box calibration and motion alignment can reintroduce
                    # duplicate boxes after the detector's own suppression.
                    people = sorted((d for d in detections if d["cls_id"] == 0 and d["h"] >= 40),
                                    key=lambda d: -d["conf"])
                    if len(people) > 1:
                        boxes = np.asarray([d["bbox"] for d in people], dtype=np.float32)
                        spans = boxes[:, 2:] - boxes[:, :2]
                        centers = boxes[:, 2:] + boxes[:, :2]
                        close = (np.abs(centers[:, None] - centers) <= .4 * np.minimum(spans[:, None], spans)).all(axis=2)
                        duplicates = np.triu(close & (box_iou(boxes, boxes) > .6), k=1)
                        suppressed = np.zeros(len(people), dtype=bool)
                        for i in range(len(people)):
                            if not suppressed[i]:
                                suppressed |= duplicates[i]
                        removed = {id(d) for d, drop in zip(people, suppressed) if drop}
                        detections = [d for d in detections if id(d) not in removed]
                return detections
            except Exception as e:
                raise RuntimeError("YOLO inference failed") from e

        # Fallback to OpenCV HOG People Detector
        if self.hog_detector is not None:
            min_w, min_h = self.hog_detector.winSize
            if w < min_w or h < min_h:
                raise RuntimeError("Frame is too small for the HOG detector")
            try:
                rects, weights = self.hog_detector.detectMultiScale(
                    frame, winStride=(4, 4), padding=(8, 8), scale=1.05
                )
                for idx, (rx, ry, rw, rh) in enumerate(rects):
                    x1, y1 = max(0, int(rx)), max(0, int(ry))
                    x2, y2 = min(w, int(rx + rw)), min(h, int(ry + rh))
                    box_w = x2 - x1
                    box_h = y2 - y1
                    conf = float(weights[idx])
                    if box_w > 5 and box_h > 5:
                        crop = frame[y1:y2, x1:x2]
                        gray_crop = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if len(crop.shape) == 3 else crop
                        sharpness = float(cv2.Laplacian(gray_crop, cv2.CV_64F).var()) if crop.size > 0 else 0.0
                        detections.append({
                            "cls_id": 0,
                            "cls_name": "person",
                            "conf": round(conf, 3),
                            "bbox": (x1, y1, x2, y2),
                            "w": box_w,
                            "h": box_h,
                            "laplacian_var": round(sharpness, 2),
                            "norm_center": ((x1 + x2) / (2.0 * w), y2 / float(h)),
                            "crop": crop
                        })
                return detections
            except Exception as e:
                raise RuntimeError("HOG inference failed") from e

        raise RuntimeError("No person detector is available")

    def _assign_tracks(self, people: List[Dict[str, Any]]) -> List[str]:
        """Assign short-term track IDs via greedy IoU matching against previous frame."""
        if not people:
            self._tracks = []
            return []
        if not self._tracks:
            assigned = []
            new_tracks = []
            for d in people:
                tid = f"TRK-{self._next_track_num:03d}"
                self._next_track_num += 1
                assigned.append(tid)
                new_tracks.append((tid, d["bbox"]))
            self._tracks = new_tracks
            return assigned

        prev_boxes = np.asarray([b for _, b in self._tracks], dtype=np.float32)
        curr_boxes = np.asarray([d["bbox"] for d in people], dtype=np.float32)
        inter = np.maximum(
            0.0,
            np.minimum(curr_boxes[:, None, 2:4], prev_boxes[:, 2:4])
            - np.maximum(curr_boxes[:, None, :2], prev_boxes[:, :2]),
        ).prod(axis=2)
        c_area = np.maximum(1.0, (curr_boxes[:, 2:4] - curr_boxes[:, :2]).prod(axis=1))
        p_area = np.maximum(1.0, (prev_boxes[:, 2:4] - prev_boxes[:, :2]).prod(axis=1))
        iou = inter / np.maximum(1.0, c_area[:, None] + p_area - inter)

        assigned: List[Optional[str]] = [None] * len(people)
        used_prev = set()
        scores = iou.ravel()
        candidates = np.flatnonzero(scores >= 0.25)
        for flat_idx in candidates[np.argsort(-scores[candidates], kind="stable")]:
            ci, pi = divmod(int(flat_idx), len(self._tracks))
            if assigned[ci] is not None or pi in used_prev:
                continue
            assigned[ci] = self._tracks[pi][0]
            used_prev.add(pi)

        new_tracks = []
        result = []
        for idx, d in enumerate(people):
            tid = assigned[idx]
            if tid is None:
                tid = f"TRK-{self._next_track_num:03d}"
                self._next_track_num += 1
            result.append(tid)
            new_tracks.append((tid, d["bbox"]))
        self._tracks = new_tracks
        return result

    def process_next_frame(
        self,
        telemetry: Dict[str, Any],
        watchlist: Dict[str, Dict[str, Any]],
        privacy_blur: bool = True,
        show_flow_overlay: bool = True,
        geofence_enabled: bool = False,
        restricted_zone_norm: Optional[List[Tuple[float, float]]] = None,
        vision_mode: str = "rgb",
        stage_timings: Optional[Dict[str, float]] = None,
    ) -> Tuple[np.ndarray, List[Dict[str, Any]], Dict[str, Any], QualityGateResult]:
        """Process one decoded frame. A watchlist never identifies someone by color or box order."""
        collect_perf = stage_timings is not None
        with self.lock:
            if self._rtsp_retry_at is not None:
                if time.monotonic() < self._rtsp_retry_at:
                    raise RuntimeError("RTSP feed interrupted; retry pending")
                try:
                    self.open_video(self.video_source, timeout_sec=3.0)
                except (ValueError, TimeoutError, cv2.error) as exc:
                    self._rtsp_retry_at = time.monotonic() + 1.0
                    raise RuntimeError("RTSP feed interrupted; retry pending") from exc
            if self.cap is None or not self.cap.isOpened():
                if self.cap is not None and self._is_rtsp(self.video_source):
                    self._mark_rtsp_disconnected()
                self._stop_reader()
                raise RuntimeError("No readable video source")
            t_decode0 = time.perf_counter() if collect_perf else 0.0
            tracking_frame = None
            if self.pending_frame is not None:
                frame = self.pending_frame
                self.pending_frame = None
                if self._reader_thread is None:
                    self._start_reader()
            else:
                if self._frame_queue is not None:
                    try:
                        ok, frame, tracking_frame = self._frame_queue.get(timeout=5.0)
                    except queue.Empty as exc:
                        if self._is_rtsp(self.video_source):
                            self._mark_rtsp_disconnected()
                        raise RuntimeError("Timed out waiting for a decoded frame") from exc
                    if self.aerial_person_detector is None:
                        tracking_frame = None
                else:
                    ok, frame = self.cap.read()
                    self._start_reader()
                if not ok and not self._is_rtsp(self.video_source) and self.total_frames > 0 and self.frame_index >= self.total_frames:
                    self._stop_reader()
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = self.cap.read()
                    self.prev_gray = None
                    self.frame_index = 0
                    self._tracks = []
                    self._trails = {}
                    self._last_crops = {}
                    self._zone_entry_time = {}
                    self._cached_flow = None
                    self._cached_overlay_cells = None
                    self._cached_mag = None
                    self._cached_ang = None
                    self._cached_motion = (None, None)
                    self.aerial_support.reset()
                    if self.aerial_person_detector is not None:
                        self.aerial_person_detector.reset()
                    if ok and frame is not None:
                        self._start_reader()
                if not ok or frame is None:
                    if self._is_rtsp(self.video_source):
                        self._mark_rtsp_disconnected()
                    raise RuntimeError("Video frame could not be decoded")
            if collect_perf:
                stage_timings["decode_ms"] = (time.perf_counter() - t_decode0) * 1000.0
            self.frame_index += 1
            recompute_flow = self.prev_gray is not None and (
                self._cached_flow is None or (self.frame_index - 1) % 3 == 0
            )
            h, w = frame.shape[:2]
            t_track_resize0 = time.perf_counter() if collect_perf else 0.0
            if tracking_frame is None and self.aerial_person_detector is not None and (w >= 1708 or h >= 960):
                tracking_frame = _tracking_image(frame)
            if collect_perf:
                stage_timings["tracking_resize_ms"] = (time.perf_counter() - t_track_resize0) * 1000.0
            preview_timing = {} if collect_perf else None
            preview_task = None
            if self.motion_worker is not None and self.aerial_person_detector is not None and max(frame.shape[:2]) >= 960:
                preview_task = self.motion_worker.submit(
                    _prepare_preview, frame, self.prev_gray, recompute_flow, tracking_frame, preview_timing
                )
            else:
                preview = _prepare_preview(frame, self.prev_gray, recompute_flow, tracking_frame, preview_timing)
            t_infer0 = time.perf_counter() if collect_perf else 0.0
            detections = self.detect_pedestrians(
                frame, measure_sharpness=bool(watchlist or geofence_enabled), tracking_frame=tracking_frame
            )
            if collect_perf:
                t_infer1 = time.perf_counter()
                stage_timings["inference_ms"] = (t_infer1 - t_infer0) * 1000.0
            gray, motion, disp_base = preview_task.result() if preview_task is not None else preview
            if collect_perf:
                t_wait1 = time.perf_counter()
                stage_timings["preview_wait_ms"] = (t_wait1 - t_infer1) * 1000.0
                stage_timings["preview_resize_ms"] = preview_timing.get("preview_resize_ms", 0.0)
                stage_timings["farneback_flow_ms"] = preview_timing.get("farneback_flow_ms", 0.0)
            t_post0 = time.perf_counter() if collect_perf else 0.0
            mean_luma = round(float(np.mean(gray)), 1)
            people = [d for d in detections if d["cls_id"] == 0]
            if motion is not None:
                angular_std, mean_speed, flow, mag, ang = motion
                self._cached_flow, self._cached_mag, self._cached_ang = flow, mag, ang
                self._cached_overlay_cells = None
                self._cached_motion = (angular_std, mean_speed)
            else:
                angular_std, mean_speed = self._cached_motion
                flow, mag, ang = self._cached_flow, self._cached_mag, self._cached_ang
            crowd = analyze_crowd_turbulence(
                self.prev_gray, gray, len(people), telemetry.get("ground_area_m2"),
                measured_motion=(angular_std, mean_speed),
            )
            self.prev_gray = gray
            crowd["source_frame"] = self.frame_index
            crowd["detector_backend"] = self.detector_backend
            crowd["mean_luma"] = mean_luma
            crowd["low_light"] = mean_luma < 75.0
            crowd["vision_mode"] = vision_mode
            if crowd.get("density_ppm2") is not None:
                self._density_window.append((time.monotonic(), float(crowd["density_ppm2"])))
            rate_per_min, eta_to_crush_sec = compute_crush_countdown(
                list(self._density_window), crowd.get("density_ppm2")
            )
            crowd["density_rate_per_min"] = rate_per_min
            crowd["eta_to_crush_sec"] = eta_to_crush_sec
            if self.aerial_person_detector is not None and self.detector_backend == self.aerial_person_detector.backend:
                crowd["detection_method"] = self.aerial_person_detector.method

            pitch_deg = telemetry.get("pitch_deg")
            quality = evaluate_face_quality_gate(
                people[0]["crop"] if people else None,
                pitch_deg,
                blur_score=people[0].get("laplacian_var") if people else None,
            )

            track_ids = self._assign_tracks(people)
            active_id_set = set(track_ids)
            for stale_id in list(self._trails.keys()):
                if stale_id not in active_id_set:
                    del self._trails[stale_id]
            for stale_id in list(self._zone_entry_time.keys()):
                if stale_id not in active_id_set:
                    del self._zone_entry_time[stale_id]

            h, w = frame.shape[:2]
            disp_h, disp_w = disp_base.shape[:2]
            sx, sy = disp_w / float(w), disp_h / float(h)
            if self._trail_scale != (sx, sy):
                self._trail_scale = (sx, sy)
                for tid, trail in self._trails.items():
                    self._trails[tid] = deque(
                        (((x, y), (int(x * sx), int(y * sy))) for (x, y), _ in trail), maxlen=trail.maxlen
                    )
            poly_pts = None
            if geofence_enabled:
                zone_norm = restricted_zone_norm or RESTRICTED_ZONE_NORM
                poly_pts = np.array([(int(zx * w), int(zy * h)) for zx, zy in zone_norm], dtype=np.int32)

            now = time.monotonic()
            tracked_records: List[Dict[str, Any]] = []
            blur_boxes: List[Tuple[int, int, int, int, bool]] = []
            trail_colors: Dict[str, Tuple[int, int, int]] = {}
            dwell_badges = []
            geofence_breaches = 0
            active_targets = [
                t for t in watchlist.values()
                if isinstance(t, dict) and t.get("appearance_profile")
            ] if watchlist else []
            prepared_targets = [
                (t.get("target_id"), t.get("target_name"), _target_profile_arrays(t["appearance_profile"]))
                for t in active_targets
            ]

            for tid, d in zip(track_ids, people):
                x1, y1, x2, y2 = d["bbox"]
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                trail = self._trails.setdefault(tid, deque(maxlen=20))
                trail.append(((cx, cy), (int(cx * sx), int(cy * sy))))

                in_zone = False
                dwell_s = 0.0
                geofence_breach = False
                if poly_pts is not None:
                    inside = cv2.pointPolygonTest(poly_pts, (float(cx), float(y2)), False) >= 0
                    if inside:
                        in_zone = True
                        entry = self._zone_entry_time.setdefault(tid, now)
                        dwell_s = round(now - entry, 2)
                        if dwell_s > 2.0:
                            geofence_breach = True
                            geofence_breaches += 1
                    else:
                        self._zone_entry_time.pop(tid, None)

                best_sim: Optional[float] = None
                best_id: Optional[str] = None
                best_name: Optional[str] = None
                is_match = False
                if prepared_targets:
                    best_score = -1.0
                    crop = d["crop"]
                    crop_arrays = _crop_appearance_arrays(crop) if (crop is not None and crop.size > 0) else None
                    for target_id, target_name, target_arrays in prepared_targets:
                        if crop_arrays is None or target_arrays is None:
                            sim = 0.0
                        else:
                            sim = _compare_prepared_appearance(crop_arrays, target_arrays)
                        if sim > best_score:
                            best_score = sim
                            best_id = target_id
                            best_name = target_name
                    if best_score >= 0.0:
                        best_sim = round(best_score, 3)
                        is_match = best_score >= 0.72

                if active_targets or geofence_enabled:
                    person_gate = evaluate_face_quality_gate(
                        d["crop"],
                        pitch_deg,
                        blur_score=d.get("laplacian_var"),
                    )
                    tracked_records.append({
                        "track_id": tid,
                        "bbox": [x1, y1, x2, y2],
                        "conf": d["conf"],
                        "similarity": best_sim,
                        "matched_target_id": best_id if is_match else None,
                        "matched_target_name": best_name if is_match else None,
                        "is_watchlist_match": is_match,
                        "in_restricted_zone": in_zone,
                        "dwell_seconds": dwell_s,
                        "geofence_breach": geofence_breach,
                        "quality_gate": {
                            "face_px": min(d["w"], d["h"]),
                            "crop_w": d["w"],
                            "crop_h": d["h"],
                            "laplacian_var": d["laplacian_var"],
                            "pitch_deg": pitch_deg,
                            "frt_allowed": person_gate.crop_quality_passed,
                            "active_modality": person_gate.active_modality,
                            "reason": person_gate.reason,
                        },
                    })
                trail_colors[tid] = (40, 40, 235) if (is_match or geofence_breach) else ((0, 180, 255) if in_zone else (220, 190, 40))
                if in_zone:
                    dwell_badges.append(((x1, y1, x2, y2), dwell_s, geofence_breach))
                blur_boxes.append((*d["bbox"], is_match))

            self._last_crops = {tid: d["crop"] for tid, d in zip(track_ids, people) if d.get("crop") is not None and d["crop"].size > 0}
            crowd["geofence_breaches"] = geofence_breaches
            if collect_perf:
                t_post1 = time.perf_counter()
                stage_timings["tracking_qg_reid_ms"] = (t_post1 - t_post0) * 1000.0

            # Scale display/overlay/blur rendering to at most 854x480 while keeping detection coordinates intact
            owns_disp = disp_base is not frame
            if owns_disp:
                disp_blur = [
                    (int(bx1 * sx), int(by1 * sy), int(bx2 * sx), int(by2 * sy), flag)
                    for bx1, by1, bx2, by2, flag in blur_boxes
                ]
                disp_people_boxes = [
                    (int(d["bbox"][0] * sx), int(d["bbox"][1] * sy), int(d["bbox"][2] * sx), int(d["bbox"][3] * sy))
                    for d in people
                ]
                disp_poly = (
                    np.array([(int(zx * disp_w), int(zy * disp_h)) for zx, zy in (restricted_zone_norm or RESTRICTED_ZONE_NORM)], dtype=np.int32)
                    if poly_pts is not None else None
                )
            else:
                disp_blur = blur_boxes
                disp_people_boxes = [d["bbox"] for d in people]
                disp_poly = poly_pts

            t_blur0 = time.perf_counter() if collect_perf else 0.0
            annotated = (
                blur_non_target_bystanders(disp_base, disp_blur, inplace=owns_disp)
                if privacy_blur
                else (disp_base if owns_disp else disp_base.copy())
            )
            if collect_perf:
                t_blur1 = time.perf_counter()
                stage_timings["privacy_blur_ms"] = (t_blur1 - t_blur0) * 1000.0
            if vision_mode != "rgb":
                annotated = apply_vision_mode(annotated, vision_mode)
            if show_flow_overlay and flow is not None:
                if self._cached_overlay_cells is None:
                    self._cached_overlay_cells = _crowd_flow_cells(flow, mag, ang)
                annotated = render_crowd_flow_overlay(
                    annotated,
                    flow,
                    disp_people_boxes,
                    crowd.get("density_ppm2"),
                    crowd.get("flow_angular_turbulence"),
                    cell_motion=self._cached_overlay_cells,
                )
            stroke = max(1, round(1.7 * min(disp_w / 854, disp_h / 480)))
            if disp_poly is not None:
                cv2.polylines(annotated, [disp_poly], True, (40, 40, 235), stroke, cv2.LINE_AA)
            trails = ((trail_colors.get(tid, (220, 190, 40)), trail)
                      for tid, trail in self._trails.items() if len(trail) >= 2)
            for color, group in groupby(trails, key=lambda item: item[0]):
                points = [np.asarray([point for _, point in trail], dtype=np.int32)
                          for _, trail in group]
                cv2.polylines(annotated, points, False, color, stroke, cv2.LINE_AA)
            display_boxes = []
            for detection in detections:
                x1, y1, x2, y2 = detection["bbox"]
                box = (int(x1 * sx), int(y1 * sy), int(x2 * sx), int(y2 * sy))
                display_boxes.append(box)
                # A one-pixel stroke keeps adjacent small boxes visually distinct at 480p.
                cv2.rectangle(annotated, box[:2], box[2:], (208, 218, 228), max(1, stroke - 1), cv2.LINE_AA)

            if detections or disp_poly is not None:
                labels = _FrameLabels(annotated.shape)
                for box, dwell, breach in sorted(dwell_badges, key=lambda item: (-item[2], -item[1])):
                    x1, y1, x2, y2 = box
                    text = f"BREACH {dwell:.1f}s" if breach else f"DWELL {dwell:.1f}s"
                    color = (219, 228, 255) if breach else (181, 228, 255)
                    labels.place((text,), (int(x1 * sx), int(y1 * sy), int(x2 * sx), int(y2 * sy)), color, inside=True)
                if disp_poly is not None:
                    x1, y1 = disp_poly.min(axis=0)
                    x2, y2 = disp_poly.max(axis=0)
                    labels.place(("VIP / BARRICADE ZONE",), (x1, y1, x2, y2), (219, 228, 255), inside=True)
                person_ids = iter(track_ids)
                vehicles = []
                for detection, box in zip(detections, display_boxes):
                    confidence = detection.get("conf")
                    score = () if confidence is None else (f"{confidence:.2f}",)
                    if detection["cls_id"] == 0:
                        tid = next(person_ids).removeprefix("TRK-").lstrip("0") or "0"
                        labels.place((f"ID #{tid}", *score), box)
                    else:
                        vehicles.append((score, box))
                for score, box in vehicles:
                    labels.place(("VEHICLE", *score), box)
                labels.draw(annotated)
            if collect_perf:
                stage_timings["hud_overlay_ms"] = (time.perf_counter() - t_blur1) * 1000.0
            return annotated, tracked_records, crowd, quality
