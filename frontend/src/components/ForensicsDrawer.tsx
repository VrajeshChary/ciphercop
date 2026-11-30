import React, { useEffect, useState } from 'react';
import {
  HitlAlert,
  SealedCertificate,
  WatchlistTarget
} from '../types';
import { extractApiError, errorMessage } from '../utils/apiError';
import { formatIstDateTime, formatIstTime, formatUtcIso } from '../utils/timeFormat';
import {
  AlertTriangle,
  CheckCircle,
  XCircle,
  Lock,
  Download,
  UserPlus,
  ChevronUp,
  ChevronDown,
  FileCheck,
  ShieldCheck,
  Loader2
} from 'lucide-react';
import { CopyButton, CopyableHash } from './CopyButton';
import { FileDropzone } from './FileDropzone';
import { validateUploadFile } from '../utils/fileValidation';
import { useArmedConfirm } from '../utils/useArmedConfirm';

interface Props {
  alerts: HitlAlert[];
  onTakeAction: (alertId: string, action: 'CONFIRM' | 'DISMISS', notes: string) => Promise<void> | void;
  sealedEvidence: SealedCertificate | null;
  onSealBuffer: () => void;
  isSealing: boolean;
  onOpenTamperModal: () => void;
  watchlist: WatchlistTarget[];
  onAddTarget: (formData: FormData) => Promise<void>;
  onHandoverTarget?: (trackId: string) => Promise<void>;
  onPurgeUnsealed?: () => Promise<void>;
  onNotify?: (type: 'success' | 'warning' | 'error', message: string) => void;
  ringBufferCount: number;
}

export const ForensicsDrawer: React.FC<Props> = ({
  alerts,
  onTakeAction,
  sealedEvidence,
  onSealBuffer,
  isSealing,
  onOpenTamperModal,
  watchlist,
  onAddTarget,
  onHandoverTarget,
  onPurgeUnsealed,
  onNotify,
  ringBufferCount
}) => {
  const [isOpen, setIsOpen] = useState(true);
  const [activeTab, setActiveTab] = useState<'alerts' | 'vault' | 'watchlist'>('alerts');
  const [actionNotes, setActionNotes] = useState<{ [key: string]: string }>({});
  const [capDispatches, setCapDispatches] = useState<{
    [key: string]: { cap_json: any; xml_download_url: string; assigned_unit?: string; distance_m?: number; eta_sec?: number };
  }>({});
  const [dispatchingId, setDispatchingId] = useState<string | null>(null);
  const [actingAlertId, setActingAlertId] = useState<string | null>(null);
  const [handoverId, setHandoverId] = useState<string | null>(null);
  const [isPurging, setIsPurging] = useState(false);
  const [isExportingAar, setIsExportingAar] = useState(false);
  const [isRegistering, setIsRegistering] = useState(false);
  const [dispatchErrors, setDispatchErrors] = useState<Record<string, string>>({});
  const [selectedAgencies, setSelectedAgencies] = useState<{ [key: string]: string[] }>({});

  const MAOC_AGENCIES = [
    { id: 'IPCC_STATE_POLICE', label: 'Police' },
    { id: 'TRAFFIC_POLICE', label: 'Traffic' },
    { id: 'MEDICAL_EMS', label: 'Medical' },
    { id: 'FIRE_SERVICES', label: 'Fire' },
    { id: 'HYDRAA_DISASTER', label: 'HYDRAA' },
  ] as const;

  const getAgenciesForAlert = (alert: HitlAlert): string[] => {
    if (selectedAgencies[alert.alert_id]) {
      return selectedAgencies[alert.alert_id];
    }
    return alert.type === 'RED_CRUSH_WARNING'
      ? ['IPCC_STATE_POLICE', 'MEDICAL_EMS', 'TRAFFIC_POLICE']
      : ['IPCC_STATE_POLICE'];
  };

  const toggleAgency = (alert: HitlAlert, agencyId: string) => {
    const current = getAgenciesForAlert(alert);
    const exists = current.includes(agencyId);
    const next = exists ? current.filter((a) => a !== agencyId) : [...current, agencyId];
    setSelectedAgencies((prev) => ({
      ...prev,
      [alert.alert_id]: next.length > 0 ? next : ['IPCC_STATE_POLICE'],
    }));
  };

  const handleAlertActionClick = async (alertId: string, action: 'CONFIRM' | 'DISMISS') => {
    if (actingAlertId === alertId) return;
    setActingAlertId(alertId);
    try {
      await onTakeAction(alertId, action, actionNotes[alertId] || '');
    } finally {
      setActingAlertId(null);
    }
  };

  const handleDispatchCap = async (alert: HitlAlert) => {
    const alertId = alert.alert_id;
    if (dispatchingId === alertId) return;
    setDispatchErrors(prev => {
      const next = { ...prev };
      delete next[alertId];
      return next;
    });
    setDispatchingId(alertId);
    try {
      const agencies = getAgenciesForAlert(alert);
      const res = await fetch(`/api/v1/alerts/${alertId}/dispatch_cap`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agencies }),
      });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'CAP dispatch failed'));
      }
      const data = await res.json();
      setCapDispatches(prev => ({
        ...prev,
        [alertId]: {
          cap_json: data.cap_json,
          xml_download_url: data.xml_download_url,
          assigned_unit: data.assigned_unit,
          distance_m: data.distance_m,
          eta_sec: data.eta_sec
        }
      }));
      onNotify?.('success', `Dispatched ${data.assigned_unit} (ETA ${data.eta_sec}s) · MAOC: ${(data.maoc_agencies || agencies).join(', ')}`);
    } catch (e: unknown) {
      const msg = errorMessage(e, 'CAP dispatch failed');
      setDispatchErrors(prev => ({ ...prev, [alertId]: msg }));
      onNotify?.('error', msg);
    } finally {
      setDispatchingId(null);
    }
  };

  const handleHandoverClick = async (targetId: string) => {
    if (!onHandoverTarget || handoverId === targetId) return;
    setHandoverId(targetId);
    try {
      await onHandoverTarget(targetId);
    } finally {
      setHandoverId(null);
    }
  };

  const { armed: isPurgeArmed, handleStep: stepPurgeConfirm } = useArmedConfirm(3000);

  const handlePurgeClick = async () => {
    if (!onPurgeUnsealed || isPurging) return;
    await stepPurgeConfirm(async () => {
      setIsPurging(true);
      try {
        await onPurgeUnsealed();
      } finally {
        setIsPurging(false);
      }
    });
  };

  const handleExportAar = async () => {
    if (isExportingAar) return;
    setIsExportingAar(true);
    try {
      const res = await fetch('/api/v1/missions/M-HYD-2026-01/aar.pdf');
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'AAR export failed'));
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      try {
        const a = document.createElement('a');
        a.href = url;
        a.download = 'Mission_AAR_M-HYD-2026-01.pdf';
        a.click();
      } finally {
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
      onNotify?.('success', 'Mission AAR (.pdf) exported');
    } catch (e: unknown) {
      onNotify?.('error', errorMessage(e, 'AAR export failed'));
    } finally {
      setIsExportingAar(false);
    }
  };

  // New target modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [targetId, setTargetId] = useState('');
  const [targetName, setTargetName] = useState('');
  const [upperColor, setUpperColor] = useState('');
  const [lowerColor, setLowerColor] = useState('');
  const [bagType, setBagType] = useState('');
  const [firRef, setFirRef] = useState('');
  const [targetPhoto, setTargetPhoto] = useState<File | null>(null);
  const [targetError, setTargetError] = useState<string | null>(null);

  useEffect(() => {
    if (!showAddModal) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        setShowAddModal(false);
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [showAddModal]);

  const handleCreateTarget = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isRegistering) return;
    if (targetPhoto) {
      const err = validateUploadFile(targetPhoto, 'image');
      if (err) {
        setTargetError(err);
        onNotify?.('error', err);
        return;
      }
    }
    setTargetError(null);
    setIsRegistering(true);
    const fd = new FormData();
    fd.append('target_id', targetId || `TRK-0${watchlist.length + 1}`);
    fd.append('target_name', targetName);
    fd.append('upper_color', upperColor);
    fd.append('lower_color', lowerColor);
    fd.append('bag_type', bagType);
    fd.append('fir_reference', firRef);
    if (targetPhoto) {
      fd.append('file', targetPhoto);
    }
    try {
      await onAddTarget(fd);
      setShowAddModal(false);
      setTargetId('');
      setTargetName('');
      setTargetPhoto(null);
    } catch (err: unknown) {
      setTargetError(errorMessage(err, 'Could not register this entry.'));
    } finally {
      setIsRegistering(false);
    }
  };

  const isPendingStatus = (status: HitlAlert['status']) =>
    status === 'PENDING_CONFIRMATION' || status === 'PENDING_REVIEW';
  const isDispatchableStatus = (status: HitlAlert['status']) =>
    status === 'OFFICER_CONFIRMED' || status === 'DISPATCHED_DIAL112';
  const pendingCount = alerts.filter(a => isPendingStatus(a.status)).length;

  return (
    <div className="bg-[var(--color-paper-2)] border-t border-[var(--color-rule)] text-xs select-none">
      {/* Drawer Control & Tab Strip (Guaranteed No-Overlap Layout) */}
      <div className="bg-[var(--color-paper)] border-b border-[var(--color-rule)] px-4 py-2 flex flex-wrap items-center justify-between gap-3">
        {/* Left: Drawer Toggle & Section Title */}
        <div className="flex items-center gap-3">
          <button
            onClick={() => setIsOpen(!isOpen)}
            className="flex items-center gap-1.5 text-[var(--color-ink)] hover:text-[var(--color-accent)] font-medium text-xs transition-colors duration-150"
          >
            {isOpen ? <ChevronDown className="w-4 h-4 text-[var(--color-cool)]" /> : <ChevronUp className="w-4 h-4 text-[var(--color-cool)]" />}
            <span className="font-medium">Human-in-the-loop review and forensic vault</span>
          </button>

          {/* Navigation Tabs */}
          <div className="flex items-center gap-1 bg-[var(--color-paper-3)] p-0.5 rounded-[var(--radius-pill)] border border-[var(--color-rule)]">
            <button
              onClick={() => { setActiveTab('alerts'); setIsOpen(true); }}
              className={`px-3 py-1 rounded-[4px] text-xs font-medium flex items-center gap-1.5 transition-colors duration-150 ${
                activeTab === 'alerts'
                  ? 'bg-[var(--color-paper-2)] text-[var(--color-ink)] border border-[var(--color-rule-2)]'
                  : 'text-[var(--color-muted)] hover:text-[var(--color-ink)]'
              }`}
            >
              <AlertTriangle className="w-3.5 h-3.5 text-[var(--color-accent)]" />
              <span>
                HITL Alerts (
                <span className="inline-block min-w-[16px] text-center font-mono tabular-nums">
                  {alerts.length}
                </span>
                )
              </span>
              {pendingCount > 0 && (
                <span className="px-1.5 py-0.2 rounded-full bg-[var(--color-bad)] text-[10px] text-white font-medium font-mono tabular-nums min-w-[18px] text-center">
                  {pendingCount}
                </span>
              )}
            </button>

            <button
              onClick={() => { setActiveTab('watchlist'); setIsOpen(true); }}
              className={`px-3 py-1 rounded-[4px] text-xs font-medium flex items-center gap-1.5 transition-colors duration-150 ${
                activeTab === 'watchlist'
                  ? 'bg-[var(--color-paper-2)] text-[var(--color-ink)] border border-[var(--color-rule-2)]'
                  : 'text-[var(--color-muted)] hover:text-[var(--color-ink)]'
              }`}
            >
              <UserPlus className="w-3.5 h-3.5 text-[var(--color-ok)]" />
              <span>
                Watchlist &amp; Handover (
                <span className="inline-block min-w-[16px] text-center font-mono tabular-nums">
                  {watchlist.length}
                </span>
                )
              </span>
            </button>

            <button
              onClick={() => { setActiveTab('vault'); setIsOpen(true); }}
              className={`px-3 py-1 rounded-[4px] text-xs font-medium flex items-center gap-1.5 transition-colors duration-150 ${
                activeTab === 'vault'
                  ? 'bg-[var(--color-paper-2)] text-[var(--color-ink)] border border-[var(--color-rule-2)]'
                  : 'text-[var(--color-muted)] hover:text-[var(--color-ink)]'
              }`}
            >
              <Lock className="w-3.5 h-3.5 text-[var(--color-cool)]" />
              <span>
                BSA-2023 Vault &amp; DPDP (
                <span className="inline-block min-w-[16px] text-center font-mono tabular-nums">
                  {sealedEvidence ? 1 : 0}
                </span>
                )
              </span>
            </button>
          </div>
        </div>

        {/* Right: RAM Buffer Gauge & Sealing Trigger */}
        <div className="flex items-center gap-3">
          <div className="text-[11px] font-mono tabular-nums text-[var(--color-muted)] hidden md:inline">
            Volatile RAM buffer:{' '}
            <span className="inline-block min-w-[92px] text-right font-mono tabular-nums text-[var(--color-cool)] font-medium">
              {ringBufferCount} / 450 frames
            </span>
          </div>

          <button
            onClick={handleExportAar}
            disabled={isExportingAar}
            aria-busy={isExportingAar}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-paper-3)] hover:bg-[var(--color-paper)] text-[var(--color-ink)] border border-[var(--color-rule)] font-medium transition-colors duration-150 disabled:opacity-50"
          >
            {isExportingAar ? <Loader2 className="w-3.5 h-3.5 animate-spin text-[var(--color-cool)]" /> : <Download className="w-3.5 h-3.5 text-[var(--color-cool)]" />}
            <span>{isExportingAar ? 'Exporting AAR...' : 'Export Mission AAR (.pdf)'}</span>
          </button>

          <button
            onClick={onSealBuffer}
            disabled={isSealing}
            aria-busy={isSealing}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-accent)] hover:brightness-105 text-[var(--color-accent-ink)] font-medium transition-colors duration-150 disabled:opacity-50"
          >
            {isSealing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
            <span>{isSealing ? 'Sealing buffer...' : 'Lock buffer'}</span>
          </button>
        </div>
      </div>

      {/* Drawer Content */}
      {isOpen && (
        <div className="p-3.5 max-h-[220px] overflow-y-auto">
          {/* TAB 1: Alert Queue */}
          {activeTab === 'alerts' && (
            <div className="space-y-2">
              {alerts.length === 0 ? (
                <div className="text-[var(--color-muted)] text-center py-5 px-4 border border-dashed border-[var(--color-rule)] rounded-[var(--radius-card)] bg-[var(--color-paper-3)] flex flex-col items-center gap-1.5">
                  <div className="p-2 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700">
                    <ShieldCheck className="w-4 h-4" />
                  </div>
                  <div className="font-medium text-[var(--color-ink)]">
                    No active HITL alerts — monitoring live stream for crowd/geofence/Re-ID triggers
                  </div>
                  <div className="text-[11px] text-[var(--color-muted)]">
                    Next step: Toggle Geofence (G) or enroll a target in Watchlist &amp; Handover to test officer verification.
                  </div>
                </div>
              ) : (
                alerts.map((alert) => (
                  <div
                    key={alert.alert_id}
                    className="p-3 rounded-[var(--radius-card)] border border-[var(--color-rule)] bg-[var(--color-paper-3)] flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="flex items-start gap-3">
                      <div className="p-2 rounded-[var(--radius-pill)] bg-[var(--color-paper-2)] border border-[var(--color-rule)] text-[var(--color-accent)]">
                        <AlertTriangle className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-medium text-[var(--color-ink)] text-xs font-mono tabular-nums">{alert.title}</span>
                          <span className="inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded-[4px] bg-[var(--color-paper-2)] text-[var(--color-cool)] border border-[var(--color-rule)] font-mono tabular-nums">
                            <span>{alert.alert_id}</span>
                            <CopyButton value={alert.alert_id} label="Alert ID" />
                          </span>
                          {(alert.occurrence_count ?? 1) > 1 && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded-[4px] bg-amber-100 text-amber-800 border border-amber-300 font-semibold font-mono tabular-nums">
                              Seen{' '}
                              <span className="inline-block min-w-[16px] text-center font-mono tabular-nums">
                                {alert.occurrence_count}
                              </span>
                              x
                            </span>
                          )}
                          <span className={`inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded-[4px] font-medium border ${
                            isPendingStatus(alert.status)
                              ? 'bg-[var(--color-accent-soft)] text-[var(--color-accent)] border-[var(--color-accent)]'
                              : isDispatchableStatus(alert.status)
                              ? 'bg-[var(--color-ok-soft)] text-[var(--color-ok)] border-[var(--color-ok)]'
                              : 'bg-[var(--color-paper-2)] text-[var(--color-muted)] border-[var(--color-rule)]'
                          }`}>
                            {isPendingStatus(alert.status) ? (
                              <AlertTriangle className="w-2.5 h-2.5" />
                            ) : isDispatchableStatus(alert.status) ? (
                              <CheckCircle className="w-2.5 h-2.5" />
                            ) : (
                              <XCircle className="w-2.5 h-2.5" />
                            )}
                            <span>{alert.status.replace('_', ' ').toLowerCase()}</span>
                          </span>
                        </div>
                        <div className="text-[var(--color-muted)] text-[11px] mt-0.5">
                          {alert.location} · Modality:{' '}
                          <span className="text-[var(--color-cool)] font-medium">{alert.modality}</span>
                          {' · '}
                          <span
                            title={`UTC: ${formatUtcIso(alert.timestamp_utc)}`}
                            className="font-mono tabular-nums text-[var(--color-ink)]"
                          >
                            {formatIstTime(alert.timestamp_utc)}
                          </span>
                        </div>
                        {alert.officer_notes && (
                          <div className="text-[var(--color-ok)] text-[11px] mt-1 measured">
                            Officer note: "{alert.officer_notes}"
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Officer Action Buttons */}
                    {isPendingStatus(alert.status) ? (
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          placeholder="Tactical directive note..."
                          value={actionNotes[alert.alert_id] || ''}
                          onChange={(e) => setActionNotes({ ...actionNotes, [alert.alert_id]: e.target.value })}
                          className="bg-[var(--color-paper-2)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-2.5 py-1 text-xs text-[var(--color-ink)] placeholder-[var(--color-muted)] focus:outline-none focus:border-[var(--color-cool)] w-48"
                        />
                        <button
                          onClick={() => handleAlertActionClick(alert.alert_id, 'CONFIRM')}
                          disabled={actingAlertId === alert.alert_id}
                          aria-busy={actingAlertId === alert.alert_id}
                          className="flex items-center gap-1 px-3 py-1 bg-[var(--color-ok-soft)] hover:bg-[var(--color-ok)] hover:text-[var(--color-accent-ink)] text-[var(--color-ok)] border border-[var(--color-ok)] font-medium rounded-[var(--radius-pill)] transition-colors duration-150 disabled:opacity-50"
                        >
                          {actingAlertId === alert.alert_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle className="w-3.5 h-3.5" />}
                          <span>{actingAlertId === alert.alert_id ? 'Saving...' : 'Confirm'}</span>
                        </button>
                        <button
                          onClick={() => handleAlertActionClick(alert.alert_id, 'DISMISS')}
                          disabled={actingAlertId === alert.alert_id}
                          aria-busy={actingAlertId === alert.alert_id}
                          className="flex items-center gap-1 px-3 py-1 bg-[var(--color-paper-2)] hover:bg-[var(--color-paper)] text-[var(--color-muted)] border border-[var(--color-rule)] font-medium rounded-[var(--radius-pill)] transition-colors duration-150 disabled:opacity-50"
                        >
                          {actingAlertId === alert.alert_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <XCircle className="w-3.5 h-3.5" />}
                          <span>{actingAlertId === alert.alert_id ? 'Saving...' : 'Dismiss'}</span>
                        </button>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-center gap-2">
                        <div className="text-[11px] text-[var(--color-muted)] measured">
                          Action recorded:{' '}
                          <span className="text-[var(--color-ink)] font-medium">{alert.officer_action}</span>
                        </div>
                        {isDispatchableStatus(alert.status) && (
                          <>
                            <div className="flex flex-wrap items-center gap-1" title="TGiCCC MAOC Agencies">
                              {MAOC_AGENCIES.map((ag) => {
                                const active = getAgenciesForAlert(alert).includes(ag.id);
                                return (
                                  <button
                                    key={ag.id}
                                    type="button"
                                    onClick={() => toggleAgency(alert, ag.id)}
                                    className={`px-2 py-0.5 rounded-[var(--radius-pill)] text-[10px] font-medium border transition-colors ${
                                      active
                                        ? 'bg-sky-600 text-white border-sky-600'
                                        : 'bg-[var(--color-paper-2)] text-[var(--color-muted)] border-[var(--color-rule)] hover:text-[var(--color-ink)]'
                                    }`}
                                  >
                                    {ag.label}
                                  </button>
                                );
                              })}
                            </div>
                            <button
                              onClick={() => handleDispatchCap(alert)}
                              disabled={dispatchingId === alert.alert_id}
                              aria-busy={dispatchingId === alert.alert_id}
                              className="flex items-center gap-1 px-2.5 py-1 rounded-[var(--radius-pill)] bg-[var(--color-accent)] hover:brightness-105 text-[var(--color-accent-ink)] text-[11px] font-medium transition-colors disabled:opacity-50"
                            >
                              {dispatchingId === alert.alert_id ? <Loader2 className="w-3 h-3 animate-spin" /> : <FileCheck className="w-3 h-3" />}
                              <span>{dispatchingId === alert.alert_id ? 'Preparing CAP...' : 'Generate CAP v1.2'}</span>
                            </button>
                            {capDispatches[alert.alert_id] && (
                              <a
                                href={capDispatches[alert.alert_id].xml_download_url}
                                download={`CAP_${alert.alert_id}.xml`}
                                className="flex items-center gap-1 px-2.5 py-1 rounded-[var(--radius-pill)] bg-[var(--color-cool)] text-[var(--color-accent-ink)] text-[11px] font-medium"
                              >
                                <Download className="w-3 h-3" />
                                <span>Download CAP .xml</span>
                              </a>
                            )}
                          </>
                        )}
                      </div>
                    )}
                    {isDispatchableStatus(alert.status) && capDispatches[alert.alert_id] && (
                      <div className="w-full mt-1.5 p-2 rounded border border-[var(--color-rule)] bg-[var(--color-paper-2)] text-[11px] font-mono tabular-nums text-[var(--color-ink)] overflow-x-auto">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span>CAP v1.2 · ID:</span>
                          <strong className="inline-flex items-center gap-1">
                            <span>{capDispatches[alert.alert_id].cap_json.identifier}</span>
                            <CopyButton value={capDispatches[alert.alert_id].cap_json.identifier} label="CAP v1.2 Alert ID" />
                          </strong>
                          <span>· Sender: {capDispatches[alert.alert_id].cap_json.sender} · Severity: {capDispatches[alert.alert_id].cap_json.info.severity} · Urgency: {capDispatches[alert.alert_id].cap_json.info.urgency} · Sent (UTC):</span>
                          <strong title={`IST: ${formatIstDateTime(capDispatches[alert.alert_id].cap_json.sent)}`}>
                            {formatUtcIso(capDispatches[alert.alert_id].cap_json.sent)}
                          </strong>
                        </div>
                        <div className="text-[var(--color-muted)] mt-0.5">
                          Area: {capDispatches[alert.alert_id].cap_json.info.area.areaDesc} ({capDispatches[alert.alert_id].cap_json.info.area.circle})
                          {capDispatches[alert.alert_id].assigned_unit && (
                            <>
                              {' '}
                              · Unit: <strong>{capDispatches[alert.alert_id].assigned_unit}</strong> (
                              <span className="inline-block min-w-[52px] text-right font-mono tabular-nums">
                                {capDispatches[alert.alert_id].distance_m?.toFixed(1) ?? '—'}m
                              </span>
                              , ETA{' '}
                              <span className="inline-block min-w-[40px] text-right font-mono tabular-nums">
                                {capDispatches[alert.alert_id].eta_sec?.toFixed(1) ?? '—'}s
                              </span>
                              )
                            </>
                          )}
                        </div>
                      </div>
                    )}
                    {dispatchErrors[alert.alert_id] && (
                      <div className="w-full text-[11px] text-[var(--color-bad)]">{dispatchErrors[alert.alert_id]}</div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {/* TAB 2: BSA-2023 Forensic Vault & Certificate */}
          {activeTab === 'vault' && (
            <div className="bg-[var(--color-paper-3)] p-3.5 rounded-[var(--radius-card)] border border-[var(--color-rule)] space-y-3">
              {sealedEvidence ? (
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-rule)] pb-2.5 mb-3">
                    <div>
                      <div className="text-xs font-medium text-[var(--color-ink)] flex flex-wrap items-center gap-2">
                        <Lock className="w-4 h-4 text-[var(--color-cool)]" />
                        <span>Sealed evidence: {sealedEvidence.evidence_id}</span>
                        <CopyButton value={sealedEvidence.evidence_id} label="Evidence ID" />
                        <span className="inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded-[4px] bg-[var(--color-ok-soft)] text-[var(--color-ok)] border border-[var(--color-ok)]">
                          <CheckCircle className="w-2.5 h-2.5 shrink-0" />
                          <span>Sealed</span>
                        </span>
                      </div>
                      <div className="text-[11px] text-[var(--color-muted)] mt-0.5 flex flex-wrap items-center gap-1.5">
                        <span>{sealedEvidence.report_type}</span>
                        <span>·</span>
                        <span className="inline-flex items-center gap-1 font-mono tabular-nums">
                          <span>Mission: {sealedEvidence.mission_id}</span>
                          <CopyButton value={sealedEvidence.mission_id} label="Mission ID" />
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={onSealBuffer}
                        disabled={isSealing}
                        aria-busy={isSealing}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-accent)] text-[var(--color-accent-ink)] font-medium transition-colors duration-150 disabled:opacity-50"
                      >
                        {isSealing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
                        <span>{isSealing ? 'Sealing...' : 'Seal 30s RAM Buffer'}</span>
                      </button>
                      <a
                        href={`/api/v1/evidence/${sealedEvidence.evidence_id}/download_pdf`}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-cool)] text-[var(--color-accent-ink)] font-medium transition-colors duration-150"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download BSA-63 PDF</span>
                      </a>
                      <a
                        href={`/api/v1/evidence/${sealedEvidence.evidence_id}/download_clip`}
                        download={`${sealedEvidence.evidence_id}.bin`}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-paper-2)] hover:bg-[var(--color-paper)] text-[var(--color-ink-2)] border border-[var(--color-rule-2)] font-medium transition-colors duration-150"
                      >
                        <Download className="w-3.5 h-3.5 text-[var(--color-cool)]" />
                        <span>Download Sealed Clip</span>
                      </a>
                      <button
                        onClick={onOpenTamperModal}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-paper-2)] hover:bg-[var(--color-paper)] text-[var(--color-ink-2)] border border-[var(--color-rule-2)] font-medium transition-colors duration-150"
                      >
                        <FileCheck className="w-3.5 h-3.5 text-[var(--color-cool)]" />
                        <span>Verify File Integrity</span>
                      </button>
                      <button
                        onClick={handleExportAar}
                        disabled={isExportingAar}
                        aria-busy={isExportingAar}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-paper-2)] hover:bg-[var(--color-paper)] text-[var(--color-ink-2)] border border-[var(--color-rule-2)] font-medium transition-colors duration-150 disabled:opacity-50"
                      >
                        {isExportingAar ? <Loader2 className="w-3.5 h-3.5 animate-spin text-[var(--color-cool)]" /> : <Download className="w-3.5 h-3.5 text-[var(--color-cool)]" />}
                        <span>{isExportingAar ? 'Exporting...' : 'Export Mission AAR (.pdf)'}</span>
                      </button>
                      {onPurgeUnsealed && (
                        <button
                          type="button"
                          onClick={handlePurgeClick}
                          disabled={isPurging}
                          aria-busy={isPurging}
                          title={isPurgeArmed ? 'Click again within 3s to confirm DPDP purge' : 'Purge unsealed PII & unconfirmed alerts'}
                          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-pill)] border font-medium transition-colors duration-150 disabled:opacity-50 ${
                            isPurgeArmed
                              ? 'bg-red-600 hover:bg-red-700 text-white border-red-700 font-semibold shadow-xs'
                              : 'bg-red-50 hover:bg-red-100 text-red-700 border-red-200'
                          }`}
                        >
                          {isPurging && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          <span>
                            {isPurging
                              ? 'Purging...'
                              : isPurgeArmed
                              ? 'Confirm Purge?'
                              : 'Purge Unsealed PII (DPDP)'}
                          </span>
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Hash Manifest Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] measured">
                    <div className="bg-[var(--color-paper-2)] p-2.5 rounded-[var(--radius-card)] border border-[var(--color-rule)] space-y-1">
                      <div className="text-[var(--color-muted)] text-[10px]">SHA-256 of concatenated frame digests</div>
                      <div className="mt-0.5">
                        <CopyableHash
                          hash={sealedEvidence.merkle_root_sha256}
                          label="Frame aggregate SHA-256"
                          className="text-[var(--color-cool)] font-medium"
                        />
                      </div>
                      <div className="text-[10px] text-[var(--color-muted)] flex items-center gap-1.5 pt-0.5">
                        <span>Raw SHA-256:</span>
                        <CopyableHash
                          hash={sealedEvidence.raw_file_sha256}
                          label="BSA-2023 SHA-256 hash"
                          className="text-[var(--color-ink)] font-medium"
                        />
                      </div>
                    </div>
                    <div className="bg-[var(--color-paper-2)] p-2.5 rounded-[var(--radius-card)] border border-[var(--color-rule)]">
                      <div className="text-[var(--color-muted)] text-[10px]">Chained forensic ledger hash</div>
                      <div className="mt-0.5">
                        <CopyableHash
                          hash={sealedEvidence.chained_ledger_sha256}
                          label="Chained ledger SHA-256"
                          className="text-[var(--color-ok)] font-medium"
                        />
                      </div>
                    </div>
                    <div className="bg-[var(--color-paper-2)] p-2.5 rounded-[var(--radius-card)] border border-[var(--color-rule)]">
                      <div className="text-[var(--color-muted)] text-[10px]">Frame range sealed</div>
                      <div className="text-[var(--color-ink)] mt-0.5 font-mono tabular-nums">
                        #{sealedEvidence.frame_range[0]} to #{sealedEvidence.frame_range[1]} ({sealedEvidence.total_frames_sealed} frames, {sealedEvidence.buffer_duration_seconds}s)
                      </div>
                    </div>
                    <div className="bg-[var(--color-paper-2)] p-2.5 rounded-[var(--radius-card)] border border-[var(--color-rule)]">
                      <div className="text-[var(--color-muted)] text-[10px]">Sealed Timestamp (UTC statutory) · Requested By</div>
                      <div className="text-[var(--color-ink)] mt-0.5 font-mono tabular-nums">
                        <span title={`IST: ${formatIstDateTime(sealedEvidence.sealed_utc)}`}>
                          {formatUtcIso(sealedEvidence.sealed_utc)}
                        </span>{' '}
                        <span className="text-[var(--color-muted)]">({formatIstTime(sealedEvidence.sealed_utc)}) · {sealedEvidence.requested_by}</span>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="text-center py-5 px-4 border border-dashed border-[var(--color-rule)] rounded-[var(--radius-card)] bg-[var(--color-paper-2)] text-[var(--color-muted)] flex flex-col items-center gap-2">
                  <div className="p-2 rounded-full bg-blue-50 border border-blue-200 text-blue-700">
                    <Lock className="w-4 h-4" />
                  </div>
                  <div className="font-medium text-[var(--color-ink)]">
                    No BSA-2023 evidence bundle sealed yet — volatile ring buffer holds live hashed frames
                  </div>
                  <div className="text-[11px] text-[var(--color-muted)]">
                    Next step: Click &quot;Seal 30s RAM Buffer&quot; to create a tamper-evident SHA-256 chain bundle and Section 63(4) integrity PDF.
                  </div>
                  <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                    <button
                      onClick={onSealBuffer}
                      disabled={isSealing}
                      aria-busy={isSealing}
                      className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-accent)] text-[var(--color-accent-ink)] font-medium transition-colors duration-150 disabled:opacity-50"
                    >
                      {isSealing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
                      <span>{isSealing ? 'Sealing...' : 'Seal 30s RAM Buffer'}</span>
                    </button>
                    <button
                      onClick={onOpenTamperModal}
                      className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-paper-2)] text-[var(--color-ink-2)] border border-[var(--color-rule-2)] font-medium"
                    >
                      <FileCheck className="w-3.5 h-3.5 text-[var(--color-cool)]" />
                      <span>Verify File Integrity</span>
                    </button>
                    {onPurgeUnsealed && (
                      <button
                        type="button"
                        onClick={handlePurgeClick}
                        disabled={isPurging}
                        aria-busy={isPurging}
                        title={isPurgeArmed ? 'Click again within 3s to confirm DPDP purge' : 'Purge unsealed PII & unconfirmed alerts'}
                        className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-[var(--radius-pill)] border font-medium transition-colors duration-150 disabled:opacity-50 ${
                          isPurgeArmed
                            ? 'bg-red-600 hover:bg-red-700 text-white border-red-700 font-semibold shadow-xs'
                            : 'bg-red-50 hover:bg-red-100 text-red-700 border-red-200'
                        }`}
                      >
                        {isPurging && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                        <span>
                          {isPurging
                            ? 'Purging...'
                            : isPurgeArmed
                            ? 'Confirm Purge?'
                            : 'Purge Unsealed PII (DPDP)'}
                        </span>
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: Watchlist Targets */}
          {activeTab === 'watchlist' && (
            <div>
              <div className="flex items-center justify-between mb-2.5">
                <span className="text-xs font-medium text-[var(--color-ink)]">
                  Active mission watchlist (
                  <span className="inline-block min-w-[16px] text-center font-mono tabular-nums">
                    {watchlist.length}
                  </span>{' '}
                  registered targets)
                </span>
                <button
                  onClick={() => setShowAddModal(true)}
                  className="flex items-center gap-1 px-3 py-1 rounded-[var(--radius-pill)] bg-[var(--color-accent)] text-[var(--color-accent-ink)] font-medium transition-colors duration-150"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  <span>Register lookout target</span>
                </button>
              </div>

              {watchlist.length === 0 ? (
                <div className="text-[var(--color-muted)] text-center py-5 px-4 flex flex-col items-center gap-1.5 border border-dashed border-[var(--color-rule)] rounded-[var(--radius-card)] bg-[var(--color-paper-3)]">
                  <div className="p-2 rounded-full bg-blue-50 border border-blue-200 text-blue-700">
                    <UserPlus className="w-4 h-4" />
                  </div>
                  <div className="font-medium text-[var(--color-ink)]">
                    No clothing references registered
                  </div>
                  <div className="text-[11px] text-[var(--color-muted)]">
                    Next step: Click &quot;Register lookout target&quot; to upload a reference crop or clothing color profile for UAV-01 → UAV-02 tracking.
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {watchlist.map((tgt) => (
                  <div key={tgt.target_id} className="bg-[var(--color-paper-3)] p-2.5 rounded-[var(--radius-card)] border border-[var(--color-rule)] flex items-center gap-3">
                    <div className="w-12 h-12 rounded-[4px] bg-[var(--color-paper-2)] border border-[var(--color-rule-2)] overflow-hidden flex items-center justify-center flex-shrink-0">
                      {tgt.thumbnail_b64 ? (
                        <img src={tgt.thumbnail_b64} alt={tgt.target_name} className="w-full h-full object-cover" />
                      ) : (
                        <span className="font-mono tabular-nums font-semibold text-[var(--color-cool)] text-[10px] px-1 text-center truncate">
                          {tgt.target_id.startsWith('HANDOVER-') ? 'UAV-02' : tgt.target_id}
                        </span>
                      )}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-[var(--color-ink)] truncate text-xs">{tgt.target_name}</span>
                        <span className="text-[10px] text-[var(--color-cool)] font-mono tabular-nums ml-1">{tgt.target_id}</span>
                      </div>
                      <div className="text-[11px] text-[var(--color-muted)] mt-0.5 truncate">
                        {tgt.upper_color} · {tgt.lower_color}
                      </div>
                      <div className="text-[10px] text-[var(--color-muted)] mt-0.5 truncate font-mono tabular-nums">
                        {tgt.fir_reference} ·{' '}
                        <span title={`UTC: ${formatUtcIso(tgt.registered_at)}`}>
                          {formatIstTime(tgt.registered_at)}
                        </span>
                      </div>
                      {onHandoverTarget && (
                        <button
                          onClick={() => handleHandoverClick(tgt.target_id)}
                          disabled={handoverId === tgt.target_id}
                          aria-busy={handoverId === tgt.target_id}
                          className="mt-1.5 inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--color-paper-2)] hover:bg-[var(--color-cool)] hover:text-white border border-[var(--color-rule)] text-[10px] font-medium text-[var(--color-cool)] transition-colors disabled:opacity-50"
                        >
                          {handoverId === tgt.target_id && <Loader2 className="w-2.5 h-2.5 animate-spin" />}
                          <span>{handoverId === tgt.target_id ? 'Handing over...' : 'Handover to UAV-02'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Target Registration Modal */}
      {showAddModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Register Lookout or Watchlist Target"
          className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4"
        >
          <div className="bg-[var(--color-paper-2)] border border-[var(--color-rule)] rounded-[var(--radius-card)] max-w-md w-full p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-[var(--color-rule)] pb-2.5">
              <div className="font-medium text-[var(--color-ink)] text-sm flex items-center gap-2">
                <UserPlus className="w-4 h-4 text-[var(--color-accent)]" />
                <span>Register Lookout / Watchlist Target</span>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                aria-label="Close lookout registration modal"
                title="Close"
                className="text-[var(--color-muted)] hover:text-[var(--color-ink)] text-sm p-1 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateTarget} className="space-y-3 text-xs">
              <div>
                <label className="block text-[var(--color-muted)] mb-1">Target ID / Code</label>
                <input
                  type="text"
                  placeholder="TRK-03"
                  value={targetId}
                  onChange={(e) => setTargetId(e.target.value)}
                  className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                />
              </div>

              <div>
                <label className="block text-[var(--color-muted)] mb-1">Target Full Name & Lookout Memo</label>
                <input
                  type="text"
                  required
                  placeholder="Name / Alias / Case details"
                  value={targetName}
                  onChange={(e) => setTargetName(e.target.value)}
                  className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[var(--color-muted)] mb-1">Upper Clothing Color</label>
                  <input
                    type="text"
                    value={upperColor}
                    onChange={(e) => setUpperColor(e.target.value)}
                    className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-muted)] mb-1">Lower Clothing Color</label>
                  <input
                    type="text"
                    value={lowerColor}
                    onChange={(e) => setLowerColor(e.target.value)}
                    className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[var(--color-muted)] mb-1">Bag / Accessory</label>
                  <input
                    type="text"
                    value={bagType}
                    onChange={(e) => setBagType(e.target.value)}
                    className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-muted)] mb-1">FIR / Lookout Reference</label>
                  <input
                    type="text"
                    value={firRef}
                    onChange={(e) => setFirRef(e.target.value)}
                    className="w-full bg-[var(--color-paper-3)] border border-[var(--color-rule-2)] rounded-[var(--radius-pill)] px-3 py-1.5 text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-cool)]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[var(--color-muted)] mb-1">Reference Crop (HSV histogram extracted in RAM; image not stored)</label>
                <FileDropzone
                  kind="image"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  file={targetPhoto}
                  onFileSelect={setTargetPhoto}
                  onValidationError={(msg) => {
                    setTargetError(msg);
                    onNotify?.('error', msg);
                  }}
                  label="Drag & drop suspect crop, or click to browse"
                  hint=".jpg, .jpeg, .png, .webp · Max 10 MB"
                  disabled={isRegistering}
                />
              </div>

              {targetError && (
                <div className="p-2.5 rounded bg-red-50 border border-red-200 text-red-800 text-[11px]">
                  {targetError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[var(--color-rule)]">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-3 py-1.5 rounded-[var(--radius-pill)] text-[var(--color-muted)] hover:text-[var(--color-ink)] border border-[var(--color-rule)] font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isRegistering}
                  aria-busy={isRegistering}
                  className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-[var(--radius-pill)] bg-[var(--color-accent)] text-[var(--color-accent-ink)] font-medium disabled:opacity-50"
                >
                  {isRegistering && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>{isRegistering ? 'Registering...' : 'Save and Register Target'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
