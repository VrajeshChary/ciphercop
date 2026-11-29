import React from 'react';
import { AlertTriangle, CheckCircle2, X, XCircle } from 'lucide-react';

export type ToastTone = 'success' | 'warning' | 'error';

export interface ToastItem {
  id: string;
  type: ToastTone;
  message: string;
}

interface Props {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

const TONE_STYLES: Record<ToastTone, { container: string; icon: React.ReactNode }> = {
  success: {
    container: 'bg-emerald-50 border-emerald-300 text-emerald-950',
    icon: <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />,
  },
  warning: {
    container: 'bg-amber-50 border-amber-300 text-amber-950',
    icon: <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />,
  },
  error: {
    container: 'bg-red-50 border-red-300 text-red-950',
    icon: <XCircle className="w-4 h-4 text-red-600 shrink-0" />,
  },
};

export const ToastContainer: React.FC<Props> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      aria-label="Notifications"
      className="fixed bottom-12 right-5 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none"
    >
      {toasts.slice(-3).map((toast) => {
        const style = TONE_STYLES[toast.type] || TONE_STYLES.error;
        return (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex items-center justify-between gap-2.5 px-3 py-2 rounded-md border shadow-lg text-xs ${style.container}`}
          >
            <div className="flex items-center gap-2 min-w-0">
              {style.icon}
              <span className="truncate font-medium" title={toast.message}>
                {toast.message}
              </span>
            </div>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Dismiss notification"
              title="Dismiss notification"
              className="text-slate-500 hover:text-slate-900 shrink-0 p-0.5 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
