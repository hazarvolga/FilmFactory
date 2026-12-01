import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { SayfaAdim, SayfaDurum } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { URETIM_SEKMELERI, type BirlesikAdim, type UretimDurum } from './adimModeli';

function hazirlik(i: number, durum: SayfaDurum, kilit: SayfaAdim['kilit'] = 'sirali'): BirlesikAdim {
  const a: SayfaAdim = { id: `a${i}`, ad: `Hazır ${i}`, aciklama: '', durum, ozet: '', bagli_adimlar: [], sert_kapi: false, kilit, hedef: null, eylem: null, onay: null };
  return { id: a.id, ad: a.ad, faz: 'hazirlik', sira: i, hazirlik: a };
}

const DURUMLAR: UretimDurum[] = ['tamam', 'siradaki', 'bekliyor', 'atlandi', 'bilinmiyor', 'tamam', 'tamam', 'bekliyor'];

function uretim(i: number): BirlesikAdim {
  const s = URETIM_SEKMELERI[i];
  return { id: `uretim:${s.id}`, ad: s.ad, faz: 'uretim', sira: 9 + i, uretim: { sekme: s.id, durum: DURUMLAR[i], etiket: '', ozet: '' } };
}

const HAZIR_DURUMLAR: SayfaDurum[] = ['yapildi', 'bekleniyor', 'eskimis', 'sirada', 'yapildi', 'yapildi', 'yapildi', 'yapildi'];
const tum = () => [...HAZIR_DURUMLAR.map((d, i) => hazirlik(i + 1, d, d === 'sirada' ? 'acik' : 'sirali')), ...URETIM_SEKMELERI.map((_, i) => uretim(i))];

function goster(adimlar = tum(), seciliId = 'a1', onSec = vi.fn()) {
  render(<AdimMenusu adimlar={adimlar} seciliId={seciliId} onSec={onSec} />);
  return { onSec, nav: screen.getByRole('navigation', { name: 'Akış adımları' }) };
}

describe('AdimMenusu', () => {
  it('iki etiketli grup ve 16 düğme gösterir, numaralar kesintisizdir', () => {
    const { nav } = goster();
    expect(within(nav).getByRole('group', { name: 'Hazırlık' })).toBeInTheDocument();
    expect(within(nav).getByRole('group', { name: 'Üretim' })).toBeInTheDocument();
    expect(within(nav).getByText('Hazırlık')).toBeVisible();
    expect(within(nav).getByText('Üretim')).toBeVisible();
    const dugmeler = within(nav).getAllByRole('button');
    expect(dugmeler).toHaveLength(16);
    expect(dugmeler.map((d) => d.querySelector('.akis-adim-n')?.textContent)).toEqual(Array.from({ length: 16 }, (_, i) => String(i + 1)));
  });

  it('hazırlık durumlarının sınıfı, yazısı ve erişilebilir adı bugünkü gibidir', () => {
    const { nav } = goster();
    const d = (ad: string) => within(nav).getByRole('button', { name: new RegExp(ad) });
    expect(d('Hazır 1')).toHaveClass('akis-adim', 'd-yapildi');
    expect(d('Hazır 1')).toHaveAccessibleName(/yapıldı/);
    expect(d('Hazır 2')).toHaveClass('d-bekleniyor');
    expect(d('Hazır 2')).toHaveTextContent('sizden bekleniyor');
    expect(d('Hazır 3')).toHaveClass('d-eskimis');
    expect(d('Hazır 3')).toHaveTextContent('eskimiş');
    expect(d('Hazır 4')).toHaveClass('d-sirada');
    expect(d('Hazır 4')).toHaveAttribute('title', 'Hazır 4: sırada, kilit açık');
    expect(d('Hazır 4')).toHaveTextContent('kilit açık');
  });

  it('üretim durumlarının sınıfı, görünür yazısı ve erişilebilir adı doğrudur', () => {
    const { nav } = goster();
    const d = (ad: string) => within(nav).getByRole('button', { name: new RegExp(ad) });
    expect(d('Niyet & Storyboard')).toHaveClass('akis-adim', 'u-tamam');
    expect(d('Niyet & Storyboard')).toHaveAccessibleName(/tamam/);
    expect(d('Müzik')).toHaveClass('u-siradaki');
    expect(d('Müzik')).toHaveTextContent('sıradaki');
    expect(d('Ses & Miks')).toHaveClass('u-bekliyor');
    expect(d('Ses & Miks')).toHaveTextContent('bekliyor');
    expect(d('Çekim')).toHaveClass('u-atlandi');
    expect(d('Çekim')).toHaveTextContent('atlandı');
    expect(d('Dailies')).toHaveClass('u-bilinmiyor');
  });

  it('yapıldı ve tamam adımlarında görünür durum yazısı yoktur', () => {
    const { nav } = goster();
    for (const ad of [/Hazır 1/, /Niyet & Storyboard/, /Kurgu/, /Dailies/]) {
      const b = within(nav).getByRole('button', { name: ad });
      expect(b.querySelector('.akis-adim-durum')).toBeNull();
    }
  });

  it('seçili adımda aria-current=step vardır ve tıklama onSec çağırır', async () => {
    const { nav, onSec } = goster(tum(), 'uretim:kurgu');
    const secili = within(nav).getAllByRole('button').filter((b) => b.getAttribute('aria-current') === 'step');
    expect(secili).toHaveLength(1);
    expect(secili[0]).toHaveAccessibleName(/Kurgu/);
    await userEvent.click(within(nav).getByRole('button', { name: /Hazır 3/ }));
    expect(onSec).toHaveBeenCalledWith('a3');
  });

  it('ok tuşları, Home ve End odağı iki grup boyunca taşır; Enter ve Space seçer', async () => {
    const { nav, onSec } = goster(tum(), 'a8');
    const dugmeler = within(nav).getAllByRole('button');
    expect(dugmeler.map((b) => b.tabIndex)).toEqual(dugmeler.map((b) => (b === dugmeler[7] ? 0 : -1)));
    dugmeler[7].focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(dugmeler[8]).toHaveFocus();
    await userEvent.keyboard('{ArrowLeft}{ArrowLeft}');
    expect(dugmeler[6]).toHaveFocus();
    await userEvent.keyboard('{End}');
    expect(dugmeler[15]).toHaveFocus();
    await userEvent.keyboard('{ArrowRight}');
    expect(dugmeler[15]).toHaveFocus();
    await userEvent.keyboard('{Home}');
    expect(dugmeler[0]).toHaveFocus();
    await userEvent.keyboard('{Enter}');
    expect(onSec).toHaveBeenLastCalledWith('a1');
    await userEvent.keyboard('{ArrowRight} ');
    expect(onSec).toHaveBeenLastCalledWith('a2');
  });

  it('adımı olmayan grubu göstermez', () => {
    const { nav } = goster(tum().filter((a) => a.faz === 'hazirlik'));
    expect(within(nav).getByRole('group', { name: 'Hazırlık' })).toBeInTheDocument();
    expect(within(nav).queryByRole('group', { name: 'Üretim' })).toBeNull();
    expect(within(nav).queryByText('Üretim')).toBeNull();
  });

  it('seçili adım değişince menüde görünür alana kaydırılır; scrollIntoView yoksa çökmez', () => {
    const orijinal = Element.prototype.scrollIntoView;
    const kaydir = vi.fn();
    Element.prototype.scrollIntoView = kaydir;
    try {
      const { rerender } = render(<AdimMenusu adimlar={tum()} seciliId="a1" onSec={vi.fn()} />);
      kaydir.mockClear();
      rerender(<AdimMenusu adimlar={tum()} seciliId="uretim:lisans" onSec={vi.fn()} />);
      expect(kaydir).toHaveBeenCalledTimes(1);
      expect(kaydir).toHaveBeenCalledWith({ block: 'nearest', inline: 'nearest' });
      expect(kaydir.mock.contexts[0]).toHaveAttribute('aria-current', 'step');
      // @ts-expect-error jsdom benzeri ortam: yöntem yok
      delete Element.prototype.scrollIntoView;
      expect(() => rerender(<AdimMenusu adimlar={tum()} seciliId="a2" onSec={vi.fn()} />)).not.toThrow();
    } finally {
      Element.prototype.scrollIntoView = orijinal;
    }
  });
});
