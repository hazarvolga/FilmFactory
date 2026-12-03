import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefView } from './BriefView';
import { secimYap } from '../test-utils/select';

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

const PROFIL = (hedef: string, ek: Record<string, unknown> = {}) => ({
  hedef, aspect: '9:16', master_res: '2160x3840', preview_res: '1080x1920', teslim_res: '1080x1920', keyframe_res: '768x1344',
  max_sure_sn: hedef === 'Instagram Reels' ? 90 : 60, platform_limit_sn: 180, kanca_sn: 3, varsayilan_sure_sn: 30,
  guvenli_alan: { ust: 0.083, alt: 0.229, yan: 0.074, sag_eylem_genislik: 0.111, sag_eylem_yukseklik: 0.375 },
  dogrulandi: hedef === 'YouTube Shorts', dogrulama_tarihi: '2026-11-30', dogrulama_notu: '', fps: 30, ...ek,
});
const PROFILLER = ['', 'Instagram Reels', 'YouTube Shorts', 'TikTok', 'X', 'LinkedIn'].map((h) => PROFIL(h));

function stub(opts: { brief?: string; story?: Record<string, unknown>; territory?: string[]; draft?: Record<string, string>; sosyalUygulama?: Record<string, unknown> } = {}) {
  const cagrilar: Cagri[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method || 'GET';
    cagrilar.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/brief/draft')) return cevap({ fields: opts.draft ?? {} });
    if (url.endsWith('/brief') && method === 'PUT') {
      return cevap({ brief: { brief_gate_error: '', h3_gate_error: '', h3_gerekli: false }, state: { aspect: '16:9' },
        ...(opts.sosyalUygulama ? { sosyal_uygulama: opts.sosyalUygulama } : {}) });
    }
    if (url.endsWith('/api/sosyal/profiller')) return cevap({ profiller: PROFILLER, dogrulama_tarihi: '2026-11-30' });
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
const kaydet = () => screen.getByRole('button', { name: 'Temel bilgileri kaydet' });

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
  it('Yayın hedefi yalnız Sosyal medya seçiliyken görünür; seçim sormadan yalnız hedefi yazar, platform metnine dokunmaz', async () => {
    stub();
    const onay = vi.spyOn(window, 'confirm');
    kur();
    await temelAc();
    expect(screen.queryByLabelText('Yayın hedefi')).toBeNull();
    expect(screen.getByTestId('dramaturji-paketi').textContent).toContain('film-3-perde');
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    expect(screen.getByTestId('dramaturji-paketi').textContent).toContain('dikey-9-16');
    const secici = screen.getByLabelText('Yayın hedefi');
    await userEvent.click(secici);
    expect(within(screen.getByRole('listbox')).getAllByRole('option').map((o) => o.textContent)).toEqual(['Seçin', 'Instagram Reels', 'YouTube Shorts', 'TikTok', 'X', 'LinkedIn']);
    await userEvent.keyboard('{Escape}');
    await secimYap(userEvent, secici, 'TikTok');
    expect(onay).not.toHaveBeenCalled();
    expect(screen.getByRole('textbox', { name: /^Platform ve en-boy/ })).toHaveValue('YouTube 16:9');
    await userEvent.click(screen.getByRole('button', { name: 'Klip' }));
    expect(screen.queryByLabelText('Yayın hedefi')).toBeNull();
  });

  it('boş platform satırı arayüzde doldurulmaz (sunucu kayıtta doldurur)', async () => {
    stub({ brief: BRIEF.replace('YouTube 16:9', '') });
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    await secimYap(userEvent, screen.getByLabelText('Yayın hedefi'), 'Instagram Reels');
    expect(screen.getByRole('textbox', { name: /^Platform ve en-boy/ })).toHaveValue('');
  });
});

describe('Temel Bilgiler: Sosyal medya ölçüleri (F20)', () => {
  it.each([
    ['Instagram Reels', 'önerilen azami 90 sn', 'Varsayılan, platformdan doğrulayın'],
    ['YouTube Shorts', 'önerilen azami 60 sn', 'Doğrulandı 30.11.2026'],
    ['TikTok', 'önerilen azami 60 sn', 'Varsayılan, platformdan doğrulayın'],
    ['X', 'önerilen azami 60 sn', 'Varsayılan, platformdan doğrulayın'],
    ['LinkedIn', 'önerilen azami 60 sn', 'Varsayılan, platformdan doğrulayın'],
  ])('kayıttan önce %s için kart profil tablosundan dolar', async (hedef, sure, rozet) => {
    const onay = vi.spyOn(window, 'confirm');
    stub();
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    await secimYap(userEvent, screen.getByLabelText('Yayın hedefi'), hedef);
    const kart = await screen.findByTestId('sosyal-olculer');
    await waitFor(() => expect(kart.textContent).toContain(sure));
    expect(kart.textContent).toContain('Ölçüler (otomatik)');
    expect(kart.textContent).toContain('9:16');
    expect(kart.textContent).toContain('2160x3840');
    expect(kart.textContent).toContain('1080x1920');
    expect(kart.textContent).toContain('ilk 3 sn');
    expect(kart.textContent).toContain('varsayılan 30 sn');
    expect(kart.textContent).toContain('üst %8, alt %23');
    expect(screen.getByTestId('sosyal-dogrulama').textContent).toBe(rozet);
    expect(onay).not.toHaveBeenCalled();
  });

  it('hedef seçilmeden de hedefsiz varsayılan ölçüler görünür', async () => {
    stub();
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('button', { name: 'Sosyal medya' }));
    const kart = await screen.findByTestId('sosyal-olculer');
    expect(kart.textContent).toContain('9:16');
  });

  it('kart yalnız Sosyal medya türünde görünür', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.queryByTestId('sosyal-olculer')).toBeNull();
  });

  it('kayıtlı sosyal_profil (story) kartı doğrulandı bilgisiyle gösterir', async () => {
    stub({ brief: `${BRIEF}\n- Tür: Sosyal medya\n- Yayın hedefi: TikTok`, story: { sosyal_profil: PROFIL('TikTok', { dogrulandi: true, dogrulama_tarihi: '2026-12-01', uygulandi: true, uygulanmadi_nedeni: null }) } });
    kur();
    await temelAc();
    expect((await screen.findByTestId('sosyal-dogrulama')).textContent).toBe('Doğrulandı 01.12.2026');
  });

  it('kayıttan sonra neyin otomatik ayarlandığını tek satırda söyler', async () => {
    stub({ brief: `${BRIEF}\n- Tür: Sosyal medya\n- Yayın hedefi: TikTok`, sosyalUygulama: { uygulandi: true, uygulanmadi_nedeni: null, doldurulan: ['platform', 'sure_hedefi'], aspect_degisti: true } });
    kur();
    await temelAc();
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '5');
    await userEvent.click(kaydet());
    const durum = await screen.findByTestId('sosyal-durum');
    expect(durum.textContent).toBe('Otomatik ayarlandı: en-boy 9:16, Platform ve en-boy, Süre hedefi.');
    expect(durum.className).not.toContain('warn-text');
  });

  it('uygulanamadıysa nedenini uyarı olarak gösterir ve en-boyu ayrıca değiştirmeye çalışmaz', async () => {
    const cagrilar = stub({ brief: `${BRIEF}\n- Tür: Sosyal medya\n- Yayın hedefi: TikTok`,
      sosyalUygulama: { uygulandi: false, uygulanmadi_nedeni: 'Kare veya take var, en-boy değişmedi', doldurulan: [], aspect_degisti: false } });
    kur();
    await temelAc();
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '5');
    await userEvent.click(kaydet());
    const durum = await screen.findByTestId('sosyal-durum');
    expect(durum.textContent).toBe('Kare veya take var, en-boy değişmedi');
    expect(durum.className).toContain('warn-text');
    expect(cagrilar.some((c) => /\/aspect$/.test(c.url))).toBe(false);
  });

  it('sosyal olmayan filmde kayıttan sonra durum satırı çıkmaz', async () => {
    stub();
    kur();
    await temelAc();
    await userEvent.type(screen.getByLabelText('Tahmini plan sayısı'), '5');
    await userEvent.click(kaydet());
    await waitFor(() => expect(kaydet()).toBeDisabled());
    expect(screen.queryByTestId('sosyal-durum')).toBeNull();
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
  it('Gösterim bölgesi hem Temel Bilgiler hem Lisans sekmesinde yazılır; ikisi aynı değeri taşır', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.getByRole('textbox', { name: /^Gösterim bölgesi/ })).toHaveValue('TR');
    await userEvent.click(screen.getByRole('tab', { name: /Yayın & Lisans/ }));
    // Lisans kapısı bölgeye bağlı: "Önerilen düzeltme" buraya getirdiğinde yönetmen başka sekme aramaz.
    expect(screen.getByRole('textbox', { name: /^Gösterim bölgesi/ })).toHaveValue('TR');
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

  it('Temel Bilgilerde "anlatımdan doldur" düğmesi yok (anlatım Hikâye Zinciri\'nde yazılır)', async () => {
    stub();
    kur();
    await temelAc();
    expect(screen.queryByRole('button', { name: /boş alanlarını doldur|boşları doldur/ })).toBeNull();
  });
});

describe('Anlatımdan Brief\'in boş alanlarını doldur (Hikâye Zinciri > Anlatım)', () => {
  const DOLDUR = "Brief'ten Başlangıç alanlarını doldur";

  it('yalnız boş alanları doldurur, dolu alana dokunmaz; dolanları sayar ve "Brief\'e kaydet" ile yazar', async () => {
    const cagrilar = stub({ brief: BRIEF.replace('- GPU bütçesi: 1 saat', '- GPU bütçesi:'), draft: { gpu: '2 saat', amac: 'başka amaç' } });
    kur();
    await temelAc();
    await userEvent.click(screen.getByRole('tab', { name: /Hikâye Zinciri/ }));
    await userEvent.click(screen.getByRole('button', { name: DOLDUR }));
    expect(await screen.findByText(/1 alan dolduruldu: GPU bütçesi/)).toBeInTheDocument();
    expect(cagrilar.some((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toBe(false);
    await userEvent.click(screen.getByRole('tab', { name: /Temel Bilgiler/ }));
    expect(screen.getByRole('textbox', { name: /^GPU bütçesi/ })).toHaveValue('2 saat');
    expect(screen.getByRole('textbox', { name: /^Amaç/ })).toHaveValue('Mimari tanıtım filmi');
    await userEvent.click(screen.getByRole('tab', { name: /Hikâye Zinciri/ }));
    expect(screen.getByText('Başlangıç bilgilerinde kaydedilmemiş değişiklik var.')).toBeInTheDocument(); // sekme dönüşünde de kaydetme yolu durur
    await userEvent.click(screen.getByRole('button', { name: "Başlangıç'a kaydet" }));
    await waitFor(() => expect(cagrilar.filter((c) => c.method === 'PUT' && /\/brief$/.test(c.url))).toHaveLength(1));
    const yazilan = cagrilar.find((c) => c.method === 'PUT' && /\/brief$/.test(c.url))!.body as { brief_md: string };
    expect(yazilan.brief_md).toContain('- GPU bütçesi: 2 saat');
    expect(yazilan.brief_md).toContain('- Amaç (bu film ne işe yarayacak): Mimari tanıtım filmi');
    await waitFor(() => expect(screen.queryByRole('button', { name: "Başlangıç'a kaydet" })).toBeNull());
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
    await userEvent.click(screen.getByRole('tab', { name: 'Plan listesi' }));
    expect(await screen.findByRole('button', { name: /Plan ve sahneleri oluştur \(özetlemeden\)/ })).toBeTruthy();
  });

  it('Temel Bilgiler bağlam satırı var; ayrı adım şeridi yok (tek gezinme: kart sekmeleri)', async () => {
    stub({ brief: `${BRIEF}\n- Tür: Fragman`, story: { senaryo: { durum: 'taslak', sahne: 4, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' } } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    expect((await screen.findByTestId('hikaye-baglam')).textContent).toBe('Tür: Fragman · 60 sn · 16:9');
    expect(screen.queryByRole('list', { name: 'Hikâye zinciri adımları' })).toBeNull();
    expect(screen.getByRole('tablist', { name: 'Hikâye halkaları' })).toBeTruthy();
  });

  it('temel_hash ile temel_kaynak farklıysa bayat uyarısı çıkar', async () => {
    stub({ story: { temel_hash: 'yeni', temel_kaynak: 'eski' } });
    kur();
    await userEvent.click(await screen.findByRole('tab', { name: /Hikâye Zinciri/ }));
    expect((await screen.findByTestId('temel-bayat')).textContent).toContain('Temel bilgiler değişti');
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
