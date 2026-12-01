import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const BRIEF = [
  '# Brief: Test Film',
  '',
  '- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi',
  '- Süre hedefi: 30 sn',
  '- Platform ve en-boy oranı: YouTube 16:9',
  '- Gösterim bölgesi: TR',
].join('\n');

const STORY = {
  anlatim: { var: true, karakter: 18 },
  sinopsis: { durum: 'onayli', model: '', zaman: '', onay: null, karakter: 5 },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: 'Sinopsis metni.',
  sahneler: [],
  yeni_oneriler: [],
};

const ok = (body: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(body) }) as Response;

function stub() {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    if (url.endsWith('/brief')) {
      return ok({ brief_md: BRIEF, anlatim: 'Kısa bir anlatım.', content_line_count: 5, territory: ['TR'], h3_lisans_kabul: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
    }
    if (url.includes('/look-dna')) return ok({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    // Kimlik var: kilitsiz ContinuityForm varsayılan olarak Karakterler'i açardı; kilit Ton ve stil'i göstermeli.
    if (url.endsWith('/continuity')) return ok({ continuity: { characters: { ali: { tr: 'Ali' } } } });
    if (url.endsWith('/cast')) return ok({ adaylar: { characters: {}, locations: {}, objects: {}, time_of_day: {} } });
    if (url.endsWith('/story')) return ok(STORY);
    if (url.includes('/models')) return ok({ roles: [], cache_only: [] });
    return ok({});
  }));
}

afterEach(() => vi.unstubAllGlobals());

const ortak = { slug: 'f', onMode: vi.fn(), onSaved: vi.fn(), notify: vi.fn() };

describe('BriefView gomulu kipi', () => {
  it('temel adımında sekme şeridi, başlık ve durum cümlesi yok; temel form ve Kaydet var', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'temel', n: 1 }} />);
    expect((await screen.findAllByLabelText(/Süre hedefi/)).length).toBeGreaterThan(0);
    expect(screen.queryByRole('tablist', { name: 'Brief bölümleri' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Filminizi tanımlayın' })).toBeNull();
    expect(screen.queryByTestId('brief-durum')).toBeNull();
    expect(screen.getByRole('button', { name: /kaydet/i })).toBeInTheDocument();
  });

  it('hikâye + senaryo isteği yalnız senaryo içeriğini gösterir, StoryPanel sekme şeridi yok', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" gomulu acilis={{ alt: 'hikaye', hikaye_sekmesi: 'senaryo', n: 1 }} />);
    expect(await screen.findByRole('button', { name: 'Sahne listesini yaz' })).toBeInTheDocument();
    expect(screen.queryByRole('tablist', { name: 'Hikâye halkaları' })).toBeNull();
    expect(screen.queryByRole('tablist', { name: 'Brief bölümleri' })).toBeNull();
    expect(screen.queryByRole('textbox', { name: 'Sinopsis' })).toBeNull();
    expect(screen.queryByText('Filminizi anlattığınız metin burada düzenlenir.')).toBeNull();
    expect(screen.getByRole('button', { name: /kaydet/i })).toBeInTheDocument();
  });

  it('mimari + rules: Ton ve stil gösterilir, ContinuityForm sekme şeridi ve Görsel dünya başlığı yok, Kaydet var', async () => {
    stub();
    render(<BriefView {...ortak} mode="mimari" gomulu acilis={{ alt: 'rules', n: 1 }} />);
    const kural = await screen.findByText('Bu filmde hiç görünmemesi gerekenler');
    await waitFor(() => expect(kural.closest('[hidden]')).toBeNull());
    expect(screen.queryByRole('tablist', { name: 'Görsel dünya bölümleri' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Görsel dünya' })).toBeNull();
    // Sayfanın tek kaydı (brief + süreklilik) ilk Kaydet düğmesidir; alt kartların kendi Kaydet düğmeleri de olabilir.
    expect(screen.getAllByRole('button', { name: 'Kaydet' })[0].closest('.actions-row')?.parentElement?.className ?? '').not.toContain('view-header');
  });

  it('gomulu yokken eski görünüm: Brief bölümleri şeridi ve başlık var', async () => {
    stub();
    render(<BriefView {...ortak} mode="brief" />);
    expect(await screen.findByRole('tablist', { name: 'Brief bölümleri' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Filminizi tanımlayın' })).toBeInTheDocument();
  });

  it('gomulu yokken mimari: Görsel dünya başlığı ve sekme şeridi var', async () => {
    stub();
    render(<BriefView {...ortak} mode="mimari" acilis={{ alt: 'rules', n: 1 }} />);
    expect(await screen.findByRole('tablist', { name: 'Görsel dünya bölümleri' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Görsel dünya' })).toBeInTheDocument();
  });
});
