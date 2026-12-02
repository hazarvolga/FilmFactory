import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';
import { BaslikYuvasiSaglayici, useBaslikYuvasi } from '../baslikYuvasi';
import { UcKolon } from './UcKolon';
import { KolonListesi } from './KolonListesi';
import { vi } from 'vitest';

const ciz = (sonrakiAd: string | null = '8 Dailies', durumlar?: { yukleniyor: boolean; hata: string | null }) => render(
  <UcKolon adimAd="Çekim" sonrakiAd={sonrakiAd} sol={<p>sol içerik</p>} orta={<p>orta içerik</p>}
    sag={<p>sağ içerik</p>} eylem={<button type="button">eylem</button>} durumlar={durumlar} />,
);

describe('UcKolon', () => {
  beforeEach(() => { localStorage.clear(); });

  it('üç bölgeyi etiketli rollerle çizer', () => {
    ciz();
    expect(screen.getByRole('complementary', { name: 'Önceki adımdan gelen' })).toHaveTextContent('sol içerik');
    expect(screen.getByRole('region', { name: 'Çekim: bu adımın işi' })).toHaveTextContent('orta içerik');
    expect(screen.getByRole('complementary', { name: 'Sonraki adım bunu kullanacak: 8 Dailies' })).toHaveTextContent('sağ içerik');
    expect(screen.getByRole('button', { name: 'eylem' })).toBeInTheDocument();
  });

  it('"Daralt" kolonu gizler, aria-expanded false olur ve tercih yazılır', async () => {
    ciz();
    const sol = screen.getByRole('complementary', { name: 'Önceki adımdan gelen' });
    const dugme = within(sol).getByRole('button', { name: 'Önceki adımdan gelen' });
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(dugme);
    expect(dugme).toHaveAttribute('aria-expanded', 'true');
    await userEvent.click(dugme);
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
    const icerik = document.getElementById(dugme.getAttribute('aria-controls') ?? '');
    expect(icerik).not.toBeNull();
    expect(icerik).toHaveAttribute('hidden');
    expect(localStorage.getItem('ff.ucKolon.sol')).toBe('0');
    expect(screen.getByText('orta içerik')).toBeVisible();
  });

  it('sonrakiAd null iken sağ başlık "Son adım"', () => {
    ciz(null);
    expect(screen.getByRole('complementary', { name: 'Son adım' })).toBeInTheDocument();
  });

  it('hata tek satırda bir kez duyurulur, orta etkilenmez', () => {
    ciz('8 Dailies', { yukleniyor: false, hata: 'ağ yok' });
    expect(screen.getAllByRole('alert')).toHaveLength(1);
    expect(screen.getByRole('alert')).toHaveTextContent('Yan kolon verisi okunamadı: ağ yok');
    expect(screen.getByText('orta içerik')).toBeInTheDocument();
  });
});

describe('KolonListesi', () => {
  const icerik = {
    baslik: 'Planlar',
    bos: 'Bu adımdan henüz çıktı yok',
    satirlar: [
      { id: 'plan:a', etiket: 'sc01_sh01', deger: 'keyframe yok', durum: 'eksik' as const, planId: 'sc01_sh01' },
      { id: 'git:d', etiket: 'Dailies', adimId: 'uretim:dailies' },
    ],
  };

  it('satır başına li; planId varsa "Çekmecede aç", adimId varsa "Git"', async () => {
    const onPlan = vi.fn();
    const onAdim = vi.fn();
    render(<KolonListesi icerik={icerik} onPlan={onPlan} onAdim={onAdim} />);
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'Çekmecede aç: sc01_sh01' }));
    expect(onPlan).toHaveBeenCalledWith('sc01_sh01', expect.any(HTMLElement));
    await userEvent.click(screen.getByRole('button', { name: 'Git: Dailies' }));
    expect(onAdim).toHaveBeenCalledWith('uretim:dailies');
  });

  it('onPlan verilmezse "Çekmecede aç" çizilmez; boşken bos metni', () => {
    const { rerender } = render(<KolonListesi icerik={icerik} />);
    expect(screen.queryByRole('button', { name: /Çekmecede aç/ })).toBeNull();
    rerender(<KolonListesi icerik={{ ...icerik, satirlar: [] }} />);
    expect(screen.getByText('Bu adımdan henüz çıktı yok')).toBeInTheDocument();
  });

  it('boşken hedef varsa "Git" düğmesi', async () => {
    const onAdim = vi.fn();
    render(<KolonListesi icerik={{ ...icerik, satirlar: [], bosHedef: { id: 'uretim:storyboard', ad: 'Niyet & Storyboard' } }} onAdim={onAdim} />);
    await userEvent.click(screen.getByRole('button', { name: 'Niyet & Storyboard adımına git' }));
    expect(onAdim).toHaveBeenCalledWith('uretim:storyboard');
  });
});

describe('UcKolon: özet düğmeleri başlık satırında (BaslikYuvasi)', () => {
  beforeEach(() => { localStorage.clear(); });

  function Yuvali({ basliga }: { basliga?: boolean }) {
    const y = useBaslikYuvasi();
    return (
      <>
        <div data-testid="yuva" ref={y?.setYuva} />
        <UcKolon adimAd="Look" sonrakiAd="4 Süreklilik" basliga={basliga} sol={<p>sol içerik</p>} orta={<p>orta</p>}
          sag={<p>sağ içerik</p>} eylem={null}
          solVeri={{ baslik: 'Senaryo', satirlar: [{ id: 'senaryo', etiket: 'Senaryo', deger: 'Sırada · Henüz yok' }], bos: '' }} />
      </>
    );
  }

  it('düğmeler yuvaya çizilir, içerik kolonda kalır; ikisi kapalıyken kolon çerçevesi gizlenir, açılınca yalnız açık kolon', async () => {
    const { container } = render(<BaslikYuvasiSaglayici><Yuvali /></BaslikYuvasiSaglayici>);
    const yuva = screen.getByTestId('yuva');
    const dugmeler = within(yuva).getAllByRole('button');
    expect(dugmeler.map((d) => d.textContent)).toEqual(['Senaryo · Henüz yok', '4 Süreklilik için']);
    const uk = container.querySelector('.akis-uk')!;
    expect(uk).toHaveClass('akis-uk-baslikta', 'bos');
    await userEvent.click(dugmeler[0]);
    expect(uk).toHaveClass('tek');
    expect(document.getElementById(dugmeler[0].getAttribute('aria-controls')!)).toHaveTextContent('sol içerik');
  });

  it('basliga=false (gizli bağlı kabuk) düğmeleri yerinde bırakır, yuvayı doldurmaz', () => {
    render(<BaslikYuvasiSaglayici><Yuvali basliga={false} /></BaslikYuvasiSaglayici>);
    expect(screen.getByTestId('yuva')).toBeEmptyDOMElement();
    expect(within(screen.getByRole('complementary', { name: 'Önceki adımdan gelen' })).getByRole('button')).toHaveTextContent('Senaryo · Henüz yok');
  });
});
