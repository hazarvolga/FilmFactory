import type { DailiesGroup, ShotItem } from '../../../types';
import { pickupDurumAdi } from '../ucKolon/pickupEtiketleri';
import type { KolonVerisi } from '../ucKolon/useKolonVerisi';

/** Çekmecede tek satır: "adım · durum · Git". `adim` 13 adım kimliğidir (Git hedefi; 6 Animatik ve 10 Skor ayrı adımlar). */
export interface PlanSatiri {
  adim: string;
  adimAd: string;
  durum: string;
  izlenmiyor: boolean;
}

const IZLENMIYOR = 'plan bazında izlenmiyor';
const GOZ: Record<string, string> = { ok: 'tamam', eksik: 'eksik', bayat: 'bayat' };
const NIYET: Record<string, string> = { ok: 'onaylı', onaysiz: 'onaysız', eksik: 'eksik', yok: 'yok', bayat: 'bayat' };

/** Kapılar film bazındadır (plan bazında kayıt yok): satır yalnız kapıya götürür. */
const KAPI_DURUMU = 'film bazında kilit; kapıda bakın';
const kapi = (adim: string, adimAd: string): PlanSatiri => ({ adim, adimAd, durum: KAPI_DURUMU, izlenmiyor: true });

const izlenmeyen = (adim: string, adimAd: string): PlanSatiri => ({ adim, adimAd, durum: IZLENMIYOR, izlenmiyor: true });
const satir = (adim: string, adimAd: string, durum: string): PlanSatiri => ({ adim, adimAd, durum, izlenmiyor: false });

function storyboardDurumu(plan: ShotItem | undefined, v: KolonVerisi): string {
  if (!plan) return 'plan listesinde yok';
  const parcalar = [plan.keyframe ? 'keyframe var' : 'keyframe yok'];
  const goz = v.approvals?.keyframe?.[plan.id] ?? plan.approval_status ?? null;
  if (goz) parcalar.push(`göz denetimi ${GOZ[goz] ?? goz}`);
  const niyet = (Array.isArray(v.intent?.shots) ? v.intent.shots : []).find((s) => s.id === plan.id)?.state;
  if (niyet) parcalar.push(`niyet ${NIYET[niyet] ?? niyet}`);
  return parcalar.join(' · ');
}

function dailiesDurumu(g: DailiesGroup | undefined): string {
  const takeler = Array.isArray(g?.takes) ? g.takes : [];
  const secili = g?.selected_take ?? takeler.find((t) => (t.karar ?? '').toUpperCase() === 'SECILDI')?.take ?? null;
  const red = takeler.filter((t) => (t.karar ?? '').toUpperCase() === 'RED').length;
  const yedek = takeler.filter((t) => (t.karar ?? '').toUpperCase() === 'YEDEK').length;
  const ilk = secili ? `seçili: ${secili}` : 'seçili take yok';
  return red || yedek ? `${ilk} · ${red} RED, ${yedek} YEDEK` : ilk;
}

function pickupDurumu(planId: string, v: KolonVerisi): string {
  const kayitlar = (Array.isArray(v.pickup?.pickups) ? v.pickup.pickups : []).filter((p) => p.kaynak_shot === planId);
  if (kayitlar.length === 0) return 'kayıt yok';
  const durumlar = [...new Set(kayitlar.map((p) => pickupDurumAdi(p.durum)))];
  return `${kayitlar.length} kayıt (${durumlar.join(', ')})`;
}

/** Bir planın her adımdaki yeri (spec §11 tablosu sırasıyla; kapılar K1/K2'ye götürür). Plan ne plan listesinde ne Dailies'te varsa boş. */
export function planSatirlari(planId: string, v: KolonVerisi): PlanSatiri[] {
  const plan = (Array.isArray(v.storyboard?.shots) ? v.storyboard.shots : []).find((s) => s.id === planId);
  const grup = (Array.isArray(v.dailies?.groups) ? v.dailies.groups : []).find((g) => g.shot_id === planId);
  if (!plan && !grup) return [];
  const takeSayisi = Array.isArray(grup?.takes) ? grup.takes.length : 0;
  const klipler = Array.isArray(v.edit?.edit_json?.klipler) ? v.edit.edit_json.klipler : [];
  return [
    satir('storyboard', '5 Storyboard', storyboardDurumu(plan, v)),
    izlenmeyen('animatik', '6 Animatik'),
    kapi('kilit-1', 'KİLİT 1'),
    satir('cekim', '7 Çekim', `motor ${plan?.engine || 'bilinmiyor'} · ${takeSayisi > 0 ? `${takeSayisi} take` : 'take yok'}`),
    satir('dailies', '8 Dailies', dailiesDurumu(grup)),
    satir('kurgu', '9 Kurgu', klipler.some((k) => k.shot === planId) ? 'kurguda' : 'kurguda değil'),
    satir('kurgu', 'Pickup', pickupDurumu(planId, v)),
    kapi('kilit-2', 'KİLİT 2'),
    izlenmeyen('skor', '10 Skor'),
    izlenmeyen('ses', '11 Ses & miks'),
    izlenmeyen('master', '12 Master'),
    izlenmeyen('teslim', '13 Teslim'),
  ];
}
