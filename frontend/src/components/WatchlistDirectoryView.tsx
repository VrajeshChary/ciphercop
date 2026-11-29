import React, { useEffect, useState } from 'react';
import { WatchlistTarget } from '../types';
import { errorMessage } from '../utils/apiError';
import { formatIstDateTime, formatUtcIso } from '../utils/timeFormat';
import {
  UserPlus,
  User,
  Search,
  X,
  Loader2
} from 'lucide-react';
import { FileDropzone } from './FileDropzone';
import { validateUploadFile } from '../utils/fileValidation';

interface Props {
  watchlist: WatchlistTarget[];
  onAddTarget: (formData: FormData) => Promise<void>;
  onNotify?: (type: 'success' | 'warning' | 'error', message: string) => void;
}

export const WatchlistDirectoryView: React.FC<Props> = ({ watchlist, onAddTarget, onNotify }) => {
  const [showAddModal, setShowAddModal] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');

  // Form states
  const [targetId, setTargetId] = useState('');
  const [targetName, setTargetName] = useState('');
  const [upperColor, setUpperColor] = useState('');
  const [lowerColor, setLowerColor] = useState('');
  const [bagType, setBagType] = useState('');
  const [firRef, setFirRef] = useState('');
  const [targetPhoto, setTargetPhoto] = useState<File | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting) return;
    if (targetPhoto) {
      const err = validateUploadFile(targetPhoto, 'image');
      if (err) {
        setSubmitError(err);
        onNotify?.('error', err);
        return;
      }
    }
    setSubmitError(null);
    setIsSubmitting(true);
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
      setSubmitError(errorMessage(err, 'Could not register this entry.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const filtered = watchlist.filter(t =>
    t.target_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    t.target_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
    t.fir_reference.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="space-y-4">
      {/* Header Banner */}
      <div className="bg-white p-5 rounded-lg border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Active Lookout & Suspect Watchlist</h2>
          <p className="text-xs text-slate-500 mt-1">
            Operator-entered descriptions for this mission.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search targets or FIR..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9 pr-3 py-1.5 rounded-md border border-slate-300 text-xs text-slate-900 focus:outline-none focus:border-blue-600 w-48 sm:w-60"
            />
          </div>

          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold shadow-sm transition-colors"
          >
            <UserPlus className="w-4 h-4" />
            <span>Register Lookout Target</span>
          </button>
        </div>
      </div>

      {/* Target Cards Grid */}
      {filtered.length === 0 ? (
        <div className="bg-white p-12 text-center rounded-lg border border-dashed border-slate-300 text-slate-500 flex flex-col items-center gap-2">
          <div className="p-2.5 rounded-full bg-blue-50 border border-blue-200 text-blue-700">
            <UserPlus className="w-5 h-5" />
          </div>
          <h4 className="font-semibold text-slate-900 text-sm">
            {watchlist.length === 0
              ? 'No lookout targets registered in active mission watchlist'
              : 'No watchlist entries match your search'}
          </h4>
          <p className="text-xs text-slate-500">
            {watchlist.length === 0
              ? 'Click "Register Lookout Target" to enroll clothing colors or a reference crop for live HSV Re-ID matching.'
              : 'Clear or adjust the search filter to display registered targets.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filtered.map((tgt) => (
          <div key={tgt.target_id} className="bg-white rounded-lg border border-slate-200 shadow-xs p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-start gap-3 border-b border-slate-100 pb-3 mb-3">
                <div className="w-14 h-14 rounded-lg bg-slate-100 border border-slate-200 flex-shrink-0 overflow-hidden flex items-center justify-center">
                  {tgt.thumbnail_b64 ? (
                    <img src={tgt.thumbnail_b64} alt={tgt.target_name} className="w-full h-full object-cover" />
                  ) : (
                    <User className="w-7 h-7 text-slate-400" />
                  )}
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900 text-sm truncate">{tgt.target_name}</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-medium bg-blue-50 text-blue-700 border border-blue-200 ml-1">
                      {tgt.target_id}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5 truncate">{tgt.fir_reference}</div>
                  <div
                    title={`UTC: ${formatUtcIso(tgt.registered_at)}`}
                    className="text-[10px] text-slate-400 mt-1 font-mono tabular-nums"
                  >
                    Registered: {formatIstDateTime(tgt.registered_at)}
                  </div>
                </div>
              </div>

              {/* Target Clothing & Visual Signature Profile */}
              <div className="space-y-1.5 text-xs text-slate-600">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Upper Garment:</span>
                  <span className="font-medium text-slate-800">{tgt.upper_color}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Lower Garment:</span>
                  <span className="font-medium text-slate-800">{tgt.lower_color}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Backpack / Bag:</span>
                  <span className="font-medium text-slate-800">{tgt.bag_type}</span>
                </div>
              </div>
            </div>

            <div className="pt-3 mt-3 border-t border-slate-100 flex items-center justify-between text-[11px]">
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-medium border border-emerald-200">
                Active in Watchlist
              </span>

            </div>
          </div>
        ))}
        </div>
      )}

      {/* Register New Suspect Modal */}
      {showAddModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Register New Lookout Target"
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
        >
          <div className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <UserPlus className="w-5 h-5 text-blue-600" />
                <h3 className="font-bold text-slate-900 text-sm">Register New Lookout Target</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                aria-label="Close lookout registration modal"
                title="Close"
                className="text-slate-400 hover:text-slate-600 p-1 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-700 font-medium mb-1">Target Tracking ID</label>
                <input
                  type="text"
                  placeholder="TRK-03"
                  value={targetId}
                  onChange={(e) => setTargetId(e.target.value)}
                  className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-medium mb-1">Suspect Full Name / Lookout Memo *</label>
                <input
                  type="text"
                  required
                  placeholder="Full name, alias, and lookout circular reference"
                  value={targetName}
                  onChange={(e) => setTargetName(e.target.value)}
                  className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-700 font-medium mb-1">Upper Clothing Color</label>
                  <input
                    type="text"
                    value={upperColor}
                    onChange={(e) => setUpperColor(e.target.value)}
                    className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                  />
                </div>
                <div>
                  <label className="block text-slate-700 font-medium mb-1">Lower Clothing Color</label>
                  <input
                    type="text"
                    value={lowerColor}
                    onChange={(e) => setLowerColor(e.target.value)}
                    className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-700 font-medium mb-1">Bag / Backpack Type</label>
                  <input
                    type="text"
                    value={bagType}
                    onChange={(e) => setBagType(e.target.value)}
                    className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                  />
                </div>
                <div>
                  <label className="block text-slate-700 font-medium mb-1">FIR / Police General Diary</label>
                  <input
                    type="text"
                    value={firRef}
                    onChange={(e) => setFirRef(e.target.value)}
                    className="w-full px-3 py-2 rounded-md border border-slate-300 text-slate-900 focus:outline-none focus:border-blue-600"
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-700 font-medium mb-1">Reference Crop (HSV histogram extracted in RAM; image not stored)</label>
                <FileDropzone
                  kind="image"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  file={targetPhoto}
                  onFileSelect={setTargetPhoto}
                  onValidationError={(msg) => {
                    setSubmitError(msg);
                    onNotify?.('error', msg);
                  }}
                  label="Drag & drop suspect crop, or click to browse"
                  hint=".jpg, .jpeg, .png, .webp · Max 10 MB"
                  disabled={isSubmitting}
                />
              </div>

              {submitError && (
                <div className="p-2.5 rounded-md bg-red-50 border border-red-200 text-red-800 text-xs">
                  {submitError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-md border border-slate-300 text-slate-700 hover:bg-slate-50 font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  aria-busy={isSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md font-semibold shadow-sm transition-colors disabled:opacity-50"
                >
                  {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>{isSubmitting ? 'Registering...' : 'Save and Register Target'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
