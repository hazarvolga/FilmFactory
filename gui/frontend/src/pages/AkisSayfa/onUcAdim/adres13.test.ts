import { describe, expect, it } from 'vitest';
import type { AkisSayfa } from '../../../lib/akisSayfa';
import { adimlar13 } from './adim13';
import { adimAnahtari, adresHedefi13, SEKANS_ALTI, ilkAcikAdim13, kanonikAdres13, pilotHedefi13, siradakiUretim13 } from './adres13';
import { durumlar13 } from './durum13';
import { birlesik, evreler, gercekSayfa, udYap } from './testVerisi';

function kur(sayfa: AkisSayfa = gercekSayfa({ temel: 'yapildi' }, 'anlatim'), st: Record<string, string> = {}) {
  const b = birlesik(sayfa, evreler(st));
  const a13 = adimlar13(b);
  const d = durumlar13(a13, b, udYap());
  return {
    a13, b, d,
    coz: (adres: string) => adresHedefi13(adres, a13, b, sayfa, d),
    pilot: (s: string) => pilotHedefi13(s, a13, b, sayfa, d),
    ilk: () => ilkAcikAdim13(a13, b, d, sayfa),
  };
}

describe('adresHedefi13 + kanonikAdres13 (spec §6.4)', () => {
  const { coz } = kur();
  it.each<[string, { adim: string; alt: string | null } | null, string]>([
    ['akis2', null, 'akis2'], ['akis', null, 'akis2'], ['', null, 'akis2'], ['xyz', null, 'akis2'],
    ['temel', { adim: 'brief', alt: 'temel' }, 'temel'],
    ['anlatim', { adim: 'senaryo', alt: 'anlatim' }, 'anlatim'],   // Anlatım, Senaryo'nun ilk alt sekmesidir
    ['sahneler', { adim: 'senaryo', alt: 'sahneler' }, 'sahneler'],
    ['senaryo', { adim: 'senaryo', alt: 'senaryo' }, 'senaryo'],
    ['gorsel_kurallar', { adim: 'senaryo', alt: 'look:anayasa' }, 'look:anayasa'],
    ['look:anayasa', { adim: 'senaryo', alt: 'look:anayasa' }, 'look:anayasa'],
    ['look:dna', { adim: 'senaryo', alt: 'look:dna' }, 'look:dna'],
    ['kimlikler', { adim: 'sureklilik', alt: 'kimlikler' }, 'kimlikler'],
    ['gorsel_kimlik', { adim: 'sureklilik', alt: 'gorsel_kimlik' }, 'gorsel_kimlik'],
    ['kapilar', { adim: 'kilit-1', alt: 'kapilar' }, 'kilit-1'],
    ['bolge', { adim: 'brief', alt: 'bolge' }, 'bolge'],
    ['muzik', { adim: 'senaryo', alt: 'muzik' }, 'muzik'],   // Senaryo'nun ilk sekmesi (sunucu adımı yok)
    ['storyboard', { adim: 'storyboard', alt: 'uretim:storyboard' }, 'storyboard'],
    ['cekim', { adim: 'cekim', alt: 'uretim:cekim' }, 'cekim'],
    ['dailies', { adim: 'dailies', alt: 'uretim:dailies' }, 'dailies'],
    ['kurgu', { adim: 'kurgu', alt: 'uretim:kurgu' }, 'kurgu'],
    ['ses', { adim: 'ses', alt: 'uretim:ses' }, 'ses'],
    ['master', { adim: 'master', alt: 'uretim:master' }, 'master'],
    ['lisans', { adim: 'teslim', alt: 'uretim:lisans' }, 'teslim'],
    ['uretim:kurgu', { adim: 'kurgu', alt: 'uretim:kurgu' }, 'kurgu'],
    ['look', { adim: 'senaryo', alt: 'look:anayasa' }, 'look:anayasa'],
    ['sureklilik', { adim: 'sureklilik', alt: 'kimlikler' }, 'kimlikler'],
    ['animatik', { adim: 'animatik', alt: 'uretim:besteci' }, 'animatik'],
    ['skor', { adim: 'skor', alt: 'uretim:besteci' }, 'skor'],
    ['teslim', { adim: 'teslim', alt: 'uretim:lisans' }, 'teslim'],
    ['kilit-1', { adim: 'kilit-1', alt: 'kapilar' }, 'kilit-1'],
    ['kilit-2', { adim: 'kilit-2', alt: null }, 'kilit-2'],
    ['besteci', { adim: 'animatik', alt: 'uretim:besteci' }, 'animatik'],
    ['brief', { adim: 'senaryo', alt: 'anlatim' }, 'anlatim'],    // eski brief sekmesi şimdiye (anlatım) gider
    ['mimari', { adim: 'senaryo', alt: 'look:anayasa' }, 'look:anayasa'],
  ])('%s', (adres, hedef, kanonik) => {
    const h = coz(adres);
    expect(h).toEqual(hedef);
    expect(kanonikAdres13(h)).toBe(kanonik);
    // Kanonik adres yeniden çözülünce aynı seçim (yönlendirme döngüsü yok).
    expect(coz(kanonikAdres13(h))).toEqual(hedef);
  });

  it('besteci: Storyboard onaylıysa Skor', () => {
    expect(kur(undefined, { storyboard: 'TAMAM' }).coz('besteci')).toEqual({ adim: 'skor', alt: 'uretim:besteci' });
  });

  it('mimari (pilot kuralı): şimdi kimliklerse Süreklilik + kimlikler alt sekmesi', () => {
    const { coz } = kur(gercekSayfa({ temel: 'yapildi', anlatim: 'yapildi', gorsel_kurallar: 'yapildi' }, 'kimlikler'));
    expect(coz('mimari')).toEqual({ adim: 'sureklilik', alt: 'kimlikler' });
  });

  it('kapilar yoksa kilit-1 alt sekmesiz; bölge sekmesi yok', () => {
    const s = gercekSayfa();
    const { coz } = kur({ ...s, adimlar: s.adimlar.filter((a) => a.id !== 'kapilar') });
    expect(coz('kapilar')).toEqual({ adim: 'kilit-1', alt: null });
    expect(coz('bolge')).toBeNull();
  });

  it('adimAnahtari: adımın varsayılan alt sekmeli adresi', () => {
    const { a13 } = kur();
    expect(a13.map(adimAnahtari)).toEqual(['temel', 'anlatim', 'kimlikler', 'storyboard', 'animatik',
      'kilit-1', 'cekim', 'dailies', 'kurgu', 'kilit-2', 'skor', 'ses', 'master', 'teslim']);
  });
});

describe('pilotHedefi13', () => {
  it('besteci, lisans, akis/akis2 ve bilinmeyen', () => {
    const { pilot } = kur();
    expect(pilot('lisans')).toEqual({ adim: 'teslim', alt: 'uretim:lisans' });
    expect(pilot('besteci')?.adim).toBe('animatik');
    expect(pilot('akis2')).toEqual({ adim: 'senaryo', alt: 'anlatim' });
    expect(pilot('yok')).toBeNull();
    expect(kur(gercekSayfa({}, null)).pilot('akis')).toBeNull();
  });
});

describe('ilkAcikAdim13 ve siradakiUretim13 (13 sırası)', () => {
  const HEPSI = gercekSayfa(Object.fromEntries(['temel', 'anlatim', 'gorsel_kurallar', 'sahneler', 'kimlikler', 'senaryo', 'gorsel_kimlik', 'kapilar'].map((k) => [k, 'yapildi'])), null);
  it('hazırlık şimdisi: kapsayan adım + alt', () => { expect(kur().ilk()).toEqual({ adim: 'senaryo', alt: 'anlatim' }); });
  it('şimdi kapilar → kilit-1', () => { expect(kur(gercekSayfa({}, 'kapilar')).ilk()).toEqual({ adim: 'kilit-1', alt: 'kapilar' }); });
  it('rehber bitmiş: storyboard TAMAM + besteci SIRADAKI → Skor', () => {
    expect(kur(HEPSI, { storyboard: 'TAMAM', besteci: 'SIRADAKI' }).ilk()?.adim).toBe('skor');
  });
  it('rehber bitmiş: kurgu ve ses sıradaki → 13 sırasında önce Kurgu', () => {
    const k = kur(HEPSI, { storyboard: 'TAMAM', besteci: 'TAMAM', ses: 'SIRADAKI', kurgu: 'SIRADAKI' });
    expect(k.ilk()?.adim).toBe('kurgu');
    expect(siradakiUretim13(k.a13, k.b, k.d)?.id).toBe('kurgu');
  });
  it('gui_stages yok: ilk üretim adımı (Storyboard); hepsi tamam: son adım', () => {
    const b = birlesik(HEPSI, undefined);
    const a13 = adimlar13(b);
    const d = durumlar13(a13, b, null);
    expect(ilkAcikAdim13(a13, b, d, HEPSI)?.adim).toBe('storyboard');
    const t = kur(HEPSI, Object.fromEntries(['storyboard', 'besteci', 'ses', 'cekim', 'dailies', 'kurgu', 'master', 'lisans'].map((k) => [k, 'TAMAM'])));
    expect(t.ilk()?.adim).toBe('teslim');
    expect(siradakiUretim13(t.a13, t.b, t.d)).toBeNull();
  });
});

describe('sekanslar adresi', () => {
  it('`#/film/<slug>/sekanslar` Senaryo adımının Sekanslar sekmesini seçer ve kanonik adres olarak geri yazılır', () => {
    const { coz } = kur();
    expect(coz(SEKANS_ALTI)).toEqual({ adim: 'senaryo', alt: SEKANS_ALTI });
    expect(kanonikAdres13(coz(SEKANS_ALTI))).toBe('sekanslar');
  });
});
