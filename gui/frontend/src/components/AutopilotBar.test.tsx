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
