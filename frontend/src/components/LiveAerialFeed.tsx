import React from 'react';
import type { LiveTelemetryFrame } from '../types';
import { WifiOff, Crosshair, Activity, AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';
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
  densityHistory: Array<{ time: string; density: number; turbulence: number }>;

}

export const LiveAerialFeed: React.FC<Props> = ({
  currentFrame,
  densityHistory
}) => {
  const telemetry = currentFrame?.drone;
  const qualityGate = currentFrame?.quality_gate;
  const crowd = currentFrame?.crowd;
  const isLowBw = currentFrame?.low_bw_mode;

  const activeFrameSrc = currentFrame?.frame_base64;
  const crowdLevel = crowd?.alert_level;
  const isCrush = crowdLevel === 'RED_CRUSH_WARNING';
  const isAmber = crowdLevel === 'AMBER_CONGESTION';
  const isPassed = Boolean(qualityGate?.crop_quality_passed ?? qualityGate?.allow_frt);
  return (
    <div className="flex flex-col gap-3">
      {/* 1. Main Aerial Surveillance Viewport Card */}
      <div className="card-panel overflow-hidden">
        {/* Header */}
        <div className="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between text-xs">
          <div className="flex items-center gap-2">
            <Crosshair className="w-4 h-4 text-blue-600" />
            <h2 className="font-semibold">Video replay</h2>
            {crowd?.low_light && (
              <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300 text-[10px] font-semibold">
                Low-Light (Luma {crowd.mean_luma?.toFixed(0)})
              </span>
            )}
          </div>
          <span>{currentFrame?.source_video}</span>
        </div>
        {/* Video Screen */}
        <div className="relative bg-slate-100 flex items-center justify-center overflow-hidden min-h-[280px]">
          {isLowBw ? (
            /* Low-Bandwidth Mode Explanatory Card */
            <div className="w-full min-h-[280px] flex flex-col items-center justify-center p-8 text-center bg-amber-50/40">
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
              <img
                src={activeFrameSrc}
                alt="Processed video frame"
                className="w-full h-full object-contain block select-none"
              />
            ) : (
              <div className="flex flex-col items-center justify-center text-slate-500 gap-2 py-16">
                <Activity className="w-6 h-6 text-blue-600 animate-spin" />
                <span className="text-xs font-medium">Establishing telemetry stream...</span>
              </div>
            )
          )}
        </div>

        {/* Primary Flight Telemetry Strip */}
        <div className="bg-slate-50 border-t border-slate-200 px-4 py-2.5 grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs measured">
          <div>
            <div className="text-[10px] text-slate-500 font-normal">Altitude</div>
            <div className="text-slate-900 font-semibold text-sm">{telemetry?.alt_m?.toFixed(1) ?? '—'} m</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-500 font-normal">Gimbal Pitch</div>
            <div className="text-slate-900 font-semibold text-sm">{telemetry?.pitch_deg?.toFixed(1) ?? '—'}°</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-500 font-normal">Heading</div>
            <div className="text-slate-900 font-semibold text-sm">{telemetry?.yaw_deg?.toFixed(0) ?? '—'}°</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-500 font-normal">GPS Coordinates</div>
            <div className="text-slate-900 font-medium truncate">
              {telemetry?.lat?.toFixed(5) ?? '—'}° N, {telemetry?.lon?.toFixed(5) ?? '—'}° E
            </div>
          </div>
          <div>
            <div className="text-[10px] text-slate-500 font-normal">Frame sequence</div>
            <div className="text-blue-700 font-semibold">#{currentFrame?.frame_seq ?? '—'}</div>
          </div>
        </div>
      </div>

      {/* 2. Unified Explainable AI Strip (Quality Gate + Predictive Crush ETA + Sparkline) */}
      <div className={`card-panel p-3.5 space-y-2.5 transition-colors duration-300 ${
        isPassed ? 'bg-emerald-50/20 border-emerald-200' : 'bg-amber-50/20 border-amber-200'
      }`}>
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <span className={`w-2 h-2 rounded-full ${isPassed ? 'bg-emerald-500' : 'bg-amber-500'}`} />
            <span className="font-semibold text-slate-900">
              {isPassed
                ? `Face Quality Gate Passed (Gimbal Pitch ${telemetry?.pitch_deg != null ? Math.abs(telemetry.pitch_deg).toFixed(1) : '35.0'}° <= 45°)`
                : (qualityGate?.status_pill ?? `Face Quality Gate Suppressed FRT: ${qualityGate?.reason ?? 'Steep Pitch (> 45°)'}`)
              }
            </span>
            <span className="text-[11px] text-slate-500 measured">
              Pitch: {telemetry?.pitch_deg?.toFixed(1) ?? '—'}° · Crop px: {qualityGate?.crop_dimensions ? Math.min(qualityGate.crop_dimensions[0], qualityGate.crop_dimensions[1]) : '—'}
            </span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <span className={`px-2 py-0.5 rounded text-[11px] font-semibold border ${
              isPassed
                ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                : 'bg-amber-100 text-amber-800 border-amber-300'
            }`}>
              {isPassed ? 'Face Quality Gate Passed -> HSV Torso Re-ID' : 'FRT Suppressed -> HSV Torso Re-ID'}
            </span>
            <span className={`flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold border ${
              isCrush
                ? 'bg-red-50 text-red-800 border-red-300'
                : isAmber
                ? 'bg-amber-50 text-amber-800 border-amber-300'
                : crowdLevel === 'NORMAL' ? 'bg-emerald-50 text-emerald-800 border-emerald-300' : 'bg-slate-50 text-slate-600 border-slate-200'
            }`}>
              {isCrush ? (
                <><ShieldAlert className="w-3.5 h-3.5 text-red-700" /><span>CRUSH WARNING (&gt;=4.5/m²)</span></>
              ) : isAmber ? (
                <><AlertTriangle className="w-3.5 h-3.5 text-amber-700" /><span>AMBER CONGESTION</span></>
              ) : crowdLevel === 'NORMAL' ? (
                <><CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /><span>Normal (&lt;3.5/m²)</span></>
              ) : (
                <span>Density unavailable</span>
              )}
            </span>
          </div>
        </div>

        <p className="text-[11px] text-slate-600 leading-relaxed">
          {isPassed
            ? 'Camera angle and resolution pass Face Quality Gate criteria (>=40px crop, Laplacian >=65, pitch <=45°). Active matching runs deterministic 16x8 upper/lower HSV torso histograms + L2 cosine & Bhattacharyya similarity.'
            : 'High downward oblique angle, blur, or low resolution prevents reliable facial geometry. FRT suppressed; system uses deterministic 16x8 HSV torso Re-ID and color profiling to prevent false matches.'
          } · Detector: {crowd?.detector_backend ?? '—'} (#{crowd?.source_frame ?? '—'})
        </p>

        {crowd?.eta_to_crush_sec != null && crowd?.density_rate_per_min != null && (
          <div className="px-2.5 py-1.5 rounded bg-amber-50 border border-amber-300 text-amber-900 text-[11px] font-medium">
            Rising +{crowd.density_rate_per_min.toFixed(1)} p/m²/min • Est. Crush Threshold in {crowd.eta_to_crush_sec.toFixed(0)}s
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

        <div className="grid grid-cols-3 gap-3 pt-1 border-t border-slate-100 text-xs measured">
          <div>
            <span className="text-[11px] text-slate-500">Crowd Density</span>
            <div className="font-semibold text-slate-900 text-sm">
              {crowd?.density_ppm2?.toFixed(2) ?? '—'} <span className="text-xs font-normal text-slate-500">p/m²</span>
            </div>
          </div>
          <div>
            <span className="text-[11px] text-slate-500">Angular Spread</span>
            <div className="font-semibold text-slate-900 text-sm">
              {crowd?.flow_angular_turbulence?.toFixed(3) ?? '—'} <span className="text-xs font-normal text-slate-500">rad</span>
            </div>
          </div>
          <div>
            <span className="text-[11px] text-slate-500">People Detected</span>
            <div className="font-semibold text-slate-900 text-sm">
              {crowd?.person_count ?? '—'}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
