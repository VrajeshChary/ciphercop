import React, { useState, useEffect, useCallback } from 'react';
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
  Activity,
  Volume2,
  VolumeX,
  X
} from 'lucide-react';
import benchmark from '../data/replayBenchmark.json';
import { CopyButton } from './CopyButton';
import { FileDropzone } from './FileDropzone';
import { validateUploadFile } from '../utils/fileValidation';
import { useArmedConfirm } from '../utils/useArmedConfirm';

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
  isTogglingLowBw?: boolean;
  onToggleLowBw: () => void;
  onOpenSealModal: () => void;
  activeTab: 'operations' | 'alerts' | 'vault' | 'watchlist';
  onSelectTab: (tab: 'operations' | 'alerts' | 'vault' | 'watchlist') => void;
  pendingAlertsCount: number;
  activeVideo?: string;
  onSourceChanged?: () => void;
  onResetDemo?: () => void;
  onNotify?: (type: 'success' | 'warning' | 'error', message: string) => void;
  onGeofenceChange?: (enabled: boolean) => void;
  onVisionModeChange?: (mode: 'rgb' | 'low_light_clahe' | 'thermal_lut') => void;
  lowLight?: boolean;
  gpsAnomaly?: boolean;
  soundEnabled?: boolean;
  onToggleSound?: () => void;
}

export const TopCommandBar: React.FC<Props> = ({
  missionId,
  fps,
  bandwidthKbps,
  ringBufferCount,
  lowBwMode,
  isSealing = false,
  isResetting = false,
  isTogglingLowBw = false,
  onToggleLowBw,
  onOpenSealModal,
  activeTab,
  onSelectTab,
  pendingAlertsCount,
  activeVideo,
  onSourceChanged,
  onResetDemo,
  onNotify,
  onGeofenceChange,
  onVisionModeChange,
  lowLight,
  gpsAnomaly,
  soundEnabled = false,
  onToggleSound
}) => {
  const [sources, setSources] = useState<MediaSource[]>([]);
  const [activeSource, setActiveSource] = useState<string>('');
  const [sourceError, setSourceError] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [isSwitchingSource, setIsSwitchingSource] = useState(false);

  useEffect(() => {
    if (activeVideo && !isSwitchingSource && activeVideo !== activeSource) {
      setActiveSource(activeVideo);
    }
  }, [activeVideo, activeSource, isSwitchingSource]);
  const [isTogglingFlow, setIsTogglingFlow] = useState(false);
  const [isTogglingGeofence, setIsTogglingGeofence] = useState(false);
  const [isChangingVision, setIsChangingVision] = useState(false);
  const [geofenceEnabled, setGeofenceEnabled] = useState(false);
  const [flowOverlayEnabled, setFlowOverlayEnabled] = useState(true);
  const [visionMode, setVisionMode] = useState<'rgb' | 'low_light_clahe' | 'thermal_lut'>('rgb');
  const [showMetricsModal, setShowMetricsModal] = useState(false);
  const [showShortcutLegend, setShowShortcutLegend] = useState(false);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [pendingVideoFile, setPendingVideoFile] = useState<File | null>(null);
  const [showRtspModal, setShowRtspModal] = useState(false);
  const [rtspUrlInput, setRtspUrlInput] = useState('rtsp://127.0.0.1:8554/live');
  const { armed: isResetArmed, disarm: disarmReset, handleStep: stepResetConfirm } = useArmedConfirm(3000);

  const handleToggleFlowOverlay = useCallback(async () => {
    if (isTogglingFlow) return;
    setIsTogglingFlow(true);
    try {
      const res = await fetch('/api/v1/media/flow_overlay', { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not toggle optical-flow overlay'));
      }
      const data = await res.json();
      setFlowOverlayEnabled(Boolean(data.show_flow_overlay));
    } catch (err: unknown) {
      onNotify?.('error', errorMessage(err, 'Could not toggle optical-flow overlay'));
    } finally {
      setIsTogglingFlow(false);
    }
  }, [isTogglingFlow, onNotify]);

  const handleVisionModeChange = useCallback(async (mode: 'rgb' | 'low_light_clahe' | 'thermal_lut') => {
    if (isChangingVision) return;
    const prev = visionMode;
    setIsChangingVision(true);
    setVisionMode(mode);
    onVisionModeChange?.(mode);
    try {
      const fd = new FormData();
      fd.append('vision_mode', mode);
      const res = await fetch('/api/v1/media/vision_mode', { method: 'POST', body: fd });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not change vision mode'));
      }
    } catch (err: unknown) {
      setVisionMode(prev);
      onVisionModeChange?.(prev);
      onNotify?.('error', errorMessage(err, 'Could not change vision mode'));
    } finally {
      setIsChangingVision(false);
    }
  }, [isChangingVision, visionMode, onNotify, onVisionModeChange]);

  const handleToggleGeofence = useCallback(async () => {
    if (isTogglingGeofence) return;
    setIsTogglingGeofence(true);
    try {
      const res = await fetch('/api/v1/media/geofence', { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Could not toggle geofence'));
      }
      const data = await res.json();
      const enabled = Boolean(data.geofence_enabled);
      setGeofenceEnabled(enabled);
      onGeofenceChange?.(enabled);
    } catch (err: unknown) {
      onNotify?.('error', errorMessage(err, 'Could not toggle geofence'));
    } finally {
      setIsTogglingGeofence(false);
    }
  }, [isTogglingGeofence, onNotify, onGeofenceChange]);

  // Fetch media sources
  const fetchSources = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/media/sources');
      if (!res.ok) {
        throw new Error(await extractApiError(null, res, 'Could not refresh media sources'));
      }
      const data = await res.json();
      setSources(data);
      const active = data.find((s: MediaSource) => s.is_active);
      if (active) setActiveSource(active.filename);
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Could not refresh media sources');
      setSourceError('Sources unavailable');
      onNotify?.('warning', msg);
    }
  }, [onNotify]);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/media/sources')
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(await extractApiError(null, res, 'Could not load media sources'));
        }
        return res.json();
      })
      .then((data) => {
        if (!active || !Array.isArray(data)) return;
        setSources(data);
        const current = data.find((s: MediaSource) => s.is_active);
        if (current) setActiveSource(current.filename);
      })
      .catch((err: unknown) => {
        if (!active) return;
        const msg = errorMessage(err, 'Could not load media sources');
        console.warn('[TopCommandBar:initSources]', msg);
        setSourceError('Sources unavailable');
        onNotify?.('warning', msg);
      });
    return () => {
      active = false;
    };
  }, [onNotify]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (showMetricsModal || showShortcutLegend || showUploadModal || showRtspModal) {
          e.preventDefault();
          setShowMetricsModal(false);
          setShowShortcutLegend(false);
          if (!isUploading) setShowUploadModal(false);
          if (!isSwitchingSource) setShowRtspModal(false);
        }
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName;
      if (
        tag === 'INPUT' ||
        tag === 'TEXTAREA' ||
        tag === 'SELECT' ||
        target?.isContentEditable ||
        Boolean(target?.closest?.('[contenteditable="true"]'))
      ) {
        return;
      }
      const key = e.key.toLowerCase();
      if (key === '?' || (e.shiftKey && e.key === '/')) {
        e.preventDefault();
        setShowShortcutLegend((prev) => !prev);
      } else if (key === 'f') {
        handleToggleFlowOverlay();
      } else if (key === 'g') {
        handleToggleGeofence();
      } else if (key === 'l') {
        if (!isTogglingLowBw) {
          onToggleLowBw();
        }
      } else if (key === 'v') {
        const order: Array<'rgb' | 'low_light_clahe' | 'thermal_lut'> = ['rgb', 'low_light_clahe', 'thermal_lut'];
        const next = order[(order.indexOf(visionMode) + 1) % order.length];
        handleVisionModeChange(next);
      } else if (key === 'r') {
        if (!isResetting) {
          disarmReset();
          setSourceError('');
          setGeofenceEnabled(false);
          onGeofenceChange?.(false);
          onResetDemo?.();
        }
      } else if (key === 'm') {
        setShowShortcutLegend(false);
        setShowMetricsModal(prev => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    visionMode,
    isResetting,
    isTogglingLowBw,
    showMetricsModal,
    showShortcutLegend,
    showUploadModal,
    showRtspModal,
    isUploading,
    isSwitchingSource,
    disarmReset,
    onToggleLowBw,
    onResetDemo,
    onGeofenceChange,
    handleToggleFlowOverlay,
    handleToggleGeofence,
    handleVisionModeChange
  ]);

  const handleSelectLiveSource = async (liveTarget: string) => {
    if (isSwitchingSource) return;
    setSourceError('');
    setIsSwitchingSource(true);
    try {
      const fd = new FormData();
      fd.append('source', liveTarget);
      const res = await fetch('/api/v1/media/live_source', {
        method: 'POST',
        body: fd
      });
      if (!res.ok) {
        const msg = await extractApiError(null, res, `Live source '${liveTarget}' unavailable; reverted to recorded clip.`);
        setSourceError('Live cam unavailable');
        onNotify?.('error', msg);
        await fetchSources();
        return;
      }
      setActiveSource(liveTarget);
      onNotify?.('success', `Live stream active: ${liveTarget}`);
      onSourceChanged?.();
    } catch (err: unknown) {
      const msg = errorMessage(err, `Live source '${liveTarget}' unreachable; reverted to recorded clip.`);
      setSourceError('Live cam unavailable');
      onNotify?.('error', msg);
      await fetchSources();
    } finally {
      setIsSwitchingSource(false);
    }
  };

  const handleSelectSource = async (filename: string) => {
    if (isSwitchingSource) return;
    if (filename === '__LIVE_WEBCAM__') {
      await handleSelectLiveSource('webcam:0');
      return;
    }
    if (filename === '__LIVE_RTSP__') {
      setShowRtspModal(true);
      return;
    }
    setSourceError('');
    setIsSwitchingSource(true);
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
    } finally {
      setIsSwitchingSource(false);
    }
  };

  const handleVideoUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pendingVideoFile || isUploading) return;
    const validationErr = validateUploadFile(pendingVideoFile, 'video');
    if (validationErr) {
      setSourceError('Invalid video');
      onNotify?.('error', validationErr);
      return;
    }
    setSourceError('');
    setIsUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', pendingVideoFile);
      const res = await fetch('/api/v1/media/upload', {
        method: 'POST',
        body: fd
      });
      if (res.ok) {
        let uploadedName = pendingVideoFile.name;
        try {
          const data = await res.json();
          if (data?.filename) uploadedName = String(data.filename);
        } catch (parseErr: unknown) {
          console.warn('[TopCommandBar:uploadParse]', parseErr);
        }
        await fetchSources();
        onSourceChanged?.();
        onNotify?.('success', `Uploaded ${uploadedName}`);
        setPendingVideoFile(null);
        setShowUploadModal(false);
      } else {
        throw new Error(await extractApiError(null, res, 'Video upload failed.'));
      }
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Video upload failed.');
      setSourceError('Upload failed');
      onNotify?.('error', msg);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <header className="bg-white border-b border-slate-700/60 select-none sticky top-0 z-40">
      {/* 1. Slim 3-Cluster Single-Row Top Command Bar */}
      <div className="px-3 py-1.5 flex flex-wrap xl:flex-nowrap items-center justify-between gap-x-2 gap-y-1.5 border-b border-slate-200 text-xs">
        {/* LEFT CLUSTER: Mission & Source */}
        <div className="flex items-center gap-1.5 pr-2 border-r border-slate-200/80 min-w-0 shrink">
          <div className="flex items-center gap-1.5 shrink-0">
            <div className="w-7 h-7 rounded-md bg-blue-600 text-white flex items-center justify-center font-bold shadow-xs shrink-0">
              <Shield className="w-4 h-4" />
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1">
                <span className="font-semibold text-slate-900 text-xs tracking-tight whitespace-nowrap">GarudaSense</span>
                <span
                  title={missionId}
                  className="hidden 2xl:inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono tabular-nums font-medium bg-blue-50 text-blue-700 border border-blue-200"
                >
                  <span className="max-w-[104px] truncate">{missionId}</span>
                  <CopyButton value={missionId} label="Mission ID" className="!border-blue-200" />
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1 bg-slate-50 border border-slate-200 px-1.5 py-1 rounded-md text-[11px] shrink-0">
            <Video className="w-3.5 h-3.5 text-blue-600 shrink-0" />
            {sourceError && (
              <span role="alert" title={sourceError} className="text-red-700 truncate max-w-[80px]">
                {sourceError}
              </span>
            )}
            <select
              value={activeSource}
              onChange={(e) => handleSelectSource(e.target.value)}
              disabled={isSwitchingSource || isUploading}
              aria-busy={isSwitchingSource}
              title={activeSource || 'Select media source'}
              className="bg-transparent text-[11px] text-slate-800 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded cursor-pointer w-[150px] 2xl:w-[185px] pr-1 truncate disabled:opacity-50"
            >
              {sources.map((s) => (
                <option key={s.filename} value={s.filename}>
                  {s.filename} ({s.size_mb} MiB)
                </option>
              ))}
              {activeSource.startsWith('webcam:') || activeSource.toLowerCase().startsWith('rtsp') ? (
                <option value={activeSource}>Active source: {activeSource}</option>
              ) : null}
              <option value="__LIVE_WEBCAM__">Live Cam / RTSP (Webcam 0)</option>
              <option value="__LIVE_RTSP__">Live RTSP Stream URL...</option>
            </select>
            <button
              type="button"
              onClick={() => setShowUploadModal(true)}
              disabled={isUploading || isSwitchingSource}
              aria-busy={isUploading}
              className="ml-0.5 text-blue-600 hover:text-blue-800 text-[11px] font-medium flex items-center gap-1 shrink-0 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded px-1"
              title="Upload MP4, AVI, or MOV video from disk"
            >
              {isUploading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Upload className="w-3 h-3" />}
              <span>{isUploading ? 'Uploading...' : 'Upload'}</span>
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
        <div className="flex items-center gap-1 pr-2 border-r border-slate-200/80 shrink-0 whitespace-nowrap">
          <button
            onClick={handleToggleFlowOverlay}
            disabled={isTogglingFlow}
            aria-pressed={flowOverlayEnabled}
            aria-busy={isTogglingFlow}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
              flowOverlayEnabled
                ? 'bg-cyan-50 text-cyan-800 border-cyan-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle Crowd Optical-Flow Overlay (Shortcut: F)"
          >
            <Activity className="w-3 h-3 shrink-0" />
            <span>Flow (F)</span>
          </button>

          <button
            onClick={handleToggleGeofence}
            disabled={isTogglingGeofence}
            aria-pressed={geofenceEnabled}
            aria-busy={isTogglingGeofence}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
              geofenceEnabled
                ? 'bg-red-50 text-red-700 border-red-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle Restricted-Zone Geofence (Shortcut: G)"
          >
            <Layers className="w-3 h-3 shrink-0" />
            <span>Geofence (G)</span>
          </button>

          <button
            onClick={onToggleLowBw}
            disabled={isTogglingLowBw}
            aria-busy={isTogglingLowBw}
            className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
              lowBwMode
                ? 'bg-amber-50 text-amber-800 border-amber-300'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
            title="Toggle 4G Low-Bandwidth Mode (Shortcut: L)"
          >
            {lowBwMode ? <WifiOff className="w-3 h-3 text-amber-600 shrink-0" /> : <Wifi className="w-3 h-3 text-blue-600 shrink-0" />}
            <span><span className="hidden 2xl:inline">4G </span>Low-BW (L)</span>
          </button>

          <div className="flex items-center gap-1 bg-slate-50 border border-slate-200 px-1.5 py-1 rounded-md text-[11px]">
            <select
              value={visionMode}
              onChange={(e) => handleVisionModeChange(e.target.value as 'rgb' | 'low_light_clahe' | 'thermal_lut')}
              disabled={isChangingVision}
              aria-busy={isChangingVision}
              className="bg-transparent text-[11px] text-slate-800 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded cursor-pointer disabled:opacity-50"
              title="Vision Mode (Shortcut: V)"
              aria-label="Vision Mode (Shortcut: V)"
            >
              <option value="rgb">RGB (V)</option>
              <option value="low_light_clahe">CLAHE (V)</option>
              <option value="thermal_lut">Thermal (V)</option>
            </select>
            {lowLight && (
              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300 text-[10px] font-semibold font-mono tabular-nums">
                <AlertTriangle className="w-2.5 h-2.5 text-amber-700 shrink-0" />
                <span>Low-Light</span>
              </span>
            )}
          </div>
        </div>

        {/* RIGHT CLUSTER: Telemetry & Ops */}
        <div className="flex items-center gap-1.5 shrink-0 whitespace-nowrap">
          <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-2 py-1 rounded-md text-[11px] font-mono tabular-nums text-slate-700 shrink-0">
            <span className="inline-block min-w-[60px] text-right font-mono tabular-nums text-blue-700 font-semibold">
              {fps?.toFixed(1) ?? '—'} FPS
            </span>
            <span className="text-slate-300">|</span>
            <span className={`inline-block min-w-[78px] text-right font-mono tabular-nums ${lowBwMode ? 'text-amber-700 font-semibold' : 'text-slate-800'}`}>
              {bandwidthKbps?.toFixed(1) ?? '—'} kB/s
            </span>
            <span className="text-slate-300">|</span>
            <span className="inline-block min-w-[82px] text-right font-mono tabular-nums text-slate-600">
              RAM {ringBufferCount}/450
            </span>
          </div>

          <button
            onClick={() => {
              setShowShortcutLegend(false);
              setShowMetricsModal(true);
            }}
            className="flex items-center gap-1 px-1.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
            title="Metrics & Benchmarks (Shortcut: M)"
          >
            <Activity className="w-3 h-3 text-blue-600 shrink-0" />
            <span>Metrics (M)</span>
          </button>

          {onResetDemo && (
            <button
              type="button"
              onClick={() => {
                if (isResetting) return;
                void stepResetConfirm(() => {
                  setSourceError('');
                  setGeofenceEnabled(false);
                  onGeofenceChange?.(false);
                  onResetDemo();
                });
              }}
              disabled={isResetting}
              aria-busy={isResetting}
              className={`px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors disabled:opacity-50 flex items-center gap-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
                isResetArmed
                  ? 'border-amber-400 bg-amber-50 hover:bg-amber-100 text-amber-900 font-semibold'
                  : 'border-slate-200 bg-white hover:bg-slate-50 text-slate-700'
              }`}
              title={
                isResetArmed
                  ? 'Click again within 3s to confirm demo reset'
                  : 'Reset Demo (2-click confirm · Keyboard R: instant reset)'
              }
            >
              {isResetting && <Loader2 className="w-3 h-3 animate-spin shrink-0" />}
              <span>
                {isResetting ? 'Resetting...' : isResetArmed ? 'Confirm Reset?' : 'Reset (R)'}
              </span>
            </button>
          )}

          {onToggleSound && (
            <button
              type="button"
              onClick={onToggleSound}
              aria-pressed={soundEnabled}
              aria-label={soundEnabled ? 'Mute tactical alert chimes' : 'Enable tactical alert chimes'}
              title={soundEnabled ? 'Audio Cues: ON (Click to mute)' : 'Audio Cues: MUTED (Click to enable)'}
              className={`flex items-center gap-1 px-1.5 py-1 rounded-md border text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
                soundEnabled
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-300 hover:bg-emerald-100'
                  : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {soundEnabled ? (
                <Volume2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              ) : (
                <VolumeX className="w-3.5 h-3.5 text-slate-500 shrink-0" />
              )}
              <span className="hidden 2xl:inline">{soundEnabled ? 'Audio On' : 'Muted'}</span>
            </button>
          )}

          <div className="relative">
              <button
                onClick={() => setShowShortcutLegend(prev => !prev)}
                aria-label="Keyboard shortcuts legend"
                aria-expanded={showShortcutLegend}
                className="px-2 py-1 rounded-md border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-mono font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                title="Shortcuts: F (Flow) · G (Geofence) · L (Low-BW) · V (Vision) · R (Reset) · M (Metrics) · ? (Help)"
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
                  <div><kbd className="font-mono font-semibold">R</kbd> — Instant Reset Demo (Toolbar: 3s confirm)</div>
                  <div><kbd className="font-mono font-semibold">M</kbd> — Metrics Modal</div>
                  <div><kbd className="font-mono font-semibold">?</kbd> — Toggle Shortcuts Legend</div>
                  <div><kbd className="font-mono font-semibold">Esc</kbd> — Close Open Modal / Menu</div>
                </div>
              )}
          </div>

          <button
            onClick={onOpenSealModal}
            disabled={isSealing}
            aria-busy={isSealing}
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
      {showRtspModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Connect Live RTSP Drone Stream"
          className="fixed inset-0 bg-slate-900/50 backdrop-blur-[1px] z-50 flex items-center justify-center p-4"
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const trimmed = rtspUrlInput.trim();
              if (!trimmed || isSwitchingSource) return;
              setShowRtspModal(false);
              await handleSelectLiveSource(trimmed);
            }}
            className="bg-white border border-slate-200 rounded-lg shadow-xl max-w-md w-full p-5 space-y-4 text-xs"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Video className="w-4 h-4 text-blue-600" />
                <h3 className="text-sm font-bold text-slate-900">Connect Live RTSP Stream</h3>
              </div>
              <button
                type="button"
                disabled={isSwitchingSource}
                onClick={() => setShowRtspModal(false)}
                aria-label="Close RTSP dialog"
                className="p-1 rounded text-slate-500 hover:text-slate-900 hover:bg-slate-100 disabled:opacity-50"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="rtsp-url-input" className="block font-medium text-slate-700">
                RTSP Stream URL
              </label>
              <input
                id="rtsp-url-input"
                type="text"
                required
                value={rtspUrlInput}
                onChange={(e) => setRtspUrlInput(e.target.value)}
                placeholder="rtsp://192.168.1.50:8554/drone"
                className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 font-mono text-xs focus:outline-none focus:border-blue-600"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                disabled={isSwitchingSource}
                onClick={() => setShowRtspModal(false)}
                className="px-3.5 py-1.5 rounded-md border border-slate-300 text-slate-700 hover:bg-slate-50 font-medium disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!rtspUrlInput.trim() || isSwitchingSource}
                aria-busy={isSwitchingSource}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 text-white font-semibold shadow-xs transition-colors disabled:opacity-40"
              >
                {isSwitchingSource && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Connect Stream</span>
              </button>
            </div>
          </form>
        </div>
      )}

      {showUploadModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Upload Custom Aerial Video"
          className="fixed inset-0 bg-slate-900/50 backdrop-blur-[1px] z-50 flex items-center justify-center p-4"
        >
          <form
            onSubmit={handleVideoUploadSubmit}
            className="bg-white border border-slate-200 rounded-lg shadow-xl max-w-md w-full p-5 space-y-4 text-xs"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Upload className="w-4 h-4 text-blue-600" />
                <h3 className="text-sm font-bold text-slate-900">Upload Aerial Video Feed</h3>
              </div>
              <button
                type="button"
                disabled={isUploading}
                onClick={() => setShowUploadModal(false)}
                aria-label="Close upload dialog"
                className="p-1 rounded text-slate-500 hover:text-slate-900 hover:bg-slate-100 disabled:opacity-50"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <FileDropzone
              kind="video"
              accept=".mp4,.avi,.mov,video/mp4,video/x-msvideo,video/quicktime"
              file={pendingVideoFile}
              onFileSelect={setPendingVideoFile}
              onValidationError={(msg) => onNotify?.('error', msg)}
              label="Drag & drop MP4, AVI, or MOV video, or click to browse"
              hint=".mp4, .avi, .mov · Max 200 MB (> 0 bytes)"
              disabled={isUploading}
            />

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                disabled={isUploading}
                onClick={() => setShowUploadModal(false)}
                className="px-3.5 py-1.5 rounded-md border border-slate-300 text-slate-700 hover:bg-slate-50 font-medium disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!pendingVideoFile || isUploading}
                aria-busy={isUploading}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 text-white font-semibold shadow-xs transition-colors disabled:opacity-40"
              >
                {isUploading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>{isUploading ? 'Uploading & Activating...' : 'Upload & Activate Feed'}</span>
              </button>
            </div>
          </form>
        </div>
      )}

      {showMetricsModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="GarudaSense Live Bandwidth and VisDrone Benchmark Metrics">
          <div className="bg-white border border-slate-200 rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-5 text-xs text-slate-800 space-y-4">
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
                <div className="text-base font-semibold font-mono tabular-nums text-slate-900 mt-0.5 min-w-[92px]">
                  {bandwidthKbps !== null ? `${bandwidthKbps.toFixed(1)} kB/s` : '—'}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {lowBwMode ? '4G Telemetry-Only Active' : 'Full JPEG + Telemetry'}
                </div>
              </div>
              <div className="p-3 rounded border border-slate-200 bg-slate-50">
                <div className="text-[11px] text-slate-500">Received video</div>
                <div className="text-base font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
                  {fps !== null ? `${fps.toFixed(1)} FPS` : '—'}
                </div>
              </div>
              <div className="p-3 rounded border border-slate-200 bg-slate-50">
                <div className="text-[11px] text-slate-500">Buffered frames</div>
                <div className="text-base font-semibold font-mono tabular-nums text-slate-900 mt-0.5">{ringBufferCount}</div>
              </div>
            </div>

            <div>
              <div className="font-semibold text-slate-900 mb-1.5">
                Recorded VisDrone replay benchmark · 11 clips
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
                  <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                    {benchmark.map(scene => (
                      <tr key={scene.id}>
                        <td className="py-1.5 px-2.5 font-sans" title={scene.id}>{scene.name}</td>
                        <td className="py-1.5 px-2.5 text-right">{(100 * scene.precision).toFixed(2)}%</td>
                        <td className="py-1.5 px-2.5 text-right">{(100 * scene.recall).toFixed(2)}%</td>
                        <td className="py-1.5 px-2.5 text-right">{scene.fps.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-[11px] text-slate-600">
                Replay recovery release, 2,887 labeled frames at IoU ≥ 0.50. CPU replay excludes network and JPEG encoding.
                The 4K result has one valid timing pair. Repeat runs gave inconsistent detections.
              </p>
            </div>
          </div>
        </div>
      )}
    </header>
  );
};
