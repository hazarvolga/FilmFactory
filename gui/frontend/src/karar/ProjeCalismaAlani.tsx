import { useCallback, useEffect, useRef, useState, type JSX } from 'react';
import type { KayitSatiri, OmurgaAdim, PilotDurum } from './api';
import { AsamaBasligi, AsamaGecisi, ilkEksikAdim } from './CalismaBilesenleri';
import { BaslangicEkrani, type BaslangicSekme } from './ekranlar/BaslangicEkrani';
import { AnimatikHub } from './ekranlar/AnimatikHub';
import { CekimHub } from './ekranlar/CekimHub';
import { DailiesHub } from './ekranlar/DailiesHub';
import { HikayeEkrani, type HikayeSekme } from './ekranlar/HikayeEkrani';
import { KurguHub } from './ekranlar/KurguHub';
import { MasterHub } from './ekranlar/MasterHub';
import { SkorSesHub } from './ekranlar/SkorSesHub';
import { StoryboardHub } from './ekranlar/StoryboardHub';
import { TeslimHub } from './ekranlar/TeslimHub';

export interface CalismaKonumu {
  no: number;
  adim?: string | null;
  sekme?: string;
  secim?: string;
}

interface Props {
  slug: string;
  ekranNo: number;
  ekranAdi: string;
  adimlar: OmurgaAdim[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  pilotDurum: PilotDurum;
  onYenile: () => void;
  aktifAdimId?: string | null;
  onEkranSec?: (no: number) => void;
  ekranAdlari?: Record<string, string>;
  onEngeliCoz?: (adim: OmurgaAdim) => void;
  donus?: string;
  onDon?: () => void;
  hedef?: CalismaKonumu;
  onKonum?: (konum: Partial<CalismaKonumu>) => void;
  ilerlemeEngeli?: OmurgaAdim;
  onKirli?: (kirli: boolean) => void;
  saltOkunur?: boolean;
}

/** Pilot adımı Hikâye'nin hangi sekmesinde çözülür (Look ve Kimlikler adımları da Hikâye sekmeleridir). */
const ADIM_HIKAYE_SEKMESI: Record<string, HikayeSekme> = {
  anlatim: 'anlatim',
  sinopsis: 'sinopsis',
  sahneler: 'senaryo',
  senaryo_gecis1: 'senaryo',
  senaryo_gecis2: 'senaryo',
  baglanti: 'senaryo',
  sureklilik: 'karakterler',
  kaynaklar: 'karakterler',
  gercek_boy: 'karakterler',
  referanslar: 'karakterler',
  look_oneri: 'look-profil',
  look_tutarlilik: 'look-profil',
};
const HIKAYE_SEKMELERI: ReadonlySet<HikayeSekme> = new Set<HikayeSekme>([
  'anlatim', 'sinopsis', 'senaryo', 'sekanslar', 'karakterler', 'mekanlar', 'nesneler', 'isik',
  'look-profil', 'look-kamera', 'look-lens', 'look-isik', 'look-yasak', 'look-kurallar',
]);

const ADIM_DURUM_ETIKET: Record<string, { etiket: string; sinif: string }> = {
  gecti: { etiket: 'Tamam', sinif: 'ok' },
  onayli: { etiket: 'Onaylı', sinif: 'ok' },
  uygulanmaz: { etiket: 'Uygulanmaz', sinif: '' },
  calisiyor: { etiket: 'Çalışıyor', sinif: 'vurgu' },
  kaldi: { etiket: 'Kaldı', sinif: 'bad' },
  hata: { etiket: 'Hata', sinif: 'bad' },
  bekliyor: { etiket: 'Bekliyor', sinif: '' },
};

/** Salt okunurluğu kendisi uygulayan HUB ekranları: dıştan fieldset kilidi okuma etkileşimini de kapatırdı. */
const HUB_EKRANLARI: ReadonlySet<string> = new Set(['Storyboard', 'Animatik', 'Çekim', 'Dailies', 'Kurgu', 'Skor ve ses', 'Master', 'Teslim']);

/** Üretim ekranları ada göre bağlanır: numaralar şerit birleşince kayar (Look ve Kimlikler Hikâye'nin sekmeleri). */
function ekranIcerigi(
  ekranAdi: string,
  slug: string,
  onYenile: () => void,
  hedef?: CalismaKonumu,
  onKonum?: (konum: Partial<CalismaKonumu>) => void,
  saltOkunur = false,
): JSX.Element | null {
  switch (ekranAdi) {
    case 'Storyboard':
      return <StoryboardHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} ilkPlan={hedef?.secim} onPlanSec={(secim) => onKonum?.({ secim })} />;
    case 'Animatik':
      return <AnimatikHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Çekim':
      return <CekimHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Dailies':
      return <DailiesHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Kurgu':
      return <KurguHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Skor ve ses':
      return <SkorSesHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Master':
      return <MasterHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    case 'Teslim':
      return <TeslimHub slug={slug} onDegisti={onYenile} saltOkunur={saltOkunur} />;
    default:
      return null;
  }
}

export function ProjeCalismaAlani({
  slug,
  ekranNo,
  ekranAdi,
  adimlar,
  gecmis,
  uyarilar,
  pilotDurum,
  onYenile,
  aktifAdimId,
  onEkranSec,
  ekranAdlari,
  onEngeliCoz,
  donus,
  onDon,
  hedef,
  onKonum,
  ilerlemeEngeli,
  onKirli,
  saltOkunur = false,
}: Props): JSX.Element {
  const ekranAdimlari = adimlar.filter((a) => a.ekran === ekranNo);

  const eksik = ilerlemeEngeli ?? ilkEksikAdim(ekranAdimlari);
  const hedefAdim = hedef?.adim ?? aktifAdimId;
  const hikayeSekmesi = (): HikayeSekme => {
    if (hedef?.sekme && HIKAYE_SEKMELERI.has(hedef.sekme as HikayeSekme)) return hedef.sekme as HikayeSekme;
    return ADIM_HIKAYE_SEKMESI[hedefAdim ?? ''] ?? 'anlatim';
  };
  const temelSekmesi = (): BaslangicSekme =>
    (hedef?.sekme ?? hedefAdim) === 'lisans' || (hedef?.sekme ?? hedefAdim) === 'bolge_lisans' ? 'lisans' : 'temel';
  const [baslangicSekme, setBaslangicSekme] = useState<BaslangicSekme>(temelSekmesi);
  const [hikayeAcilis] = useState(() => ({ sekme: hikayeSekmesi(), secim: hedef?.secim }));
  const [kirli, setKirli] = useState(false);
  const hedefPanel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (hedef) hedefPanel.current?.focus({ preventScroll: true });
  }, [hedef]);

  const kirliDegisti = useCallback((deger: boolean) => {
    setKirli(deger);
    onKirli?.(deger);
  }, [onKirli]);

  const asamaAdi = (no: number) => ekranAdlari?.[String(no)];
  const calismaIcerigi = ekranNo === 1 ? (
    <BaslangicEkrani slug={slug} sekme={baslangicSekme} onSekme={(sekme) => {
      setBaslangicSekme(sekme);
      onKonum?.({ sekme });
    }} saltOkunur={saltOkunur} onDegisti={onYenile} onKirli={kirliDegisti} />
  ) : ekranNo === 2 ? (
    <HikayeEkrani slug={slug} acilis={hikayeAcilis} saltOkunur={saltOkunur}
      onDegisti={onYenile} onKirli={kirliDegisti} onSekme={(sekme) => onKonum?.({ sekme })} />
  ) : ekranIcerigi(ekranAdi, slug, onYenile, hedef, onKonum, saltOkunur);

  return (
    <section className="studyo-bolum calisma-alani">
      <AsamaBasligi ad={ekranAdi} adimlar={eksik ? [eksik] : ekranAdimlari}
        onEngeliAc={eksik && onEngeliCoz ? () => onEngeliCoz(eksik) : undefined} />
      {saltOkunur && <p className="muted">İnceleme görünümü</p>}
      <div ref={hedefPanel} tabIndex={-1} aria-label={hedefAdim ? ekranAdimlari.find((a) => a.id === hedefAdim)?.ad : undefined}>
        {saltOkunur && ekranNo > 2 && !HUB_EKRANLARI.has(ekranAdi) ? (
          <fieldset className="calisma-fieldset" disabled>{calismaIcerigi}</fieldset>
        ) : calismaIcerigi}
      </div>
      {ekranNo > 2 && ekranAdimlari.length > 0 && (
        <details>
          <summary>Adım ayrıntıları</summary>
        <div className="adim-kart-listesi">
          {ekranAdimlari.map((a) => {
            const durumBilgi = ADIM_DURUM_ETIKET[a.durum] ?? {
              etiket: a.durum,
              sinif: '',
            };
            const karar = gecmis.find((g) => g.adim === a.id);
            const uyari = uyarilar.find((u) => u.adim === a.id);
            const kaldiMi = a.durum === 'kaldi' || a.durum === 'hata';

            return (
              <article className="adim-kart" key={a.id}>
                <div className="panel-baslik">
                  <strong>{a.ad}</strong>
                  <span
                    className={`rozet${durumBilgi.sinif ? ` ${durumBilgi.sinif}` : ''}`}
                  >
                    {durumBilgi.etiket}
                  </span>
                </div>
                {a.neden && (
                  <p className={`kucuk adim-neden${kaldiMi ? ' bad' : ' muted'}`}>
                    {a.neden}
                  </p>
                )}
                {karar && (
                  <p className="kucuk muted adim-neden">
                    {karar.kaynak === 'otomatik'
                      ? `Pilot: ${karar.soz ?? karar.ad ?? 'otomatik geçti'}`
                      : `Kararınız: ${karar.soz ?? karar.ad ?? 'onaylandı'}`}
                  </p>
                )}
                {uyari && (
                  <p className="kucuk bad adim-neden">
                    {uyari.metin ?? uyari.soz ?? uyari.ad ?? 'Uyarı'}
                  </p>
                )}
              </article>
            );
          })}
        </div>
        </details>
      )}

      {onEkranSec && (
        <AsamaGecisi onceki={asamaAdi(ekranNo - 1)}
          sonraki={asamaAdi(ekranNo + 1) ? `${asamaAdi(ekranNo + 1)} · İleri` : undefined}
          donus={donus} onDon={onDon} mesgul={kirli}
          engel={eksik && !saltOkunur ? eksik.neden || `${eksik.ad} bekliyor.` : undefined}
          onOnceki={() => onEkranSec(ekranNo - 1)} onSonraki={() => onEkranSec(ekranNo + 1)} />
      )}
    </section>
  );
}
