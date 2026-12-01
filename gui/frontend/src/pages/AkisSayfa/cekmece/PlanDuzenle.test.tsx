import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, detayProplari } = vi.hoisted(() => ({ apiFetch: vi.fn(), detayProplari: [] as Record<string, unknown>[] }));
vi.mock('../../../api', () => ({ apiFetch }));
vi.mock('../../../components/ShotDetail', async () => {
  const { createElement } = await import('react');
  return { ShotDetail: (p: Record<string, unknown>) => { detayProplari.push(p); return createElement('div', { 'data-testid': 'shot-detail' }); } };
});

import { PlanDuzenle } from './PlanDuzenle';

const SB = { aspect: '21:9', continuity_options: { locations: ['liman'], objects: [], characters: [] },
  shots: [{ id: 'sc01_sh01', keyframe: 'k.png' }, { id: 'sc01_sh02', keyframe: null }] };
const INTENT = { zorunlu: true, niyet_gate: null, shots: [{ id: 'sc01_sh01', state: 'ok' }] };

describe('PlanDuzenle', () => {
  beforeEach(() => {
    apiFetch.mockReset();
    detayProplari.length = 0;
    apiFetch.mockImplementation(async (url: string) => (url.endsWith('/storyboard') ? SB : url.endsWith('/intent') ? INTENT : {}));
  });

  it('ShotDetail çekmece kipinde, doğru plan ve 21:9 oranıyla bağlanır', async () => {
    const onKapat = vi.fn();
    render(<PlanDuzenle slug="f" planId="sc01_sh01" notify={vi.fn()} onKapat={onKapat} />);
    expect(await screen.findByTestId('shot-detail')).toBeInTheDocument();
    const p = detayProplari.at(-1) ?? {};
    expect(p.inline).toBe(false);
    expect((p.shot as { id: string }).id).toBe('sc01_sh01');
    expect(p.ratioClass).toBe('ratio-21x9');
    expect((p.intent as { id: string }).id).toBe('sc01_sh01');
    expect(p.continuityOptions).toEqual(SB.continuity_options);
    (p.onClose as () => void)();
    expect(onKapat).toHaveBeenCalledTimes(1);
    for (const [, init] of apiFetch.mock.calls) expect(init).toBeUndefined();
  });

  it('yüklenemezse hata satırı', async () => {
    apiFetch.mockRejectedValue(new Error('ağ yok'));
    render(<PlanDuzenle slug="f" planId="sc01_sh01" notify={vi.fn()} onKapat={vi.fn()} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Plan ayrıntısı yüklenemedi: ağ yok');
    expect(screen.queryByTestId('shot-detail')).toBeNull();
  });
});
