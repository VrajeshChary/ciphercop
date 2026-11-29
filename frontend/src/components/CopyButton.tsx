import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { formatWgs84, truncateHash } from '../utils/forensicFormat';

export interface CopyButtonProps {
  value?: string | null;
  label?: string;
  className?: string;
}

async function writeTextWithFallback(text: string): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback below when Clipboard API is blocked by permissions or insecure origin.
    }
  }

  if (typeof document === 'undefined') return false;
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', 'true');
  textarea.style.position = 'fixed';
  textarea.style.left = '-9999px';
  textarea.style.top = '0';
  textarea.style.opacity = '0';
  textarea.style.pointerEvents = 'none';
  document.body.appendChild(textarea);
  try {
    textarea.focus();
    textarea.select();
    textarea.setSelectionRange(0, text.length);
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    document.body.removeChild(textarea);
  }
}

export const CopyButton: React.FC<CopyButtonProps> = ({
  value,
  label = 'value',
  className = '',
}) => {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
    };
  }, []);

  const normalized = value?.trim() ?? '';

  const handleCopy = useCallback(
    async (e: React.MouseEvent<HTMLButtonElement>) => {
      e.stopPropagation();
      if (!normalized) return;
      const ok = await writeTextWithFallback(normalized);
      if (!ok) return;
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      setCopied(true);
      timerRef.current = window.setTimeout(() => {
        setCopied(false);
        timerRef.current = null;
      }, 1800);
    },
    [normalized],
  );

  return (
    <button
      type="button"
      onClick={handleCopy}
      disabled={!normalized}
      aria-label={copied ? `${label} copied` : `Copy ${label}`}
      title={copied ? 'Copied!' : normalized ? `Copy ${label}: ${normalized}` : `No ${label} available`}
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded border text-[10px] font-sans font-medium leading-none transition-colors shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 disabled:opacity-40 disabled:cursor-not-allowed ${
        copied
          ? 'bg-emerald-50 text-emerald-700 border-emerald-300'
          : 'bg-white hover:bg-slate-100 text-slate-600 hover:text-slate-900 border-slate-200'
      } ${className}`}
    >
      {copied ? (
        <>
          <Check className="w-3 h-3 text-emerald-600 shrink-0" />
          <span>Copied ✓</span>
        </>
      ) : (
        <Copy className="w-3 h-3 shrink-0" />
      )}
    </button>
  );
};

export interface CopyableHashProps {
  hash?: string | null;
  label?: string;
  className?: string;
}

export const CopyableHash: React.FC<CopyableHashProps> = ({
  hash,
  label = 'SHA-256 hash',
  className = '',
}) => {
  const full = hash?.trim() ?? '';
  if (!full) {
    return <span className={`font-mono tabular-nums text-slate-400 ${className}`}>—</span>;
  }
  return (
    <span className={`inline-flex items-center gap-1.5 min-w-0 max-w-full ${className}`}>
      <span
        title={full}
        className="font-mono tabular-nums truncate select-all cursor-help"
      >
        {truncateHash(full)}
      </span>
      <CopyButton value={full} label={label} />
    </span>
  );
};

export interface CopyableCoordsProps {
  lat?: number | null;
  lon?: number | null;
  className?: string;
}

export const CopyableCoords: React.FC<CopyableCoordsProps> = ({
  lat,
  lon,
  className = '',
}) => {
  const formatted = formatWgs84(lat, lon);
  return (
    <span className={`inline-flex items-center gap-1 min-w-0 ${className}`}>
      <span
        title={formatted ?? 'Awaiting GPS'}
        className="font-mono tabular-nums truncate"
      >
        {formatted ?? '—° N, —° E'}
      </span>
      <CopyButton value={formatted} label="WGS84 coordinates" />
    </span>
  );
};
