import React, { useState } from 'react';
import { HitlAlert } from '../types';
import {
  AlertTriangle,
  CheckCircle,
  XCircle,
  MapPin,
  Clock,
  Shield,
  CheckCircle2,
  Loader2
} from 'lucide-react';

interface Props {
  alerts: HitlAlert[];
  onTakeAction: (alertId: string, action: 'CONFIRM' | 'DISMISS', notes: string) => Promise<void> | void;
}

export const IncidentReviewView: React.FC<Props> = ({ alerts, onTakeAction }) => {
  const [actionNotes, setActionNotes] = useState<{ [key: string]: string }>({});
  const [actingAlertId, setActingAlertId] = useState<string | null>(null);
  const [filter, setFilter] = useState<'ALL' | 'PENDING' | 'RESOLVED'>('ALL');

  const handleActionClick = async (alertId: string, action: 'CONFIRM' | 'DISMISS') => {
    setActingAlertId(alertId);
    try {
      await onTakeAction(alertId, action, actionNotes[alertId] || '');
    } finally {
      setActingAlertId(null);
    }
  };

  const filteredAlerts = alerts.filter(a => {
    if (filter === 'PENDING') return a.status === 'PENDING_CONFIRMATION';
    if (filter === 'RESOLVED') return a.status !== 'PENDING_CONFIRMATION';
    return true;
  });

  const pendingCount = alerts.filter(a => a.status === 'PENDING_CONFIRMATION').length;

  return (
    <div className="space-y-4">
      {/* Page Header */}
      <div className="bg-white p-5 rounded-lg border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">Incident Review & Suspect Verification</h2>
            {pendingCount > 0 && (
              <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800 border border-red-200">
                {pendingCount} Pending Action
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Human-in-the-Loop verification queue: Review recorded alerts and save operator notes.
          </p>
        </div>

        {/* Filter Chips */}
        <div className="flex items-center gap-2 bg-slate-100 p-1 rounded-lg text-xs font-medium">
          <button
            onClick={() => setFilter('ALL')}
            className={`px-3 py-1.5 rounded-md transition-colors ${
              filter === 'ALL' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All Alerts ({alerts.length})
          </button>
          <button
            onClick={() => setFilter('PENDING')}
            className={`px-3 py-1.5 rounded-md transition-colors ${
              filter === 'PENDING' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Pending Review ({pendingCount})
          </button>
          <button
            onClick={() => setFilter('RESOLVED')}
            className={`px-3 py-1.5 rounded-md transition-colors ${
              filter === 'RESOLVED' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Resolved ({alerts.length - pendingCount})
          </button>
        </div>
      </div>

      {/* Alerts List */}
      <div className="space-y-3">
        {filteredAlerts.length === 0 ? (
          <div className="bg-white p-12 text-center rounded-lg border border-slate-200 text-slate-500">
            <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
            <h4 className="font-semibold text-slate-800">No alerts match the selected filter</h4>
            <p className="text-xs text-slate-500 mt-1"></p>
          </div>
        ) : (
          filteredAlerts.map((alert) => (
            <div
              key={alert.alert_id}
              className={`p-5 rounded-lg border transition-shadow shadow-xs bg-white ${
                alert.status === 'PENDING_CONFIRMATION'
                  ? 'border-amber-300 ring-1 ring-amber-100'
                  : alert.status === 'OFFICER_CONFIRMED'
                  ? 'border-emerald-300'
                  : 'border-slate-200 opacity-80'
              }`}
            >
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                {/* Alert Information */}
                <div className="flex items-start gap-4">
                  <div className={`p-3 rounded-lg border flex-shrink-0 ${
                    alert.status === 'PENDING_CONFIRMATION'
                      ? 'bg-amber-50 border-amber-200 text-amber-700'
                      : alert.status === 'OFFICER_CONFIRMED'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                      : 'bg-slate-50 border-slate-200 text-slate-500'
                  }`}>
                    <AlertTriangle className="w-6 h-6" />
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-bold text-slate-900 text-base">{alert.title}</h3>
                      <span className="px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-slate-100 text-slate-700 border border-slate-200">
                        {alert.alert_id}
                      </span>
                      <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                        alert.status === 'PENDING_CONFIRMATION'
                          ? 'bg-amber-100 text-amber-800 border border-amber-300'
                          : alert.status === 'OFFICER_CONFIRMED'
                          ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                          : 'bg-slate-100 text-slate-600'
                      }`}>
                        {alert.status.replace('_', ' ')}
                      </span>
                      <span className="px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-blue-50 text-blue-700 border border-blue-200">
                        {Number.isFinite(alert.confidence) ? `Confidence: ${(alert.confidence * 100).toFixed(0)}%` : 'Confidence unavailable'}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
                      <span className="flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-slate-400" />
                        {alert.location}
                      </span>
                      <span>·</span>
                      <span className="flex items-center gap-1">
                        <Shield className="w-3.5 h-3.5 text-slate-400" />
                        Modality: <strong className="text-slate-700">{alert.modality}</strong>
                      </span>
                      <span>·</span>
                      <span className="flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-slate-400" />
                        {new Date(alert.timestamp_utc).toLocaleTimeString()}
                      </span>
                    </div>

                    {alert.officer_notes && (
                      <div className="p-2.5 rounded bg-slate-50 border border-slate-200 text-xs text-slate-700 mt-2">
                        <span className="font-semibold text-slate-900">Officer Decision Note: </span>
                        "{alert.officer_notes}"
                      </div>
                    )}
                  </div>
                </div>

                {/* Officer Action Form */}
                {alert.status === 'PENDING_CONFIRMATION' ? (
                  <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 pt-3 md:pt-0 border-t md:border-t-0 border-slate-100">
                    <input
                      type="text"
                      placeholder="Tactical dispatch notes..."
                      value={actionNotes[alert.alert_id] || ''}
                      onChange={(e) => setActionNotes({ ...actionNotes, [alert.alert_id]: e.target.value })}
                      className="px-3 py-2 rounded-md border border-slate-300 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-blue-600 min-w-[200px]"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleActionClick(alert.alert_id, 'CONFIRM')}
                        disabled={actingAlertId === alert.alert_id}
                        className="flex-1 sm:flex-initial flex items-center justify-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-md text-xs font-semibold shadow-sm transition-colors disabled:opacity-50"
                      >
                        {actingAlertId === alert.alert_id ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle className="w-4 h-4" />}
                        <span>Confirm alert</span>
                      </button>
                      <button
                        onClick={() => handleActionClick(alert.alert_id, 'DISMISS')}
                        disabled={actingAlertId === alert.alert_id}
                        className="flex-1 sm:flex-initial flex items-center justify-center gap-1.5 px-3 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-300 rounded-md text-xs font-medium transition-colors disabled:opacity-50"
                      >
                        <XCircle className="w-4 h-4" />
                        <span>Dismiss</span>
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="text-right text-xs">
                    <span className="text-slate-500">Audit Status:</span>
                    <div className="font-semibold text-slate-800">{alert.officer_action}</div>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
