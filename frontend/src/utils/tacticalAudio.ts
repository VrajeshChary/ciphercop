/**
 * Synthesized zero-asset tactical audio cues via the browser Web Audio API.
 * Defaults to muted so control rooms remain silent unless explicitly enabled.
 */

const SOUND_STORAGE_KEY = 'garudasense.soundEnabled';

export type TacticalChimeSeverity = 'critical' | 'warning';

let sharedAudioCtx: AudioContext | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  const Ctor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!sharedAudioCtx) {
    sharedAudioCtx = new Ctor();
  }
  if (sharedAudioCtx.state === 'suspended') {
    void sharedAudioCtx.resume().catch(() => {});
  }
  return sharedAudioCtx;
}

export function loadSoundPreference(): boolean {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return false;
    return window.localStorage.getItem(SOUND_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function saveSoundPreference(enabled: boolean): void {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return;
    window.localStorage.setItem(SOUND_STORAGE_KEY, enabled ? 'true' : 'false');
  } catch {
    // Ignore storage failures in private/restricted browser contexts.
  }
}

export function primeTacticalAudio(): void {
  try {
    getAudioContext();
  } catch {
    // Ignore blocked Web Audio initialization.
  }
}

/**
 * Plays a subtle 120ms 2-tone dispatch chime using pure Web Audio oscillators.
 */
export function playTacticalChime(severity: TacticalChimeSeverity): void {
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const freqs: [number, number] =
      severity === 'critical' ? [880, 1174.66] : [659.25, 783.99];
    const peakGain = severity === 'critical' ? 0.06 : 0.045;
    const toneSec = 0.06;

    freqs.forEach((freq, idx) => {
      const start = now + idx * toneSec;
      const stop = start + toneSec;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, start);

      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(peakGain, start + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0001, stop);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(start);
      osc.stop(stop + 0.005);
    });
  } catch {
    // Never break telemetry rendering if browser blocks Web Audio.
  }
}
