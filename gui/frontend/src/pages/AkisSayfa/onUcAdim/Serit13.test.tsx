import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { adimlar13 } from './adim13';
import { durumlar13, type AdimDurumu } from './durum13';
import { Serit13 } from './Serit13';
import { birlesik, evreler, gercekSayfa, udYap } from './testVerisi';

const HEPSI = Object.fromEntries(['temel', 'anlatim', 'gorsel_kurallar', 'sahneler', 'kimlikler', 'senaryo', 'gorsel_kimlik', 'kapilar'].map((k) => [k, 'yapildi' as const]));

function ciz(seciliId = 'senaryo', ek: Record<string, AdimDurumu> = {}, h = {}, onSec = vi.fn()) {
  const b = birlesik(gercekSayfa(h), evreler());
  const a13 = adimlar13(b);
  const durumlar = { ...durumlar13(a13, b, udYap()), ...ek };
  const r = render(<Serit13 adimlar={a13} durumlar={durumlar} seciliId={seciliId} simdiId="senaryo" onSec={onSec} />);
  return { ...r, onSec, nav: screen.getByRole('navigation', { name: 'Üretim adımları' }) };
}

describe('Serit13', () => {
  it('4 faz grubu, 12 numaralı öğe + K1 ve K2 (Pilot durak ipucu)', () => {
    const { nav } = ciz();
    expect(within(nav).getAllByRole('group').map((g) => g.getAttribute('aria-label'))).toEqual(['Geliştirme', 'Ön prodüksiyon', 'Prodüksiyon', 'Post']);
    const dugmeler = within(nav).getAllByRole('button');
    expect(dugmeler).toHaveLength(14);
    const k1 = within(nav).getByRole('button', { name: /^K1 Ön prodüksiyon onayı/ });
    expect(k1).toHaveTextContent('K1');
    expect(k1).toHaveAttribute('title', 'Pilot durak 1');
    expect(within(nav).getByRole('button', { name: /^K2 Picture lock/ })).toHaveAttribute('title', 'Pilot durak 2');
    const sira = dugmeler.map((d) => d.getAttribute('aria-label')?.split(',')[0]);
    expect(sira).toEqual(['1 Başlangıç', '2 Senaryo & Look', '3 Süreklilik', '4 Storyboard', '5 Animatik', 'K1 Ön prodüksiyon onayı',
      '6 Çekim', '7 Dailies', '8 Kurgu', 'K2 Picture lock', '9 Skor', '10 Ses & miks', '11 Master', '12 Teslim']);
  });

  it('onaylı öğede görünür durum yazısı yok, erişilebilir adda ", onaylı"/", tamam"; eskimiş "▲ eskimiş" ve title nedeni', () => {
    const { nav } = ciz('sureklilik', {
      senaryo: { durum: 'onayli', etiket: 'onaylı', neden: null, izlenmiyor: false },
      skor: { durum: 'eskimis', etiket: 'eskimiş', neden: 'KİLİT 2 eskidi: kesim kilitten sonra değişti', izlenmiyor: false },
    });
    const sen = within(nav).getByRole('button', { name: /^2 Senaryo & Look/ });
    expect(sen).toHaveAccessibleName('2 Senaryo & Look, onaylı, sizden bekleniyor');
    expect(sen).not.toHaveTextContent('onaylı');
    const skor = within(nav).getByRole('button', { name: /^9 Skor/ });
    expect(skor).toHaveTextContent('▲ eskimiş');
    expect(skor).toHaveAttribute('title', 'KİLİT 2 eskidi: kesim kilitten sonra değişti');
    expect(skor).toHaveAccessibleName('9 Skor, eskimiş, KİLİT 2 eskidi: kesim kilitten sonra değişti');
  });

  it('seçili öğe aria-current="step"; şimdi adımı "sizden bekleniyor" der; tıklama onSec(adım kimliği)', async () => {
    const { nav, onSec } = ciz('cekim');
    const cekim = within(nav).getByRole('button', { name: /^6 Çekim/ });
    expect(cekim).toHaveAttribute('aria-current', 'step');
    expect(nav.querySelectorAll('[aria-current="step"]')).toHaveLength(1);
    expect(within(nav).getByRole('button', { name: /^2 Senaryo & Look/ })).toHaveAccessibleName(/sizden bekleniyor$/);
    await userEvent.click(within(nav).getByRole('button', { name: /^K1/ }));
    expect(onSec).toHaveBeenCalledWith('kilit-1');
  });

  it('Geliştirme tümü onaylı ve seçili adım Çekim → Geliştirme tek düğme aria-expanded=false; tıklanınca açılır', async () => {
    const { nav } = ciz('cekim', {}, HEPSI);
    const grup = within(nav).getByRole('group', { name: 'Geliştirme' });
    const dugme = within(grup).getByRole('button');
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
    expect(dugme).toHaveTextContent('Geliştirme ✓ 2/2');
    expect(within(nav).queryByRole('button', { name: /^1 Başlangıç/ })).toBeNull();
    await userEvent.click(dugme);
    expect(within(nav).getByRole('button', { name: /^1 Başlangıç/ })).toBeInTheDocument();
    expect(within(nav).getByRole('button', { name: /^2 Senaryo/ })).toBeInTheDocument();
  });

  it('kapalı faz açılınca odak o fazın ilk öğesine taşınır (body\'ye düşmez) ve roving durağı odur', async () => {
    const { nav } = ciz('cekim', {}, HEPSI);
    const dugme = within(within(nav).getByRole('group', { name: 'Geliştirme' })).getByRole('button');
    dugme.focus();
    await userEvent.keyboard('{Enter}');
    const brief = within(nav).getByRole('button', { name: /^1 Başlangıç/ });
    expect(brief).toHaveFocus();
    expect(brief).toHaveAttribute('tabindex', '0');
  });

  it('seçili adımı içeren faz hep açıktır', () => {
    const { nav } = ciz('brief', {}, HEPSI);
    expect(within(nav).getByRole('button', { name: /^1 Başlangıç/ })).toHaveAttribute('aria-current', 'step');
  });

  it('roving tabindex: yalnız seçili öğe sekme durağı; ArrowRight odağı K1\'e de taşır; Home/End uçlar', async () => {
    const { nav } = ciz('animatik');
    const anim = within(nav).getByRole('button', { name: /^5 Animatik/ });
    expect(within(nav).getAllByRole('button').filter((d) => d.tabIndex === 0)).toEqual([anim]);
    anim.focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(document.activeElement).toBe(within(nav).getByRole('button', { name: /^K1/ }));
    await userEvent.keyboard('{ArrowRight}');
    expect(document.activeElement).toBe(within(nav).getByRole('button', { name: /^6 Çekim/ }));
    await userEvent.keyboard('{End}');
    expect(document.activeElement).toBe(within(nav).getByRole('button', { name: /^12 Teslim/ }));
    await userEvent.keyboard('{Home}');
    expect(document.activeElement).toBe(within(nav).getByRole('button', { name: /^1 Başlangıç/ }));
  });

  it('seçili öğe değişince görünür alana kaydırılır; scrollIntoView yoksa çökmez', () => {
    const kaydir = vi.fn();
    const eski = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = kaydir;
    try {
      const { rerender } = ciz('brief');
      const b = birlesik(gercekSayfa(), evreler());
      const a13 = adimlar13(b);
      rerender(<Serit13 adimlar={a13} durumlar={durumlar13(a13, b, null)} seciliId="teslim" simdiId={null} onSec={vi.fn()} />);
      expect(kaydir).toHaveBeenCalled();
    } finally {
      Element.prototype.scrollIntoView = eski;
    }
  });
});
