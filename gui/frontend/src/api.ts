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
  yazimBildir(url, init?.method);
  return data as T;
}

/** Bir filme başarıyla yazılınca (GET/HEAD dışı `apiFetch`) çağrılır; argüman film kimliği (çözülmüş). */
export type YazimDinleyici = (slug: string) => void;

const yazimDinleyicileri = new Set<YazimDinleyici>();

/**
 * `/api/projects/<slug>/…` adresine başarılı her yazımı dinler (ör. sayfa düzeyi kolon önbelleği o filmi bayat sayar).
 * Ekranların kodu değişmez: yazım `apiFetch`ten geçtiği sürece duyulur. Dönen işlev aboneliği kaldırır.
 */
export function yazimDinle(f: YazimDinleyici): () => void {
  yazimDinleyicileri.add(f);
  return () => { yazimDinleyicileri.delete(f); };
}

const FILM_YOLU = /^\/api\/projects\/([^/?#]+)\//;

function yazimBildir(url: string, method: string | undefined): void {
  const m = (method ?? 'GET').toUpperCase();
  if (m === 'GET' || m === 'HEAD' || yazimDinleyicileri.size === 0) return;
  const eslesme = FILM_YOLU.exec(url);
  if (!eslesme) return;
  let slug = eslesme[1];
  try { slug = decodeURIComponent(slug); } catch { /* bozuk kodlama: ham kimlik */ }
  for (const f of [...yazimDinleyicileri]) {
    try { f(slug); } catch { /* bir dinleyicinin hatası yanıtı ve diğerlerini etkilemez */ }
  }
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
