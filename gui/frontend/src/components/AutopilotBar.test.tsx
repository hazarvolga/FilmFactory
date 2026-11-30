import { render, screen } from '@testing-library/react';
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
    expect(screen.getByRole('button', { name: 'Sıradaki: Referans Önizlemeleri →' })).toBeTruthy();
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

    expect(await screen.findByText(/10\/13 adım tamamlandı · Sıradaki: Referans Önizlemeleri/)).toBeTruthy();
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
