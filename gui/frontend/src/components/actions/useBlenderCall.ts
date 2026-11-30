import { useCallback, useState } from 'react';
import { apiFetch } from '../../api';
import { describeBlenderError } from '../../lib/blenderErrors';

export interface BlenderCallState<T> {
  running: boolean;
  result: T | null;
  error: string | null;
  /** 409: başka bir GPU işi sürüyor. */
  busy: boolean;
  run: (url: string, body?: unknown) => Promise<T | null>;
  clear: () => void;
}

/** Blender uçları işi eşzamanlı yürütür (~180 sn'ye kadar): arka plan işi yok, istek bitene kadar uzun bekleme göstergesi. */
export function useBlenderCall<T>(fallbackError: string): BlenderCallState<T> {
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (url: string, body?: unknown) => {
    setRunning(true);
    setError(null);
    setBusy(false);
    setResult(null);
    try {
      const res = await apiFetch<T>(url, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
      setResult(res);
      return res;
    } catch (err) {
      const f = describeBlenderError(err, fallbackError);
      setBusy(f.busy);
      setError(f.message);
      return null;
    } finally {
      setRunning(false);
    }
  }, [fallbackError]);

  const clear = useCallback(() => { setResult(null); setError(null); setBusy(false); }, []);
  return { running, result, error, busy, run, clear };
}

/** Sonuç sözlüğündeki dosya yolu benzeri metinleri (kısa özet için) ayıklar. */
export function pathValues(result: unknown, limit = 3): string[] {
  if (!result || typeof result !== 'object') return [];
  return Object.values(result as Record<string, unknown>)
    .filter((v): v is string => typeof v === 'string' && /[\\/]/.test(v) && v.length < 300)
    .slice(0, limit);
}
