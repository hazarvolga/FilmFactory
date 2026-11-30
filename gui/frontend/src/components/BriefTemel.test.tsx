import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';

const BRIEF = [
  '# Brief: Test Film',
  '',
  '- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi',
  '- Süre hedefi: 1 dk',
  '- Platform ve en-boy oranı: YouTube 16:9',
  '- Gösterim bölgesi: TR',
  '- GPU bütçesi: 1 saat',
  '- Ton / duygu: sakin',
  '- Özel Not: korunmalı',
].join('\n');

interface Cagri { url: string; method: string; body: unknown }

function stub(opts: { brief?: string; story?: Record<string, unknown>; territory?: string[]; draft?: Record<string, string> } = {}) {
  const cagrilar: Cagri[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method || 'GET';
    cagrilar.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/brief/draft')) return cevap({ fields: opts.draft ?? {} });
    if (url.endsWith('/brief') && method === 'PUT') {
      return cevap({ brief: { brief_gate_error: '', h3_gate_error: '', h3_gerekli: false }, state: { aspect: '16:9' } });
    }
    if (url.endsWith('/brief')) {
      return cevap({ brief_md: opts.brief ?? BRIEF, anlatim: 'Yağmurlu bir sabah.', content_line_count: 6, territory: opts.territory ?? ['TR'],
        h3_lisans_kabul: true, h3_gerekli: false, brief_gate_error: '', h3_gate_error: '', aspect: '16:9' });
    }
    if (url.includes('/models')) return cevap({ roles: [], cache_only: [] });
    if (url.endsWith('/continuity')) return cevap({ continuity: {} });
    if (url.endsWith('/story')) {
      return cevap({ anlatim: { var: true, karakter: 5 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
        senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
        sinopsis_metin: '', sahneler: [], yeni_oneriler: [], ...(opts.story ?? {}) });
    }
    return cevap({});
  }));
  return cagrilar;
}

const kur = () => render(<BriefView slug="film" mode="brief" onMode={vi.fn()} onSaved={vi.fn()} notify={vi.fn()} />);
const temelAc = async () => { await screen.findByRole('group', { name: 'Tür' }); };
const kaydet = () => screen.getByRole('button', { name: "Brief'i kaydet" });

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('Temel Bilgiler: Tür', () => {
  it('Tür satırı yoksa "Kısa film" gösterilir ama hiçbir şey yazılmaz (kaydet pasif)', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.getByRole('button', { name: 'Kısa film' }).getAttribute('aria-pressed')).toBe('true');
    expect(within(screen.getByRole('group', { name: 'Tür' })).getAllByRole('button', { pressed: true })).toHaveLength(1);
    ['Fragman', 'Reklam', 'Klip', 'Belgesel', 'Sosyal medya'].forEach((t) => expect(screen.getByRole('button', { name: t })).toBeTruthy());
    expect(kaydet()).toBeDisabled();
  });

  it('çip seçimi Tür satırını yazar; kayıtta diğer tüm satırlar korunur', async () => {
    const cagrilar = stub();
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Fragman' }));
    expect(screen.getByRole('button', { name: 'Fragman' }).getAttribute('aria-pressed')).toBe('true');
    await userEvent.click(kaydet());
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toBe(true));
    const md = String((cagrilar.find((c) => c.method === 'PUT' && /\/brief$/.test(c.url))!.body as { brief_md: string }).brief_md);
    expect(md).toContain('- Tür: Fragman');
    BRIEF.split('\n').forEach((satir) => expect(md).toContain(satir));
  });

  it('kayıtlı Tür satırı okunur', async () => {
    stub({ brief: `${BRIEF}\n- Tür: Reklam` });
    kur();
    await temelAc();
    expect(screen.getByRole('button', { name: 'Reklam' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: 'Kısa film' }).getAttribute('aria-pressed')).toBe('false');
    expect(screen.getByTestId('dramaturji-paketi').textContent).toContain('reklam-av');
  });
});

describe('Temel Bilgiler: Yayın hedefi ve dramaturji', () => {
  it('Yayın hedefi yalnız Sosyal medya seçiliyken görünür; seçim 9:16 önerir (dolu platform onayla değişir)', async () => {
    stub();
    const onay = vi.spyOn(window, 'confirm').mockReturnValue(true);
    kur();
    await temelAc();
    expect(screen.queryByLabelText('Yayın hedefi')).toBeNull();
    expect(screen.getByTestId('dramaturji-paketi').textContent).toContain('film-3-perde');
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    expect(screen.getByTestId('dramaturji-paketi').textContent).toContain('dikey-9-16');
    const secici = screen.getByLabelText('Yayın hedefi');
    expect(within(secici).getAllByRole('option').map((o) => o.textContent)).toEqual(['Seçin', 'Instagram Reels', 'YouTube Shorts', 'TikTok', 'X', 'LinkedIn']);
    await userEvent.selectOptions(secici, 'TikTok');
    expect(onay).toHaveBeenCalled();
    expect(screen.getByRole('textbox', { name: /^Platform ve en-boy/ })).toHaveValue('TikTok 9:16');
    await userEvent.click(screen.getByRole('button', { name: 'Klip' }));
    expect(screen.queryByLabelText('Yayın hedefi')).toBeNull();
  });

  it('platform değişimi onaylanmazsa yönetmenin metnine dokunulmaz', async () => {
    stub();
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    await userEvent.selectOptions(screen.getByLabelText('Yayın hedefi'), 'YouTube Shorts');
    expect(screen.getByRole('textbox', { name: /^Platform ve en-boy/ })).toHaveValue('YouTube 16:9');
  });

  it('boş platform onaysız doldurulur', async () => {
    stub({ brief: BRIEF.replace('YouTube 16:9', '') });
    const onay = vi.spyOn(window, 'confirm');
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    await userEvent.selectOptions(screen.getByLabelText('Yayın hedefi'), 'Instagram Reels');
    expect(onay).not.toHaveBeenCalled();
    expect(screen.getByRole('textbox', { name: /^Platform ve en-boy/ })).toHaveValue('Instagram Reels 9:16');
  });
});

describe('Temel Bilgiler: tempo ipucu', () => {
  it('tutarlı: 1 dk / 20 plan = 3 sn', async () => {
    stub();
    kur();
    await temelAc();
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '20');
    const ipucu = screen.getByTestId('tempo-ipucu');
    expect(ipucu.textContent).toContain('Ortalama plan süresi 3 sn');
    expect(ipucu.textContent).toContain('tempo tutarlı');
  });

  it('sıra dışı: 1 dk / 5 plan = 12 sn uyarı verir; 2 ve 8 sınırı dahildir', async () => {
    stub();
    kur();
    await temelAc();
    const plan = screen.getByLabelText('Tahmini plan sayısı');
    await userEvent.type(plan, '5');
    expect(screen.getByTestId('tempo-ipucu').textContent).toContain('tempo sıra dışı, süreyi ya da plan sayısını gözden geçirin');
    await userEvent.clear(plan);
    await userEvent.type(plan, '30');
    expect(screen.getByTestId('tempo-ipucu').textContent).toContain('Ortalama plan süresi 2 sn');
    expect(screen.getByTestId('tempo-ipucu').textContent).toContain('tempo tutarlı');
    await userEvent.clear(plan);
    await userEvent.type(plan, '60');
    expect(screen.getByTestId('tempo-ipucu').textContent).toContain('sıra dışı');
  });

  it('okunamayan süre ya da boş plan sayısı: ipucu yok', async () => {
    stub({ brief: BRIEF.replace('1 dk', 'uzun bir film') });
    kur();
    await temelAc();
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '10');
    expect(screen.queryByTestId('tempo-ipucu')).toBeNull();
  });

  it('plan sayısı boşken ipucu çıkmaz', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.queryByTestId('tempo-ipucu')).toBeNull();
  });
});

describe('Temel Bilgiler: bölge, rozet, eksikler, doldurma', () => {
  it('Gösterim bölgesi Temel Bilgiler sekmesindedir; Lisans sekmesinde yalnız H3 kabulü ve not kalır', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.getByRole('textbox', { name: /^Gösterim bölgesi/ })).toHaveValue('TR');
    await userEvent.click(screen.getByRole('tab', { name: /Yayın & Lisans/ }));
    expect(screen.queryByRole('textbox', { name: /^Gösterim bölgesi/ })).toBeNull();
    expect(screen.getByTestId('lisans-bolge-notu').textContent).toContain('TR');
  });

  it('sekme rozeti zorunlu alanlar üzerinden n/N gösterir', async () => {
    stub({ brief: BRIEF.replace('- GPU bütçesi: 1 saat', '- GPU bütçesi:') });
    kur();
    const sekme = await screen.findByRole('tab', { name: /Temel Bilgiler/ });
    await waitFor(() => expect(sekme.textContent).toContain('4/5'));
  });

  it('bölge boşsa Eksikler satırı ve ilk eksik alana git Temel Bilgiler\'deki alana götürür', async () => {
    stub({ territory: [] });
    Element.prototype.scrollIntoView = vi.fn();
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Yayın & Lisans/ }));
    const ilk = await screen.findByRole('button', { name: /eksik adım/ });
    expect(ilk.getAttribute('title')).toContain('İlk eksik alana git');
    expect(screen.getByRole('button', { name: 'Gösterim bölgesini yazın' })).toBeTruthy();
    await userEvent.click(ilk);
    await waitFor(() => expect(screen.getByRole('tab', { name: /Temel Bilgiler/ }).getAttribute('aria-selected')).toBe('true'));
    await waitFor(() => expect(document.activeElement?.id).toBe('brief-bolge'));
  });

  it('Anlatımdan boşları doldur yalnız boş alanları doldurur, dolu alana dokunmaz', async () => {
    const cagrilar = stub({ brief: BRIEF.replace('- GPU bütçesi: 1 saat', '- GPU bütçesi:'), draft: { gpu: '2 saat', amac: 'başka amaç' } });
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Anlatımdan boşları doldur' }));
    await waitFor(() => expect(screen.getByRole('textbox', { name: /^GPU bütçesi/ })).toHaveValue('2 saat'));
    expect(screen.getByRole('textbox', { name: /^Amaç/ })).toHaveValue('Mimari tanıtım filmi');
    expect(cagrilar.some((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toBe(false);
  });
});

describe('Hikâye Zinciri sekmesi', () => {
  it('anlatım kutusu ve tür rozeti Hikâye Zinciri\'nde; Temel Bilgiler\'de yok', async () => {
    const kanit = { kelime: 40, pik_satir: 17, kimlikli: 17, slugline: 0 };
    stub({ story: { anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit } } });
    kur();
    await temelAc();
    expect(screen.queryByLabelText('Filmin anlatımı')).toBeNull();
    await userEvent.click(screen.getByRole('tab', { name: /Hikâye Zinciri/ }));
    expect(screen.getByLabelText('Filmin anlatımı')).toHaveValue('Yağmurlu bir sabah.');
    expect((await screen.findByTestId('anlatim-tur-rozet')).textContent).toContain('Plan listesi');
    expect(screen.getByTestId('anlatim-tur-aciklama').textContent).toContain('özetlenmeyecek');
    expect(await screen.findByRole('button', { name: /Plan ve sahneleri oluştur \(özetlemeden\)/ })).toBeTruthy();
  });

  it('tek adım göstergesi ve Temel Bilgiler bağlam satırı', async () => {
    stub({ brief: `${BRIEF}\n- Tür: Fragman`, story: { senaryo: { durum: 'taslak', sahne: 4, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' } } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    const adimlar = screen.getByRole('list', { name: 'Hikâye zinciri adımları' });
    await waitFor(() => expect(within(adimlar).getAllByRole('listitem').map((li) => li.querySelector('.hikaye-adim-ad')?.textContent))
      .toEqual(['Anlatım', 'Sinopsis', 'Sahneler', 'Senaryo', 'Bağlantı']));
    expect(screen.getByTestId('adim-sahneler').textContent).toContain('4 sahne');
    expect(screen.getByTestId('hikaye-baglam').textContent).toBe('Tür: Fragman · 60 sn · 16:9');
  });

  it('plan listesi türünde ikinci adım "Plan listesi" olur', async () => {
    const kanit = { kelime: 40, pik_satir: 17, kimlikli: 17, slugline: 0 };
    stub({ story: { anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit } } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    await waitFor(() => expect(screen.getByTestId('adim-plan')).toBeTruthy());
    expect(screen.queryByTestId('adim-sinopsis')).toBeNull();
  });

  it('temel_hash ile temel_kaynak farklıysa bayat uyarısı çıkar', async () => {
    stub({ story: { temel_hash: 'yeni', temel_kaynak: 'eski' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    expect((await screen.findByTestId('temel-bayat')).textContent).toContain('Temel bilgiler değişti, hikâye zincirini gözden geçirin');
  });

  it('özetler aynıysa, alanlar yoksa ya da biri eksikse uyarı yok', async () => {
    stub({ story: { temel_hash: 'ayni', temel_kaynak: 'ayni' } });
    const a = kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    await screen.findByTestId('hikaye-baglam');
    expect(screen.queryByTestId('temel-bayat')).toBeNull();
    a.unmount();
    stub();
    const b = kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    await screen.findByTestId('hikaye-baglam');
    expect(screen.queryByTestId('temel-bayat')).toBeNull();
    b.unmount();
    stub({ story: { temel_hash: 'yeni' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    await screen.findByTestId('hikaye-baglam');
    expect(screen.queryByTestId('temel-bayat')).toBeNull();
  });
});
