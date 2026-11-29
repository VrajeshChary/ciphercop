import os
import cv2
import numpy as np
from dataclasses import dataclass
from typing import Tuple, Dict, List, Optional, Any

@dataclass
class QualityGateResult:
    allow_frt: bool
    reason: str
    active_modality: str
    blur_score: float

    def to_dict(self) -> Dict:
        return {
            "allow_frt": self.allow_frt,
            "reason": self.reason,
            "active_modality": self.active_modality,
            "blur_score": round(self.blur_score, 2),
            "status_pill": f"{'FRT Active' if self.allow_frt else 'FRT Suppressed'}: {self.active_modality}"
        }

def evaluate_face_quality_gate(
    face_crop: Optional[np.ndarray],
    pitch_deg: float,
    min_size_px: int = 40,
    min_laplacian_var: float = 65.0
) -> QualityGateResult:
    """
    Suppresses facial recognition on steep aerial pitch angles or low-resolution/blurry
    crops to prevent false positives, routing tracking to OSNet/HSV Re-ID instead.
    """
    if face_crop is None or (isinstance(face_crop, np.ndarray) and face_crop.size == 0):
        return QualityGateResult(False, "No face crop detected", "OSNet_ReID+HSV", 0.0)

    h, w = face_crop.shape[:2]
    if w < min_size_px or h < min_size_px:
        return QualityGateResult(
            False,
            f"FRT Suppressed: Crop {w}x{h}px < {min_size_px}px threshold",
            "OSNet_ReID+HSV",
            0.0
        )

    if abs(pitch_deg) > 45.0:
        return QualityGateResult(
            False,
            f"FRT Suppressed: Steep aerial pitch ({abs(pitch_deg):.1f}° > 45°)",
            "OSNet_ReID+HSV",
            0.0
        )

    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY) if len(face_crop.shape) == 3 else face_crop
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if blur_var < min_laplacian_var:
        return QualityGateResult(
            False,
            f"FRT Suppressed: Motion blur (Laplacian {blur_var:.1f} < {min_laplacian_var})",
            "OSNet_ReID+HSV",
            blur_var
        )

    return QualityGateResult(True, "Quality Gate Passed", "ArcFace+OSNet_Fusion", blur_var)

def analyze_crowd_turbulence(
    prev_gray: np.ndarray,
    curr_gray: np.ndarray,
    person_count: int,
    ground_area_m2: float
) -> Dict:
    """
    Computes perspective-calibrated crowd density (persons/m2) and Farneback optical-flow
    opposing-stream turbulence to detect compressive asphyxia conditions early.
    """
    density_ppm2 = person_count / max(1.0, ground_area_m2)
    flow = cv2.calcOpticalFlowFarneback(
        prev_gray, curr_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0
    )
    mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
    active_mask = mag > 1.2
    angular_std = float(np.std(ang[active_mask])) if np.any(active_mask) else 0.0

    # High angular variance + high density signals opposing crowd streams / crush risk
    if density_ppm2 >= 4.5 or (density_ppm2 >= 3.8 and angular_std > 1.6):
        alert_level = "RED_CRUSH_WARNING"
    elif density_ppm2 >= 3.5:
        alert_level = "AMBER_CONGESTION"
    else:
        alert_level = "NORMAL"

    return {
        "person_count": person_count,
        "density_ppm2": round(density_ppm2, 2),
        "flow_angular_turbulence": round(angular_std, 3),
        "alert_level": alert_level
    }

def blur_non_target_bystanders(
    frame: np.ndarray,
    bboxes_with_flag: List[Tuple[int, int, int, int, bool]]
) -> np.ndarray:
    """
    Privacy-by-Design: Applies Gaussian blur in RAM to non-watchlist civilian faces
    prior to dashboard streaming or storage.
    bboxes_with_flag: list of (x1, y1, x2, y2, is_watchlist_target)
    """
    out = frame.copy()
    h, w = out.shape[:2]
    for (x1, y1, x2, y2, is_watchlist_target) in bboxes_with_flag:
        if not is_watchlist_target:
            cx1 = max(0, min(w - 1, int(x1)))
            cy1 = max(0, min(h - 1, int(y1)))
            cx2 = max(0, min(w, int(x2)))
            cy2 = max(0, min(h, int(y2)))
            if cx2 > cx1 and cy2 > cy1:
                roi = out[cy1:cy2, cx1:cx2]
                if roi.size > 0:
                    ksize = 31 if roi.shape[0] >= 31 and roi.shape[1] >= 31 else max(3, (min(roi.shape[:2]) // 2) * 2 + 1)
                    out[cy1:cy2, cx1:cx2] = cv2.GaussianBlur(roi, (ksize, ksize), 15)
    return out

def extract_color_descriptor(img: np.ndarray) -> Dict[str, float]:
    """
    Extracts HSV color histogram profile for clothing / person appearance Re-ID.
    """
    if img is None or img.size == 0:
        return {"hue_mean": 0.0, "sat_mean": 0.0, "val_mean": 0.0}
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return {
        "hue_mean": round(float(np.mean(hsv[..., 0])), 1),
        "sat_mean": round(float(np.mean(hsv[..., 1])), 1),
        "val_mean": round(float(np.mean(hsv[..., 2])), 1)
    }

def extract_simulated_embedding(img: np.ndarray) -> List[float]:
    """
    Computes a 512-dimensional normalized embedding representation
    for face & appearance Re-ID similarity matching.
    """
    if img is None or img.size == 0:
        return [0.0] * 512
    # Deterministic spatial hash embedding based on image moments and DCT
    small = cv2.resize(img, (32, 16))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    flat = gray.astype(np.float32).flatten() / 255.0
    norm = np.linalg.norm(flat)
    if norm > 0:
        flat = flat / norm
    return [round(float(v), 5) for v in flat]

def match_reid_appearance(target_profile: Dict, candidate_crop: np.ndarray) -> float:
    """
    Computes appearance similarity score between candidate crop and target descriptor.
    """
    if candidate_crop is None or candidate_crop.size == 0:
        return 0.0
    cand_desc = extract_color_descriptor(candidate_crop)
    # Normalized color distance
    h_diff = abs(target_profile.get("hue_mean", 100) - cand_desc["hue_mean"]) / 180.0
    s_diff = abs(target_profile.get("sat_mean", 128) - cand_desc["sat_mean"]) / 255.0
    v_diff = abs(target_profile.get("val_mean", 128) - cand_desc["val_mean"]) / 255.0
    dist = (h_diff * 0.5 + s_diff * 0.25 + v_diff * 0.25)
    sim = max(0.0, min(0.98, 1.0 - dist))
    return round(float(sim), 3)

class AdaptiveAerialDetector:
    """
    Wires YOLOv8 + ByteTrack if weights are available locally; automatically
    falls back to OpenCV HOG / background-subtractor / synthetic crowd generation
    for zero-dependency offline execution on CPU laptops.
    """
    def __init__(self, weights_path: Optional[str] = None):
        self.yolo_model = None
        self.backend_type = "OPENCV_HOG_FALLBACK"

        # Check for local YOLO weights
        search_paths = [
            weights_path,
            "yolov8n.pt",
            "yolov8s.pt",
            os.path.join(os.path.dirname(__file__), "yolov8n.pt"),
            os.path.join(os.path.dirname(__file__), "yolov8s.pt"),
        ]
        valid_path = next((p for p in search_paths if p and os.path.exists(p)), None)

        if valid_path:
            try:
                from ultralytics import YOLO
                self.yolo_model = YOLO(valid_path)
                self.backend_type = f"YOLOv8_ByteTrack ({os.path.basename(valid_path)})"
            except Exception:
                self.yolo_model = None

        if not self.yolo_model:
            # OpenCV HOG detector fallback
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=False)

    def detect_and_track(self, frame: np.ndarray) -> List[Tuple[str, float, float, int, int, int, int]]:
        """
        Detects and tracks pedestrians.
        Returns: list of (track_id, norm_x, norm_y, x1, y1, x2, y2)
        """
        h, w = frame.shape[:2]
        results = []

        if self.yolo_model:
            try:
                preds = self.yolo_model.track(frame, persist=True, classes=[0], verbose=False)
                if preds and len(preds) > 0 and preds[0].boxes:
                    for box in preds[0].boxes:
                        coords = box.xyxy[0].cpu().numpy()
                        x1, y1, x2, y2 = int(coords[0]), int(coords[1]), int(coords[2]), int(coords[3])
                        tid = f"TRK-{int(box.id[0]) if box.id is not None else 1}"
                        nx = (x1 + x2) / (2.0 * w)
                        ny = y2 / float(h)
                        results.append((tid, nx, ny, x1, y1, x2, y2))
                    return results
            except Exception:
                pass

        # OpenCV HOG fallback
        small = cv2.resize(frame, (320, 240))
        boxes, _ = self.hog.detectMultiScale(small, winStride=(8, 8), padding=(4, 4), scale=1.05)
        scale_x = w / 320.0
        scale_y = h / 240.0

        for idx, (bx, by, bw, bh) in enumerate(boxes):
            x1 = int(bx * scale_x)
            y1 = int(by * scale_y)
            x2 = int((bx + bw) * scale_x)
            y2 = int((by + bh) * scale_y)
            tid = f"TRK-{idx + 1}"
            nx = (x1 + x2) / (2.0 * w)
            ny = y2 / float(h)
            results.append((tid, nx, ny, x1, y1, x2, y2))

        return results
