import { describe, expect, it } from 'vitest';
import type { KolonBaglami, KolonSatiri } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { KOLON_TANIMLARI, type UretimAdimi } from './index';
import { kurguKolonlari } from './kurgu';
import { masterKolonlari } from './master';
import { sesKolonlari } from './ses';
import { storyboardKolonlari } from './storyboard';
import { teslimKolonlari } from './teslim';

const AD: Record<string, string> = {
  storyboard: '5 Storyboard', animatik: '6 Animatik', 'kilit-1': 'KİLİT 1', cekim: '7 Çekim', dailies: '8 Dailies', kurgu: '9 Kurgu',
  'kilit-2': 'KİLİT 2', skor: '10 Skor', ses: '11 Ses & miks', master: '12 Master', teslim: '13 Teslim',
};
const B = (ileri: string | null): KolonBaglami => ({ ileri: ileri ? { id: ileri, ad: AD[ileri] ?? ileri } : null, hatalar: {} });
const ADIMLAR: UretimAdimi[] = ['storyboard', 'animatik', 'cekim', 'dailies', 'kurgu', 'skor', 'ses', 'master', 'teslim'];
const bul = (satirlar: KolonSatiri[], id: string) => satirlar.find((s) => s.id === id);
const v = (x: object) => x as unknown as KolonVerisi;

describe('KOLON_TANIMLARI', () => {
  it('13 adım kimliğiyle 9 üretim adımı (Animatik ve Skor ayrı, Lisans yerine Teslim); her kayıt plan listesini okur', () => {
    expect(Object.keys(KOLON_TANIMLARI).sort()).toEqual([...ADIMLAR].sort());
    expect(KOLON_TANIMLARI).not.toHaveProperty('besteci');
    expect(KOLON_TANIMLARI).not.toHaveProperty('lisans');
    for (const id of ADIMLAR) expect(KOLON_TANIMLARI[id].kaynaklar, id).toContain('storyboard');
    expect(KOLON_TANIMLARI.animatik.tanim).not.toBe(KOLON_TANIMLARI.skor.tanim);
  });

  it('veri yokken hiçbir tanım çökmez ve eylem kapanmaz (bilinmeyen veri engel değil)', () => {
    for (const id of ADIMLAR) {
      const t = KOLON_TANIMLARI[id].tanim({}, B('x'));
      expect(t.eylem.devreDisi, id).toBe(false);
      expect(t.sol.bos.length, id).toBeGreaterThan(0);
    }
  });
});

describe('storyboardKolonlari', () => {
  it('tahta yoksa sağda "Tahta yok" eksik; plan sayısı ve toplam süre', () => {
    const t = storyboardKolonlari(v({ storyboard: { shots: [{ id: 'a', duration_s: 4 }, { id: 'b', duration_s: 6 }], boards: [], animatics: [] } }), B('animatik'));
    expect(bul(t.sag.satirlar, 'tahta')).toMatchObject({ deger: 'Tahta yok', durum: 'eksik' });
    expect(bul(t.sag.satirlar, 'plan')).toMatchObject({ deger: '2 plan · 10 sn' });
    expect(t.eylem).toMatchObject({ metin: 'Devam → 6 Animatik', hedefId: 'animatik', devreDisi: false });
  });

  it('niyet bayat plan sağda uyarı ve çekmeceye açılır; Look DNA kilitli değilse solda uyarı', () => {
    const t = storyboardKolonlari(v({
      storyboard: { shots: [{ id: 'a' }], boards: [{ name: 'b' }], continuity_options: { characters: ['x'], locations: [], objects: [] } },
      intent: { shots: [{ id: 'a', state: 'bayat' }] }, lookDna: { var: true, kilitli: false, uyarilar: [] },
    }), B('animatik'));
    expect(bul(t.sag.satirlar, 'niyet:a')).toMatchObject({ durum: 'uyari', planId: 'a' });
    expect(bul(t.sol.satirlar, 'look')).toMatchObject({ durum: 'uyari' });
    expect(bul(t.sol.satirlar, 'kimlik:mekan')).toMatchObject({ durum: 'eksik' });
  });
});

describe('sesKolonlari', () => {
  it('son miks yoksa sağda eksik; VO dosyaları solda', () => {
    const t = sesKolonlari(v({ audio: { latest_mix_rel: null, vo_files: [{ name: 'vo1' }], sfx_items: [] }, music: { mx_tam_rel: 'mx.wav' } }), B('master'));
    expect(bul(t.sag.satirlar, 'miks')).toMatchObject({ durum: 'eksik' });
    expect(bul(t.sol.satirlar, 'vo')).toMatchObject({ deger: '1 dosya', durum: 'ok' });
    expect(bul(t.sol.satirlar, 'mx')).toMatchObject({ durum: 'ok' });
  });
});

describe('kurguKolonlari', () => {
  it('klip yoksa eylem açık, "Kurguda klip yok. Yine de geçebilirsiniz."; okunamadıysa not', () => {
    const t = kurguKolonlari(v({ edit: { edit_json: { klipler: [] }, exports: [] } }), B('master'));
    expect(t.eylem).toMatchObject({ devreDisi: false, neden: 'Kurguda klip yok. Yine de geçebilirsiniz.' });
    expect(kurguKolonlari({}, { ...B('master'), hatalar: { edit: 'x' } }).eylem).toMatchObject({ devreDisi: false, neden: 'Kurgu okunamadı' });
  });

  it('süre KARE cinsinden giris/cikis ve fps\'ten: amat edit.json biçimi 21 × 56 kare @24 → 49 sn (1404 sn değil)', () => {
    const take = (i: number) => ({ shot: `sc01_sh${String(i).padStart(2, '0')}`, take: `04_cekim/takes/sc01_sh${i}__taslak__s60${i}.mp4`, giris: 0, cikis: 56 });
    const edit = { fps: 24, baslik: 'amat', cozunurluk: [1920, 1080], klipler: Array.from({ length: 21 }, (_, i) => take(i + 1)), ses: [] };
    const t = kurguKolonlari(v({ edit: { edit_json: edit, exports: [] } }), B('master'));
    expect(bul(t.sag.satirlar, 'klip')).toMatchObject({ deger: '21 klip · 49 sn' });
  });

  it('dissolve bindirmesi düşülür, cikis yoksa süresi bilinmeyen sayılır', () => {
    const klipler = [{ shot: 'a', giris: 0, cikis: 48 }, { shot: 'b', giris: 0, cikis: 48, gecis: 'dissolve', gecis_sn: 0.5 }, { shot: 'c' }];
    const t = kurguKolonlari(v({ edit: { edit_json: { fps: 24, klipler }, exports: [] } }), B('master'));
    expect(bul(t.sag.satirlar, 'klip')).toMatchObject({ deger: '3 klip · 3.5 sn (1 klibin süresi bilinmiyor)' });
  });

  it('sağ: son çıktının miks durumu', () => {
    const t = kurguKolonlari(v({ edit: { edit_json: { fps: 24, klipler: [{ shot: 'a', giris: 0, cikis: 60 }, { shot: 'b', giris: 24, cikis: 72 }] },
      exports: [{ name: 'eski.mp4', mtime: 1, miks_durum: 'tamam' }, { name: 'son.mp4', mtime: 9, miks_durum: 'bayat' }] } }), B('master'));
    expect(bul(t.sag.satirlar, 'klip')).toMatchObject({ deger: '2 klip · 4.5 sn' });
    expect(bul(t.sag.satirlar, 'cikti')).toMatchObject({ etiket: 'son.mp4', durum: 'uyari' });
  });
});

describe('masterKolonlari', () => {
  it('master yoksa sağda eksik', () => {
    const t = masterKolonlari(v({ master: { masters: [], clips_4k: [], target_lufs: -14 } }), B('teslim'));
    expect(bul(t.sag.satirlar, 'master')).toMatchObject({ deger: 'Master yok', durum: 'eksik' });
    expect(t.eylem.metin).toBe('Devam → 13 Teslim');
  });
});

describe('teslimKolonlari', () => {
  it('son adım: hedef yok, durum metni "Lisans raporu yok" / "Film teslime hazır"; bölge sağda, rapor yolu satırı yok', () => {
    const yok = teslimKolonlari(v({ master: { masters: [{ name: 'm.mov' }], license_report_exists: false } }), { ...B(null), bolge: ['TR', 'EU'] });
    expect(yok.eylem).toMatchObject({ metin: 'Lisans raporu yok', hedefId: null, devreDisi: false });
    expect(bul(yok.sag.satirlar, 'bolge')).toMatchObject({ deger: 'TR, EU' });
    expect(bul(yok.sag.satirlar, 'yol')).toBeUndefined();
    const guncel = { ...B(null), ud: { lisans: 'guncel' } as never };
    const mastersiz = teslimKolonlari(v({ master: { masters: [], license_report_exists: true } }), guncel);
    expect(mastersiz.eylem.metin).toBe('Master yok');
    const masterli = v({ master: { masters: [{ name: 'm.mov' }], license_report_exists: true } });
    const bilinmiyor = teslimKolonlari(masterli, B(null));
    expect(bilinmiyor.eylem.metin).toBe('Lisans raporunun güncelliği bilinmiyor');
    expect(bul(bilinmiyor.sol.satirlar, 'rapor')?.durum).toBe('uyari');
    const var_ = teslimKolonlari(masterli, guncel);
    expect(var_.eylem).toMatchObject({ metin: 'Film teslime hazır', hedefId: null, devreDisi: false });
  });

  it('rapor güncelliği uretim-durum.lisans\'tan: eski → solda uyarı ve son adım metni; güncel → "var · güncel"', () => {
    const m = v({ master: { masters: [], license_report_exists: true } });
    const eski = teslimKolonlari(m, { ...B(null), ud: { lisans: 'eski' } as never });
    expect(bul(eski.sol.satirlar, 'rapor')).toMatchObject({ deger: 'var · kurgudan eski', durum: 'uyari' });
    expect(eski.eylem.metin).toBe('Lisans raporu kurgudan eski');
    const guncel = teslimKolonlari(m, { ...B(null), ud: { lisans: 'guncel' } as never });
    expect(bul(guncel.sol.satirlar, 'rapor')).toMatchObject({ deger: 'var · güncel', durum: 'ok' });
  });
});
