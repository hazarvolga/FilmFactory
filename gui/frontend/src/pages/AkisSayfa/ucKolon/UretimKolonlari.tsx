import type { ReactNode } from 'react';
import { AkisHataSiniri } from '../AkisHataSiniri';
import { AdimEylemi } from './AdimEylemi';
import { adimEtiketi } from './eylemler';
import { KolonListesi } from './KolonListesi';
import type { AdimBag, KolonBaglami } from './kolonTipleri';
import type { UretimDurum } from '../../../lib/uretimDurum';
import type { AdimDurumu } from '../onUcAdim/durumTipleri';
import { durumSatiri } from './durumSatiri';
import { KOLON_TANIMLARI, SEKME_ADIMI, type KolonTanimKaydi, type UretimAdimi } from './tanimlar';
import { UcKolon } from './UcKolon';
import { hataOzeti, useKolonVerisi } from './useKolonVerisi';

/** Çekmeceyi açan istek: plan, odağın döneceği öğe ve ← / → sırası. */
export type PlanAc = (planId: string, acan: HTMLElement | null, planlar: string[]) => void;

export interface UretimKolonlariProps {
  slug: string;
  sekme: string;
  /** 13 adım kimliği (Animatik/Skor aynı sekmenin iki adımı); verilmezse sekmeden türetilir. */
  adimId?: string;
  refreshTick: number;
  orta: ReactNode;
  /** Birleşik adım kimliğiyle seçim (sayfanın `sec`'i). */
  onSec: (id: string) => void;
  /** Verilmezse yan kolonlarda "Çekmecede aç" çizilmez. */
  onPlan?: PlanAc;
  onCekimSecimi: (planlar: string[]) => void;
  /** Alt eylemin "← Geri", "Şimdiki/Sıradaki adıma dön" ve "Devam" hedefleri (sayfanın birleşik listesinden). */
  geri?: AdimBag | null;
  donus?: AdimBag | null;
  ileri?: AdimBag | null;
  bolge?: string[];
  /** Bu adımın `gui_stages` durumu (tamam/atlandı iken alt eylem uyarısı yok). */
  asama?: string;
  /** Ortanın üstündeki araç satırı (plan seçici); planlar `GET /storyboard`'dan. */
  ust?: (planlar: string[]) => ReactNode;
  /** Sayfa düzeyi `uretim-durum` (doğrulanmış; yoksa null). */
  ud?: UretimDurum | null;
  /** Adımın beş durumu: eskimişse nedeni (kapıya "Git"), izlenmiyorsa bunu söyleyen satır sol kolonun sonunda. */
  durum?: AdimDurumu | null;
}

/** Üretim adımının kolon kaydı: 13 adım kimliği, yoksa eski sekme adı. */
export function kolonKaydi(adimId: string | undefined, sekme: string): KolonTanimKaydi | undefined {
  const id = (adimId && adimId in KOLON_TANIMLARI ? adimId : SEKME_ADIMI[sekme]) as UretimAdimi | undefined;
  return id ? KOLON_TANIMLARI[id] : undefined;
}

function KolonluEkran({ kayit, p }: { kayit: KolonTanimKaydi; p: UretimKolonlariProps }) {
  const { veri, yukleniyor, hatalar, yenile } = useKolonVerisi(p.slug, kayit.kaynaklar, p.refreshTick);
  const ileri = p.ileri ?? null;
  const baglam: KolonBaglami = { ileri, hatalar, bolge: p.bolge, asama: p.asama, slug: p.slug, ud: p.ud ?? null };
  const ham = kayit.tanim(veri, baglam);
  const ek = durumSatiri(p.durum ?? null);
  const tanim = ek ? { ...ham, sol: { ...ham.sol, satirlar: [...ham.sol.satirlar, ek] } } : ham;
  const planlar = (Array.isArray(veri.storyboard?.shots) ? veri.storyboard.shots : []).map((x) => x.id);
  const { onPlan, onSec, onCekimSecimi } = p;
  const planAc = onPlan ? (id: string, acan: HTMLElement | null) => onPlan(id, acan, planlar) : undefined;
  const sol = (
    <AkisHataSiniri baslik="Sol kolon">
      <KolonListesi icerik={tanim.sol} onPlan={planAc} onAdim={onSec} />
      {tanim.secim && (
        <button type="button" className="akis-dugme akis-dugme-kucuk akis-uk-kuyruk"
          onClick={() => onCekimSecimi(tanim.secim?.planlar ?? [])}>{tanim.secim.metin}</button>
      )}
    </AkisHataSiniri>
  );
  const sag = <AkisHataSiniri baslik="Sağ kolon"><KolonListesi icerik={tanim.sag} onPlan={planAc} onAdim={onSec} /></AkisHataSiniri>;
  const durumlar = { yukleniyor: yukleniyor && Object.keys(veri).length === 0, hata: hataOzeti(hatalar), yenidenDene: yenile };
  return (
    <UcKolon solVeri={tanim.sol} sagVeri={tanim.sag} adimAd={kayit.adimAd} sonrakiAd={adimEtiketi(ileri)} sol={sol} orta={p.orta} sag={sag} durumlar={durumlar}
      ust={p.ust?.(planlar)} eylem={<AdimEylemi tanim={tanim.eylem} geri={p.geri ?? null} donus={p.donus ?? null} onSec={onSec} />} />
  );
}

/** Üretim ekranını üç kolon kabuğuna oturtur; kolon tanımı olmayan adımda `orta`yı olduğu gibi döndürür. */
export function UretimKolonlari(props: UretimKolonlariProps) {
  const kayit = kolonKaydi(props.adimId, props.sekme);
  if (!kayit) return <>{props.orta}</>;
  return <KolonluEkran key={props.adimId ?? props.sekme} kayit={kayit} p={props} />;
}
