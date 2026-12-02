import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch, isBusyConflictError, subscribeJobLogs } from '../api';
import { bitisBildirimi } from './jobBitis';

export type JobLogEvent = { type: string; line?: string; status?: string; exit_code?: number; hata?: string };

/**
 * Manages a single SSE job log subscription, closing any prior stream and cleaning up on unmount.
 * `subscribe` calls arriving after unmount (e.g. a start response that resolves late) are ignored.
 */
export function useJobSubscription() {
  const unsubRef = useRef<(() => void) | null>(null);
  const mountedRef = useRef(false);

  const close = useCallback(() => {
    unsubRef.current?.();
    unsubRef.current = null;
  }, []);

  const subscribe = useCallback((jobId: string, onEvent: (ev: JobLogEvent) => void) => {
    if (!mountedRef.current) return;
    unsubRef.current?.();
    unsubRef.current = subscribeJobLogs(jobId, (ev) => {
      if (ev.type === 'done' || ev.type === 'error') {
        unsubRef.current = null;
      }
      onEvent(ev);
    });
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      close();
    };
  }, [close]);

  return { subscribe, close };
}

/**
 * Birden çok eşzamanlı iş aboneliği (aynı ekranda iki ayrı iş). Bileşen kapanınca açık akışların hepsi kapanır;
 * kapandıktan sonra gelen abonelik istekleri yok sayılır. Dönen işlev tek aboneliği erken kapatır.
 */
export function useJobSubscriptions() {
  const acik = useRef(new Set<() => void>());
  const mountedRef = useRef(false);
  useEffect(() => {
    mountedRef.current = true;
    const kume = acik.current;
    return () => {
      mountedRef.current = false;
      kume.forEach((kapat) => kapat());
      kume.clear();
    };
  }, []);
  return useCallback((jobId: string, onEvent: (ev: JobLogEvent) => void): (() => void) => {
    if (!mountedRef.current) return () => undefined;
    let unsub: (() => void) | null = null;
    const kapat = () => {
      acik.current.delete(kapat);
      unsub?.();
      unsub = null;
    };
    unsub = subscribeJobLogs(jobId, (ev) => {
      if (ev.type === 'done' || ev.type === 'error') {
        acik.current.delete(kapat);
        unsub = null;
      }
      onEvent(ev);
    });
    acik.current.add(kapat);
    return kapat;
  }, []);
}

interface DryRun { confirm_token: string; estimate?: string; stdout?: string }

/** Two-step GPU job: dry run first (shows the estimate), then start with the confirm token. */
export function useConfirmedJob(notify: (m: string) => void, onJobStarted?: (id: string) => void) {
  const [pending, setPending] = useState<{ url: string; body: object; dry: DryRun; label: string } | null>(null);
  const [log, setLog] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const { subscribe: subscribeJob } = useJobSubscription();

  const clearBusyNotice = useCallback(() => setBusyNotice(null), []);

  const prepare = useCallback(async (url: string, body: object, label: string) => {
    setBusyNotice(null);
    try {
      const dry = await apiFetch<DryRun>(url, { method: 'POST', body: JSON.stringify({ ...body, dry_run: true }) });
      setPending({ url, body, dry, label });
    } catch (err: unknown) {
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
        notify(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Kuru calistirma basarisiz');
      }
    }
  }, [notify]);

  const confirm = useCallback(async (onDone?: () => void) => {
    if (!pending) return;
    const { url, body, dry, label } = pending;
    setPending(null);
    setBusyNotice(null);
    try {
      const res = await apiFetch<{ job_id: string }>(url, {
        method: 'POST', body: JSON.stringify({ ...body, dry_run: false, confirm_token: dry.confirm_token }),
      });
      setRunning(true);
      setLog([`${label} basladi...`]);
      onJobStarted?.(res.job_id);
      subscribeJob(res.job_id, (ev) => {
        if (ev.line) setLog((prev) => [...prev.slice(-12), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          setRunning(false);
          notify(bitisBildirimi(label, ev));
          onDone?.();
        }
      });
    } catch (err: unknown) {
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
        notify(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Is baslatilamadi');
      }
    }
  }, [pending, notify, onJobStarted, subscribeJob]);

  return { pending, cancel: () => setPending(null), prepare, confirm, log, running, busyNotice, clearBusyNotice };
}
