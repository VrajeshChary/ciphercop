export interface DroneTelemetry {
  lat: number;
  lon: number;
  alt_m: number;
  pitch_deg: number;
  yaw_deg: number;
  battery_pct: number;
  speed_mps: number;
}

export interface QualityGateState {
  allow_frt: boolean;
  crop_quality_passed?: boolean;
  reason: string;
  active_modality: string;
  blur_score: number | null;
  crop_dimensions?: [number, number];
  status_pill: string;
}

export interface CrowdMetrics {
  detector_backend?: string;
  detection_method?: 'detector' | 'optical_flow_and_patch_check';
  source_frame?: number;
  person_count: number | null;
  density_ppm2: number | null;
  flow_angular_turbulence: number | null;
  mean_luma?: number | null;
  low_light?: boolean;
  vision_mode?: 'rgb' | 'low_light_clahe' | 'thermal_lut';
  density_rate_per_min?: number | null;
  eta_to_crush_sec?: number | null;
  status?: 'NORMAL' | 'AMBER' | 'RED' | string;
  alert_level: 'UNAVAILABLE' | 'NORMAL' | 'AMBER_CONGESTION' | 'RED_CRUSH_WARNING';
}

export interface TargetThumbnail {
  target_id: string;
  confidence: number;
  modality: string;
  thumbnail_base64: string | null;
}

export interface LiveTelemetryFrame {
  type: string;
  frame_seq: number;
  timestamp_utc: string;
  source_video?: string;
  drone: DroneTelemetry | null;
  fov_polygon: {
    type: 'Feature';
    properties: Record<string, any>;
    geometry: {
      type: 'Polygon';
      coordinates: number[][][];
    };
  } | null;
  targets: Array<{
    type: 'Feature';
    properties: {
      track_id: string;
      norm_x?: number;
      norm_y?: number;
    };
    geometry: {
      type: 'Point';
      coordinates: [number, number];
    };
  }>;
  crowd: CrowdMetrics;
  quality_gate: QualityGateState;
  low_bw_mode: boolean;
  geofence_enabled?: boolean;
  show_flow_overlay?: boolean;
  telemetry_status?: 'NOMINAL' | 'GPS_ANOMALY_HOLD';
  gps_spoof_warning?: {
    status: string;
    warning: string;
    implied_speed_mps?: number | null;
    reason?: string;
  } | null;
  dispatch_route?: {
    assigned_unit: string;
    unit_type: string;
    unit_lat: number;
    unit_lon: number;
    distance_m: number;
    eta_sec: number;
    route_feature: {
      type: 'Feature';
      properties: Record<string, any>;
      geometry: {
        type: 'LineString';
        coordinates: number[][];
      };
    };
  } | null;

  frame_base64: string | null;
  tracked_persons?: Array<{
    track_id?: string;
    geofence_breach?: boolean;
  }>;
  target_thumbnails: TargetThumbnail[];
  vault_status?: {
    ring_buffer_count: number;
    max_buffer_count: number;
    latest_frame_sha256: string;
  };
}

export interface HitlAlert {
  alert_id: string;
  mission_id: string;
  target_id: string;
  type: string;
  title: string;
  modality: string;
  confidence: number;
  status: 'PENDING_REVIEW' | 'PENDING_CONFIRMATION' | 'OFFICER_CONFIRMED' | 'OFFICER_DISMISSED' | 'DISPATCHED_DIAL112';
  timestamp_utc: string;
  location: string;
  officer_action?: string | null;
  officer_notes?: string | null;
  occurrence_count?: number;
  last_seen_utc?: string;
}

export interface SealedCertificate {
  evidence_id: string;
  mission_id: string;
  device_identifier: string;
  frame_range: [number, number];
  total_frames_sealed: number;
  buffer_duration_seconds: number;
  merkle_root_sha256: string;
  raw_file_sha256?: string;
  raw_file_size_bytes?: number;
  chained_ledger_sha256: string;
  previous_ledger_sha256: string;
  sealed_utc: string;
  pdf_download_url?: string;
  report_type: string;
  signature_status: string;
  requested_by: string;
  first_ingested_utc: string;
  last_ingested_utc: string;
}

export interface WatchlistTarget {
  target_id: string;
  target_name: string;
  upper_color: string;
  lower_color: string;
  bag_type: string;
  fir_reference: string;
  thumbnail_b64?: string | null;
  registered_at: string;
}
