const STATUS_HINTS: Record<number, string> = {
  401: 'Authentication required or invalid credentials',
  409: 'Action blocked by workflow state or duplicate ID',
  413: 'Uploaded file exceeds maximum allowed size limit',
  415: 'Unsupported media file type or invalid file header',
  422: 'Validation error or corrupt media payload rejected',
  429: 'Rate limit exceeded — please wait a moment and retry',
  503: 'Live stream or upstream service temporarily unavailable',
};

function stringifyDetail(value: unknown): string {
  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (trimmed && trimmed !== '[object Object]') {
      return trimmed;
    }
    return '';
  }
  if (Array.isArray(value)) {
    const parts = value
      .map((item) => {
        if (item && typeof item === 'object') {
          const obj = item as Record<string, unknown>;
          const loc = Array.isArray(obj.loc) ? obj.loc.filter((s) => s !== 'body').join('.') : '';
          const msg = typeof obj.msg === 'string' ? obj.msg : stringifyDetail(obj.detail ?? obj.message);
          if (loc && msg) return `${loc}: ${msg}`;
          if (msg) return msg;
        }
        return stringifyDetail(item);
      })
      .filter(Boolean);
    return parts.join('; ');
  }
  if (value && typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    const nested =
      stringifyDetail(obj.detail) ||
      stringifyDetail(obj.message) ||
      stringifyDetail(obj.msg) ||
      stringifyDetail(obj.reason);
    if (nested) return nested;
    if (typeof obj.error === 'string' && obj.error.trim()) {
      return obj.error.trim();
    }
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value);
  }
  return '';
}

export async function extractApiError(
  errOrRes: unknown,
  resOrFallback?: Response | string | null,
  maybeFallback?: string
): Promise<string> {
  let err: unknown = null;
  let res: Response | null = null;
  let fallback = 'Request failed';

  if (errOrRes instanceof Response) {
    res = errOrRes;
    if (typeof resOrFallback === 'string' && resOrFallback.trim()) {
      fallback = resOrFallback.trim();
    }
  } else {
    err = errOrRes;
    if (resOrFallback instanceof Response) {
      res = resOrFallback;
      if (typeof maybeFallback === 'string' && maybeFallback.trim()) {
        fallback = maybeFallback.trim();
      }
    } else if (typeof resOrFallback === 'string' && resOrFallback.trim()) {
      fallback = resOrFallback.trim();
    } else if (typeof maybeFallback === 'string' && maybeFallback.trim()) {
      fallback = maybeFallback.trim();
    }
  }

  if (res) {
    let rawText = '';
    try {
      rawText = await res.text();
    } catch (readErr: unknown) {
      console.warn('[apiError] Could not read response text:', readErr);
    }

    if (rawText.trim()) {
      try {
        const parsed: unknown = JSON.parse(rawText);
        if (parsed && typeof parsed === 'object') {
          const rec = parsed as Record<string, unknown>;
          const detailText = stringifyDetail(rec.detail) || stringifyDetail(rec.message);
          const errorCode = typeof rec.error === 'string' ? rec.error.trim() : '';
          if (detailText) {
            return detailText;
          }
          if (errorCode) {
            const hint = STATUS_HINTS[res.status];
            return hint ? `${hint} (${errorCode})` : errorCode;
          }
        }
      } catch (parseErr: unknown) {
        console.warn('[apiError] Non-JSON error response:', parseErr);
      }
    }

    const hint = STATUS_HINTS[res.status];
    return hint ? `${hint} (HTTP ${res.status})` : `${fallback} (HTTP ${res.status})`;
  }

  return errorMessage(err, fallback);
}

export function errorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error) {
    const msg = err.message.trim();
    if (msg && msg !== '[object Object]') {
      return msg;
    }
  }
  const extracted = stringifyDetail(err);
  if (extracted) {
    return extracted;
  }
  return fallback;
}
