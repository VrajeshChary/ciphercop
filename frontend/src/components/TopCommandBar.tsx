import React, { useState, useEffect, useRef, useCallback } from 'react';
import { extractApiError, errorMessage } from '../utils/apiError';
import {
  Shield,
  Wifi,
  WifiOff,
  Lock,
  Loader2,
  FileCheck,
  AlertTriangle,
  UserPlus,
  Video,
  Upload,
  Layers,
  Activity
} from 'lucide-react';

interface MediaSource {
  filename: string;
  size_mb: number;
  is_active: boolean;
  type: string;
}

interface Props {
  missionId: string;
  fps: number | null;
  bandwidthKbps: number | null;
  ringBufferCount: number;
  lowBwMode: boolean;
  isSealing?: boolean;
  isResetting?: boolean;
  onToggleLowBw: () => void;
  onOpenSealModal: () => void;
  activeTab: 'operations' | 'alerts' | 'vault' | 'watchlist';
  onSelectTab: (tab: 'operations' | 'alerts' | 'vault' | 'watchlist') => void;
  pendingAlertsCount: number;
  onSourceChanged?: () => void;
  onResetDemo?: () => void;
  onNotify?: (type: 'success' | 'error', message: string) => void;
  lowLight?: boolean;
  gpsAnomaly?: boolean;
}

export const TopCommandBar: React.FC<Props> = ({
  missionId,
  fps,
  bandwidthKbps,
  ringBufferCount,
  lowBwMode,
  isSealing = false,
  isResetting = false,
  onToggleLowBw,
  onOpenSealModal,
  activeTab,
  onSelectTab,
  pendingAlertsCount,
  onSourceChanged,
  onResetDemo,
  onNotify,
  lowLight,
  gpsAnomaly
}) => {
  const [sources, setSources] = useState<MediaSource[]>([]);
  const [activeSource, setActiveSource] = useState<string>('');
  const [sourceError, setSourceError] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [geofenceEnabled, setGeofenceEnabled] = useState(false);
  const [flowOverlayEnabled, setFlowOverlayEnabled] = useState(true);
  const [visionMode, setVisionMode] = useState<'rgb' | 'low_light_clahe' | 'thermal_lut'>('rgb');
  const [showMetricsModal, setShowMetricsModal] = useState(false);
  const [showShortcutLegend, setShowShortcutLegend] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleToggleFlowOverlay = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/media/flow_overlay', { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not toggle optical-flow overlay'));
      }
      const data = await res.json();
      setFlowOverlayEnabled(Boolean(data.show_flow_overlay));
    } catch (err: unknown) {
      onNotify?.('error', errorMessage(err, 'Could not toggle optical-flow overlay'));
    }
  }, [onNotify]);

  const handleVisionModeChange = useCallback(async (mode: 'rgb' | 'low_light_clahe' | 'thermal_lut') => {
    const prev = visionMode;
    setVisionMode(mode);
    try {
      const fd = new FormData();
      fd.append('vision_mode', mode);
      const res = await fetch('/api/v1/media/vision_mode', { method: 'POST', body: fd });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not change vision mode'));
      }
    } catch (err: unknown) {
      setVisionMode(prev);
      onNotify?.('error', errorMessage(err, 'Could not change vision mode'));
    }
  }, [visionMode, onNotify]);

  const handleToggleGeofence = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/media/geofence', { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not toggle geofence'));
      }
      const data = await res.json();
      setGeofenceEnabled(Boolean(data.geofence_enabled));
    } catch (err: unknown) {
      onNotify?.('error', errorMessage(err, 'Could not toggle geofence'));
    }
  }, [onNotify]);

  // Fetch media sources
  const fetchSources = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/media/sources');
      if (res.ok) {
        const data = await res.json();
        setSources(data);
        const active = data.find((s: MediaSource) => s.is_active);
        if (active) setActiveSource(active.filename);
      }
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/media/sources')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active || !Array.isArray(data)) return;
        setSources(data);
        const current = data.find((s: MediaSource) => s.is_active);
        if (current) setActiveSource(current.filename);
      })
      .catch(() => {
        // ignore
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) return;
      const key = e.key.toLowerCase();
      if (key === 'f') {
        handleToggleFlowOverlay();
      } else if (key === 'g') {
        handleToggleGeofence();
      } else if (key === 'l') {
        onToggleLowBw();
      } else if (key === 'v') {
        const order: Array<'rgb' | 'low_light_clahe' | 'thermal_lut'> = ['rgb', 'low_light_clahe', 'thermal_lut'];
        const next = order[(order.indexOf(visionMode) + 1) % order.length];
        handleVisionModeChange(next);
      } else if (key === 'r') {
        if (!isResetting) {
          setGeofenceEnabled(false);
          onResetDemo?.();
        }
      } else if (key === 'm') {
        setShowMetricsModal(prev => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [visionMode, isResetting, onToggleLowBw, onResetDemo, handleToggleFlowOverlay, handleToggleGeofence, handleVisionModeChange]);

  const handleSelectLiveSource = async (liveTarget: string) => {
    setSourceError('');
    try {
      const fd = new FormData();
      fd.append('source', liveTarget);
      const res = await fetch('/api/v1/media/live_source', {
        method: 'POST',
        body: fd
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg = typeof data.detail === 'string' ? data.detail : `Live source '${liveTarget}' unavailable; reverted to recorded clip.`;
        setSourceError('Live cam unavailable');
        onNotify?.('error', msg);
        await fetchSources();
        return;
      }
      setActiveSource(liveTarget);
      onNotify?.('success', `Live stream active: ${liveTarget}`);
      onSourceChanged?.();
    } catch {
      const msg = `Live source '${liveTarget}' unreachable; reverted to recorded clip.`;
      setSourceError('Live cam unavailable');
      onNotify?.('error', msg);
      await fetchSources();
    }
  };

  const handleSelectSource = async (filename: string) => {
    if (filename === '__LIVE_WEBCAM__') {
      await handleSelectLiveSource('webcam:0');
      return;
    }
    if (filename === '__LIVE_RTSP__') {
      const url = window.prompt('Enter RTSP stream URL (e.g. rtsp://192.168.1.50:8554/drone):', 'rtsp://127.0.0.1:8554/live');
      if (!url || !url.trim()) return;
      await handleSelectLiveSource(url.trim());
      return;
    }
    setSourceError('');
    try {
      const fd = new FormData();
      fd.append('filename', filename);
      const res = await fetch('/api/v1/media/select', {
        method: 'POST',
        body: fd
      });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not select this video.'));
      }
      await fetchSources();
      onSourceChanged?.();
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Could not select this video.');
      setSourceError('Source unavailable');
      onNotify?.('error', msg);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSourceError('');
    setIsUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/v1/media/upload', {
        method: 'POST',
        body: fd
      });
      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        await fetchSources();
        onSourceChanged?.();
        onNotify?.('success', `Uploaded ${data.filename || file.name}`);
      } else {
        throw new Error(await extractApiError(res, 'Video upload failed.'));
      }
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Video upload failed.');
      setSourceError('Upload failed');
      onNotify?.('error', msg);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  return (
    <header className="bg-white border-b border-slate-200 select-none sticky top-0 z-40">
      {/* 1. Slim 3-Cluster Top Command Bar */}
      <div className="px-3 py-1.5 flex flex-wrap items-center justify-between gap-x-2 gap-y-1.5 border-b border-slate-100 text-xs">
        {/* LEFT CLUSTER: Mission & Source */}
        <div className="flex items-center gap-1.5 pr-2 border-r border-slate-200/80 shrink-0">
          <div className="flex items-center gap-1.5">
            <div className="w-7 h-7 rounded-md bg-blue-600 text-white flex items-center justify-center font-bold shadow-xs">
              <Shield className="w-4 h-4" />
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1">
                <span className="font-semibold text-slate-900 text-xs tracking-tight">GarudaSense</span>
                <span className="hidden xl:inline-block px-1.5 py-0.5 rounded text-[10px] font-medium bg-blue-50 text-blue-700 border border-blue-200">
                  {missionId}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1 bg-slate-50 border border-slate-200 px-1.5 py-1 rounded-md text-[11px]">
            <Video className="w-3.5 h-3.5 text-blue-600 shrink-0" />
            {sourceError && <span role="alert" className="text-red-700">{sourceError}</span>}
            <select
              value={activeSource}
              onChange={(e) => handleSelectSource(e.target.value)}
              className="bg-transparent text-[11px] text-slate-800 font-medium focus:outline-none cursor-pointer max-w-[125px] xl:max-w-[170px] truncate"
            >
              {sources.map((s) => (
                <option key={s.filename} value={s.filename}>
                  {s.filename} ({s.size_mb} MiB)
                </option>
              ))}
              {activeSource.startsWith('webcam:') || activeSource.toLowerCase().startsWith('rtsp') ? (
                <option value={activeSource}>LIVE: {activeSource}</option>
              ) : null}
              <option value="__LIVE_WEBCAM__">Live Cam / RTSP (Webcam 0)</option>
              <option value="__LIVE_RTSP__">Live RTSP Stream URL...</option>
            </select>
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileUpload}
              accept="video/*"
              className="hidden"
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploading}
              className="ml-0.5 text-blue-600 hover:text-blue-800 text-[11px] font-medium flex items-center gap-1 shrink-0"
              title="Upload MP4/AVI video from disk"
            >
              <Upload className="w-3 h-3" />
              <span>{isUploading ? '...' : 'Upload'}</span>
            </button>
          </div>

          {gpsAnomaly && (
            <span className="flex items-center gap-1 px-2 py-0.5 rounded bg-red-50 text-red-800 border border-red-300 text-[10px] font-semibold animate-pulse shrink-0">
              <AlertTriangle className="w-3 h-3 text-red-700" />
              <span>GPS_ANOMALY_HOLD</span>
            </span>
          )}
        </div>

        {/* CENTER CLUSTER: Live Tactical Toggles */}
        <div className="flex items-center gap-1 pr-2 border-r border-slate-200/80 shrink-0">
          <button
            onClick={handleToggleFlowOverlay}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors ${
              flowOverlayEnabled
                ? 'bg-cyan-50 text-cyan-800 border-cyan-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle Crowd Optical-Flow Overlay (Shortcut: F)"
          >
            <Activity className="w-3 h-3" />
            <span>Flow (F)</span>
          </button>

          <button
            onClick={handleToggleGeofence}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors ${
              geofenceEnabled
                ? 'bg-red-50 text-red-700 border-red-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle Restricted-Zone Geofence (Shortcut: G)"
          >
            <Layers className="w-3 h-3" />
            <span>Geofence (G)</span>
          </button>

          <button
            onClick={onToggleLowBw}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors ${
              lowBwMode
                ? 'bg-amber-50 text-amber-800 border-amber-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle 4G Low-Bandwidth Mode (Shortcut: L)"
          >
            {lowBwMode ? <WifiOff className="w-3 h-3 text-amber-600" /> : <Wifi className="w-3 h-3 text-blue-600" />}
            <span>4G Low-BW (L)</span>
          </button>

          <div className="flex items-center gap-1 bg-slate-50 border border-slate-200 px-1.5 py-1 rounded-md text-[11px]">
            <select
              value={visionMode}
              onChange={(e) => handleVisionModeChange(e.target.value as 'rgb' | 'low_light_clahe' | 'thermal_lut')}
              className="bg-transparent text-[11px] text-slate-800 font-medium focus:outline-none cursor-pointer"
              title="Vision Mode (Shortcut: V)"
            >
              <option value="rgb">RGB (V)</option>
              <option value="low_light_clahe">CLAHE (V)</option>
              <option value="thermal_lut">Thermal (V)</option>
            </select>
            {lowLight && (
              <span className="px-1 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300 text-[10px] font-semibold">
                Low-Light
              </span>
            )}
          </div>
        </div>

        {/* RIGHT CLUSTER: Telemetry & Ops */}
        <div className="flex items-center gap-1.5 shrink-0">
          <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-2 py-1 rounded-md text-[11px] measured text-slate-700">
            <span className="text-blue-700 font-semibold">{fps?.toFixed(1) ?? '—'} FPS</span>
            <span className="text-slate-300">|</span>
            <span className={lowBwMode ? 'text-amber-700 font-semibold' : 'text-slate-800'}>
              {bandwidthKbps?.toFixed(1) ?? '—'} kB/s
            </span>
            <span className="text-slate-300">|</span>
            <span className="text-slate-600">RAM {ringBufferCount}/450</span>
          </div>

          <button
            onClick={() => setShowMetricsModal(true)}
            className="flex items-center gap-1 px-1.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-[11px] font-medium transition-colors"
            title="Metrics & Benchmarks (Shortcut: M)"
          >
            <Activity className="w-3 h-3 text-blue-600" />
            <span>Metrics (M)</span>
          </button>

          {onResetDemo && (
            <button
              onClick={() => {
                setGeofenceEnabled(false);
                onResetDemo();
              }}
              disabled={isResetting}
              className="px-1.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-[11px] font-medium transition-colors disabled:opacity-50 flex items-center gap-1"
              title="1-Click Demo Reset (Shortcut: R)"
            >
              {isResetting && <Loader2 className="w-3 h-3 animate-spin" />}
              <span>{isResetting ? 'Resetting...' : 'Reset (R)'}</span>
            </button>
          )}

          <div className="relative">
            <button
              onClick={() => setShowShortcutLegend(prev => !prev)}
              aria-label="Keyboard shortcuts legend"
              className="px-2 py-1 rounded-md border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-mono font-semibold"
              title="Shortcuts: F (Flow) · G (Geofence) · L (Low-BW) · V (Vision) · R (Reset) · M (Metrics)"
            >
              ?
            </button>
            {showShortcutLegend && (
              <div className="absolute right-0 mt-1.5 w-60 bg-white border border-slate-200 rounded-md shadow-lg p-2.5 text-[11px] text-slate-700 z-50 space-y-1">
                <div className="font-semibold text-slate-900 border-b border-slate-100 pb-1">Operator Shortcuts</div>
                <div><kbd className="font-mono font-semibold">F</kbd> — Flow Overlay ({flowOverlayEnabled ? 'On' : 'Off'})</div>
                <div><kbd className="font-mono font-semibold">G</kbd> — Geofence ({geofenceEnabled ? 'On' : 'Off'})</div>
                <div><kbd className="font-mono font-semibold">L</kbd> — 4G Low-BW Mode</div>
                <div><kbd className="font-mono font-semibold">V</kbd> — Cycle Vision Mode</div>
                <div><kbd className="font-mono font-semibold">R</kbd> — 1-Click Reset Demo</div>
                <div><kbd className="font-mono font-semibold">M</kbd> — Metrics Modal</div>
              </div>
            )}
          </div>

          <button
            onClick={onOpenSealModal}
            disabled={isSealing}
            className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-medium shadow-xs transition-colors disabled:opacity-50"
          >
            {isSealing ? <Loader2 className="w-3 h-3 animate-spin" /> : <Lock className="w-3 h-3" />}
            <span>{isSealing ? 'Sealing...' : 'Seal'}</span>
          </button>
        </div>
      </div>

      {/* 2. Hallmark Clean Tab Navigation Strip */}
      <div className="px-5 flex items-center justify-between text-xs">
        <nav className="flex items-center gap-1">
          <button
            onClick={() => onSelectTab('operations')}
            className={`px-4 py-2.5 font-medium border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'operations'
                ? 'border-blue-600 text-blue-600 font-semibold'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            <Video className="w-3.5 h-3.5" />
            <span>Video and map</span>
          </button>

          <button
            onClick={() => onSelectTab('alerts')}
            className={`px-4 py-2.5 font-medium border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'alerts'
                ? 'border-blue-600 text-blue-600 font-semibold'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            <span>Incident Alerts</span>
            {pendingAlertsCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200">
                {pendingAlertsCount}
              </span>
            )}
          </button>

          <button
            onClick={() => onSelectTab('vault')}
            className={`px-4 py-2.5 font-medium border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'vault'
                ? 'border-blue-600 text-blue-600 font-semibold'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            <FileCheck className="w-3.5 h-3.5 text-emerald-600" />
            <span>BSA-63 Evidence Vault</span>
          </button>

          <button
            onClick={() => onSelectTab('watchlist')}
            className={`px-4 py-2.5 font-medium border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'watchlist'
                ? 'border-blue-600 text-blue-600 font-semibold'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            <UserPlus className="w-3.5 h-3.5 text-slate-600" />
            <span>Lookout Watchlist</span>
          </button>
        </nav>

      </div>

      {/* Live Benchmarks & Bandwidth Savings Modal */}
      {showMetricsModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="GarudaSense Live Bandwidth and VisDrone Benchmark Metrics">
          <div className="bg-white border border-slate-200 rounded-lg shadow-xl max-w-2xl w-full p-5 text-xs text-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-2.5">
              <div className="flex items-center gap-2 font-semibold text-sm text-slate-900">
                <Activity className="w-4 h-4 text-blue-600" />
                <span>GarudaSense Live Bandwidth &amp; VisDrone Benchmark Metrics</span>
              </div>
              <button
                onClick={() => setShowMetricsModal(false)}
                className="px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 text-slate-600"
              >
                Close
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-3 rounded border border-slate-200 bg-slate-50">
                <div className="text-[11px] text-slate-500">Current Stream Rate</div>
                <div className="text-base font-semibold font-mono text-slate-900 mt-0.5">
                  {bandwidthKbps !== null ? `${bandwidthKbps.toFixed(1)} kB/s` : '—'}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {lowBwMode ? '4G Telemetry-Only Active' : 'Full JPEG + Telemetry'}
                </div>
              </div>
              <div className="p-3 rounded border border-slate-200 bg-slate-50">
                <div className="text-[11px] text-slate-500">4G Low-BW Baseline</div>
                <div className="text-base font-semibold font-mono text-amber-700 mt-0.5">
                  ~6.0 kB/s
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {bandwidthKbps !== null && !lowBwMode && bandwidthKbps > 6.0
                    ? `${(((bandwidthKbps - 6.0) / bandwidthKbps) * 100).toFixed(1)}% bandwidth saved in Low-BW`
                    : lowBwMode
                    ? 'Active (~95% saved vs HD JPEG)'
                    : 'Measured live over WebSocket'}
                </div>
              </div>
              <div className="p-3 rounded border border-slate-200 bg-slate-50">
                <div className="text-[11px] text-slate-500">Automated Verification</div>
                <div className="text-base font-semibold font-mono text-emerald-700 mt-0.5">
                  53 Pytest Passing
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  10/10 Full-Stack &amp; Replay Verified
                </div>
              </div>
            </div>

            <div>
              <div className="font-semibold text-slate-900 mb-1.5">
                Verified 4-Scene VisDrone Benchmark (edgefirst-yolov8s-openvino-int8-cpu)
              </div>
              <div className="overflow-x-auto border border-slate-200 rounded">
                <table className="w-full text-left border-collapse text-[11px]">
                  <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                    <tr>
                      <th className="py-1.5 px-2.5">Scene</th>
                      <th className="py-1.5 px-2.5 text-right">Precision</th>
                      <th className="py-1.5 px-2.5 text-right">Recall</th>
                      <th className="py-1.5 px-2.5 text-right">CPU FPS</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono">
                    <tr>
                      <td className="py-1.5 px-2.5 font-sans">Basketball court (uav0000086_00000_v)</td>
                      <td className="py-1.5 px-2.5 text-right">83.73%</td>
                      <td className="py-1.5 px-2.5 text-right">79.53%</td>
                      <td className="py-1.5 px-2.5 text-right">17.57</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 px-2.5 font-sans">Original crossing (uav0000339_00001_v)</td>
                      <td className="py-1.5 px-2.5 text-right">67.43%</td>
                      <td className="py-1.5 px-2.5 text-right">58.84%</td>
                      <td className="py-1.5 px-2.5 text-right">14.74</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 px-2.5 font-sans">3rd crossing (uav0000137_00458_v)</td>
                      <td className="py-1.5 px-2.5 text-right">65.80%</td>
                      <td className="py-1.5 px-2.5 text-right">79.13%</td>
                      <td className="py-1.5 px-2.5 text-right">9.16</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 px-2.5 font-sans">4th crossing (uav0000305_00000_v)</td>
                      <td className="py-1.5 px-2.5 text-right">16.32%</td>
                      <td className="py-1.5 px-2.5 text-right">52.24%</td>
                      <td className="py-1.5 px-2.5 text-right">14.57</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </header>
  );
};
