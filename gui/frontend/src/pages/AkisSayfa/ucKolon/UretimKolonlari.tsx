import type { ReactNode } from 'react';
import { URETIM_SEKMELERI } from '../adimModeli';
import { AkisHataSiniri } from '../AkisHataSiniri';
import { AdimEylemi } from './AdimEylemi';
import { KolonListesi } from './KolonListesi';
import type { AdimBag } from './kolonTipleri';
import { yenidenCekilecekler } from './planHesaplari';
import { cekimKolonlari } from './tanimlar/cekim';
import { UcKolon } from './UcKolon';
import { useKolonVerisi, type Kaynak, type KolonVerisi } from './useKolonVerisi';

export interface UretimKolonlariProps {
  slug: string;
  sekme: string;
  refreshTick: number;
  orta: ReactNode;
  onSec: (id: string) => void;
  /** Verilmezse yan kolonlarda "Çekmecede aç" çizilmez. `planlar`: çekmecede ← / → sırası (plan listesi). */
  onPlan?: (planId: string, acan: HTMLElement | null, planlar: string[]) => void;
  onCekimSecimi: (planlar: string[]) => void;
  /** Alt eylemin "← Geri" ve "Şimdiki adıma dön" hedefleri (sayfanın birleşik listesinden). */
  geri?: AdimBag | null;
  donus?: AdimBag | null;
  /** Ortanın üstündeki araç satırı (plan seçici). */
  ust?: (veri: KolonVerisi) => ReactNode;
}

/** Faz 1: yalnız Çekim üç kolonda; diğer üretim ekranları bugünkü gibi. */
export function kolonluSekme(sekme: string): boolean {
  return sekme === 'cekim';
}

const CEKIM_KAYNAKLARI: ReadonlyArray<Kaynak> = ['storyboard', 'dailies', 'approvals', 'pickup'];

/** Eylem hedefi üretim sekmesi adıysa birleşik adım kimliğine çevrilir (`dailies` → `uretim:dailies`). */
function adimKimligi(id: string): string {
  return URETIM_SEKMELERI.some((s) => s.id === id) ? `uretim:${id}` : id;
}

function hataOzeti(hatalar: Partial<Record<Kaynak, string>>): string | null {
  const satirlar = Object.entries(hatalar).map(([k, m]) => `${k} (${m})`);
  return satirlar.length ? satirlar.join(', ') : null;
}

function CekimKolonlari({ slug, refreshTick, orta, onSec, onPlan, onCekimSecimi, geri = null, donus = null, ust }: UretimKolonlariProps) {
  const { veri, yukleniyor, hatalar, yenile } = useKolonVerisi(slug, CEKIM_KAYNAKLARI, refreshTick);
  const tanim = cekimKolonlari(veri);
  const donenler = yenidenCekilecekler(veri.dailies);
  const sec = (id: string) => onSec(adimKimligi(id));
  const planSirasi = (veri.storyboard?.shots ?? []).map((x) => x.id);
  const planAc = onPlan ? (id: string, acan: HTMLElement | null) => onPlan(id, acan, planSirasi) : undefined;
  const sol = (
    <AkisHataSiniri baslik="Sol kolon">
      <KolonListesi icerik={tanim.sol} onPlan={planAc} onAdim={sec} />
      {donenler.length > 0 && (
        <button type="button" className="akis-dugme akis-dugme-kucuk akis-uk-kuyruk" onClick={() => onCekimSecimi(donenler)}>
          Kuyrukta seç ({donenler.length} plan)
        </button>
      )}
    </AkisHataSiniri>
  );
  const sag = <AkisHataSiniri baslik="Sağ kolon"><KolonListesi icerik={tanim.sag} onPlan={planAc} onAdim={sec} /></AkisHataSiniri>;
  const durumlar = { yukleniyor: yukleniyor && Object.keys(veri).length === 0, hata: hataOzeti(hatalar), yenidenDene: yenile };
  return (
    <UcKolon adimAd="Çekim" sonrakiAd="8 Dailies" sol={sol} orta={orta} sag={sag} durumlar={durumlar}
      ust={ust?.(veri)} eylem={<AdimEylemi tanim={tanim.eylem} geri={geri} donus={donus} onSec={sec} />} />
  );
}

/** Üretim ekranını üç kolon kabuğuna oturtur; kolon tanımı olmayan sekmede `orta`yı olduğu gibi döndürür. */
export function UretimKolonlari(props: UretimKolonlariProps) {
  if (!kolonluSekme(props.sekme)) return <>{props.orta}</>;
  return <CekimKolonlari {...props} />;
}
