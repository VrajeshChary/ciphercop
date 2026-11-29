import React, { useEffect, useState } from 'react';
import { extractApiError, errorMessage } from '../utils/apiError';
import {
  Shield,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Terminal,
  X,
  Loader2
} from 'lucide-react';
import { SealedCertificate } from '../types';
import { CopyButton, CopyableHash } from './CopyButton';
import { FileDropzone } from './FileDropzone';
import { validateUploadFile } from '../utils/fileValidation';

interface VerificationResult {
  evidence_id: string;
  status: string;
  match: boolean;
  message: string;
  filename: string;
  computed_sha256: string;
  expected_sha256: string;
  candidate_size_bytes: number;
  tamper_details?: {
    first_altered_byte_offset: number;
    expected_byte_hex: string;
    altered_byte_hex: string;
  };
}

interface Props {
  isOpen: boolean;
  onClose: () => void;
  sealedEvidence: SealedCertificate | null;
  onNotify?: (type: 'success' | 'warning' | 'error', message: string) => void;
}

export const TamperVerificationModal: React.FC<Props> = ({
  isOpen,
  onClose,
  sealedEvidence,
  onNotify
}) => {
  const [candidateFile, setCandidateFile] = useState<File | null>(null);
  const [isVerifying, setIsVerifying] = useState(false);
  const [verificationResult, setVerificationResult] = useState<VerificationResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [isOpen, onClose]);

  if (!isOpen || !sealedEvidence) return null;

  const evId = sealedEvidence?.evidence_id ?? '';

  // 1. Verify original file stored on server disk
  const handleVerifyOriginalDisk = async () => {
    if (isVerifying) return;
    setIsVerifying(true);
    setVerificationResult(null);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/evidence/${encodeURIComponent(evId)}/verify-original`, { method: 'POST' });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Verification failed'));
      }
      const data: VerificationResult = await res.json();
      setVerificationResult(data);
      onNotify?.(
        data.status === 'VERIFIED_INTACT' ? 'success' : 'error',
        data.message || (data.status === 'VERIFIED_INTACT' ? 'Stored bundle digest verified intact' : 'Tampering detected on disk bundle')
      );
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Verification request failed');
      setErrorMsg(msg);
      onNotify?.('error', msg);
    } finally {
      setIsVerifying(false);
    }
  };

  // 2. Upload any candidate file from user's machine to compute real SHA-256 and test match
  const handleUploadAndVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!candidateFile || isVerifying) return;
    const validationErr = validateUploadFile(candidateFile, 'evidence');
    if (validationErr) {
      setErrorMsg(validationErr);
      onNotify?.('error', validationErr);
      return;
    }

    setIsVerifying(true);
    setVerificationResult(null);
    setErrorMsg(null);
    const fd = new FormData();
    fd.append('evidence_id', evId);
    fd.append('file', candidateFile);

    try {
      const res = await fetch('/api/v1/evidence/verify', {
        method: 'POST',
        body: fd
      });
      if (!res.ok) {
        throw new Error(await extractApiError(res, 'Verification failed'));
      }
      const data: VerificationResult = await res.json();
      setVerificationResult(data);
      onNotify?.(
        data.status === 'VERIFIED_INTACT' ? 'success' : 'error',
        data.message || (data.status === 'VERIFIED_INTACT' ? 'Uploaded file matches sealed digest' : 'Uploaded file digest mismatch')
      );
    } catch (err: unknown) {
      const msg = errorMessage(err, 'Verification failed');
      setErrorMsg(msg);
      onNotify?.('error', msg);
    } finally {
      setIsVerifying(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Evidence file verification"
      className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 select-none"
    >
      <div className="bg-white border border-slate-200 rounded-lg max-w-2xl w-full p-5 space-y-4 shadow-xl">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded bg-blue-50 text-blue-700 border border-blue-200">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-slate-900 font-semibold text-sm">
                Evidence file verification
              </h2>
              <div className="text-[11px] text-slate-500">
                Compare a file with its sealed SHA-256 digest
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close tamper verification modal"
            title="Close"
            className="text-slate-400 hover:text-slate-700 p-1 rounded"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Evidence Target Details */}
        <div className="bg-slate-50 p-3 rounded-md border border-slate-200 flex flex-wrap items-center justify-between text-xs measured gap-2">
          <div className="flex items-center gap-1.5">
            <span className="text-slate-500">Target Evidence Record: </span>
            <span className="text-blue-700 font-semibold font-mono">{evId}</span>
            <CopyButton value={evId} label="Evidence ID" />
          </div>
          <div className="text-slate-500 text-[11px] flex items-center gap-1.5">
            <span>Expected SHA-256 Digest:</span>
            <CopyableHash
              hash={sealedEvidence?.raw_file_sha256}
              label="BSA-2023 SHA-256 hash"
              className="text-slate-800"
            />
          </div>
        </div>

        {/* Verification Controls */}
        <div className="bg-slate-50 p-4 rounded-lg border border-slate-200 space-y-3">
          <div className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
            <Terminal className="w-4 h-4 text-blue-600" />
            <span>Authentic Verification Methods (Real File Hashing)</span>
          </div>
          <p className="text-slate-600 text-xs leading-relaxed">
            Every verification computes the genuine NIST SHA-256 hash of actual file bytes on disk or in the uploaded payload and validates against the unsigned integrity report.
          </p>

          <div className="pt-1">
            <button
              onClick={handleVerifyOriginalDisk}
              disabled={isVerifying}
              aria-busy={isVerifying}
              className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-md bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs transition-colors shadow-xs disabled:opacity-50"
            >
              {isVerifying ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
              <span>{isVerifying ? 'Computing SHA-256...' : 'Verify Original Stored Record on Server Disk'}</span>
            </button>
          </div>
        </div>

        {/* Candidate File Upload Form */}
        <form onSubmit={handleUploadAndVerify} className="bg-slate-50 p-4 rounded-lg border border-slate-200 space-y-2.5 text-xs">
          <label className="block font-medium text-slate-700">
            Choose a copy of the sealed bundle to verify
          </label>
          <FileDropzone
            kind="evidence"
            accept="*/*"
            file={candidateFile}
            onFileSelect={(selected) => {
              setCandidateFile(selected);
              setVerificationResult(null);
              setErrorMsg(null);
            }}
            onValidationError={(msg) => {
              setErrorMsg(msg);
              onNotify?.('error', msg);
            }}
            label="Drag & drop sealed bundle copy, or click to browse"
            hint="Any candidate file (.bin, .mp4, etc.) · Must be > 0 bytes"
            disabled={isVerifying}
          />
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={!candidateFile || isVerifying}
              aria-busy={isVerifying}
              className="flex items-center gap-1.5 px-4 py-1.5 rounded-md bg-slate-900 hover:bg-slate-800 text-white font-medium text-xs transition-colors disabled:opacity-40"
            >
              {isVerifying && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{isVerifying ? 'Verifying...' : 'Verify File'}</span>
            </button>
          </div>
        </form>

        {/* Error message banner */}
        {errorMsg && (
          <div className="p-3 rounded-md bg-red-50 border border-red-200 text-red-800 text-xs">
            {errorMsg}
          </div>
        )}

        {/* Verification Result Card */}
        {verificationResult?.evidence_id === evId && (
          <div className={`p-4 rounded-lg border ${
            verificationResult.status === 'VERIFIED_INTACT'
              ? 'bg-emerald-50 border-emerald-300'
              : 'bg-red-50 border-red-300'
          }`}>
            <div className="flex items-start gap-3">
              {verificationResult.status === 'VERIFIED_INTACT' ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
              )}
              <div className="space-y-1.5 text-xs flex-1">
                <div className="font-bold text-sm text-slate-900">
                  {verificationResult.status === 'VERIFIED_INTACT'
                    ? 'Digest matches sealed bundle'
                    : 'Digest differs from sealed bundle'}
                </div>
                <div className="text-[11px] text-slate-600 leading-relaxed">
                  {verificationResult.message}
                </div>

                <div className="pt-2 space-y-1 measured text-[11px] bg-white/70 p-2.5 rounded border border-slate-200">
                  <div className="truncate">
                    <span className="text-slate-500">File Examined: </span>
                    <span className="text-slate-800 font-semibold">{verificationResult.filename}</span>
                    <span className="text-slate-400"> ({verificationResult.candidate_size_bytes} bytes)</span>
                  </div>
                  <div className="flex items-center gap-1.5 font-mono">
                    <span className="text-slate-500 shrink-0">Expected SHA-256: </span>
                    <CopyableHash
                      hash={verificationResult.expected_sha256}
                      label="Expected SHA-256"
                      className="text-slate-800"
                    />
                  </div>
                  <div className="flex items-center gap-1.5 font-mono">
                    <span className="text-slate-500 shrink-0">Computed SHA-256: </span>
                    <CopyableHash
                      hash={verificationResult.computed_sha256}
                      label="Computed SHA-256"
                      className={verificationResult.status === 'VERIFIED_INTACT' ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}
                    />
                  </div>
                  {verificationResult.tamper_details && (
                    <div className="mt-1 pt-1 border-t border-slate-200 text-red-700 font-mono text-[10px]">
                      First Altered Byte Offset: {verificationResult.tamper_details.first_altered_byte_offset} (Expected: {verificationResult.tamper_details.expected_byte_hex}, Got: {verificationResult.tamper_details.altered_byte_hex})
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Modal Footer */}
        <div className="flex items-center justify-end pt-2 border-t border-slate-100">
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium text-xs transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
