import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  LiveTelemetryFrame,
  HitlAlert,
  SealedCertificate,
  WatchlistTarget
} from './types';
import { TopCommandBar } from './components/TopCommandBar';
import { LiveAerialFeed } from './components/LiveAerialFeed';
import { GeospatialMap } from './components/GeospatialMap';
import { ForensicsDrawer } from './components/ForensicsDrawer';
import { IncidentReviewView } from './components/IncidentReviewView';
import { EvidenceVaultView } from './components/EvidenceVaultView';
import { WatchlistDirectoryView } from './components/WatchlistDirectoryView';
import { TamperVerificationModal } from './components/TamperVerificationModal';
import { ErrorBoundary } from './components/ErrorBoundary';
import { ToastContainer, type ToastItem, type ToastTone } from './components/ToastContainer';
import { extractApiError, errorMessage } from './utils/apiError';
import { formatIstTime } from './utils/timeFormat';
import { Lock, Wifi, WifiOff, Loader2 } from 'lucide-react';

export const App: React.FC = () => {
  const missionId = 'M-HYD-2026-01';
  const [activeTab, setActiveTab] = useState<'operations' | 'alerts' | 'vault' | 'watchlist'>('operations');

  const [currentFrame, setCurrentFrame] = useState<LiveTelemetryFrame | null>(null);
  const [densityHistory, setDensityHistory] = useState<Array<{ time: string; density: number; turbulence: number }>>([]);
  const [fps, setFps] = useState<number | null>(null);
  const [bandwidthKbps, setBandwidthKbps] = useState<number | null>(null);
  const [payloadBytes, setPayloadBytes] = useState<number | null>(null);
  const [lowBwMode, setLowBwMode] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [connectionError, setConnectionError] = useState<string | null>(null);

  const [alerts, setAlerts] = useState<HitlAlert[]>([]);
  const [sealedEvidence, setSealedEvidence] = useState<SealedCertificate | null>(null);
  const [isSealing, setIsSealing] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [wsSessionKey, setWsSessionKey] = useState(0);
  const [isTamperModalOpen, setIsTamperModalOpen] = useState(false);
  const [watchlist, setWatchlist] = useState<WatchlistTarget[]>([]);
  const [ringBufferCount, setRingBufferCount] = useState(0);
  const [geofenceActive, setGeofenceActive] = useState(false);
  const [visionMode, setVisionMode] = useState<'rgb' | 'low_light_clahe' | 'thermal_lut'>('rgb');
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastTimersRef = useRef<Set<ReturnType<typeof setTimeout>>>(new Set());
  const sealInFlightRef = useRef(false);
  const resetInFlightRef = useRef(false);

  const dismissToast = useCallback((id: string) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  }, []);

  const addToast = useCallback((type: ToastTone, message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts(prev => [...prev.slice(-2), { id, type, message }]);
    const timer = setTimeout(() => {
      toastTimersRef.current.delete(timer);
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 4000);
    toastTimersRef.current.add(timer);
  }, []);

  useEffect(() => {
    const timers = toastTimersRef.current;
    return () => {
      timers.forEach(t => clearTimeout(t));
      timers.clear();
    };
  }, []);

  const wsRef = useRef<WebSocket | null>(null);
  // 1. Fetch initial state
  const loadInitialData = useCallback(async () => {
    try {
      const [wRes, aRes, eRes] = await Promise.all([
        fetch(`/api/v1/missions/${missionId}/watchlist`),
        fetch(`/api/v1/missions/${missionId}/alerts`),
        fetch(`/api/v1/evidence/list`)
      ]);

      if (wRes.ok) {
        const wData = await wRes.json();
        setWatchlist(wData);
      }
      if (aRes.ok) {
        const aData = await aRes.json();
        setAlerts(aData);
      }
      if (eRes.ok) {
        const eData = await eRes.json();
        if (Array.isArray(eData) && eData.length > 0) {
          setSealedEvidence(eData[eData.length - 1]);
        }
      }
    } catch (err: unknown) {
      console.warn('[InitialLoad] Notice:', err);
    }
  }, [missionId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch(`/api/v1/missions/${missionId}/watchlist`),
      fetch(`/api/v1/missions/${missionId}/alerts`),
      fetch(`/api/v1/evidence/list`)
    ])
      .then(async ([wRes, aRes, eRes]) => {
        if (!active) return;
        if (wRes.ok) setWatchlist(await wRes.json());
        if (aRes.ok) setAlerts(await aRes.json());
        if (eRes.ok) {
          const eData = await eRes.json();
          if (Array.isArray(eData) && eData.length > 0) {
            setSealedEvidence(eData[eData.length - 1]);
          }
        }
      })
      .catch((err: unknown) => {
        console.warn('[InitialLoad] Notice:', err);
      });
    return () => {
      active = false;
    };
  }, [missionId]);

  // 2. Setup WebSocket Live Stream
  useEffect(() => {
    let stopped = false;
    let reconnectTimeout: ReturnType<typeof setTimeout> | undefined;
    let meter: ReturnType<typeof setInterval> | undefined;
    let backoffMs = 500;
    const encoder = new TextEncoder();

    const closeSocket = (sock: WebSocket | null) => {
      if (!sock) return;
      sock.onopen = null;
      sock.onmessage = null;
      sock.onclose = null;
      sock.onerror = null;
      if (sock.readyState === WebSocket.OPEN || sock.readyState === WebSocket.CONNECTING) {
        try {
          sock.close(1000, 'cleanup');
        } catch (closeErr: unknown) {
          console.warn('[WebSocket:close]', closeErr);
        }
      }
    };

    let latestHiddenFrame: LiveTelemetryFrame | null = null;
    let latestHiddenBytes: number | null = null;
    let lastSourceVideo: string | undefined;

    const applyFramePacket = (data: LiveTelemetryFrame, size: number | null) => {
      if (size !== null) setPayloadBytes(size);
      setCurrentFrame(data);
      setLowBwMode(Boolean(data.low_bw_mode));
      setRingBufferCount(data.vault_status?.ring_buffer_count ?? 0);
      const nextDensity = data.crowd?.density_ppm2;
      if (lastSourceVideo !== data.source_video) {
        lastSourceVideo = data.source_video;
        setDensityHistory(
          Number.isFinite(nextDensity) && nextDensity !== null
            ? [{
                time: formatIstTime(data.timestamp_utc || new Date()),
                density: nextDensity,
                turbulence: data.crowd.flow_angular_turbulence ?? 0,
              }]
            : []
        );
      } else if (Number.isFinite(nextDensity) && nextDensity !== null) {
        setDensityHistory(prev => [
          ...prev,
          {
            time: formatIstTime(data.timestamp_utc || new Date()),
            density: nextDensity,
            turbulence: data.crowd.flow_angular_turbulence ?? 0,
          },
        ].slice(-60));
      }
    };

    const onVisibilityChange = () => {
      if (stopped || document.hidden) return;
      if (latestHiddenFrame !== null) {
        const frameToRender = latestHiddenFrame;
        const sizeToRender = latestHiddenBytes;
        latestHiddenFrame = null;
        latestHiddenBytes = null;
        applyFramePacket(frameToRender, sizeToRender);
      }
    };
    document.addEventListener('visibilitychange', onVisibilityChange);

    const connectWebSocket = () => {
      if (stopped) return;
      reconnectTimeout = undefined;
      closeSocket(wsRef.current);
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
      const ws = new WebSocket(`${protocol}//${location.host}/ws/v1/missions/${missionId}/live`);
      wsRef.current = ws;
      let bytes = 0;
      let frames = 0;
      let start = performance.now();
      let failure = '';
      ws.onopen = () => {
        if (stopped || wsRef.current !== ws) {
          closeSocket(ws);
          return;
        }
        backoffMs = 500;
        start = performance.now();
        setIsConnected(true);
        setConnectionError(null);
        if (meter !== undefined) clearInterval(meter);
        meter = setInterval(() => {
          if (document.hidden) {
            frames = 0;
            bytes = 0;
            start = performance.now();
            return;
          }
          const now = performance.now();
          const elapsed = Math.max(1, now - start);
          setBandwidthKbps(bytes / elapsed);
          setFps(frames * 1000 / elapsed);
          frames = 0;
          bytes = 0;
          start = now;
        }, 1000);
      };
      ws.onmessage = ({ data: raw }) => {
        if (stopped || wsRef.current !== ws || typeof raw !== 'string') return;
        const size = encoder.encode(raw).byteLength;
        bytes += size;
        try {
          const data = JSON.parse(raw);
          if (data.error) {
            failure = String(data.error);
            setConnectionError(failure);
            setCurrentFrame(null);
            return;
          }
          if (typeof data.frame_seq !== 'number') return;
          frames++;
          if (document.hidden) {
            // Buffer only the latest frame in background tab; resume on visibilitychange
            latestHiddenFrame = data as LiveTelemetryFrame;
            latestHiddenBytes = size;
            return;
          }
          applyFramePacket(data as LiveTelemetryFrame, size);
        } catch (parseErr: unknown) {
          console.warn('[WebSocket:onmessage]', parseErr);
          setConnectionError('Could not decode a stream message.');
        }
      };
      ws.onerror = () => {
        if (stopped || wsRef.current !== ws) return;
        failure = failure || 'WebSocket connection interrupted.';
      };
      ws.onclose = () => {
        if (stopped || wsRef.current !== ws) return;
        if (meter !== undefined) {
          clearInterval(meter);
          meter = undefined;
        }
        setIsConnected(false);
        setCurrentFrame(null);
        setPayloadBytes(null);
        setBandwidthKbps(null);
        setFps(null);
        setDensityHistory([]);
        latestHiddenFrame = null;
        latestHiddenBytes = null;
        setConnectionError(failure || 'Reconnecting...');
        reconnectTimeout = setTimeout(connectWebSocket, backoffMs);
        backoffMs = Math.min(4000, backoffMs * 2);
      };
    };
    connectWebSocket();
    return () => {
      stopped = true;
      document.removeEventListener('visibilitychange', onVisibilityChange);
      if (meter !== undefined) clearInterval(meter);
      if (reconnectTimeout !== undefined) clearTimeout(reconnectTimeout);
      latestHiddenFrame = null;
      latestHiddenBytes = null;
      closeSocket(wsRef.current);
      wsRef.current = null;
    };
  }, [missionId, wsSessionKey]);

  // Toggle Low-BW Mode
  const handleToggleLowBw = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/demo/toggle_congestion', { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Bandwidth mode change failed.'));
      }
      const data = await res.json();
      setLowBwMode(Boolean(data.low_bw_mode));
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'Bandwidth mode change failed.'));
    }
  }, [addToast]);

  // Seal Incident Evidence
  const handleSealBuffer = useCallback(async () => {
    if (sealInFlightRef.current || isSealing) return;
    sealInFlightRef.current = true;
    setIsSealing(true);
    const evId = `EV-${new Date().getFullYear()}-HYD-${crypto.randomUUID()}`;
    try {
      const res = await fetch(`/api/v1/evidence/seal/${missionId}/${evId}`, { method: 'POST' });
      if (res.ok) {
        const cert = await res.json();
        setSealedEvidence(cert);
        setActiveTab('vault');
        addToast('success', `Sealed ${cert.total_frames_sealed} frames (${cert.evidence_id})`);
      } else {
        throw new Error(await extractApiError(res, 'Could not seal the buffer.'));
      }
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'Could not seal the buffer.'));
    } finally {
      sealInFlightRef.current = false;
      setIsSealing(false);
    }
  }, [isSealing, missionId, addToast]);

  // Take Alert Action
  const handleTakeAlertAction = useCallback(async (alertId: string, action: 'CONFIRM' | 'DISMISS', notes: string) => {
    try {
      const res = await fetch(`/api/v1/missions/${missionId}/alerts/${alertId}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, officer_notes: notes })
      });
      if (res.ok) {
        const data = await res.json();
        setAlerts(prev => prev.map(a => a.alert_id === alertId ? data.alert : a));
        addToast('success', `Alert ${alertId} marked ${data.alert.status.replace('_', ' ').toLowerCase()}`);
      } else {
        throw new Error(await extractApiError(res, 'Alert update failed.'));
      }
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'Alert update failed.'));
    }
  }, [missionId, addToast]);

  // Add Watchlist Target
  const handleAddWatchlistTarget = useCallback(async (formData: FormData) => {
    try {
      const res = await fetch(`/api/v1/missions/${missionId}/watchlist`, {
        method: 'POST',
        body: formData
      });
      if (res.ok) {
        const data = await res.json();
        setWatchlist(prev => {
          const filtered = prev.filter(item => item.target_id !== data.target.target_id);
          return [...filtered, data.target];
        });
        addToast('success', `Registered lookout target ${data.target.target_id}`);
      } else {
        throw new Error(await extractApiError(res, 'Could not register this entry.'));
      }
    } catch (e: unknown) {
      const msg = errorMessage(e, 'Could not register this entry.');
      addToast('error', msg);
      throw new Error(msg);
    }
  }, [missionId, addToast]);

  // Cross-Drone Re-ID Handover
  const handleHandoverToUav2 = useCallback(async (trackId: string) => {
    try {
      const res = await fetch(`/api/v1/missions/${missionId}/handover`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          from_drone_id: 'UAV-01',
          to_drone_id: 'UAV-02',
          target_video: 'VisDrone-val-uav0000339_00001_v.avi',
          track_id: trackId
        })
      });
      if (res.ok) {
        await loadInitialData();
        addToast('success', `Handover to UAV-02 active for ${trackId}`);
      } else {
        throw new Error(await extractApiError(res, 'Drone handover failed.'));
      }
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'Drone handover failed.'));
    }
  }, [missionId, loadInitialData, addToast]);

  // Reset active frame preview cleanly while switching source clips
  const handleSourceChanged = useCallback(async () => {
    setCurrentFrame(null);
    setDensityHistory([]);
    await loadInitialData();
  }, [loadInitialData]);

  // 1-Click Jury Demo Reset
  const handleResetDemo = useCallback(async () => {
    if (resetInFlightRef.current || isResetting) return;
    resetInFlightRef.current = true;
    setIsResetting(true);
    try {
      const res = await fetch('/api/v1/demo/reset', { method: 'POST' });
      if (res.ok) {
        setAlerts([]);
        setWatchlist([]);
        setSealedEvidence(null);
        setDensityHistory([]);
        setCurrentFrame(null);
        setLowBwMode(false);
        setGeofenceActive(false);
        setRingBufferCount(0);
        setFps(null);
        setBandwidthKbps(null);
        setPayloadBytes(null);
        setConnectionError(null);
        setWsSessionKey(k => k + 1);
        await loadInitialData();
        addToast('success', 'Demo state reset cleanly to frame 0');
      } else {
        throw new Error(await extractApiError(res, 'Demo reset failed.'));
      }
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'Demo reset failed.'));
    } finally {
      resetInFlightRef.current = false;
      setIsResetting(false);
    }
  }, [isResetting, loadInitialData, addToast]);

  // DPDP Purge Unsealed PII
  const handlePurgeUnsealed = useCallback(async () => {
    try {
      const res = await fetch(`/api/v1/missions/${missionId}/purge_unsealed`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setRingBufferCount(0);
        await loadInitialData();
        addToast('warning', `DPDP purge complete: ${data.purged_ring_buffer_frames} frames & ${data.purged_unconfirmed_alerts} unconfirmed alerts wiped`);
      } else {
        throw new Error(await extractApiError(res, 'DPDP purge failed.'));
      }
    } catch (e: unknown) {
      addToast('error', errorMessage(e, 'DPDP purge failed.'));
    }
  }, [missionId, loadInitialData, addToast]);

  const pendingAlertsCount = alerts.filter(a => a.status === 'PENDING_CONFIRMATION').length;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col font-sans">
      {/* 1. Top Command Navigation Bar */}
      <TopCommandBar
        missionId={missionId}
        fps={fps}
        bandwidthKbps={bandwidthKbps}
        ringBufferCount={ringBufferCount}
        lowBwMode={lowBwMode}
        isSealing={isSealing}
        isResetting={isResetting}
        onToggleLowBw={handleToggleLowBw}
        onOpenSealModal={handleSealBuffer}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        pendingAlertsCount={pendingAlertsCount}
        onSourceChanged={handleSourceChanged}
        onResetDemo={handleResetDemo}
        onNotify={addToast}
        onGeofenceChange={setGeofenceActive}
        onVisionModeChange={setVisionMode}
        lowLight={Boolean(currentFrame?.crowd?.low_light)}
        gpsAnomaly={currentFrame?.telemetry_status === 'GPS_ANOMALY_HOLD'}
      />

      {/* Disconnection Banner */}
      {connectionError && (
        <div className="bg-amber-50 border-b border-amber-200 px-5 py-2 text-xs text-amber-900 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <WifiOff className="w-4 h-4 text-amber-700" />
            <span>{connectionError}</span>
          </div>

        </div>
      )}

      {/* 2. Main Page View Container */}
      <main className="flex-1 p-5 max-w-[1600px] w-full mx-auto">
        {/* VIEW 1: 50/50 Live Surveillance & MapLibre GIS Radar */}
        {activeTab === 'operations' && (
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 items-stretch">
              {/* Left Column (50%): Live Privacy-Filtered Aerial Optical Feed */}
              <div className="flex flex-col gap-3 min-w-0 h-full">
                <ErrorBoundary panelName="Live Aerial Feed">
                  <LiveAerialFeed
                    currentFrame={currentFrame}
                    densityHistory={densityHistory}
                    fps={fps}
                    geofenceActive={geofenceActive}
                    visionMode={visionMode}
                  />
                </ErrorBoundary>
              </div>

              {/* Right Column (50%): Real MapLibre GL Tactical GIS Map */}
              <div className="flex flex-col min-h-[420px] min-w-0 h-full">
                <ErrorBoundary panelName="Geospatial Radar">
                  <GeospatialMap currentFrame={currentFrame} />
                </ErrorBoundary>
              </div>
            </div>

            {/* Bottom: Structured Tabbed Command Dock */}
            <div className="rounded-[var(--radius-card)] overflow-hidden border border-slate-700/60 bg-white shadow-xs">
              <ErrorBoundary panelName="Forensics & HITL Dock">
                <ForensicsDrawer
                  alerts={alerts}
                  onTakeAction={handleTakeAlertAction}
                  sealedEvidence={sealedEvidence}
                  onSealBuffer={handleSealBuffer}
                  isSealing={isSealing}
                  onOpenTamperModal={() => setIsTamperModalOpen(true)}
                  watchlist={watchlist}
                  onAddTarget={handleAddWatchlistTarget}
                  onHandoverTarget={handleHandoverToUav2}
                  onPurgeUnsealed={handlePurgeUnsealed}
                  onNotify={addToast}
                  ringBufferCount={ringBufferCount}
                />
              </ErrorBoundary>
            </div>
          </div>
        )}

        {/* VIEW 2: Incident Review & Suspect Verification */}
        {activeTab === 'alerts' && (
          <ErrorBoundary panelName="Incident Review">
            <IncidentReviewView
              alerts={alerts}
              onTakeAction={handleTakeAlertAction}
            />
          </ErrorBoundary>
        )}

        {/* VIEW 3: BSA-63 Evidence Vault & Tamper Audit */}
        {activeTab === 'vault' && (
          <ErrorBoundary panelName="Evidence Vault">
            <EvidenceVaultView
              sealedEvidence={sealedEvidence}
              onSealBuffer={handleSealBuffer}
              isSealing={isSealing}
              ringBufferCount={ringBufferCount}
              onNotify={addToast}
            />
          </ErrorBoundary>
        )}

        {/* VIEW 4: Lookout Watchlist Directory */}
        {activeTab === 'watchlist' && (
          <ErrorBoundary panelName="Lookout Watchlist">
            <WatchlistDirectoryView
              watchlist={watchlist}
              onAddTarget={handleAddWatchlistTarget}
            />
          </ErrorBoundary>
        )}
      </main>

      {/* 3. Global Bottom Flight Telemetry & Sealing Status Strip */}
      <footer className="bg-white border-t border-slate-700/60 px-5 py-2 text-xs flex flex-wrap items-center justify-between gap-3 text-slate-600 select-none">
        <div className="flex items-center gap-3 min-w-0">
          <div className={`inline-flex items-center gap-1.5 font-medium shrink-0 px-2 py-0.5 rounded border ${
            isConnected
              ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
              : 'bg-amber-50 text-amber-900 border-amber-200'
          }`}>
            {isConnected ? (
              <Wifi className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            ) : (
              <WifiOff className="w-3.5 h-3.5 text-amber-600 animate-pulse shrink-0" />
            )}
            <span>{isConnected ? 'Video replay connection · Live' : 'Video replay connection · Reconnecting'}</span>
          </div>
          <span className="text-slate-300">|</span>
          <div className="font-mono tabular-nums text-[11px] text-slate-600 flex flex-wrap items-center gap-2">
            <span>
              Frame:{' '}
              <strong className="inline-block min-w-[44px] text-slate-900 font-mono tabular-nums">
                #{currentFrame?.frame_seq ?? '---'}
              </strong>
            </span>
            <span>·</span>
            <span>
              Alt:{' '}
              <strong className="inline-block min-w-[46px] text-right text-slate-800 font-mono tabular-nums">
                {currentFrame?.drone?.alt_m?.toFixed(1) ?? '—'}m
              </strong>
            </span>
            <span>·</span>
            <span>
              Pitch:{' '}
              <strong className="inline-block min-w-[46px] text-right text-slate-800 font-mono tabular-nums">
                {currentFrame?.drone?.pitch_deg?.toFixed(1) ?? '—'}°
              </strong>
            </span>
            <span>·</span>
            <span>
              Hdg:{' '}
              <strong className="inline-block min-w-[36px] text-right text-slate-800 font-mono tabular-nums">
                {currentFrame?.drone?.yaw_deg?.toFixed(0) ?? '—'}°
              </strong>
            </span>
            <span>·</span>
            <span>
              GPS:{' '}
              <strong className="inline-block min-w-[168px] text-slate-800 font-mono tabular-nums">
                {currentFrame?.drone?.lat?.toFixed(5) ?? '—'}° N, {currentFrame?.drone?.lon?.toFixed(5) ?? '—'}° E
              </strong>
            </span>
            <span>·</span>
            <span>
              Rate:{' '}
              <strong className="inline-block min-w-[60px] text-right text-slate-900 font-mono tabular-nums">
                {fps?.toFixed(1) ?? '—'} FPS
              </strong>
            </span>
            <span>·</span>
            <span>
              Packet:{' '}
              <strong className="inline-block min-w-[54px] text-right text-slate-900 font-mono tabular-nums">
                {payloadBytes === null ? '—' : (payloadBytes / 1000).toFixed(1)} kB
              </strong>
            </span>
          </div>
        </div>

        <div className="flex items-center gap-4 shrink-0">
          <div className="text-[11px] font-mono tabular-nums text-slate-600">
            Volatile Ring Buffer:{' '}
            <strong className="inline-block min-w-[92px] text-right text-blue-700 font-mono tabular-nums">
              {ringBufferCount} / 450 frames
            </strong>
          </div>
          <button
            onClick={handleSealBuffer}
            disabled={isSealing}
            aria-busy={isSealing}
            className="flex items-center gap-1 px-3 py-1 rounded bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs shadow-xs transition-colors disabled:opacity-50"
          >
            {isSealing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
            <span>{isSealing ? 'Sealing...' : 'Seal buffer'}</span>
          </button>
        </div>
      </footer>

      {/* 4. Judicial Tamper Verification Modal */}
      <TamperVerificationModal
        isOpen={isTamperModalOpen}
        onClose={() => setIsTamperModalOpen(false)}
        sealedEvidence={sealedEvidence}
        onNotify={addToast}
      />

      {/* 5. Non-blocking Toast Notification Queue (max 3 visible, auto-dismiss in 4s) */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
};

export default App;
