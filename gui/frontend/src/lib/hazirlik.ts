export interface PlanHazirlik {
  id: string; baslik: string;
  sure: { sn: number; varsayilan: boolean };
  kimlik: { mekan: boolean; saat: boolean; kisi: boolean };
  isik: boolean; kamera: 'taslak' | 'belirlendi'; ses: boolean; niyet: boolean;
}

export interface HazirlikOzet {
  toplam: number; mekan: number; saat: number; kisi: number; isik: number; ses: number; niyet: number;
  kamera_taslak: number; sure_varsayilan: number;
}

export interface Hazirlik {
  planlar: PlanHazirlik[]; ozet: HazirlikOzet; film_kilitleri_sablon: boolean;
  olcek: { sure_hedef_sn?: number; toplam_sn?: number; uyari?: string | null } | null;
}

export interface PlanChip { ad: string; etiket: string; tamam: boolean }

const sn = (n: number) => `${String(n).replace('.', ',')} sn`;

/** Tek satırlık özet: neyin kaç planda hâlâ boş ya da taslak olduğu. */
export function hazirlikOzetMetni(h: Hazirlik): string {
  const o = h.ozet;
  return `Hazırlık: mekân ${o.mekan}/${o.toplam} · saat ${o.saat}/${o.toplam} · ışık ${o.isik}/${o.toplam} · kamera taslak ${o.kamera_taslak}/${o.toplam} · süre varsayılan ${o.sure_varsayilan}/${o.toplam} · niyet kartı ${o.niyet}/${o.toplam}`;
}

/** Bir planın sahne kartındaki küçük durum çipleri. */
export function planChipleri(p: PlanHazirlik): PlanChip[] {
  return [
    { ad: 'Mekân', etiket: p.kimlik.mekan ? 'Mekân' : 'Mekân yok', tamam: p.kimlik.mekan },
    { ad: 'Saat', etiket: p.kimlik.saat ? 'Saat' : 'Saat yok', tamam: p.kimlik.saat },
    { ad: 'Işık', etiket: p.isik ? 'Işık' : 'Işık yok', tamam: p.isik },
    { ad: 'Kamera', etiket: p.kamera === 'taslak' ? 'Kamera taslak' : 'Kamera belirlendi', tamam: p.kamera !== 'taslak' },
    { ad: 'Süre', etiket: p.sure.varsayilan ? `${sn(p.sure.sn).replace(' sn', '')} sn varsayılan` : sn(p.sure.sn), tamam: !p.sure.varsayilan },
  ];
}
