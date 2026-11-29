import React, { useRef, useState } from 'react';
import { FileCheck2, Upload, X } from 'lucide-react';
import { formatFileSize, UploadKind, validateUploadFile } from '../utils/fileValidation';

export interface FileDropzoneProps {
  kind: UploadKind;
  file: File | null;
  onFileSelect: (file: File | null) => void;
  onValidationError?: (message: string) => void;
  accept: string;
  label?: string;
  hint: string;
  disabled?: boolean;
}

export const FileDropzone: React.FC<FileDropzoneProps> = ({
  kind,
  file,
  onFileSelect,
  onValidationError,
  accept,
  label = 'Drag and drop file here, or click to browse',
  hint,
  disabled = false,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [inlineError, setInlineError] = useState<string | null>(null);

  const acceptCandidate = (candidate: File | null) => {
    if (!candidate) return;
    const err = validateUploadFile(candidate, kind);
    if (err) {
      setInlineError(err);
      onFileSelect(null);
      if (inputRef.current) inputRef.current.value = '';
      onValidationError?.(err);
      return;
    }
    setInlineError(null);
    onFileSelect(candidate);
  };

  const handleClear = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    setInlineError(null);
    onFileSelect(null);
    if (inputRef.current) inputRef.current.value = '';
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!disabled && !isDragging) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.currentTarget.contains(e.relatedTarget as Node | null)) return;
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (disabled) return;
    const dropped = e.dataTransfer.files?.[0] ?? null;
    acceptCandidate(dropped);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (disabled) return;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      inputRef.current?.click();
    }
  };

  return (
    <div className="space-y-1.5">
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-disabled={disabled}
        aria-label={label}
        onClick={() => {
          if (!disabled) inputRef.current?.click();
        }}
        onKeyDown={handleKeyDown}
        onDragOver={handleDragOver}
        onDragEnter={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`relative rounded-lg border-2 border-dashed px-3.5 py-3 transition-colors select-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
          disabled
            ? 'opacity-50 cursor-not-allowed border-slate-200 bg-slate-50'
            : isDragging
            ? 'border-sky-400 bg-sky-500/10 cursor-copy'
            : file
            ? 'border-emerald-300 bg-emerald-50/40 cursor-pointer hover:border-emerald-400'
            : 'border-slate-300 bg-white hover:border-sky-400 hover:bg-slate-50/70 cursor-pointer'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          disabled={disabled}
          onChange={(e) => acceptCandidate(e.target.files?.[0] ?? null)}
          className="sr-only"
          tabIndex={-1}
        />

        {file ? (
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="p-1.5 rounded-md bg-emerald-100 text-emerald-700 border border-emerald-200 shrink-0">
                <FileCheck2 className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <div
                  title={file.name}
                  className="text-xs font-semibold text-slate-900 truncate"
                >
                  {file.name}
                </div>
                <div className="text-[11px] text-slate-500 font-mono tabular-nums">
                  {formatFileSize(file.size)} · Ready to submit
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={handleClear}
              disabled={disabled}
              aria-label={`Clear selected file ${file.name}`}
              title="Clear selection"
              className="p-1 rounded-md border border-slate-200 bg-white hover:bg-red-50 hover:border-red-300 text-slate-500 hover:text-red-700 transition-colors shrink-0"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-3">
            <div
              className={`p-2 rounded-md border shrink-0 transition-colors ${
                isDragging
                  ? 'bg-sky-100 text-sky-700 border-sky-300'
                  : 'bg-slate-50 text-slate-500 border-slate-200'
              }`}
            >
              <Upload className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-medium text-slate-800">{label}</div>
              <div className="text-[11px] text-slate-500">{hint}</div>
            </div>
          </div>
        )}
      </div>

      {inlineError && (
        <div role="alert" className="text-[11px] text-red-700 bg-red-50 border border-red-200 rounded px-2.5 py-1.5">
          {inlineError}
        </div>
      )}
    </div>
  );
};
