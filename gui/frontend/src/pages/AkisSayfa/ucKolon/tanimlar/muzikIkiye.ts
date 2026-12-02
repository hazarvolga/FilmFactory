import type { UretimDurum } from '../../../../lib/uretimDurum';
import { devamEylemi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi, kesimMetni, kesimOzeti, sayimSatiri, sn } from './ortak';

export const MOD_ADI = { music_first: 'Music-First', picture_first: 'Picture-First' } as const;

/** Müzik modu satırı `uretim-durum`'dan; alınamadıysa dürüst "bilinmiyor". */
export function modSatiri(ud: UretimDurum | null | undefined, bolum?: string): KolonSatiri {
  if (!ud) return { id: 'mod', etiket: 'Müzik modu', deger: 'bilinmiyor (üretim durumu alınamadı)', durum: 'bilgi', bolum };
  const ek = ud.muzik_modu_kayitli ? '' : ' (varsayılan)';
  return { id: 'mod', etiket: 'Müzik modu', deger: `${MOD_ADI[ud.muzik_modu] ?? ud.muzik_modu}${ek}`, durum: 'bilgi', bolum };
}

function planSatirlari(v: KolonVerisi): KolonSatiri[] {
  if (!v.storyboard) return [];
  const shots = dizi(v.storyboard.shots);
  const sure = shots.reduce((t, s) => t + (Number(s.duration_s) || 0), 0);
  return [
    { id: 'plan', etiket: 'Plan süreleri', deger: `${shots.length} plan · ${sn(sure)}`, durum: shots.length ? 'ok' : 'eksik' },
    sayimSatiri('tahta', 'Tahta', dizi(v.storyboard.boards).length, 'tahta', 'Tahta yok'),
  ];
}

function animatikSag(v: KolonVerisi, ud: UretimDurum | null | undefined): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.storyboard) satirlar.push(sayimSatiri('animatik', 'Animatik', dizi(v.storyboard.animatics).length, 'dosya', 'Animatik yok'));
  if (v.music) satirlar.push({ id: 'maket', etiket: 'Maket', deger: `${dizi(v.music.cues).filter((c) => c.maket).length} maketli cue`, durum: 'bilgi' });
  return [...satirlar, modSatiri(ud)];
}

/** 6 Animatik (ön prodüksiyon, geçici müzik): sol plan süreleri ve tahta; sağ KİLİT 1 için animatik dosyaları, maketli cue. */
export function animatikKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Storyboard\'dan', satirlar: planSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.', bosHedef: { id: 'storyboard', ad: '5 Storyboard' } },
    sag: { baslik: 'KİLİT 1 için', satirlar: animatikSag(v, b.ud), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}

function temaSatiri(v: KolonVerisi, ud: UretimDurum | null | undefined): KolonSatiri[] {
  const bayat = Array.isArray(ud?.tema_bayat) ? ud.tema_bayat : null;
  if (bayat && bayat.length) return [{ id: 'tema', etiket: 'Tema onayı', deger: `bayat: ${bayat.join(', ')}`, durum: 'uyari' }];
  if (!v.approvals) return bayat ? [{ id: 'tema', etiket: 'Tema onayı', deger: 'bayat tema yok', durum: 'ok' }] : [];
  const n = Object.keys(v.approvals.kaynak?.tema ?? {}).length;
  return [{ id: 'tema', etiket: 'Tema onayı', deger: n ? `${n} tema onay kaydı${bayat ? ', bayat yok' : ''}` : 'tema onay kaydı yok', durum: n ? 'ok' : 'bilgi' }];
}

function skorSol(v: KolonVerisi, ud: UretimDurum | null | undefined): KolonSatiri[] {
  const uyari: KolonSatiri[] = ud?.muzik_modu === 'picture_first' && ud.kilit_2?.durum !== 'ok'
    ? [{ id: 'pf', etiket: 'Picture-First', deger: 'kesim kilitlenmeden skor bestelenmez', durum: 'uyari', adimId: 'kilit-2' }] : [];
  const kesim: KolonSatiri[] = v.edit
    ? [{ id: 'kesim', etiket: 'Kesim', deger: kesimOzeti(v.edit).klip ? kesimMetni(v.edit) : 'kurguda klip yok', durum: kesimOzeti(v.edit).klip ? 'ok' : 'bilgi' }]
    : [];
  return [...uyari, ...kesim, ...temaSatiri(v, ud), modSatiri(ud)];
}

function skorSag(v: KolonVerisi): KolonSatiri[] {
  if (!v.music) return [];
  const cues = dizi(v.music.cues);
  return [
    { id: 'mx', etiket: 'MX_tam', deger: v.music.mx_tam_rel ? 'hazır' : 'MX_tam yok', durum: v.music.mx_tam_rel ? 'ok' : 'eksik' },
    { id: 'cue', etiket: 'Cue', deger: `${cues.filter((c) => c.secili).length}/${cues.length} cue seçili`, durum: cues.length && cues.every((c) => c.secili) ? 'ok' : 'bilgi' },
  ];
}

/**
 * 10 Skor (post): sol kesim, tema onayları, müzik modu; sağ Ses için MX_tam ve seçili cue'lar. Picture-First ve picture
 * lock yokken sol üstte uyarı satırı; eylem kapanmaz (yumuşak ön koşul, R13/R14).
 */
export function skorKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Kesim ve tema', satirlar: skorSol(v, b.ud), bos: 'Bu adımın girdisi henüz okunmadı.', bosHedef: { id: 'kurgu', ad: '9 Kurgu' } },
    sag: { baslik: 'Ses için', satirlar: skorSag(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}
