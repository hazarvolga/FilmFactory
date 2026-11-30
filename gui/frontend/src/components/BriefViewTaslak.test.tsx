import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const BRIEF = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak): x\n- Süre hedefi: 30 sn\n- Platform ve en-boy oranı: 16:9\n';
const story = (sinDurum: string) => ({
  anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit: { kelime: 9, pik_satir: 17, kimlikli: 17, slugline: 0 } },
  anlatim: { var: true, karakter: 18 },
  sinopsis: { durum: sinDurum, model: '', zaman: '', onay: null, karakter: 5 },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: sinDurum === 'yok' ? '' : 'metin', sahneler: [], yeni_oneriler: [],
});
function stub(sinDurum: string) {
  vi.stubGlobal('fetch', vi.fn(async (u: string | URL) => {
    const url = String(u);
    const body = url.endsWith('/brief') ? { brief_md: BRIEF, anlatim: 'a', territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' }
      : url.endsWith('/continuity') ? { continuity: {} }
      : url.endsWith('/story') ? story(sinDurum) : {};
    return { ok: true, status: 200, text: async () => JSON.stringify(body) } as Response;
  }));
}
afterEach(() => vi.unstubAllGlobals());

describe('BriefView Hikâye sekme rozeti', () => {
  it('sinopsis taslağı varken Taslak gösterir, Yok değil', async () => {
    stub('taslak');
    render(<BriefView slug="f" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);
    const tab = await screen.findByRole('tab', { name: /Hikâye/ });
    await waitFor(() => expect(tab.textContent).toContain('Taslak'));
    expect(tab.textContent).not.toContain('Yok');
  });
  it('hiç sinopsis yokken Yok', async () => {
    stub('yok');
    render(<BriefView slug="f" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);
    const tab = await screen.findByRole('tab', { name: /Hikâye/ });
    await waitFor(() => expect(tab.textContent).toContain('Yok'));
  });
});
