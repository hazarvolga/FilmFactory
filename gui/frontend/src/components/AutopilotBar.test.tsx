import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AutopilotBar } from './AutopilotBar';
import type { OtoStatus, OtoStep } from '../types';

const THIRTEEN_STEPS: OtoStep[] = [
  { id: 'brief', ad: 'Brief', durak: 1, sekme: 'brief', durum: 'tamam', kaynak: 'yonetmen', ozet: '6/4 satir dolu' },
  { id: 'sinopsis', ad: 'Sinopsis', durak: 1, sekme: 'brief', durum: 'tamam', kaynak: 'otomatik', ozet: 'Onayli' },
  { id: 'sureklilik', ad: 'Sureklilik Onerisi', durak: 1, sekme: 'mimari', durum: 'tamam', kaynak: 'otomatik', ozet: '4 kimlik' },
  { id: 'sahneler', ad: 'Sahne Listesi', durak: 1, sekme: 'brief', durum: 'tamam', kaynak: null, ozet: '3 sahne' },
  { id: 'senaryo', ad: 'Senaryo', durak: 1, sekme: 'brief', durum: 'tamam', kaynak: 'otomatik', ozet: 'Onayli' },
  { id: 'baglanti', ad: 'Baglanti Denetimi', durak: 1, sekme: 'mimari', durum: 'tamam', kaynak: null, ozet: 'Temiz' },
  { id: 'plan_taslagi', ad: 'Plan Taslagi', durak: 1, sekme: 'storyboard', durum: 'tamam', kaynak: null, ozet: '6 plan' },
  { id: 'niyet', ad: 'Niyet Kartlari', durak: 1, sekme: 'storyboard', durum: 'tamam', kaynak: 'otomatik', ozet: '6/6 kart' },
  { id: 'kaynaklar', ad: 'Gercek Kaynaklar', durak: 1, sekme: 'mimari', durum: 'tamam', kaynak: null, ozet: 'Tamam' },
  { id: 'referanslar', ad: 'Referans Onizlemeleri', durak: 1, sekme: 'mimari', durum: 'hazir', kaynak: null, ozet: '2/4 kilitli' },
  { id: 'keyframes', ad: 'Keyframe Onerileri', durak: 1, sekme: 'storyboard', durum: 'tamam', kaynak: null, ozet: 'Hazir' },
  { id: 'ses_taslagi', ad: 'Ses ve Muzik Taslagi', durak: 1, sekme: 'besteci', durum: 'bekliyor', kaynak: null, ozet: 'Bekliyor' },
  { id: 'storyboard_tahta', ad: 'Storyboard Tahtasi', durak: 1, sekme: 'storyboard', durum: 'bekliyor', kaynak: null, ozet: 'Bekliyor' },
];

function stubOto(status: OtoStatus) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string | URL) => {
      const url = String(input);
      if (url.endsWith('/api/system/quality-policy')) {
        return { ok: true, status: 200, text: async () => JSON.stringify({ prova_katman: 'kilit' }) } as Response;
      }
      if (url.endsWith('/oto')) {
        return { ok: true, status: 200, text: async () => JSON.stringify(status) } as Response;
      }
      return { ok: true, status: 200, text: async () => '{}' } as Response;
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AutopilotBar kompakt tasarım', () => {
  it('aynı hata metnini iki kez göstermez ve 2 Otomatik Onay rozetini korur', async () => {
    const errText = 'MLX-Serve bağlantı zaman aşımı';
    stubOto({
      film: 'demo',
      durum: 'hata',
      aktif_durak: 1,
      mevcut_asama: 'kaynaklar',
      sonraki_adim: 'referanslar',
      sonraki_sekme: 'mimari',
      ozet: `Pilot hata nedeniyle durdu: ${errText}`,
      otomatik_onay_sayisi: 2,
      h3_lisans_gerekli: false,
      adimlar: THIRTEEN_STEPS,
      son_hata: errText,
    });

    render(
      <AutopilotBar
        slug="demo"
        refreshTick={0}
        onNavigateStage={vi.fn()}
        onJobStarted={vi.fn()}
        onStateChanged={vi.fn()}
        notify={vi.fn()}
      />,
    );

    expect(await screen.findByText('Pilot · Hata')).toBeTruthy();
    expect(screen.getAllByText(new RegExp(errText))).toHaveLength(1);
    expect(screen.getByText('2 Otomatik Onay')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'AI ile Üret (Durak 1)' })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Otomatik ilerle: Referans Önizlemeleri/ })).toBeTruthy();
    expect(screen.getByText('Otomatik ilerle ▸')).toBeTruthy();
  });

  it('13 adım varsayılan olarak daraltılmıştır; açılınca Hikâye, Süreklilik, Previz kümeleri görünür', async () => {
    const onNavigateStage = vi.fn();
    stubOto({
      film: 'demo',
      durum: 'hazir',
      aktif_durak: 1,
      mevcut_asama: 'kaynaklar',
      sonraki_adim: 'referanslar',
      sonraki_sekme: 'mimari',
      ozet: 'Sıradaki adım: Referans Önizlemeleri',
      otomatik_onay_sayisi: 0,
      h3_lisans_gerekli: false,
      adimlar: THIRTEEN_STEPS,
      son_hata: null,
    });

    render(
      <AutopilotBar
        slug="demo"
        refreshTick={0}
        onNavigateStage={onNavigateStage}
        onJobStarted={vi.fn()}
        onStateChanged={vi.fn()}
        notify={vi.fn()}
      />,
    );

    expect(await screen.findByText(/10\/13 adım tamamlandı/)).toBeTruthy();
    // Tek rehber: pilot kendi "sıradaki" cümlesini ve etiketini göstermez (rehber şeridi söyler).
    expect(screen.queryByText(/Sıradaki/)).toBeNull();
    expect(screen.queryByText('Storyboard Tahtası')).toBeNull();

    const toggle = screen.getByRole('button', { name: 'Adımları Göster (13)' });
    await userEvent.click(toggle);

    expect(screen.getByText('Hikâye')).toBeTruthy();
    expect(screen.getByText('Süreklilik')).toBeTruthy();
    expect(screen.getByText('Previz')).toBeTruthy();

    const boardBtn = screen.getByRole('button', { name: 'Storyboard Tahtası' });
    await userEvent.click(boardBtn);
    expect(onNavigateStage).toHaveBeenCalledWith('storyboard');
  });
});

const D1_TAMAM: OtoStep[] = THIRTEEN_STEPS.map((a) => ({ ...a, durum: 'tamam' as const }));
const D2_STEP: OtoStep = { id: 'muzik', ad: 'Muzik', durak: 2, sekme: 'besteci', durum: 'bekliyor', kaynak: null, ozet: 'Bekliyor' };

function stubDurak2(dry: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    if (url.endsWith('/api/system/quality-policy')) return cevap({ prova_katman: 'kilit' });
    if (url.endsWith('/oto/start') && init?.method === 'POST') return cevap(dry);
    if (url.endsWith('/oto')) {
      return cevap({ film: 'demo', durum: 'hazir', aktif_durak: 2, mevcut_asama: 'muzik', sonraki_adim: 'muzik', sonraki_sekme: 'besteci',
        ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar: [...D1_TAMAM, D2_STEP], son_hata: null });
    }
    return cevap({});
  }));
}

const durak2Ac = async () => {
  render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={vi.fn()} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
  await userEvent.click(await screen.findByRole('button', { name: /Durak 2: Müzik/ }));
};

describe('AutopilotBar Durak 2 onay kartı (F14)', () => {
  it('GPU kalemlerini tahminin altında listeler ve tahmin >0 iken "GPU gerektiren adım yok" demez', async () => {
    stubDurak2({ dry_run: true, ozet: 'Durak 2 dry-run', gpu_tahmin_dk: 6.5,
      gpu_kalemleri: ['ACE-Step muzik: 2 cue x 3 aday ~4.5 dk', { ad: 'konusma (Kokoro): 4 oge', dk: 2, aciklama: 'alt sinir' }] });
    await durak2Ac();
    expect(await screen.findByText('Tahmini GPU süresi: ~6.5 dk')).toBeTruthy();
    const liste = await screen.findByTestId('gpu-kalemleri');
    expect(liste.textContent).toContain('ACE-Step muzik: 2 cue x 3 aday ~4.5 dk');
    expect(liste.textContent).toContain('konusma (Kokoro): 4 oge ~2.0 dk · alt sinir');
    expect(screen.queryByText(/GPU gerektiren adım yok/)).toBeNull();
  });

  it('tahmin 0 ve kalem yokken "GPU gerektiren adım yok" der', async () => {
    stubDurak2({ dry_run: true, ozet: 'Durak 2 dry-run', gpu_tahmin_dk: 0, gpu_kalemleri: [] });
    await durak2Ac();
    expect(await screen.findByText(/GPU gerektiren adım yok/)).toBeTruthy();
    expect(screen.queryByTestId('gpu-kalemleri')).toBeNull();
  });

  it('bellek ön kontrolünün 412 mesajını olduğu gibi gösterir', async () => {
    const mesaj = 'Bellek ön kontrolü: kullanılabilir RAM en az 24 GB olmalı (kural: H3 planı var).';
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const cevap = (b: unknown, status = 200) => ({ ok: status < 400, status, statusText: 'x', text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/oto/start') && init?.method === 'POST') return cevap({ detail: mesaj }, 412);
      if (url.endsWith('/oto')) return cevap({ film: 'demo', durum: 'hazir', aktif_durak: 2, mevcut_asama: 'm', sonraki_adim: 'muzik', sonraki_sekme: 'besteci', ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar: [...D1_TAMAM, D2_STEP], son_hata: null });
      return cevap({ prova_katman: 'kilit' });
    }));
    await durak2Ac();
    expect(await screen.findByText(mesaj)).toBeTruthy();
  });
});

describe('AutopilotBar kendiliğinden yenilenme (F16)', () => {
  it('refreshTick değişince durumu yeniden okur', async () => {
    let brief = 'brief';
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
      const url = String(input);
      const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/api/system/quality-policy')) return cevap({ prova_katman: 'kilit' });
      if (url.endsWith('/oto')) {
        const adimlar = THIRTEEN_STEPS.map((a) => (a.id === 'brief' ? { ...a, durum: brief === 'brief' ? ('hazir' as const) : ('tamam' as const) } : a));
        return cevap({ film: 'demo', durum: 'hazir', aktif_durak: 1, mevcut_asama: 'brief', sonraki_adim: brief, sonraki_sekme: 'brief', ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar, son_hata: null });
      }
      return cevap({});
    }));
    const props = { slug: 'demo', onNavigateStage: vi.fn(), onJobStarted: vi.fn(), onStateChanged: vi.fn(), notify: vi.fn() };
    const { rerender } = render(<AutopilotBar {...props} refreshTick={0} />);
    expect(await screen.findByRole('button', { name: /Otomatik ilerle: Brief/ })).toBeTruthy();
    brief = 'sonraki';
    rerender(<AutopilotBar {...props} refreshTick={1} />);
    await waitFor(() => expect(screen.queryByRole('button', { name: /Otomatik ilerle: Brief/ })).toBeNull());
  });
});

describe('AutopilotBar Blender planı (engine=blender)', () => {
  const BLENDER_DRY = {
    dry_run: true, ozet: 'Durak 2 dry-run', gpu_tahmin_dk: 3.2,
    gpu_kalemleri: ['Blender EEVEE cekim: 2 plan (1280x720) ~3.2 dk'],
    calistirilan: [
      { adim: 'blender_sahne', komut: ['blender', 'sahne-kur', '/f', '--plan', 'sc01_sh01', '--json'] },
      { adim: 'blender_cekim', komut: ['blender', 'cekim', '/f', '--shot', 'sc01_sh01', '--onay'] },
    ],
  };

  function izle(dry: Record<string, unknown>) {
    const govdeler: Record<string, unknown>[] = [];
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/api/system/quality-policy')) return cevap({ prova_katman: 'kilit' });
      if (url.endsWith('/oto/start') && init?.method === 'POST') {
        const g = JSON.parse(String(init.body));
        govdeler.push(g);
        return cevap(g.dry_run ? dry : { ok: true, job_id: 'j1' });
      }
      if (url.endsWith('/oto')) {
        return cevap({ film: 'demo', durum: 'hazir', aktif_durak: 2, mevcut_asama: 'muzik', sonraki_adim: 'muzik', sonraki_sekme: 'besteci',
          ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar: [...D1_TAMAM, D2_STEP], son_hata: null });
      }
      return cevap({});
    }));
    return govdeler;
  }

  it('onay penceresi Blender çekiminin bu onayla başlayacağını söyler ve blender_onay gönderir', async () => {
    const govdeler = izle(BLENDER_DRY);
    await durak2Ac();
    expect(await screen.findByTestId('blender-onay-notu')).toHaveTextContent('Blender çekimi bu onayla başlar');
    await userEvent.click(screen.getByRole('button', { name: 'Onayla ve Başlat' }));
    await waitFor(() => expect(govdeler.some((g) => g.dry_run === false)).toBe(true));
    expect(govdeler.find((g) => g.dry_run === false)).toMatchObject({ durak: 2, blender_onay: true });
  });

  it('Blender planı yoksa not da blender_onay da yoktur', async () => {
    const govdeler = izle({ dry_run: true, ozet: 'Durak 2 dry-run', gpu_tahmin_dk: 0, gpu_kalemleri: [] });
    await durak2Ac();
    await screen.findByText(/GPU gerektiren adım yok/);
    expect(screen.queryByTestId('blender-onay-notu')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Onayla ve Başlat' }));
    await waitFor(() => expect(govdeler.some((g) => g.dry_run === false)).toBe(true));
    expect(govdeler.find((g) => g.dry_run === false)).not.toHaveProperty('blender_onay', true);
  });

  it('pilot Blender onayı için durakladıysa mesaj üst çubukta görünür (gizli uyarı listesinde kalmaz)', async () => {
    const mesaj = 'Blender cekimi onay bekliyor: 2 plan, tahmini ~3.2 dk (EEVEE, 1280x720). Agir is oldugu icin onay gerekir: Durak 2 penceresinden onaylayin ya da --blender-onay ile baslatin.';
    stubOto({ film: 'demo', durum: 'duraklatildi', aktif_durak: 2, mevcut_asama: 'cekim', sonraki_adim: 'cekim', sonraki_sekme: 'cekim',
      ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, adimlar: [...D1_TAMAM, D2_STEP], son_hata: null, uyarilar: [mesaj] });
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={vi.fn()} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
    expect(await screen.findByTestId('blender-bekliyor')).toHaveTextContent('Blender çekimi onay bekliyor');
    expect(screen.getByTestId('blender-bekliyor')).toHaveTextContent('Durak 2 penceresinden onaylayın');
    expect(screen.getByTestId('blender-bekliyor')).not.toHaveTextContent('--blender-onay');
  });

  it('çekim adımı Blender de içerdiğini adında söyler', async () => {
    stubOto({ film: 'demo', durum: 'hazir', aktif_durak: 2, mevcut_asama: 'cekim', sonraki_adim: 'cekim', sonraki_sekme: 'cekim',
      ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false,
      adimlar: [...D1_TAMAM, { id: 'cekim', ad: 'Cekim (AI / Kod / Blender)', durak: 2, sekme: 'cekim', durum: 'bekliyor', kaynak: null, ozet: '0/2 Blender plani cekildi, 0 take' }], son_hata: null });
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={vi.fn()} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('button', { name: /Adımları Göster/ }));
    expect(await screen.findByText('Çekim (AI / Kod / Blender)')).toBeTruthy();
  });
});

describe('AutopilotBar: onay tuzağı ve rehber kararı', () => {
  const SENARYO_HAZIR: OtoStep[] = THIRTEEN_STEPS.map((a) => (a.id === 'senaryo' ? { ...a, durum: 'hazir' as const, kaynak: null, ozet: 'Taslak hazir, onay bekliyor' } : a))
    .map((a) => (['baglanti', 'plan_taslagi', 'niyet', 'kaynaklar', 'referanslar', 'keyframes'].includes(a.id) ? { ...a, durum: 'bekliyor' as const } : a));
  const BASE = { film: 'demo', durum: 'hazir' as const, aktif_durak: 1, mevcut_asama: 'senaryo', sonraki_adim: 'senaryo', sonraki_sekme: 'brief',
    ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, son_hata: null };

  function izle(status: Record<string, unknown>) {
    const posts: { url: string; body: Record<string, unknown> }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/api/system/quality-policy')) return cevap({ prova_katman: 'kilit' });
      if (init?.method === 'POST') { posts.push({ url, body: JSON.parse(String(init.body || '{}')) }); return cevap({ ok: true, job_id: 'j1' }); }
      if (url.endsWith('/oto')) return cevap(status);
      return cevap({});
    }));
    return posts;
  }

  it('senaryo taslağı hazırken "Otomatik ilerle" onay GÖNDERMEZ: Hikâye sekmesine götürür ve onayın yönetmene ait olduğunu söyler', async () => {
    const posts = izle({ ...BASE, adimlar: SENARYO_HAZIR });
    const onNavigateStage = vi.fn();
    const notify = vi.fn();
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={onNavigateStage} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={notify} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Taslağı incele: Senaryo (onay sizin)' }));
    expect(screen.queryByRole('button', { name: /Otomatik ilerle/ })).toBeNull();
    expect(posts.filter((p) => p.url.endsWith('/oto/step'))).toHaveLength(0);
    expect(onNavigateStage).toHaveBeenCalledWith('brief');
    expect(notify).toHaveBeenCalledWith(expect.stringMatching(/onay.*sizin|yönetmen/i));
    expect(notify).toHaveBeenCalledWith(expect.stringContaining('akıştaki "Senaryo" adımında'));
    expect(notify).not.toHaveBeenCalledWith(expect.stringContaining('Hikâye sekmesinde'));
  });

  it('taslak üretilecek adımda istek onayla:false gider ve otomatik_onay hiç gönderilmez', async () => {
    const adimlar = THIRTEEN_STEPS.map((a) => (a.id === 'sahneler' ? { ...a, durum: 'bekliyor' as const } : a));
    const posts = izle({ ...BASE, mevcut_asama: 'sahneler', sonraki_adim: 'sahneler', adimlar });
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={vi.fn()} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
    await userEvent.click(await screen.findByRole('button', { name: /Otomatik ilerle/ }));
    await waitFor(() => expect(posts.some((p) => p.url.endsWith('/oto/step'))).toBe(true));
    const govde = posts.find((p) => p.url.endsWith('/oto/step'))!.body;
    expect(govde.onayla).toBe(false);
    expect(govde).not.toHaveProperty('otomatik_onay');
  });

  it('rehber yönetmen kararı bekliyorsa pilot ilerlemez: "Önce karar" düğmesi kararın sayfasına götürür', async () => {
    const posts = izle({ ...BASE, adimlar: THIRTEEN_STEPS,
      rehber_karar: { adim: 'gorsel_kurallar', ad: 'Ton ve stil', ozet: 'onay bekliyor', onay_eylem: 'Ton ve stili onayla', hedef: { sekme: 'mimari', alt: 'rules' } } });
    const onNavigateStage = vi.fn();
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={onNavigateStage} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
    const dugme = await screen.findByRole('button', { name: 'Önce sizin kararınız: Ton ve stil' });
    expect(screen.queryByRole('button', { name: /Otomatik ilerle/ })).toBeNull();
    await userEvent.click(dugme);
    expect(onNavigateStage).toHaveBeenCalledWith('mimari');
    expect(posts.filter((p) => p.url.endsWith('/oto/step'))).toHaveLength(0);
  });
});


describe('AutopilotBar: H3 olmayan filmde H3 ifadeleri ve seçenekleri', () => {
  function kurDurak2(h3PlaniVar: boolean) {
    const dry = { dry_run: true, ozet: 'Durak 2 dry-run', gpu_tahmin_dk: 2.4, h3_plani_var: h3PlaniVar,
      gpu_kalemleri: [h3PlaniVar ? 'MiniMax H3 cekim: 2 plan (kilit) ~28 dk' : 'Blender EEVEE cekim: 2 plan (1280x720) ~2.4 dk'], calistirilan: [] };
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
      const url = String(input);
      const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
      if (url.endsWith('/api/system/quality-policy')) return cevap({ prova_katman: 'kilit' });
      if (url.endsWith('/oto/start') && init?.method === 'POST') return cevap(dry);
      if (url.endsWith('/oto')) {
        return cevap({ film: 'demo', durum: 'hazir', aktif_durak: 2, mevcut_asama: 'muzik', sonraki_adim: 'muzik', sonraki_sekme: 'besteci',
          ozet: 'x', otomatik_onay_sayisi: 0, h3_lisans_gerekli: false, h3_plani_var: h3PlaniVar, adimlar: [...D1_TAMAM, D2_STEP], son_hata: null });
      }
      return cevap({});
    }));
    render(<AutopilotBar slug="demo" refreshTick={0} onNavigateStage={vi.fn()} onJobStarted={vi.fn()} onStateChanged={vi.fn()} notify={vi.fn()} />);
  }

  it('H3 planı yokken düğme başlığı "GPU H3 kullanır" demez ve pencere H3 katman seçeneklerini göstermez', async () => {
    kurDurak2(false);
    const dugme = await screen.findByRole('button', { name: /Durak 2: Müzik/ });
    expect(dugme.getAttribute('title') || '').not.toMatch(/H3/);
    await userEvent.click(dugme);
    expect(await screen.findByText('Tahmini GPU süresi: ~2.4 dk')).toBeTruthy();
    expect(screen.queryByText('Taslak (hızlı)')).toBeNull();
    expect(screen.getByTestId('h3-yok-notu')).toHaveTextContent('H3 planı yok');
  });

  it('H3 planı varsa eski başlık ve katman seçenekleri korunur', async () => {
    kurDurak2(true);
    const dugme = await screen.findByRole('button', { name: /Durak 2: Müzik/ });
    expect(dugme.getAttribute('title')).toMatch(/GPU H3 kullanır/);
    await userEvent.click(dugme);
    expect(await screen.findByText('Taslak (hızlı)')).toBeTruthy();
    expect(screen.queryByTestId('h3-yok-notu')).toBeNull();
  });
});
