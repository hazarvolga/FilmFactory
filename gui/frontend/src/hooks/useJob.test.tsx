import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { JobsModal } from '../components/JobsModal';
import { useConfirmedJob, useJobSubscription } from './useJob';
import type { JobSummary } from '../types';

const { subscribeJobLogsMock } = vi.hoisted(() => ({
  subscribeJobLogsMock: vi.fn(),
}));

vi.mock('../api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api')>();
  return {
    ...actual,
    subscribeJobLogs: subscribeJobLogsMock,
  };
});

afterEach(() => {
  vi.unstubAllGlobals();
  subscribeJobLogsMock.mockReset();
});

describe('SSE EventSource abonelik temizliği', () => {
  it('useConfirmedJob unmount olunca ve yeni iş açılınca önceki aboneliği kapatır', async () => {
    const unsub1 = vi.fn();
    const unsub2 = vi.fn();
    subscribeJobLogsMock.mockReturnValueOnce(unsub1).mockReturnValueOnce(unsub2);

    let callIdx = 0;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_input: string | URL, init?: RequestInit) => {
        const body = init?.body ? JSON.parse(String(init.body)) : {};
        if (body.dry_run) {
          return {
            ok: true,
            status: 200,
            text: async () => JSON.stringify({ confirm_token: `tok-${++callIdx}` }),
          } as Response;
        }
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({ job_id: `job-${callIdx}` }),
        } as Response;
      }),
    );

    const { result, unmount } = renderHook(() => useConfirmedJob(vi.fn()));

    await act(async () => {
      await result.current.prepare('/api/test', {}, 'İş 1');
    });
    await act(async () => {
      await result.current.confirm();
    });
    expect(subscribeJobLogsMock).toHaveBeenCalledTimes(1);
    expect(unsub1).not.toHaveBeenCalled();

    await act(async () => {
      await result.current.prepare('/api/test', {}, 'İş 2');
    });
    await act(async () => {
      await result.current.confirm();
    });
    expect(unsub1).toHaveBeenCalledTimes(1);
    expect(subscribeJobLogsMock).toHaveBeenCalledTimes(2);

    unmount();
    expect(unsub2).toHaveBeenCalledTimes(1);
  });

  it('JobsModal başka iş günlüğü açılınca ve modal kapanınca önceki aboneliği kapatır', async () => {
    const unsub1 = vi.fn();
    const unsub2 = vi.fn();
    subscribeJobLogsMock.mockReturnValueOnce(unsub1).mockReturnValueOnce(unsub2);

    const jobs: JobSummary[] = [
      {
        job_id: 'j1',
        subcommand: 'kod',
        command_label: 'Kod 1',
        slug: 'demo',
        is_gpu: false,
        status: 'running',
        exit_code: null,
        started_at: '2026-11-29T10:00:00Z',
        ended_at: null,
        line_count: 1,
      },
      {
        job_id: 'j2',
        subcommand: 'kod',
        command_label: 'Kod 2',
        slug: 'demo',
        is_gpu: false,
        status: 'running',
        exit_code: null,
        started_at: '2026-11-29T10:01:00Z',
        ended_at: null,
        line_count: 1,
      },
    ];

    const { unmount } = render(<JobsModal jobs={jobs} onClose={vi.fn()} onRefresh={vi.fn()} />);

    const buttons = screen.getAllByRole('button', { name: 'Gunluk' });
    await userEvent.click(buttons[0]);
    await waitFor(() => {
      expect(subscribeJobLogsMock).toHaveBeenCalledWith('j1', expect.any(Function));
    });

    await userEvent.click(buttons[1]);
    expect(unsub1).toHaveBeenCalledTimes(1);
    expect(subscribeJobLogsMock).toHaveBeenCalledWith('j2', expect.any(Function));

    unmount();
    expect(unsub2).toHaveBeenCalledTimes(1);
  });

  it('useConfirmedJob 409 Conflict aldığında busyNotice alanını doldurur ve temizleyebilir', async () => {
    const detail = 'Yerel AI/GPU motoru meşgul: MiniMax H3 Çekim (22 sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. Kimin başlattığını ve kuyruğu \'Arka plan işleri\' penceresinde görebilirsiniz.';
    const notify = vi.fn();
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: false,
        status: 409,
        statusText: 'Conflict',
        text: async () => JSON.stringify({ detail }),
      }) as Response),
    );

    const { result } = renderHook(() => useConfirmedJob(notify));

    await act(async () => {
      await result.current.prepare('/api/projects/demo/keyframes/generate', { shot_id: 'S01' }, 'S01 keyframe');
    });

    expect(result.current.busyNotice).toBe(detail);
    expect(result.current.pending).toBeNull();
    expect(notify).toHaveBeenCalledWith(detail);

    act(() => {
      result.current.clearBusyNotice();
    });
    expect(result.current.busyNotice).toBeNull();
  });
});

describe('useJobSubscription bağlantı kesildikten sonra', () => {
  it('unmount sonrası gelen subscribe çağrısı EventSource açmaz', () => {
    const unsub = vi.fn();
    subscribeJobLogsMock.mockReturnValue(unsub);
    const { result, unmount } = renderHook(() => useJobSubscription());
    const { subscribe } = result.current;
    unmount();
    subscribe('gec-is', vi.fn());
    expect(subscribeJobLogsMock).not.toHaveBeenCalled();
  });

  it('bağlıyken abone olur ve unmount aboneliği kapatır', () => {
    const unsub = vi.fn();
    subscribeJobLogsMock.mockReturnValue(unsub);
    const { result, unmount } = renderHook(() => useJobSubscription());
    result.current.subscribe('is-1', vi.fn());
    expect(subscribeJobLogsMock).toHaveBeenCalledTimes(1);
    unmount();
    expect(unsub).toHaveBeenCalledTimes(1);
  });

  it('useConfirmedJob: başlatma yanıtı unmount sonrası gelirse abonelik açılmaz', async () => {
    let coz: (r: Response) => void = () => undefined;
    vi.stubGlobal('fetch', vi.fn(async (_u: string | URL, init?: RequestInit) => {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      if (body.dry_run) return { ok: true, status: 200, text: async () => JSON.stringify({ confirm_token: 't' }) } as Response;
      return new Promise<Response>((r) => { coz = r; });
    }));
    const { result, unmount } = renderHook(() => useConfirmedJob(vi.fn()));
    await act(async () => { await result.current.prepare('/api/test', {}, 'İş'); });
    let bitti: Promise<void> = Promise.resolve();
    act(() => { bitti = result.current.confirm(); });
    unmount();
    coz({ ok: true, status: 200, text: async () => JSON.stringify({ job_id: 'gec' }) } as Response);
    await bitti;
    expect(subscribeJobLogsMock).not.toHaveBeenCalled();
  });
});
