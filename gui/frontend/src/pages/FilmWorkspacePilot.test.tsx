import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { FilmWorkspace } from './FilmWorkspace';

const BRIEF = ['# Brief: T', '', '- Amaç (bu film ne işe yarayacak): Tanıtım', '- Süre hedefi: 1 dk', '- Platform ve en-boy oranı: YouTube 16:9', '- Gösterim bölgesi: TR', '- GPU bütçesi: 1 saat'].join('\n');

afterEach(() => { vi.unstubAllGlobals(); });

const SAYFA = {
  adimlar: [{ id: 'temel', ad: 'Temel bilgiler', aciklama: '', durum: 'bekleniyor', ozet: '', bagli_adimlar: [], sert_kapi: false,
    kilit: 'sirali', hedef: { sekme: 'brief', alt: 'temel' }, eylem: 'Devam', onay: false }],
  simdi: 'temel', toplam: 1, yapilan: 0, kilit: { tumu_acik: false, kayitlar: [] }, sonraki_ekran: { sekme: 'storyboard', ad: 'x' },
};

describe('FilmWorkspace pilot çubuğu (F16)', () => {
  it('akışta gömülü brief kaydedilince pilot durumu "Yenile" demeden yeniden okunur', async () => {
    let otoOkuma = 0;
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method || 'GET';
      const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/akis-sayfa')) return cevap(SAYFA);
      if (url.endsWith('/oto')) { otoOkuma += 1; return cevap({ film: 'f', durum: 'hazir', aktif_durak: 1, mevcut_asama: 'brief', sonraki_adim: 'brief', sonraki_sekme: 'brief', ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar: [], son_hata: null }); }
      if (url.endsWith('/brief') && method === 'PUT') return cevap({ brief: { brief_gate_error: '', h3_gate_error: '', h3_gerekli: false }, state: { aspect: '16:9' } });
      if (url.endsWith('/brief')) return cevap({ brief_md: BRIEF, anlatim: '', content_line_count: 6, territory: ['TR'], h3_lisans_kabul: true, h3_gerekli: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
      if (url.endsWith('/state')) return cevap({ title: 'f', aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 0 });
      if (url.endsWith('/story')) return cevap({ anlatim: { var: false, karakter: 0 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 }, senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' }, sinopsis_metin: '', sahneler: [], yeni_oneriler: [] });
      if (url.endsWith('/continuity')) return cevap({ continuity: {} });
      if (url.includes('/models')) return cevap({ roles: [], cache_only: [] });
      return cevap({});
    }));
    render(<FilmWorkspace slug="f" stage="temel" onStage={vi.fn()} telemetry={null} notify={vi.fn()} onJobsChanged={vi.fn()} onProjectsChanged={vi.fn()} />);
    await screen.findByRole('group', { name: 'Tür' });
    await waitFor(() => expect(otoOkuma).toBeGreaterThan(0));
    const once = otoOkuma;
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '5');
    await userEvent.click(screen.getByRole('button', { name: 'Temel bilgileri kaydet' }));
    await waitFor(() => expect(otoOkuma).toBeGreaterThan(once));
  });
});
