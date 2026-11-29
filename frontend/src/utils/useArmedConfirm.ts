import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Two-step inline confirmation hook to prevent accidental single-click destructive actions.
 * Arms on first click and reverts automatically after `timeoutMs` (default 3000ms).
 */
export function useArmedConfirm(timeoutMs = 3000) {
  const [armed, setArmed] = useState(false);
  const timerRef = useRef<number | null>(null);

  const disarm = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setArmed(false);
  }, []);

  useEffect(() => disarm, [disarm]);

  const handleStep = useCallback(
    async (action: () => Promise<void> | void) => {
      if (!armed) {
        setArmed(true);
        if (timerRef.current !== null) {
          window.clearTimeout(timerRef.current);
        }
        timerRef.current = window.setTimeout(() => {
          timerRef.current = null;
          setArmed(false);
        }, timeoutMs);
        return;
      }
      disarm();
      await action();
    },
    [armed, disarm, timeoutMs],
  );

  return { armed, disarm, handleStep };
}
