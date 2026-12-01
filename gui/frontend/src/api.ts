export class ApiError extends Error {
  status: number;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

export function isBusyConflictError(err: unknown): err is ApiError {
  return err instanceof ApiError && err.status === 409;
}

const BUSY_DESEN = /(?:şu anda )?meşgul: (.+) \((\d+) sn\)/;

/** 409 meşgul iletisinden etiket ve süreyi çözer (eski "şu anda meşgul" metni de); çözemezse null. */
export function busyAyrintisi(err: unknown): { etiket: string; sn: number } | null {
  if (!isBusyConflictError(err)) return null;
  const m = BUSY_DESEN.exec(err.message);
  return m ? { etiket: m[1], sn: Number(m[2]) } : null;
}

export async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  });
  const text = await resp.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!resp.ok) {
    throw new ApiError(resp.status, String(data.detail || resp.statusText || 'Beklenmeyen hata'));
  }
  return data as T;
}

export function mediaUrl(slug: string, relPath: string): string {
  return `/api/media/${encodeURIComponent(slug)}/${relPath
    .split('/')
    .map((p) => encodeURIComponent(p))
    .join('/')}`;
}

export function subscribeJobLogs(
  jobId: string,
  onEvent: (ev: { type: string; line?: string; status?: string; exit_code?: number }) => void,
): () => void {
  const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/stream`);
  let closed = false;
  const finish = () => {
    closed = true;
    es.close();
  };
  es.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data);
      onEvent(parsed);
      if (parsed.type === 'done' || parsed.type === 'error') {
        finish();
      }
    } catch {
      // ignore malformed log chunk
    }
  };
  es.onerror = () => {
    if (closed) return;
    finish();
    onEvent({ type: 'error', status: 'error', line: 'İş günlüğü bağlantısı kesildi.' });
  };
  return finish;
}
