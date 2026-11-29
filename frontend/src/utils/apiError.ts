export async function extractApiError(res: Response, fallback: string): Promise<string> {
  try {
    const body: unknown = await res.json();
    if (body && typeof body === 'object') {
      const rec = body as Record<string, unknown>;
      if (typeof rec.detail === 'string' && rec.detail.trim()) {
        return rec.detail;
      }
      if (Array.isArray(rec.detail) && rec.detail.length > 0) {
        const msgs = rec.detail
          .map((item) => {
            if (item && typeof item === 'object' && 'msg' in item) {
              return String((item as Record<string, unknown>).msg);
            }
            return String(item);
          })
          .filter(Boolean);
        if (msgs.length > 0) return msgs.join('; ');
      }
      if (typeof rec.message === 'string' && rec.message.trim()) {
        return rec.message;
      }
    }
  } catch {
    // ignore non-JSON body
  }
  return `${fallback} (HTTP ${res.status})`;
}

export function errorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message.trim()) {
    return err.message;
  }
  return fallback;
}
