import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const BRIEF = ['# Brief: T', '', '- Amaç (bu film ne işe yarayacak): Tanıtım', '- Süre hedefi: 1 dk', '- Platform ve en-boy oranı: YouTube 16:9', '- Gösterim bölgesi: TR', '- GPU bütçesi: 1 saat'].join('\n');

function story(sinopsisDurum: string) {
  return { anlatim: { var: true, karakter: 5 }, sinopsis: { durum: sinopsisDurum, model: '', zaman: sinopsisDurum, onay: null, karakter: 0 },
    senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' }, sinopsis_metin: '', sahneler: [], yeni_oneriler: [] };
}

function stub() {
  let sinopsis = 'yok';
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method || 'GET';
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/brief') && method === 'PUT') return cevap({ brief: { brief_gate_error: '', h3_gate_error: '', h3_gerekli: false }, state: { aspect: '16:9' } });
    if (url.endsWith('/brief')) return cevap({ brief_md: BRIEF, anlatim: '', content_line_count: 6, territory: ['TR'], h3_lisans_kabul: true, h3_gerekli: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
    if (url.endsWith('/brief/anlatim')) return cevap({});
    if (url.endsWith('/story/sinopsis') && method === 'PUT') { sinopsis = 'taslak'; return cevap(story(sinopsis)); }
    if (url.endsWith('/story')) return cevap(story(sinopsis));
    if (url.endsWith('/continuity')) return cevap({ continuity: {} });
    if (url.includes('/models')) return cevap({ roles: [], cache_only: [] });
    return cevap({});
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Pilot çubuğu otomatik yenilenir (F16)', () => {
  it('anlatım diske yazılınca onPilotChanged çağrılır', async () => {
    stub();
    const onPilotChanged = vi.fn();
    render(<BriefView slug="film" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} onPilotChanged={onPilotChanged} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    await userEvent.type(await screen.findByLabelText('Filmin anlatımı'), 'Bir sabah.');
    await waitFor(() => expect(onPilotChanged).toHaveBeenCalled(), { timeout: 3000 });
  });

  it('brief kaydedilince onSaved çağrılır (pilot bu yoldan yenilenir)', async () => {
    stub();
    const onSaved = vi.fn();
    render(<BriefView slug="film" mode="brief" onMode={vi.fn()} onSaved={onSaved} notify={vi.fn()} />);
    await screen.findByRole('group', { name: 'Tür' });
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '5');
    await userEvent.click(screen.getByRole('button', { name: 'Temel bilgileri kaydet' }));
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1));
  });
});
