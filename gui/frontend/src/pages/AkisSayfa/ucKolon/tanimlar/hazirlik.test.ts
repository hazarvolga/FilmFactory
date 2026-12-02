import { describe, expect, it } from 'vitest';
import { adimlar13 } from '../../onUcAdim/adim13';
import { birlesik, evreler, gercekSayfa, udYap } from '../../onUcAdim/testVerisi';
import type { AdimBag, KolonSatiri } from '../kolonTipleri';
import { hazirlikKolonlari } from './hazirlik';

type H = Parameters<typeof gercekSayfa>[0];
const bul = (s: KolonSatiri[], id: string) => s.find((x) => x.id === id);

function kolon(id: string, h: H = {}, ileri: AdimBag | null = { id: 'kimlikler', ad: '3 Süreklilik' }, ud = udYap(), ps: object | null = null) {
  const b = birlesik(gercekSayfa(h), evreler());
  const adim = adimlar13(b).find((a) => a.id === id)!;
  return hazirlikKolonlari(adim, b, ud, ps as never, ileri);
}

describe('hazirlikKolonlari', () => {
  it('Senaryo & Look onaysız → eylem onay türü "Onaya git → 3 Süreklilik" (yazmaz, kapanmaz)', () => {
    expect(kolon('senaryo').eylem).toEqual({ metin: 'Onaya git → 3 Süreklilik', tur: 'onay', hedefId: 'kimlikler', devreDisi: false, neden: null });
  });

  it('Senaryo & Look yalnız senaryo onaylı → hâlâ onay gerekli (gorsel_kurallar onaysız); ikisi de onaylı → "Devam → 3 Süreklilik"', () => {
    expect(kolon('senaryo', { senaryo: 'yapildi' }).eylem).toMatchObject({ metin: 'Onaya git → 3 Süreklilik', tur: 'onay', hedefId: 'kimlikler' });
    expect(kolon('senaryo', { senaryo: 'yapildi', gorsel_kurallar: 'yapildi' }).eylem).toMatchObject({ metin: 'Devam → 3 Süreklilik', tur: 'devam', hedefId: 'kimlikler' });
  });

  it('Senaryo & Look: sağda Look DNA uretim-durum\'dan, yoksa "bilinmiyor"', () => {
    const t = kolon('senaryo', {}, { id: 'kimlikler', ad: '3 Süreklilik' }, udYap({ look_dna: { var: true, kilitli: true, uyari_sayisi: 0 } }));
    expect(t.eylem).toMatchObject({ metin: 'Onaya git → 3 Süreklilik', tur: 'onay' });
    expect(bul(t.sag.satirlar, 'look')).toMatchObject({ deger: 'kilitli', durum: 'ok' });
    const yok = kolon('senaryo', {}, null, null as never);
    expect(bul(yok.sag.satirlar, 'look')).toMatchObject({ deger: 'bilinmiyor', durum: 'bilgi' });
  });

  it('Brief: sol film künyesi (projectState), sağ temel + bölge (Anlatım ve müzik sırası Senaryo\'da); Devam', () => {
    const t = kolon('brief', {}, { id: 'sahneler', ad: '2 Senaryo' }, udYap({ muzik_modu: 'picture_first', muzik_modu_kayitli: true }),
      { title: 'Deniz', aspect: '16:9', fps: 24, territory: ['TR'] });
    expect(bul(t.sol.satirlar, 'baslik')).toMatchObject({ deger: 'Deniz', durum: 'ok' });
    expect(bul(t.sol.satirlar, 'bicim')).toMatchObject({ deger: '16:9 · 24 fps' });
    expect(bul(t.sag.satirlar, 'mod')).toBeUndefined();
    expect(bul(t.sag.satirlar, 'temel')).toBeDefined();
    expect(bul(t.sag.satirlar, 'anlatim')).toBeUndefined();
    expect(t.eylem).toMatchObject({ metin: 'Devam → 2 Senaryo', tur: 'devam' });
  });

  it('Senaryo: sol Brief (temel + bölge), Anlatım sol kolonda değil (adımın kendi alt sekmesi)', () => {
    const t = kolon('senaryo', { temel: 'yapildi' }, { id: 'gorsel_kurallar', ad: '3 Look' }, udYap(),
      { title: 'Deniz', aspect: '16:9', fps: 24, territory: ['TR'] });
    expect(t.sol.baslik).toBe('Başlangıç');
    expect(bul(t.sol.satirlar, 'temel')).toMatchObject({ durum: 'ok', adimId: 'temel' });
    expect(bul(t.sol.satirlar, 'bolge')).toMatchObject({ deger: 'TR' });
    expect(bul(t.sol.satirlar, 'anlatim')).toBeUndefined();
  });

  it('Süreklilik: sol Look onayı ve DNA, sağ kimlikler ve önizleme kilidi; Devam → 5 Storyboard', () => {
    const t = kolon('sureklilik', { gorsel_kurallar: 'yapildi', gorsel_kimlik: 'yapildi' }, { id: 'storyboard', ad: '5 Storyboard' });
    expect(bul(t.sol.satirlar, 'gorsel_kurallar')).toMatchObject({ durum: 'ok', adimId: 'gorsel_kurallar' });
    expect(bul(t.sag.satirlar, 'gorsel_kimlik')).toMatchObject({ durum: 'ok' });
    expect(t.eylem).toMatchObject({ metin: 'Devam → 5 Storyboard', tur: 'devam' });
  });

  it('K1: kontrol listesi (senaryo, Look, kimlik kilidi, kapılar, storyboard onayı); ud yoksa kilit "bilinmiyor"; eylem Devam (yazma düğmesi sunulmaz)', () => {
    const t = kolon('kilit-1', { senaryo: 'yapildi' }, { id: 'cekim', ad: '7 Çekim' }, null as never);
    expect(t.sol.satirlar.map((s) => s.id)).toEqual(['k:senaryo', 'k:gorsel_kurallar', 'k:gorsel_kimlik', 'k:kapilar', 'kilit1']);
    expect(bul(t.sol.satirlar, 'k:senaryo')).toMatchObject({ durum: 'ok' });
    expect(bul(t.sol.satirlar, 'k:kapilar')).toMatchObject({ durum: 'eksik' });
    expect(bul(t.sol.satirlar, 'kilit1')?.deger).toMatch(/^bilinmiyor/);
    expect(t.eylem).toMatchObject({ metin: 'Devam → 7 Çekim', tur: 'devam', devreDisi: false });
  });

  it('K2: kurgu özeti ve picture lock durumu uretim-durum\'dan; Devam → 10 Skor', () => {
    const t = kolon('kilit-2', {}, { id: 'skor', ad: '10 Skor' }, udYap({ klip_sayisi: 9, miks: 'bayat', kilit_2: { durum: 'ok', zaman: 'z', not: 'n', kaynak: 'yonetmen' } }));
    expect(bul(t.sol.satirlar, 'klip')).toMatchObject({ deger: '9 klip', durum: 'ok' });
    expect(bul(t.sol.satirlar, 'miks')).toMatchObject({ deger: 'bayat', durum: 'uyari' });
    expect(bul(t.sag.satirlar, 'kilit2')).toMatchObject({ deger: 'kilitli', durum: 'ok' });
    expect(t.eylem).toMatchObject({ metin: 'Devam → 10 Skor', tur: 'devam' });
  });

  it('K2 sol kolon: kesim süresi ve son kurgu çıktısı (GET uretim-durum.kesim); eski sunucuda bilinmiyor/yok', () => {
    const t = kolon('kilit-2', {}, { id: 'skor', ad: '10 Skor' }, udYap({ klip_sayisi: 2, kesim: { sure_sn: 5, cikti: 'kaba_v1.mp4' } }));
    expect(bul(t.sol.satirlar, 'sure')).toMatchObject({ deger: '5 sn' });
    expect(bul(t.sol.satirlar, 'cikti')).toMatchObject({ deger: 'kaba_v1.mp4', durum: 'ok' });
    const eski = kolon('kilit-2', {}, { id: 'skor', ad: '10 Skor' }, udYap());
    expect(bul(eski.sol.satirlar, 'sure')).toMatchObject({ deger: 'bilinmiyor' });
    expect(bul(eski.sol.satirlar, 'cikti')).toMatchObject({ deger: 'yok', durum: 'bilgi' });
  });

  it.each([['yok'], ['otomatik'], ['bayat'], ['kaldirildi']])('K1 kaydı "%s" → alt eylem "Onaya git → 7 Çekim" (onay türü: yalnız odak, R12)', (durum) => {
    const t = kolon('kilit-1', {}, { id: 'cekim', ad: '7 Çekim' }, udYap({ kilit_1: { durum: durum as 'yok', zaman: null, not: null, kaynak: null } }));
    expect(t.eylem).toEqual({ metin: 'Onaya git → 7 Çekim', tur: 'onay', hedefId: 'cekim', devreDisi: false, neden: null });
  });

  it('K1 bayat → storyboard satırı uyarı "tahta onaydan sonra değişti"; K2 yok → "Onaya git → 10 Skor"', () => {
    const t = kolon('kilit-1', {}, { id: 'cekim', ad: '7 Çekim' }, udYap({ kilit_1: { durum: 'bayat', zaman: null, not: null, kaynak: 'yonetmen' } }));
    expect(bul(t.sol.satirlar, 'kilit1')).toMatchObject({ durum: 'uyari', deger: 'eskimiş · tahta onaydan sonra değişti' });
    const k2 = kolon('kilit-2', {}, { id: 'skor', ad: '10 Skor' }, udYap({ kilit_2: { durum: 'yok', zaman: null, not: null, kaynak: null } }));
    expect(k2.eylem).toMatchObject({ metin: 'Onaya git → 10 Skor', tur: 'onay' });
  });
});
