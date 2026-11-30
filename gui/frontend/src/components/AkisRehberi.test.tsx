import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AkisRehberi } from './AkisRehberi';

type Adim = { id: string; ad: string; grup: string; durum: string; ozet: string; neden: string; eylem: string; hedef: Record<string, string>; kilit_nedeni: string; bayat: boolean };

function adim(id: string, ad: string, grup: string, durum: string, ozet = '', ek: Partial<Adim> = {}): Adim {
  return { id, ad, grup, durum, ozet, neden: `${ad} nedeni`, eylem: `${ad} eylemi`, hedef: { sekme: 'brief', alt: 'temel' }, kilit_nedeni: '', bayat: false, ...ek };
}

const ARA = {
  film: 'amat-v03', simdi: 'kimlikler', sonra: 'senaryo', bitti: false, ilerleme: { yapildi: 3, toplam: 8 },
  sonraki_ekran: { sekme: 'storyboard', ad: 'Niyet ve storyboard' },
  adimlar: [
    adim('temel', 'Temel bilgiler', 'Hikâye', 'yapildi', 'Fragman · 2 dk · Sinema 21:9'),
    adim('anlatim', 'Anlatım', 'Hikâye', 'yapildi', 'plan listesi, 2802 karakter'),
    adim('sahneler', 'Sahneler', 'Hikâye', 'yapildi', '17 sahne', { bayat: true, hedef: { sekme: 'brief', alt: 'hikaye', hikaye_sekmesi: 'sinopsis' } }),
    adim('kimlikler', 'Kimlikler', 'Hikâye', 'simdi', 'Henüz çıkarılmadı', { eylem: 'Kimlikleri öner', hedef: { sekme: 'mimari', alt: 'characters' } }),
    adim('senaryo', 'Senaryo', 'Hikâye', 'kilitli', 'Taslak', { kilit_nedeni: 'Önce: Kimlikler' }),
    adim('gorsel_kurallar', 'Görsel kurallar', 'Görsel dünya', 'kilitli', '', { kilit_nedeni: 'Önce: Kimlikler' }),
    adim('gorsel_kimlik', 'Görsel kimlik', 'Görsel dünya', 'kilitli', '', { kilit_nedeni: 'Önce: Kimlikler' }),
    adim('kapilar', 'Kapılar', 'Çekim öncesi', 'kilitli', '', { kilit_nedeni: 'Önce: Kimlikler' }),
  ],
};

function kur(govde: unknown, ok = true, onGit = vi.fn()) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok, status: ok ? 200 : 500, statusText: '', text: async () => JSON.stringify(govde) }) as Response));
  render(<AkisRehberi slug="amat-v03" onGit={onGit} />);
  return onGit;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('AkisRehberi', () => {
  it('üstte şimdi kartı: adım, sonra, ilerleme', async () => {
    kur(ARA);
    expect(await screen.findByTestId('akis-simdi')).toHaveTextContent('Kimlikler');
    expect(screen.getByTestId('akis-ust')).toHaveTextContent('Şimdi · adım 4 / 8');
    expect(screen.getByTestId('akis-ust')).toHaveTextContent('Sonra: Senaryo');
  });

  it('tek ana düğme hedefe gider', async () => {
    const onGit = kur(ARA);
    await userEvent.click(await screen.findByRole('button', { name: /Kimlikleri öner/ }));
    expect(onGit).toHaveBeenCalledWith({ sekme: 'mimari', alt: 'characters' });
  });

  it('biten adımlar tek satır, Düzenle hedefe gider, bayat uyarı gösterilir', async () => {
    const onGit = kur(ARA);
    expect(await screen.findByText('17 sahne')).toBeInTheDocument();
    expect(screen.getByText(/Temel bilgiler değişti/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Sahneler düzenle' }));
    expect(onGit).toHaveBeenCalledWith({ sekme: 'brief', alt: 'hikaye', hikaye_sekmesi: 'sinopsis' });
  });

  it('kilitli adımlar nedenini gösterir ve tıklanamaz', async () => {
    kur(ARA);
    const nedenler = await screen.findAllByText('Önce: Kimlikler');
    expect(nedenler).toHaveLength(4);
    expect(screen.queryByRole('button', { name: /Senaryo eylemi/ })).toBeNull();
  });

  it('her şey bitince sonraki ekrana yönlendirir', async () => {
    const bitti = { ...ARA, simdi: null, sonra: null, bitti: true, ilerleme: { yapildi: 8, toplam: 8 },
      adimlar: ARA.adimlar.map((a) => ({ ...a, durum: 'yapildi', kilit_nedeni: '', bayat: false })) };
    const onGit = kur(bitti);
    await userEvent.click(await screen.findByRole('button', { name: /Niyet ve storyboard/ }));
    expect(onGit).toHaveBeenCalledWith({ sekme: 'storyboard', alt: '' });
  });

  it('hata olursa nedenini gösterir ve yeniden denenebilir', async () => {
    kur({ detail: 'Akış okunamadı' }, false);
    expect(await screen.findByRole('alert')).toHaveTextContent('Akış okunamadı');
    expect(screen.getByRole('button', { name: 'Yeniden dene' })).toBeInTheDocument();
  });
});
