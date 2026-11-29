import React from 'react';
import type { LiveTelemetryFrame } from '../types';
import { formatIstTime, formatUtcIso } from '../utils/timeFormat';
import { CopyableCoords } from './CopyButton';
import { WifiOff, Crosshair, Activity, AlertTriangle, CheckCircle2, ShieldAlert, Eye } from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  ReferenceLine,
  Tooltip
} from 'recharts';

interface Props {
  currentFrame: LiveTelemetryFrame | null;
  videoFrame: LiveTelemetryFrame | null;
  frameAgeMs: number | null;
  deliveryMs: number | null;
  isConnected: boolean;
  videoPaused: boolean;
  densityHistory: Array<{ time: string; density: number; turbulence: number }>;
  fps?: number | null;
  geofenceActive?: boolean;
  visionMode?: 'rgb' | 'low_light_clahe' | 'thermal_lut';
}

const VISION_MODE_LABELS: Record<'rgb' | 'low_light_clahe' | 'thermal_lut', string> = {
  rgb: 'Vision: RGB',
  low_light_clahe: 'Vision: CLAHE',
  thermal_lut: 'Vision: Thermal',
};

export const LiveAerialFeed: React.FC<Props> = ({
  currentFrame,
  videoFrame,
  frameAgeMs,
  deliveryMs,
  isConnected,
  videoPaused,
  densityHistory,
  fps = null,
  geofenceActive = false,
  visionMode = 'rgb',
}) => {
  const telemetry = currentFrame?.drone;
  const qualityGate = currentFrame?.quality_gate;
  const crowd = currentFrame?.crowd;
  const activeFrameSrc = videoFrame?.frame_base64;
  const displayedPacket = videoPaused ? currentFrame : videoFrame ?? currentFrame;
  const stale = !isConnected || frameAgeMs === null || frameAgeMs > 4000;
  const delayed = !stale && frameAgeMs !== null && frameAgeMs >= 1500;
  const feedStatus = stale ? 'FEED STALE / RECONNECTING' : delayed ? 'DELAYED' : 'LIVE';
  const feedTone = stale ? 'border-rose-400/60 text-rose-200'
    : delayed ? 'border-amber-400/60 text-amber-200' : 'border-emerald-400/55 text-emerald-200';
  const feedDot = stale ? 'bg-rose-500'
    : delayed ? 'bg-amber-400' : 'bg-emerald-400 motion-safe:animate-pulse';
  const activeVisionMode = crowd?.vision_mode ?? visionMode;
  const isGeofenceActive = currentFrame?.geofence_enabled ?? geofenceActive;
  const crowdLevel = crowd?.alert_level;
  const isCrush = crowdLevel === 'RED_CRUSH_WARNING' || crowd?.status === 'RED';
  const isAmber = crowdLevel === 'AMBER_CONGESTION';
  const isUrgencyHeader = isCrush || currentFrame?.telemetry_status === 'GPS_ANOMALY_HOLD';
  const isPassed = Boolean(qualityGate?.crop_quality_passed ?? qualityGate?.allow_frt);
  return (
    <div className="flex flex-col gap-3 h-full min-w-0">
      {/* 1. Main Aerial Surveillance Viewport Card */}
      <div className="rounded-lg bg-white border border-slate-700/60 shadow-xs overflow-hidden flex flex-col">
        {/* Aligned Pane Header (matches GeospatialMap h-11 px-4 border-b border-slate-700/60) */}
        <div
          className={`h-11 px-4 border-b border-slate-700/60 flex items-center justify-between gap-2 text-xs bg-white shrink-0 transition-shadow ${
            isUrgencyHeader ? 'urgency-ring-crimson' : ''
          }`}
        >
          <div className="flex items-center gap-2 min-w-0">
            <Crosshair className="w-4 h-4 text-blue-600 shrink-0" />
            <h2 className="font-semibold whitespace-nowrap">Video replay</h2>
            {crowd?.low_light && (
              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300 text-[10px] font-semibold font-mono tabular-nums whitespace-nowrap">
                <AlertTriangle className="w-3 h-3 text-amber-700 shrink-0" />
                <span>
                  Low-Light (Luma{' '}
                  <span className="inline-block min-w-[24px] text-right font-mono tabular-nums">
                    {crowd.mean_luma?.toFixed(0) ?? '—'}
                  </span>
                  )
                </span>
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 min-w-0">
            <span
              title={displayedPacket?.timestamp_utc ? `UTC: ${formatUtcIso(displayedPacket.timestamp_utc)}` : 'Awaiting stream timestamp'}
              className="hidden sm:inline-block font-mono tabular-nums text-[11px] text-slate-500 px-1.5 py-0.5 rounded bg-slate-50 border border-slate-200 whitespace-nowrap"
            >
              {formatIstTime(displayedPacket?.timestamp_utc)}
            </span>
            <span
              title={displayedPacket?.source_video || 'No active video source'}
              className="font-mono tabular-nums text-[11px] text-slate-600 truncate max-w-[140px] xl:max-w-[200px]"
            >
              {displayedPacket?.source_video ?? '—'}
            </span>
          </div>
        </div>
        {/* Video Screen (Fixed aspect-video container + object-contain prevents stretching across 4:3, 16:9, or custom MP4s) */}
        <div className="relative aspect-video w-full bg-slate-950 flex items-center justify-center overflow-hidden shrink-0">
          {/* HUD Overlay Pills (legible over bright daylight & dark thermal frames) */}
          {!videoPaused && (
            <>
              <div className="absolute top-2.5 left-2.5 z-10 flex flex-wrap items-center gap-1.5 pointer-events-none select-none max-w-[66%]">
                <span role="status" className="sr-only">{feedStatus}</span>
                <span
                  aria-hidden="true"
                  className={`inline-flex flex-wrap items-center gap-x-1.5 rounded-md border bg-slate-950/90 px-2 py-0.5 text-[10px] font-mono font-semibold tabular-nums shadow-sm ${feedTone}`}
                >
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${feedDot}`} />
                  <span>{feedStatus}{delayed && frameAgeMs !== null ? ` (${(frameAgeMs / 1000).toFixed(1)}s)` : ''}</span>
                  {!stale && !delayed && (
                    <span className="whitespace-nowrap text-slate-200" title="Timestamp-to-browser latency and received video frames per second">
                      {deliveryMs === null ? '—' : Math.round(deliveryMs)} ms · {fps?.toFixed(1) ?? '—'} FPS
                    </span>
                  )}
                </span>

                <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-slate-950/75 backdrop-blur-sm border border-white/15 text-slate-100 text-[10px] font-mono tabular-nums font-semibold shadow-sm whitespace-nowrap">
                  <span
                    className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                      activeVisionMode === 'thermal_lut'
                        ? 'bg-rose-400'
                        : activeVisionMode === 'low_light_clahe'
                        ? 'bg-amber-400'
                        : 'bg-emerald-400'
                    }`}
                  />
                  <Eye className="w-3 h-3 text-sky-300 shrink-0" />
                  <span>{VISION_MODE_LABELS[activeVisionMode]}</span>
                </span>

                {crowd?.low_light && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-950/75 backdrop-blur-sm border border-amber-400/50 text-amber-300 text-[10px] font-mono tabular-nums font-semibold shadow-sm whitespace-nowrap">
                    <AlertTriangle className="w-3 h-3 text-amber-400 shrink-0" />
                    <span>
                      Low-Light (Luma{' '}
                      <span className="inline-block min-w-[24px] text-right font-mono tabular-nums">
                        {crowd.mean_luma?.toFixed(0) ?? '—'}
                      </span>
                      )
                    </span>
                  </span>
                )}
              </div>

              <div className="absolute top-2.5 right-2.5 z-10 flex flex-wrap items-center justify-end gap-1.5 pointer-events-none select-none max-w-[34%]">
                {isGeofenceActive && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-950/75 backdrop-blur-sm border border-rose-400/50 text-rose-200 text-[10px] font-mono tabular-nums font-semibold shadow-sm whitespace-nowrap">
                    <ShieldAlert className="w-3 h-3 text-rose-400 shrink-0" />
                    <span>Geofence Active</span>
                  </span>
                )}

              </div>
            </>
          )}

          {videoPaused ? (
            /* Low-Bandwidth Mode Explanatory Card */
            <div className="w-full h-full flex flex-col items-center justify-center p-8 text-center bg-amber-50">
              <div className="p-3 rounded-full bg-amber-100 text-amber-700 mb-3 border border-amber-200">
                <WifiOff className="w-6 h-6" />
              </div>
              <h3 className="text-amber-900 font-semibold text-sm mb-1">
                Video paused in low-bandwidth mode
              </h3>
              <p className="text-xs text-slate-600">Measurements continue over the WebSocket.</p>
            </div>
          ) : (
            activeFrameSrc ? (
              <>
                <img
                  src={activeFrameSrc}
                  alt={stale ? 'Last received video frame' : 'Processed video frame'}
                  className={`w-full h-full object-contain block select-none bg-slate-950 ${stale ? 'brightness-75' : ''}`}
                />
                {stale && (
                  <div className="pointer-events-none absolute bottom-2.5 left-2.5 z-10 max-w-[calc(100%_-_1.25rem)] rounded-full border border-rose-400/60 bg-slate-950/95 px-3 py-1.5 text-xs font-semibold text-rose-100 shadow-sm">
                    Signal Interrupted — Auto-Reconnecting...
                  </div>
                )}
              </>
            ) : (
              <div
                role="status"
                aria-live="polite"
                className="relative w-full h-full bg-slate-950 text-slate-200 flex flex-col items-center justify-center p-6 overflow-hidden select-none"
              >
                {/* Tactical Pulse Grid & Reticle */}
                <div className="w-4/5 max-w-md space-y-3 animate-pulse">
                  <div className="flex items-center justify-between text-[10px] font-mono tabular-nums text-sky-400/80 uppercase tracking-wider">
                    <span>[EDGE-CV · OPENVINO INT8]</span>
                    <span>WS TELEMETRY SYNC</span>
                  </div>
                  <div className="h-24 rounded-md border border-sky-500/25 bg-slate-900/90 flex items-center justify-center">
                    <div className="flex items-center gap-2.5 px-4 py-2 rounded-full bg-slate-950/90 border border-sky-500/40 shadow-sm">
                      <Activity className="w-4 h-4 text-sky-400 animate-spin shrink-0" />
                      <span className="text-xs font-mono font-medium text-sky-100">
                        Synchronizing Edge CV Stream...
                      </span>
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <div className="h-2.5 rounded bg-slate-800/90" />
                    <div className="h-2.5 rounded bg-slate-800/70" />
                    <div className="h-2.5 rounded bg-slate-800/90" />
                  </div>
                </div>
              </div>
            )
          )}
        </div>

        {/* Primary Flight Telemetry Strip (12-col weighted so GPS lat/lon fits without truncation at 1280x720) */}
        <div className="bg-slate-50 border-t border-slate-200 px-4 py-2.5 grid grid-cols-2 sm:grid-cols-12 gap-2 text-xs">
          <div className="min-w-0 sm:col-span-2">
            <div className="text-[10px] text-slate-500 font-normal">Altitude</div>
            <div className="text-slate-900 font-semibold text-sm font-mono tabular-nums min-w-[68px]">
              {telemetry?.alt_m?.toFixed(1) ?? '—'} m
            </div>
          </div>
          <div className="min-w-0 sm:col-span-2">
            <div className="text-[10px] text-slate-500 font-normal">Gimbal Pitch</div>
            <div className="text-slate-900 font-semibold text-sm font-mono tabular-nums min-w-[60px]">
              {telemetry?.pitch_deg?.toFixed(1) ?? '—'}°
            </div>
          </div>
          <div className="min-w-0 sm:col-span-2">
            <div className="text-[10px] text-slate-500 font-normal">Heading</div>
            <div className="text-slate-900 font-semibold text-sm font-mono tabular-nums min-w-[48px]">
              {telemetry?.yaw_deg?.toFixed(0) ?? '—'}°
            </div>
          </div>
          <div className="min-w-0 col-span-2 sm:col-span-4">
            <div className="text-[10px] text-slate-500 font-normal">GPS Coordinates</div>
            <CopyableCoords
              lat={telemetry?.lat}
              lon={telemetry?.lon}
              className="text-slate-900 font-medium min-w-[172px]"
            />
          </div>
          <div className="min-w-0 sm:col-span-2">
            <div className="text-[10px] text-slate-500 font-normal">Frame sequence</div>
            <div className="text-blue-700 font-semibold text-sm font-mono tabular-nums min-w-[58px]">
              #{currentFrame?.frame_seq ?? '—'}
            </div>
          </div>
        </div>
      </div>

      {/* 2. Unified Explainable AI Strip (Quality Gate + Predictive Crush ETA + Sparkline) */}
      <div className={`rounded-lg border border-slate-700/60 shadow-xs p-3.5 space-y-2.5 flex-1 flex flex-col justify-between transition-colors duration-300 ${
        isPassed ? 'bg-emerald-50/20' : 'bg-amber-50/20'
      }`}>
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              {isPassed ? (
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              ) : (
                <ShieldAlert className="w-3.5 h-3.5 text-amber-600 shrink-0" />
              )}
              <span className="font-semibold text-slate-900">
                {isPassed
                  ? `Face Quality Gate Passed (Gimbal Pitch ${telemetry?.pitch_deg != null ? Math.abs(telemetry.pitch_deg).toFixed(1) : '35.0'}° <= 45°)`
                  : (qualityGate?.status_pill ?? `Face Quality Gate Suppressed FRT: ${qualityGate?.reason ?? 'Steep Pitch (> 45°)'}`)
                }
              </span>
              <span className="text-[11px] text-slate-500 font-mono tabular-nums">
                Pitch:{' '}
                <span className="inline-block min-w-[44px] text-right font-mono tabular-nums">
                  {telemetry?.pitch_deg?.toFixed(1) ?? '—'}°
                </span>{' '}
                · Crop px:{' '}
                <span className="inline-block min-w-[28px] text-right font-mono tabular-nums">
                  {qualityGate?.crop_dimensions ? Math.min(qualityGate.crop_dimensions[0], qualityGate.crop_dimensions[1]) : '—'}
                </span>
              </span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold border whitespace-nowrap ${
                isPassed
                  ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                  : 'bg-amber-100 text-amber-800 border-amber-300'
              }`}>
                {isPassed ? (
                  <CheckCircle2 className="w-3 h-3 text-emerald-700 shrink-0" />
                ) : (
                  <ShieldAlert className="w-3 h-3 text-amber-700 shrink-0" />
                )}
                <span>{isPassed ? 'Face Quality Gate Passed -> HSV Torso Re-ID' : 'FRT Suppressed -> HSV Torso Re-ID'}</span>
              </span>
              <span className={`flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold border whitespace-nowrap ${
                isCrush
                  ? 'bg-red-50 text-red-800 border-red-300'
                  : isAmber
                  ? 'bg-amber-50 text-amber-800 border-amber-300'
                  : crowdLevel === 'NORMAL' ? 'bg-emerald-50 text-emerald-800 border-emerald-300' : 'bg-slate-50 text-slate-600 border-slate-200'
              }`}>
                {isCrush ? (
                  <><ShieldAlert className="w-3.5 h-3.5 text-red-700 shrink-0" /><span>CRUSH WARNING (&gt;=4.5/m²)</span></>
                ) : isAmber ? (
                  <><AlertTriangle className="w-3.5 h-3.5 text-amber-700 shrink-0" /><span>AMBER CONGESTION</span></>
                ) : crowdLevel === 'NORMAL' ? (
                  <><CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0" /><span>Normal (&lt;3.5/m²)</span></>
                ) : (
                  <><Activity className="w-3 h-3 text-slate-500 shrink-0" /><span>Density unavailable</span></>
                )}
              </span>
            </div>
          </div>

          <p className="text-[11px] text-slate-600 leading-relaxed">
            {isPassed
              ? 'Camera angle and resolution pass Face Quality Gate criteria (>=40px crop, Laplacian >=65, pitch <=45°). Active matching runs deterministic 16x8 upper/lower HSV torso histograms + L2 cosine & Bhattacharyya similarity.'
              : 'High downward oblique angle, blur, or low resolution prevents reliable facial geometry. FRT suppressed; system uses deterministic 16x8 HSV torso Re-ID and color profiling to prevent false matches.'
            } · Detector: {crowd?.detector_backend ?? '—'} (
            <span className="inline-block min-w-[40px] font-mono tabular-nums">
              #{crowd?.source_frame ?? '—'}
            </span>
            )
          </p>

          {crowd?.eta_to_crush_sec != null && crowd?.density_rate_per_min != null && (
            <div className="px-2.5 py-1.5 rounded bg-amber-50 border border-amber-300 text-amber-900 text-[11px] font-medium font-mono tabular-nums">
              Rising +
              <span className="inline-block min-w-[36px] text-right font-mono tabular-nums">
                {crowd.density_rate_per_min.toFixed(1)}
              </span>{' '}
              p/m²/min • Est. Crush Threshold in{' '}
              <span className="inline-block min-w-[32px] text-right font-mono tabular-nums">
                {crowd.eta_to_crush_sec.toFixed(0)}s
              </span>
            </div>
          )}

          {densityHistory.length > 0 && <div className="h-16 w-full bg-slate-50 rounded border border-slate-100 p-1">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={densityHistory}>
                <XAxis dataKey="time" hide />
                <YAxis domain={[0, 6]} hide />
                <ReferenceLine y={4.5} stroke="#dc2626" strokeDasharray="3 3" />
                <ReferenceLine y={3.5} stroke="#d97706" strokeDasharray="3 3" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#ffffff',
                    borderColor: '#e2e8f0',
                    fontSize: '11px',
                    borderRadius: '6px',
                    color: '#0f172a'
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="density"
                  stroke="#2563eb"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>}
        </div>

        <div className="grid grid-cols-3 gap-3 pt-2 border-t border-slate-100 text-xs">
          <div>
            <span className="text-[11px] text-slate-500">Crowd Density</span>
            <div className="font-semibold text-slate-900 text-sm font-mono tabular-nums">
              <span className="inline-block min-w-[44px] font-mono tabular-nums">
                {crowd?.density_ppm2?.toFixed(2) ?? '—'}
              </span>{' '}
              <span className="text-xs font-normal font-sans text-slate-500">p/m²</span>
            </div>
          </div>
          <div>
            <span className="text-[11px] text-slate-500">Angular Spread</span>
            <div className="font-semibold text-slate-900 text-sm font-mono tabular-nums">
              <span className="inline-block min-w-[48px] font-mono tabular-nums">
                {crowd?.flow_angular_turbulence?.toFixed(3) ?? '—'}
              </span>{' '}
              <span className="text-xs font-normal font-sans text-slate-500">rad</span>
            </div>
          </div>
          <div>
            <span className="text-[11px] text-slate-500">People Detected</span>
            <div className="font-semibold text-slate-900 text-sm font-mono tabular-nums">
              <span className="inline-block min-w-[36px] font-mono tabular-nums">
                {crowd?.person_count ?? '—'}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
