import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { OtoStatus } from '../types';
import { AutopilotBar } from './AutopilotBar';

// İş günlüğü aboneliği: iş hemen "done" ile biter (gerçek iş başlamaz).
vi.mock('../api', async (asil) => ({
  ...(await asil<typeof import('../api')>()),
  subscribeJobLogs: (_id: string, cb: (ev: { type: string }) => void) => { setTimeout(() => cb({ type: 'done' }), 0); return () => undefined; },
}));

const DURUM: OtoStatus = {
  film: 'demo', durum: 'hazir', aktif_durak: 1, mevcut_asama: 'niyet', sonraki_adim: 'plan_taslagi', sonraki_sekme: 'storyboard',
  ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, son_hata: null,
  adimlar: [{ id: 'plan_taslagi', ad: 'Plan Taslagi', durak: 1, sekme: 'storyboard', durum: 'bekliyor', kaynak: null, ozet: '' }],
};

afterEach(() => { vi.unstubAllGlobals(); });

describe('AutopilotBar: iş bitince otomatik gezinme', () => {
  it('iş bitince sonraki ekrana otomatik (geçmişe eklemeden) gider', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const govde = init?.method === 'POST' ? { ok: true, job_id: 'j1' } : url.endsWith('/oto') ? DURUM
        : url.endsWith('/quality-policy') ? { prova_katman: 'kilit' } : {};
      return { ok: true, status: 200, text: async () => JSON.stringify(govde) } as Response;
    }));
    const onNavigateStage = vi.fn();
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={onNavigateStage} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('button', { name: /Otomatik ilerle/ }));
    await waitFor(() => expect(onNavigateStage).toHaveBeenCalledWith('storyboard', true));
  });
});
