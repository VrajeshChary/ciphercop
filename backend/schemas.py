from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ErrorResponse(BaseModel):
    error: str
    detail: Any
    timestamp_utc: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": "HTTP_404",
                "detail": "Unknown evidence record.",
                "timestamp_utc": "2026-11-29T02:30:00+00:00",
            }
        }
    )


class HealthzResponse(BaseModel):
    status: str
    service: str
    compliance: str
    cv_detector_backend: str
    active_video: str
    uptime_seconds: float
    active_ws_clients: int
    sqlite_status: str
    db_status: str
    db_row_counts: Dict[str, int] = Field(default_factory=dict)
    timestamp_utc: str


class SystemMetricsResponse(BaseModel):
    status: str
    uptime_seconds: float
    active_ws_clients: int
    pipeline_fps: float
    ram_buffer_frames: int
    ram_buffer_capacity: int
    ram_buffer_utilization_pct: float
    evidence_storage_bytes: int
    sqlite_status: str
    db_status: str
    db_row_counts: Dict[str, int] = Field(default_factory=dict)
    last_error_utc: Optional[str] = None
    cv_detector_backend: str
    active_video: str
    timestamp_utc: str


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)

    model_config = ConfigDict(
        json_schema_extra={"example": {"username": "operator", "password": "operator123"}}
    )


class LoginResponse(BaseModel):
    status: str
    access_token: str
    token_type: str
    user: Dict[str, Any]


class AlertActionRequest(BaseModel):
    action: Literal["CONFIRM", "DISMISS"] = Field(..., description="Officer decision: CONFIRM or DISMISS")
    officer_notes: str = ""

    @field_validator("action", mode="before")
    @classmethod
    def _normalize_action(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip().upper()
        return v

    model_config = ConfigDict(
        json_schema_extra={"example": {"action": "CONFIRM", "officer_notes": "Dispatch nearest Blue Colt unit"}}
    )


class HandoverRequest(BaseModel):
    from_drone_id: str = "UAV-01"
    to_drone_id: str = "UAV-02"
    target_video: str = "VisDrone-val-uav0000339_00001_v.avi"
    track_id: str = "TRK-001"

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "from_drone_id": "UAV-01",
                "to_drone_id": "UAV-02",
                "target_video": "VisDrone-val-uav0000339_00001_v.avi",
                "track_id": "TRK-001",
            }
        }
    )


class CapDispatchRequest(BaseModel):
    agencies: Optional[List[str]] = None


class CapDispatchResponse(BaseModel):
    status: str
    alert_id: str
    assigned_unit: str
    distance_m: float
    eta_sec: float
    maoc_agencies: List[str] = Field(default_factory=list)
    cap_json: Dict[str, Any]
    cap_xml: str
    xml_download_url: str


class PurgeResponse(BaseModel):
    status: str
    mission_id: str
    purged_ring_buffer_frames: int
    purged_unconfirmed_alerts: int
    preserved_sealed_records: int
    purged_at_utc: str


class TelemetryPacket(BaseModel):
    mission_id: str
    frame_seq: int
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    alt_m: float = Field(..., gt=0.0, le=500.0)
    pitch_deg: float = Field(..., ge=-90.0, le=0.0)
    yaw_deg: float
    timestamp: Optional[float] = None
    low_bw_mode: bool = False
    targets: List[Tuple[str, float, float]] = []

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "mission_id": "M-HYD-2026-01",
                "frame_seq": 42,
                "lat": 17.4239,
                "lon": 78.4738,
                "alt_m": 52.0,
                "pitch_deg": -34.0,
                "yaw_deg": 135.0,
                "low_bw_mode": False,
                "targets": [["TRK-01", 0.48, 0.55]],
            }
        }
    )


class ResetDemoResponse(BaseModel):
    status: str
    active_video: str
    total_frames: int
