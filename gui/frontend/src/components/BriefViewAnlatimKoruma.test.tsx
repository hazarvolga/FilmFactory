import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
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
  sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: '',
  sahneler: [],
  yeni_oneriler: [],
};

const ok = (body: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(body) }) as Response;

/** Değiştirilebilir sunucu durumu: GET /brief güncel değerleri döner, PUT /brief/anlatim metni saklar. */
type Sunucu = { anlatim: string; gateError: string; okuma: number };
function stub(sunucu: Sunucu) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/brief/anlatim') && init?.method === 'PUT') {
      sunucu.anlatim = JSON.parse(String(init.body)).metin;
      return ok({ ok: true });
    }
    if (url.endsWith('/brief')) {
      sunucu.okuma += 1;
      return ok({ brief_md: BRIEF, anlatim: sunucu.anlatim, content_line_count: 5, territory: ['TR'], h3_lisans_kabul: true, brief_gate_error: sunucu.gateError, h3_gate_error: '', aspect: '16:9' });
    }
    if (url.includes('/look-dna')) return ok({ var: false, kilitli: false, dna: {}, sablon: {}, uyarilar: [] });
    if (url.endsWith('/continuity')) return ok({ continuity: {} });
    if (url.endsWith('/story')) return ok(STORY);
    if (url.includes('/models')) return ok({ roles: [], cache_only: [] });
    return ok({});
  }));
}

afterEach(() => vi.unstubAllGlobals());

const ortak = { slug: 'f', mode: 'brief' as const, onMode: vi.fn(), onSaved: vi.fn(), notify: vi.fn() };
const kutu = () => screen.findByRole('textbox', { name: 'Filmin anlatımı' }) as Promise<HTMLTextAreaElement>;
const HIKAYE = { acilis: { alt: 'hikaye', hikaye_sekmesi: 'anlatim', n: 1 } };
const GECIKME = { timeout: 3000 };

describe.each([
  ['normal', { acilis: { alt: 'hikaye', hikaye_sekmesi: 'anlatim', n: 1 } }],
  ['gömülü', { gomulu: true, acilis: { alt: 'hikaye', hikaye_sekmesi: 'anlatim', n: 1 } }],
])('BriefView Anlatım koruması (%s)', (_ad, ekstra) => {
  it('kaydedilmemiş Anlatım yenilemede korunur ve onKirli true olur', async () => {
    const sunucu = { anlatim: 'Eski sunucu metni.', gateError: '', okuma: 0 };
    stub(sunucu);
    const onKirli = vi.fn();
    const { rerender } = render(<BriefView {...ortak} {...ekstra} refreshTick={0} onKirli={onKirli} />);
    const alan = await kutu();
    await waitFor(() => expect(alan.value).toBe('Eski sunucu metni.'));
    await userEvent.type(alan, ' Yeni.');
    expect(onKirli).toHaveBeenLastCalledWith(true);
    // Otomatik kayıt devreye girmeden yenileme gelir: sunucu hâlâ eski metni taşır.
    sunucu.anlatim = 'Eski sunucu metni.';
    rerender(<BriefView {...ortak} {...ekstra} refreshTick={1} onKirli={onKirli} />);
    await waitFor(() => expect(sunucu.okuma).toBeGreaterThan(1));
    expect(alan.value).toBe('Eski sunucu metni. Yeni.');
    expect(onKirli).toHaveBeenLastCalledWith(true);
  });

  it('kaydedilen Anlatım kirli sayılmaz; sonraki yenileme sunucunun değerini uygular', async () => {
    const sunucu = { anlatim: 'Eski.', gateError: '', okuma: 0 };
    stub(sunucu);
    const onKirli = vi.fn();
    const { rerender } = render(<BriefView {...ortak} {...ekstra} refreshTick={0} onKirli={onKirli} />);
    const alan = await kutu();
    await waitFor(() => expect(alan.value).toBe('Eski.'));
    await userEvent.type(alan, ' Yazıldı.');
    await waitFor(() => expect(sunucu.anlatim).toBe('Eski. Yazıldı.'), GECIKME);
    await waitFor(() => expect(onKirli).toHaveBeenLastCalledWith(false), GECIKME);
    sunucu.anlatim = 'Başka yerden gelen metin.';
    rerender(<BriefView {...ortak} {...ekstra} refreshTick={1} onKirli={onKirli} />);
    await waitFor(() => expect(alan.value).toBe('Başka yerden gelen metin.'));
    expect(onKirli).toHaveBeenLastCalledWith(false);
  });

  it('hiçbir şey kirli değilken yenileme sunucu değerini uygular', async () => {
    const sunucu = { anlatim: 'Birinci.', gateError: '', okuma: 0 };
    stub(sunucu);
    const { rerender } = render(<BriefView {...ortak} {...ekstra} refreshTick={0} />);
    const alan = await kutu();
    await waitFor(() => expect(alan.value).toBe('Birinci.'));
    sunucu.anlatim = 'İkinci.';
    rerender(<BriefView {...ortak} {...ekstra} refreshTick={1} />);
    await waitFor(() => expect(alan.value).toBe('İkinci.'));
  });
});

describe('BriefView Anlatım koruması: diğer alanlar', () => {
  it('kirli Anlatım, sunucudaki kapı hatasının yenilenmesini dondurmaz', async () => {
    const sunucu = { anlatim: 'Eski.', gateError: '', okuma: 0 };
    stub(sunucu);
    const { rerender } = render(<BriefView {...ortak} {...HIKAYE} refreshTick={0} />);
    const alan = await kutu();
    await waitFor(() => expect(alan.value).toBe('Eski.'));
    await userEvent.type(alan, ' Ek.');
    sunucu.gateError = 'Brief kapısı kapalı: deneme';
    rerender(<BriefView {...ortak} {...HIKAYE} refreshTick={1} />);
    expect(await screen.findByText('Kapı kapalı')).toBeInTheDocument();
    expect(alan.value).toBe('Eski. Ek.');
  });

  it('kirli brief alanı hâlâ korunur (mevcut davranış)', async () => {
    const sunucu = { anlatim: 'Eski.', gateError: '', okuma: 0 };
    stub(sunucu);
    const { rerender } = render(<BriefView {...ortak} refreshTick={0} />);
    const sure = (await screen.findAllByLabelText(/Süre hedefi/))[0] as HTMLInputElement;
    await userEvent.clear(sure);
    await userEvent.type(sure, '99');
    rerender(<BriefView {...ortak} refreshTick={1} />);
    await waitFor(() => expect(sunucu.okuma).toBeGreaterThan(1));
    expect((screen.getAllByLabelText(/Süre hedefi/)[0] as HTMLInputElement).value).toBe('99');
  });
});
