export type HealthStatus = 'ok' | 'degraded' | 'error';

export interface Health {
  status: HealthStatus;
  issues: string[];
  sinema_version: string;
}

const STATUSES: HealthStatus[] = ['ok', 'degraded', 'error'];

/**
 * /api/health answers HTTP 503 with a full body when status is "error"; apiFetch throws on non-2xx
 * and would drop that body, so health uses its own fetch and always reads the body.
 */
export async function fetchHealth(): Promise<Health> {
  let resp: Response;
  try {
    resp = await fetch('/api/health');
  } catch {
    return { status: 'error', issues: ['Sunucuya ulaşılamadı'], sinema_version: '' };
  }
  let body: Record<string, unknown> = {};
  try {
    const text = await resp.text();
    body = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    body = {};
  }
  const raw = body.status;
  const status: HealthStatus = STATUSES.includes(raw as HealthStatus) ? (raw as HealthStatus) : resp.ok ? 'ok' : 'error';
  const issues = Array.isArray(body.issues) ? body.issues.map(String) : [];
  if (issues.length === 0 && status === 'error' && !STATUSES.includes(raw as HealthStatus)) {
    issues.push(`Sağlık denetimi HTTP ${resp.status} döndürdü`);
  }
  return { status, issues, sinema_version: typeof body.sinema_version === 'string' ? body.sinema_version : '' };
}

export const HEALTH_LABEL: Record<HealthStatus, string> = {
  ok: 'Sistem sağlıklı',
  degraded: 'Sistem kısmen sağlıklı',
  error: 'Sistem hatalı',
};
