import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';

vi.mock('../api', async (orijinal) => ({
  ...(await orijinal<typeof import('../api')>()),
  kuyrukOku: vi.fn().mockResolvedValue({ items: [{ id: 'k1', durum: 'bekliyor', shot: 'S1' }], pending_minutes: 4 }),
  isleriOku: vi.fn().mockResolvedValue([
    { job_id: 'j1', command_label: 'Çekim S1', status: 'running', started_at: '2026-12-03T10:00:00' },
  ]),
}));
import type { PilotYaniti } from '../api';
import { ProjeOzetiEkrani, type OzetSekme } from './ProjeOzetiEkrani';

const EKRANLAR: Record<string, string> = {
  '1': 'Başlangıç', '2': 'Hikâye', '3': 'Storyboard', '4': 'Animatik', '5': 'Çekim',
  '6': 'Dailies', '7': 'Kurgu', '8': 'Skor ve ses', '9': 'Master', '10': 'Teslim',
};

function veriYap(ek: Partial<PilotYaniti['pilot']> = {}, adimlar?: PilotYaniti['omurga']['adimlar']): PilotYaniti {
  return {
    pilot: {
      durum: 'duraklatildi', adim: null, karar: null, sor: [],
      gecmis: [{ adim: 'anlatim', ad: 'Brief', soz: 'Onaylandı', kaynak: 'yonetmen' }],
      uyarilar: [{ adim: 'look', metin: 'Look bayat' }],
      teslim: null, son_hata: null, ...ek,
    },
    omurga: {
      adimlar: adimlar ?? [
        { id: 'temel', ad: 'Temel', durum: 'gecti', ekran: 1 },
        { id: 'anlatim', ad: 'Brief', durum: 'gecti', ekran: 2 },
        { id: 'k1', ad: 'Kilit 1', durum: 'gecti', ekran: 3 },
        { id: 'sb', ad: 'Storyboard', durum: 'bekliyor', ekran: 3 },
      ],
      siradaki: 'sb', kip: 'otomatik',
    },
    ekranlar: EKRANLAR,
  } as PilotYaniti;
}

function cizer(veri: PilotYaniti, ek: Partial<Parameters<typeof ProjeOzetiEkrani>[0]> = {}) {
  const props = {
    slug: 'deneme', veri, gonderiliyor: false,
    onGonder: vi.fn().mockResolvedValue(true), onEkranAc: vi.fn(), onBaslangicAc: vi.fn(),
    sekme: 'ozet' as OzetSekme, onSekme: vi.fn(), ...ek,
  };
  return { ...render(<ProjeOzetiEkrani {...props} />), props };
}

afterEach(() => vi.clearAllMocks());

describe('ProjeOzetiEkrani', () => {
  it('üç grubu ve kilit durumlarını gösterir', () => {
    cizer(veriYap());
    expect(screen.getByText('Hazırlık')).toBeInTheDocument();
    expect(screen.getByText('Prodüksiyon')).toBeInTheDocument();
    expect(screen.getByText('Post ve teslim')).toBeInTheDocument();
    expect(screen.getByText(/Ön prodüksiyon kilidi/)).toHaveTextContent('Onaylı');
    expect(screen.getByText(/Görüntü kilidi/)).toHaveTextContent('Bilinmiyor');
  });

  it('akış satırına tıklayınca onEkranAc ekran numarasıyla çağrılır', () => {
    const { props } = cizer(veriYap());
    fireEvent.click(screen.getByRole('button', { name: /Storyboard/ }));
    expect(props.onEkranAc).toHaveBeenCalledWith(3);
  });

  it('Kararlar sekmesi pilot geçmişini ve PilotKontrolu gösterir', () => {
    const { props } = cizer(veriYap(), { sekme: 'kararlar' });
    expect(screen.getByText(/Onaylandı/)).toBeInTheDocument();
    expect(screen.getByText('Look bayat')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Devam et' }));
    expect(props.onGonder).toHaveBeenCalledWith('devam');
  });

  it('pilot hata durumunda çökmez ve Hata rozeti görünür', () => {
    cizer(veriYap({ durum: 'hata', son_hata: 'Çekim motoru yanıt vermedi' }));
    expect(screen.getByText('Hata')).toBeInTheDocument();
    expect(screen.getByText(/Çekim motoru yanıt vermedi/)).toBeInTheDocument();
  });

  it("hata durumunda 'Hatayı aç' onKarariAc çağırır, karar beklerken 'Kararı aç' gösterilir", () => {
    const { props, unmount } = cizer(veriYap({ durum: 'hata', son_hata: 'x' }), { onKarariAc: vi.fn() });
    fireEvent.click(screen.getByRole('button', { name: 'Hatayı aç' }));
    expect(props.onKarariAc).toHaveBeenCalledTimes(1);
    unmount();
    const { props: p2 } = cizer(veriYap({ durum: 'karar_bekliyor', karar: 'sinopsis', adim: 'sinopsis' }), { onKarariAc: vi.fn() });
    fireEvent.click(screen.getByRole('button', { name: 'Kararı aç' }));
    expect(p2.onKarariAc).toHaveBeenCalledTimes(1);
  });

  it('pilot bitti durumunda Teslim satırı bitti rozeti alır', () => {
    const adimlar = Object.keys(EKRANLAR).map((no) => ({
      id: `a${no}`, ad: `Adım ${no}`, durum: 'gecti', ekran: Number(no),
    }));
    cizer(veriYap({ durum: 'bitti' }, adimlar));
    const teslim = screen.getByRole('button', { name: /Teslim/ });
    expect(within(teslim).getByText('Hazır')).toBeInTheDocument();
  });

  it('brief eksikken Başlangıç\'ı aç düğmesi onBaslangicAc çağırır', () => {
    const adimlar = [{ id: 'temel', ad: 'Temel', durum: 'bekliyor', ekran: 1 }];
    const { props } = cizer(veriYap({ durum: 'bosta' }, adimlar));
    expect(screen.getByText('Brief eksik')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: "Başlangıç'ı aç" }));
    expect(props.onBaslangicAc).toHaveBeenCalledTimes(1);
  });

  it('karar bekleyenler kartı karar adını bir kez gösterir (sor tekrarı yok)', () => {
    const v = veriYap({ durum: 'karar_bekliyor', karar: 'sinopsis', adim: 'sinopsis', sor: ['sinopsis'] });
    v.omurga.adimlar.push({ id: 'sinopsis', ad: 'Sinopsis', durum: 'bekliyor', ekran: 2 });
    cizer(v);
    const kart = screen.getByRole('region', { name: 'Karar bekleyenler' });
    expect(within(kart).getAllByText('Sinopsis')).toHaveLength(1);
  });

  it('serbest gezinme kapalıyken gelecek ekran satırı devre dışıdır', () => {
    const { props } = cizer(veriYap(), { serbestGezinme: false });
    const sat = screen.getByRole('button', { name: /Animatik/ });
    expect(sat).toBeDisabled();
    fireEvent.click(sat);
    expect(props.onEkranAc).not.toHaveBeenCalled();
  });

  it('boş adımlarda çökmez', () => {
    cizer(veriYap({}, []));
    expect(screen.getByText('Hazırlık')).toBeInTheDocument();
  });

  it('sekme düğmesi onSekme çağırır', () => {
    const { props } = cizer(veriYap());
    fireEvent.click(screen.getByRole('tab', { name: 'Kararlar' }));
    expect(props.onSekme).toHaveBeenCalledWith('kararlar');
  });

  it('İş kuyruğu sekmesi kuyruk ve işleri listeler', async () => {
    cizer(veriYap(), { sekme: 'is-kuyrugu' });
    expect(await screen.findByText('Çekim S1')).toBeInTheDocument();
    expect(await screen.findByText(/S1/, { selector: '.hub-ozet-kuyruk li' })).toBeInTheDocument();
  });
});
