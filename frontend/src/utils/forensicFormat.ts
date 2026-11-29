/**
 * Shared formatting helpers for cryptographic hashes and WGS84 coordinates.
 */

export function truncateHash(hash?: string | null, head = 8, tail = 8): string {
  if (!hash) return '—';
  const trimmed = hash.trim();
  if (!trimmed) return '—';
  if (trimmed.length <= head + tail + 3) return trimmed;
  return `${trimmed.slice(0, head)}…${trimmed.slice(-tail)}`;
}

export function formatWgs84(
  lat?: number | null,
  lon?: number | null,
  decimals = 4,
): string | null {
  if (
    typeof lat !== 'number' ||
    typeof lon !== 'number' ||
    !Number.isFinite(lat) ||
    !Number.isFinite(lon)
  ) {
    return null;
  }
  const latHemi = lat >= 0 ? 'N' : 'S';
  const lonHemi = lon >= 0 ? 'E' : 'W';
  return `${Math.abs(lat).toFixed(decimals)}° ${latHemi}, ${Math.abs(lon).toFixed(decimals)}° ${lonHemi}`;
}
