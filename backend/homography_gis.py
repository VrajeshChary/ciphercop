import math
from typing import Any, Dict, List, Optional, Tuple


def _haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def validate_telemetry_kinematics(
    lat: float,
    lon: float,
    alt_m: float,
    pitch_deg: float,
    timestamp: float,
    prev_telemetry: Optional[Dict[str, Any]] = None,
    max_speed_mps: float = 45.0,
) -> Dict[str, Any]:
    """Reject non-finite/out-of-bounds telemetry or physically impossible (>45 m/s) GPS jumps."""
    if not all(math.isfinite(v) for v in (lat, lon, alt_m, pitch_deg, timestamp)):
        return {
            "valid": False,
            "status": "GPS_ANOMALY_HOLD",
            "reason": "Non-finite telemetry value",
            "implied_speed_mps": None,
        }
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0 and 0.0 <= alt_m <= 5000.0 and -90.0 <= pitch_deg <= 90.0):
        return {
            "valid": False,
            "status": "GPS_ANOMALY_HOLD",
            "reason": "Telemetry outside physical UAV bounds",
            "implied_speed_mps": None,
        }
    implied_speed_mps: Optional[float] = None
    if prev_telemetry is not None:
        dt = max(1e-3, float(timestamp) - float(prev_telemetry["timestamp"]))
        dist_m = _haversine_distance_m(
            float(prev_telemetry["lat"]),
            float(prev_telemetry["lon"]),
            lat,
            lon,
        )
        implied_speed_mps = round(dist_m / dt, 2)
        if implied_speed_mps > max_speed_mps:
            return {
                "valid": False,
                "status": "GPS_ANOMALY_HOLD",
                "reason": f"Implied horizontal jump {implied_speed_mps:.1f} m/s exceeds {max_speed_mps:.1f} m/s",
                "implied_speed_mps": implied_speed_mps,
            }
    return {
        "valid": True,
        "status": "NOMINAL",
        "reason": "Telemetry kinematics within bounds",
        "implied_speed_mps": implied_speed_mps,
    }

def project_fov_and_targets(
    drone_lat: float,
    drone_lon: float,
    alt_m: float,
    pitch_deg: float,
    yaw_deg: float,
    hfov_deg: float = 65.0,
    vfov_deg: float = 40.0,
    normalized_targets: List[Tuple[str, float, float]] = None
) -> Dict:
    """
    Projects drone camera Field-of-View (FOV) trapezoid and normalized (x, y in [0,1])
    pedestrian detections onto WGS84 GeoJSON coordinates using planar ground homography.
    """
    normalized_targets = normalized_targets or []
    # Clamp pitch to safe oblique bounds (-85 to -15 deg)
    pitch_rad = math.radians(max(-85.0, min(-15.0, pitch_deg)))
    yaw_rad = math.radians(yaw_deg)
    hfov_rad = math.radians(hfov_deg)
    vfov_rad = math.radians(vfov_deg)

    # Ground distance to near, center, and far edges of camera frustum
    d_center = alt_m / math.tan(abs(pitch_rad))
    d_near = alt_m / math.tan(min(math.radians(88.0), abs(pitch_rad) + vfov_rad / 2.0))
    d_far = alt_m / math.tan(max(math.radians(5.0), abs(pitch_rad) - vfov_rad / 2.0))

    half_w_near = d_near * math.tan(hfov_rad / 2.0)
    half_w_far = d_far * math.tan(hfov_rad / 2.0)

    meters_per_deg_lat = 111320.0
    meters_per_deg_lon = 111320.0 * math.cos(math.radians(drone_lat))

    def local_to_wgs84(forward_m: float, right_m: float) -> List[float]:
        north_m = forward_m * math.cos(yaw_rad) - right_m * math.sin(yaw_rad)
        east_m = forward_m * math.sin(yaw_rad) + right_m * math.cos(yaw_rad)
        lat = drone_lat + (north_m / meters_per_deg_lat)
        lon = drone_lon + (east_m / meters_per_deg_lon)
        return [round(lon, 7), round(lat, 7)]

    fov_ring = [
        local_to_wgs84(d_near, -half_w_near),
        local_to_wgs84(d_near, half_w_near),
        local_to_wgs84(d_far, half_w_far),
        local_to_wgs84(d_far, -half_w_far),
        local_to_wgs84(d_near, -half_w_near),
    ]

    projected_targets = []
    for target in normalized_targets:
        if len(target) >= 3:
            track_id, nx, ny = target[0], target[1], target[2]
        else:
            continue
        # ny=1 is bottom (near), ny=0 is top (far)
        fwd = d_near + (1.0 - ny) * (d_far - d_near)
        half_w = half_w_near + (1.0 - ny) * (half_w_far - half_w_near)
        rgt = (nx - 0.5) * 2.0 * half_w
        coords = local_to_wgs84(fwd, rgt)
        projected_targets.append({
            "type": "Feature",
            "properties": {
                "track_id": track_id,
                "norm_x": round(nx, 3),
                "norm_y": round(ny, 3)
            },
            "geometry": {
                "type": "Point",
                "coordinates": coords
            }
        })

    ground_area_m2 = 0.5 * (2 * half_w_near + 2 * half_w_far) * max(1.0, (d_far - d_near))

    return {
        "fov_polygon": {
            "type": "Feature",
            "properties": {
                "altitude_m": alt_m,
                "pitch_deg": pitch_deg,
                "yaw_deg": yaw_deg,
                "ground_area_m2": round(ground_area_m2, 2)
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [fov_ring]
            }
        },
        "targets": projected_targets,
        "ground_area_m2": round(ground_area_m2, 2)
    }
