const IST_TIME_FMT = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
});

const IST_DATE_TIME_FMT = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  year: 'numeric',
  month: 'short',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
});

function parseDateSafe(input?: string | number | Date | null): Date | null {
  if (input === undefined || input === null || input === '') return null;
  const d = input instanceof Date ? input : new Date(input);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatIstTime(input?: string | number | Date | null): string {
  const d = parseDateSafe(input);
  if (!d) return '— IST';
  return `${IST_TIME_FMT.format(d)} IST`;
}

export function formatIstDateTime(input?: string | number | Date | null): string {
  const d = parseDateSafe(input);
  if (!d) return '— IST';
  return `${IST_DATE_TIME_FMT.format(d)} IST`;
}

export function formatUtcIso(input?: string | number | Date | null): string {
  if (typeof input === 'string' && input.trim()) {
    const parsed = parseDateSafe(input);
    if (!parsed) return input;
    return parsed.toISOString();
  }
  const d = parseDateSafe(input);
  return d ? d.toISOString() : '— UTC';
}
