import { describe, expect, it } from 'vitest';
import type { UretimDurum } from '../../../lib/uretimDurum';
import { adimlar13 } from './adim13';
import { adimDurumu13, durumlar13, kilittenEskime } from './durum13';
import { birlesik, evreler, gercekSayfa, udYap } from './testVerisi';

type H = Parameters<typeof gercekSayfa>[0];

function durum(id: string, h: H = {}, st: Record<string, string> = {}, ud: UretimDurum | null = udYap()) {
  const b = birlesik(gercekSayfa(h), evreler(st));
  const a = adimlar13(b).find((x) => x.id === id)!;
  return adimDurumu13(a, b, ud);
}

describe('adimDurumu13 (kural tablosu)', () => {
  it.each<[string, string, H, Record<string, string>, Partial<UretimDurum> | null, string, string]>([
    ['Brief temel yapıldı (anlatım da) → tamam', 'brief', { temel: 'yapildi', anlatim: 'yapildi' }, {}, {}, 'onayli', 'tamam'],
    ['Brief tek alt adımı (temel) yapıldı → tamam (Bölge ve lisans K1 kapısıdır, Anlatım Senaryo\'da)', 'brief', { temel: 'yapildi' }, {}, {}, 'onayli', 'tamam'],
    ['Senaryo yalnız Anlatım yapıldı → boş (Anlatım girdidir, taslak değil)', 'senaryo', { anlatim: 'yapildi' }, {}, {}, 'bos', 'boş'],
    ['Brief hiçbiri → boş', 'brief', {}, {}, {}, 'bos', 'boş'],
    ['Senaryo: sahneler yapıldı, senaryo sırada → öneri', 'senaryo', { sahneler: 'yapildi' }, {}, {}, 'oneri', 'öneri'],
    ['Senaryo: yalnız ikinci alt (senaryo) yapıldı → boş (ilk alt yapılmadan öneri yok)', 'senaryo', { senaryo: 'yapildi' }, {}, {}, 'bos', 'boş'],
    ['Senaryo & Look: üç hikâye alt adımı yapıldı, Look kaldı → öneri', 'senaryo', { anlatim: 'yapildi', sahneler: 'yapildi', senaryo: 'yapildi' }, {}, {}, 'oneri', 'öneri'],
    ['Senaryo & Look: dört alt (anlatım, sinopsis, senaryo, gorsel_kurallar) yapıldı → onaylı', 'senaryo', { anlatim: 'yapildi', sahneler: 'yapildi', senaryo: 'yapildi', gorsel_kurallar: 'yapildi' }, {}, {}, 'onayli', 'onaylı'],
    ['Senaryo eskimiş alt → eskimiş', 'senaryo', { sahneler: 'eskimis', senaryo: 'yapildi' }, {}, {}, 'eskimis', 'eskimiş'],
    ['Süreklilik: gorsel_kimlik yapıldı → kilitli', 'sureklilik', { gorsel_kimlik: 'yapildi' }, {}, {}, 'kilitli', 'kilitli'],
    ['Süreklilik: yalnız kimlikler → öneri', 'sureklilik', { kimlikler: 'yapildi' }, {}, {}, 'oneri', 'öneri'],
    ['Senaryo & Look: tümü yapıldı + DNA kilitli → kilitli', 'senaryo', { anlatim: 'yapildi', sahneler: 'yapildi', senaryo: 'yapildi', gorsel_kurallar: 'yapildi' }, {}, { look_dna: { var: true, kilitli: true, uyari_sayisi: 0 } }, 'kilitli', 'kilitli'],
    ['Senaryo & Look: tümü yapıldı + ud yok → onaylı (kilitli değil)', 'senaryo', { anlatim: 'yapildi', sahneler: 'yapildi', senaryo: 'yapildi', gorsel_kurallar: 'yapildi' }, {}, null, 'onayli', 'onaylı'],
    ['Storyboard SIRADAKI + tahta 0 → boş (fail-closed)', 'storyboard', {}, { storyboard: 'SIRADAKI' }, { tahta_sayisi: 0 }, 'bos', 'boş'],
    ['Storyboard SIRADAKI + tahta 2 → öneri', 'storyboard', {}, { storyboard: 'SIRADAKI' }, { tahta_sayisi: 2 }, 'oneri', 'öneri'],
    ['Storyboard TAMAM + niyet bayat → eskimiş', 'storyboard', {}, { storyboard: 'TAMAM' }, { niyet_bayat: ['sc01_sh02'] }, 'eskimis', 'eskimiş'],
    ['Storyboard boş + niyet bayat → boş (çıktı yok)', 'storyboard', {}, {}, { niyet_bayat: ['x'] }, 'bos', 'boş'],
    ['Çekim SIRADAKI, take 0 → boş', 'cekim', {}, { cekim: 'SIRADAKI' }, { take_sayisi: 0 }, 'bos', 'boş'],
    ['Çekim take 3 → öneri', 'cekim', {}, { cekim: 'SIRADAKI' }, { take_sayisi: 3 }, 'oneri', 'öneri'],
    ['Dailies SIRADAKI → öneri', 'dailies', {}, { dailies: 'SIRADAKI' }, {}, 'oneri', 'öneri'],
    ['Kurgu SIRADAKI, klip 0 → boş', 'kurgu', {}, { kurgu: 'SIRADAKI' }, {}, 'bos', 'boş'],
    ['Master ATLANDI → boş "atlandı"', 'master', {}, { master: 'ATLANDI' }, {}, 'bos', 'atlandı'],
    ['Master TAMAM → tamam', 'master', {}, { master: 'TAMAM' }, {}, 'onayli', 'tamam'],
    ['Skor TAMAM + tema bayat → eskimiş', 'skor', {}, { besteci: 'TAMAM' }, { tema_bayat: ['A'] }, 'eskimis', 'eskimiş'],
    ['Ses SIRADAKI + miks bayat → eskimiş', 'ses', {}, { ses: 'SIRADAKI' }, { miks: 'bayat' }, 'eskimis', 'eskimiş'],
    ['Teslim TAMAM + lisans eski → eskimiş', 'teslim', {}, { lisans: 'TAMAM' }, { lisans: 'eski' }, 'eskimis', 'eskimiş'],
    ['Animatik dosyası → tamam', 'animatik', {}, {}, { animatik_sayisi: 1 }, 'onayli', 'tamam'],
    ['Animatik yalnız maketli cue → öneri', 'animatik', {}, {}, { maketli_cue_sayisi: 2 }, 'oneri', 'öneri'],
    ['Animatik ud yok → boş "bilinmiyor"', 'animatik', {}, {}, null, 'bos', 'bilinmiyor'],
    ['K1 otomatik → öneri "pilot önerisi"', 'kilit-1', {}, {}, { kilit_1: { durum: 'otomatik', zaman: null, not: null, kaynak: 'otomatik' } }, 'oneri', 'pilot önerisi'],
    ['K1 ok → kilitli', 'kilit-1', {}, {}, { kilit_1: { durum: 'ok', zaman: 'z', not: 'n', kaynak: 'yonetmen' } }, 'kilitli', 'kilitli'],
    ['K1 bayat → eskimiş', 'kilit-1', {}, {}, { kilit_1: { durum: 'bayat', zaman: null, not: null, kaynak: 'yonetmen' } }, 'eskimis', 'eskimiş'],
    ['K2 kaldırıldı → eskimiş', 'kilit-2', {}, {}, { kilit_2: { durum: 'kaldirildi', zaman: '2026-12-01', not: null, kaynak: null } }, 'eskimis', 'eskimiş'],
    ['K2 null alan → boş "bilinmiyor"', 'kilit-2', {}, {}, { kilit_2: null }, 'bos', 'bilinmiyor'],
  ])('%s', (_ad, id, h, st, ud, beklenen, etiket) => {
    const d = durum(id, h, st, ud === null ? null : udYap(ud));
    expect(d.durum).toBe(beklenen);
    expect(d.etiket).toBe(etiket);
  });

  it('ud === null: kapılar boş "bilinmiyor", hiçbir adım kilitli değil', () => {
    const b = birlesik(gercekSayfa({ temel: 'yapildi', anlatim: 'yapildi', gorsel_kurallar: 'yapildi' }), evreler({ storyboard: 'TAMAM' }));
    const d = durumlar13(adimlar13(b), b, null);
    expect(d['kilit-1']).toMatchObject({ durum: 'bos', etiket: 'bilinmiyor' });
    expect(d['kilit-2']).toMatchObject({ durum: 'bos', etiket: 'bilinmiyor' });
    expect(Object.values(d).some((x) => x.durum === 'kilitli')).toBe(false);
  });

  it('kendi eskimişliği izlenmeyen adımlar: Animatik, Çekim, Dailies, Kurgu, Master', () => {
    for (const id of ['animatik', 'cekim', 'dailies', 'kurgu', 'master']) expect(durum(id).izlenmiyor, id).toBe(true);
    for (const id of ['brief', 'storyboard', 'skor', 'ses', 'teslim']) expect(durum(id).izlenmiyor, id).toBe(false);
  });
});

describe('kilittenEskime', () => {
  it('KİLİT 1 bayat: take\'li Çekim eskimiş "KİLİT 1 eskidi"; take\'siz Çekim boş kalır; Skor etkilenmez', () => {
    const b = birlesik(gercekSayfa(), evreler({ cekim: 'SIRADAKI', besteci: 'TAMAM' }));
    const a13 = adimlar13(b);
    const k1 = { kilit_1: { durum: 'bayat' as const, zaman: null, not: null, kaynak: 'yonetmen' as const } };
    const takeli = durumlar13(a13, b, udYap({ ...k1, take_sayisi: 4 }));
    expect(takeli.cekim.durum).toBe('eskimis');
    expect(takeli.cekim.neden).toMatch(/^KİLİT 1 eskidi: tahta onaydan sonra değişti/);
    expect(takeli.skor.durum).toBe('onayli');
    expect(durumlar13(a13, b, udYap({ ...k1, take_sayisi: 0 })).cekim.durum).toBe('bos');
  });

  it('KİLİT 2 kaldırıldı: onaylı Skor eskimiş, Kurgu etkilenmez; girdi değişmez', () => {
    const b = birlesik(gercekSayfa(), evreler({ besteci: 'TAMAM', kurgu: 'TAMAM' }));
    const a13 = adimlar13(b);
    const ham = Object.fromEntries(a13.map((a) => [a.id, adimDurumu13(a, b, udYap({ kilit_2: { durum: 'kaldirildi', zaman: null, not: null, kaynak: null } }))]));
    const kopya = JSON.stringify(ham);
    const d = kilittenEskime(a13, ham);
    expect(d.skor).toMatchObject({ durum: 'eskimis', neden: expect.stringMatching(/^KİLİT 2 eskidi/) });
    expect(d.kurgu.durum).toBe('onayli');
    expect(JSON.stringify(ham)).toBe(kopya);
  });
});
