import React, { useState } from 'react';
import { SealedCertificate } from '../types';
import { extractApiError, errorMessage } from '../utils/apiError';
import { formatIstDateTime, formatIstTime, formatUtcIso } from '../utils/timeFormat';
import {
  Lock,
  Download,
  ShieldCheck,
  FileCheck,
  Hash,
  Terminal,
  CheckCircle2,
  XCircle,
  Loader2
} from 'lucide-react';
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
  sealedEvidence: SealedCertificate | null;
  onSealBuffer: () => void;
  isSealing: boolean;
  ringBufferCount: number;
  onNotify?: (type: 'success' | 'warning' | 'error', message: string) => void;
}

export const EvidenceVaultView: React.FC<Props> = ({
  sealedEvidence,
  onSealBuffer,
  isSealing,
  ringBufferCount,
  onNotify
}) => {
  const [isVerifying, setIsVerifying] = useState(false);
  const [verificationResult, setVerificationResult] = useState<VerificationResult | null>(null);
  const [candidateFile, setCandidateFile] = useState<File | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const evId = sealedEvidence?.evidence_id ?? '';

  // 1. Verify original stored evidence file on disk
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

  // 2. User candidate file upload for independent cryptographic re-hashing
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
    <div className="space-y-4">
      {/* 1. Header Banner */}
      <div className="bg-white p-5 rounded-lg border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">Evidence vault</h2>
            <span className="px-2 py-0.5 rounded text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
              SHA-256 integrity checks
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Seal recent frames and compare an exported bundle against its recorded SHA-256 digest.
            Airborne circular buffers are cryptographically hashed in volatile RAM to preserve chain-of-custody without unauthorized storage writes.
          </p>
        </div>

        {/* Circular RAM Buffer Lock CTA */}
        <div className="flex items-center gap-3 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
          <div className="text-xs text-right hidden sm:block">
            <div className="text-slate-500 text-[11px]">Volatile Ring Buffer:</div>
            <div className="font-semibold text-slate-900 font-mono tabular-nums min-w-[92px]">
              {ringBufferCount} / 450 frames
            </div>
          </div>
          <button
            onClick={onSealBuffer}
            disabled={isSealing || !ringBufferCount}
            aria-busy={isSealing}
            className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold shadow-sm transition-colors disabled:opacity-50"
          >
            {isSealing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4" />}
            <span>{isSealing ? 'Sealing Cryptographic Buffer...' : 'Seal buffered frames'}</span>
          </button>
        </div>
      </div>

      {/* 2. Sealed Evidence Certificate Card */}
      {sealedEvidence ? (
        <div className="bg-white p-5 rounded-lg border border-slate-200 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <FileCheck className="w-5 h-5 text-emerald-600" />
                <h3 className="font-bold text-slate-900 text-base">
                  Sealed evidence: {sealedEvidence.evidence_id}
                </h3>
                <CopyButton value={sealedEvidence.evidence_id} label="Evidence ID" />
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">
                  <CheckCircle2 className="w-3 h-3 text-emerald-700 shrink-0" />
                  <span>SEALED</span>
                </span>
              </div>
              <div className="text-xs text-slate-500 mt-0.5 flex flex-wrap items-center gap-1.5">
                <span className="inline-flex items-center gap-1">
                  <span>Mission:</span>
                  <span className="text-slate-700 font-medium font-mono tabular-nums">{sealedEvidence.mission_id}</span>
                  <CopyButton value={sealedEvidence.mission_id} label="Mission ID" />
                </span>
                <span>·</span>
                <span>
                  Device: <span className="text-slate-700 font-medium">{sealedEvidence.device_identifier}</span>
                </span>
                <span>·</span>
                <span>
                  Sealed At (UTC):{' '}
                  <span
                    title={`IST: ${formatIstDateTime(sealedEvidence.sealed_utc)}`}
                    className="text-slate-700 font-medium font-mono tabular-nums"
                  >
                    {formatUtcIso(sealedEvidence.sealed_utc)}
                  </span>{' '}
                  <span className="text-slate-500 font-mono tabular-nums">({formatIstTime(sealedEvidence.sealed_utc)})</span>
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <a
                href={`/api/v1/evidence/${sealedEvidence.evidence_id}/download_pdf`}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium transition-colors shadow-xs"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download integrity report</span>
              </a>
              <a className="text-xs font-semibold text-blue-700 underline" href={`/api/v1/evidence/${encodeURIComponent(evId)}/bundle`} download>
                Download sealed bundle
              </a>
            </div>
          </div>

          {/* Cryptographic Ledger Details Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="text-slate-500 font-medium flex items-center gap-1">
                <Hash className="w-3.5 h-3.5 text-blue-600" />
                <span>Sealed bundle SHA-256</span>
              </div>
              <div className="font-mono text-slate-900 text-[11px] bg-white p-2 rounded border border-slate-200">
                <CopyableHash
                  hash={sealedEvidence.raw_file_sha256}
                  label="BSA-2023 SHA-256 hash"
                  className="text-slate-900"
                />
              </div>
              <div className="text-[11px] text-slate-500 font-mono tabular-nums">
                File Size: <span className="font-semibold text-slate-700">{sealedEvidence.raw_file_size_bytes} bytes</span> ·
                Total Frames: <span className="font-semibold text-slate-700">{sealedEvidence.total_frames_sealed}</span>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="text-slate-500 font-medium flex items-center gap-1">
                <Hash className="w-3.5 h-3.5 text-emerald-600" />
                <span>SHA-256 of concatenated frame digests</span>
              </div>
              <div className="font-mono text-slate-900 text-[11px] bg-white p-2 rounded border border-slate-200">
                <CopyableHash
                  hash={sealedEvidence.merkle_root_sha256}
                  label="Frame aggregate SHA-256"
                  className="text-slate-900"
                />
              </div>
              <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
                <span>Chained Ledger Hash:</span>
                <CopyableHash
                  hash={sealedEvidence.chained_ledger_sha256}
                  label="Chained ledger SHA-256"
                  className="text-slate-700"
                />
              </div>
            </div>
          </div>

          <p className="text-sm text-slate-600 font-mono tabular-nums">
            Unsigned integrity report · {sealedEvidence.total_frames_sealed} frames over {sealedEvidence.buffer_duration_seconds.toFixed(3)} seconds of ingestion.
          </p>

          {/* 3. Live Bitstream Tamper Verification Section */}
          <div className="mt-4 pt-4 border-t border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <div className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <Terminal className="w-4 h-4 text-blue-600" />
                <span>File integrity verification</span>
              </div>
              <button
                onClick={handleVerifyOriginalDisk}
                disabled={isVerifying}
                aria-busy={isVerifying}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200 text-xs font-semibold transition-colors disabled:opacity-50"
              >
                {isVerifying ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
                <span>{isVerifying ? 'Verifying...' : 'Verify Stored Record on Disk'}</span>
              </button>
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
                  className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-md bg-slate-900 hover:bg-slate-800 text-white font-medium text-xs transition-colors disabled:opacity-40"
                >
                  {isVerifying && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>{isVerifying ? 'Hashing...' : 'Upload & Verify'}</span>
                </button>
              </div>
            </form>

            {errorMsg && (
              <div className="p-3 rounded-md bg-red-50 border border-red-200 text-red-800 text-xs">
                {errorMsg}
              </div>
            )}

            {/* Verification Result */}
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
                  <div className="space-y-1 text-xs flex-1">
                    <div className="font-bold text-sm text-slate-900">
                      {verificationResult.status === 'VERIFIED_INTACT'
                        ? 'Digest matches sealed bundle'
                        : 'Digest differs from sealed bundle'}
                    </div>
                    <div className="text-slate-600 leading-relaxed text-[11px]">
                      {verificationResult.message}
                    </div>
                    <div className="pt-2 font-mono text-[11px] space-y-1 bg-white/70 p-2.5 rounded border border-slate-200">
                      <div className="truncate">
                        <span className="text-slate-500">File: </span>
                        <span className="text-slate-800">{verificationResult.filename} ({verificationResult.candidate_size_bytes} bytes)</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-slate-500 shrink-0">Expected SHA-256: </span>
                        <CopyableHash
                          hash={verificationResult.expected_sha256}
                          label="Expected SHA-256"
                          className="text-slate-800"
                        />
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-slate-500 shrink-0">Computed SHA-256: </span>
                        <CopyableHash
                          hash={verificationResult.computed_sha256}
                          label="Computed SHA-256"
                          className={verificationResult.status === 'VERIFIED_INTACT' ? 'text-emerald-700 font-bold' : 'text-red-700 font-bold'}
                        />
                      </div>
                      {verificationResult.tamper_details && (
                        <div>
                          First differing byte at offset {verificationResult.tamper_details.first_altered_byte_offset}
                          {' '}({verificationResult.tamper_details.expected_byte_hex} → {verificationResult.tamper_details.altered_byte_hex})
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="bg-white p-10 rounded-lg border border-dashed border-slate-300 text-center text-slate-500 text-xs flex flex-col items-center gap-2">
          <div className="p-2.5 rounded-full bg-blue-50 border border-blue-200 text-blue-700">
            <Lock className="w-5 h-5" />
          </div>
          <div className="font-semibold text-slate-900">
            No BSA-2023 evidence bundle locked in vault yet
          </div>
          <div className="text-[11px] text-slate-500">
            Next step: Click &quot;Seal buffered frames&quot; above once the volatile RAM ring buffer captures frames to freeze SHA-256 chain custody.
          </div>
        </div>
      )}
    </div>
  );
};
