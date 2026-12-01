import { useEffect, useRef, useState } from 'react';
import { akisKilitKapat, akisKilitTemizle, akisKilitYaz, useAkisSayfa, type AkisSayfa } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { AksiyonCubugu } from './AksiyonCubugu';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import { UstCubuk } from './UstCubuk';
import type { UretimEkrani } from './UretimGecisi';
import { useGosterilenVeri } from './canliVeri';
import { sonrakiSecim } from './otomatikIlerle';
import { useAdimSecimi } from './useAdimSecimi';
import type { ProjectState, TelemetryData } from '../../types';
import './akisSayfa.css';

export { durumImzasi } from './canliVeri';
interface Props {
  slug: string;
  /** Eski sekme kimliği → görünen ad (bağlantı metni için). */
  sekmeAdlari?: Record<string, string>;
  notify?: (msg: string) => void;
  onPilotChanged?: () => void;
  onSaved?: () => void;
  /** Çalışma alanı sürümü; canlı yenileme bunu artırmaz. */
  refreshTick?: number;
  onKirli?: (kirli: boolean) => void;
  /** Onay başarıyla kaydedilince de çağrılır (yönlendirmeden bağımsız bildirim). */
  onEylemBitti?: () => void;
  /** Arka planda iş (pilot, model) çalışıyorsa sayfa 5 sn'de bir yeniden okunur. */
  isCalisiyor?: boolean;
  /** Üst çubuk menüsü: üretim ekranları (yalnız bağlantı; kapıları atlatmaz). */
  uretimEkranlari?: UretimEkrani[];
  /** Üretim adımları: durumlar (`gui_stages`) ve gömülü ekranların prop'ları (FilmWorkspace'ten). */
  projectState?: ProjectState | null;
  telemetry?: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
}

const BOS: Record<string, string> = {};
const YOK = () => undefined;
const BOS_EKRAN: UretimEkrani[] = [];
const CANLI_ARALIK_MS = 5000;

interface Yonlendirme { metin: string; oncekiId: string | null; oncekiAd: string | null }

/** Akış tek sayfa (opt-in rota `akis2`): üst menü, başlık satırı, çalışma alanı, yapışkan alt çubuk. */
export function AkisSayfaGorunumu({ slug, sekmeAdlari = BOS, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK, isCalisiyor = false, uretimEkranlari = BOS_EKRAN, projectState, telemetry = null, onJobStarted }: Props) {
  const { veri: gelen, yukleniyor, hata, yenile, uygula } = useAkisSayfa(slug, { aralikMs: isCalisiyor ? CANLI_ARALIK_MS : null });
  // Gömülü formda kaydedilmemiş değişiklik: arka plandan gelen farklı durum bekletilir (şerit çıkar).
  const [kirli, setKirli] = useState(false);
  const { veri, durumDegisti, goster } = useGosterilenVeri(slug, gelen, kirli);
  // projectState === null: FilmWorkspace durumu henüz yüklüyor (undefined: hiç verilmedi).
  const { adimlar, seciliId, setSecili } = useAdimSecimi(slug, veri, projectState?.gui_stages, projectState === null);
  const [tekrarDeniyor, setTekrarDeniyor] = useState(false);
  useEffect(() => { setTekrarDeniyor(false); }, [slug]);
  const kirliBildir = (k: boolean) => { setKirli(k); onKirli(k); };

  // İş bitişi (true → false) ve refreshTick değişimi: best-effort ek okuma. Bu tetikler, işin
  // on_finish adımı bitmeden de ateşlenebilir; sayfa dosyalardan canlı hesaplandığı için zararsızdır.
  // Kalanı odak/görünürlük okumaları ve 5 sn'lik canlı yenileme kapsar. Okuma arka plan verisidir
  // (kirli formda bekletilir); karar/otomatik ilerleme yapmaz, refreshTick'i artırmaz.
  const sonCalisiyor = useRef(isCalisiyor);
  useEffect(() => {
    if (sonCalisiyor.current && !isCalisiyor) void yenile();
    sonCalisiyor.current = isCalisiyor;
  }, [isCalisiyor, yenile]);
  const sonTick = useRef(refreshTick);
  useEffect(() => {
    if (sonTick.current === refreshTick) return;
    sonTick.current = refreshTick;
    void yenile();
  }, [refreshTick, yenile]);
  const [yonlendirme, setYonlendirme] = useState<Yonlendirme | null>(null);
  const veriRef = useRef<AkisSayfa | null>(null);
  const seciliRef = useRef<string | null>(null);
  const slugRef = useRef(slug);
  slugRef.current = slug;
  veriRef.current = veri;
  seciliRef.current = seciliId;

  const sec = (id: string) => { setYonlendirme(null); setSecili(id); };

  /** Eylem sonrası taze veriyle karar: yalnız slug ve seçim eylemden beri değişmediyse uygulanır.
   * Yalnız hazırlıkta etkilidir: `sonrakiSecim` yalnız eski "şimdi" seçiliyken ve hazırlık adımına ilerletir. */
  const karar = (onceki: AkisSayfa, yeni: AkisSayfa, seciliId: string, s: string) => {
    if (slugRef.current !== s || seciliRef.current !== seciliId) return;
    const k = sonrakiSecim(onceki, yeni, seciliId, true);
    if (!k.ileti) { setYonlendirme(null); return; }
    const eski = onceki.adimlar.find((a) => a.id === seciliId);
    setSecili(k.secilecek ?? seciliId);
    setYonlendirme({ metin: k.ileti, oncekiId: k.secilecek ? seciliId : null, oncekiAd: k.secilecek ? (eski?.ad ?? null) : null });
  };

  // yenile() eylemden sonra başlayan istekten gelen veriyle çözülür; arka plan yenilemeleri karar vermez.
  // Eylem sonucu kullanıcının kendi işidir: form kirli olsa da gösterilir.
  const eylemBitti = async () => {
    // onceki = ekranda gösterilen veri; form kirliyken bekletilmiş (daha eski) veri olabilir, bilerek.
    const onceki = veriRef.current;
    const seciliId = seciliRef.current;
    const s = slug;
    const yeni = await yenile();
    if (!yeni || slugRef.current !== s) return;
    goster(yeni);
    if (onceki && seciliId) karar(onceki, yeni, seciliId, s);
  };

  const tekrarDene = async () => {
    setTekrarDeniyor(true);
    try { await yenile(); } finally { setTekrarDeniyor(false); }
  };

  if (!veri) {
    if (tekrarDeniyor) {
      return (
        <div className="akis-sayfa akis-sayfa-ileti">
          <p role="status">Yükleniyor…</p>
          <button type="button" className="akis-dugme" disabled>Yeniden dene</button>
        </div>
      );
    }
    if (hata && !yukleniyor) {
      return (
        <div className="akis-sayfa akis-sayfa-ileti">
          <p className="akis-hata" role="alert">Akış yüklenemedi: {hata}</p>
          <button type="button" className="akis-dugme" onClick={() => { void tekrarDene(); }}>Yeniden dene</button>
        </div>
      );
    }
    return <div className="akis-sayfa akis-sayfa-ileti"><p role="status">Akış yükleniyor…</p></div>;
  }
  if (veri.adimlar.length === 0) {
    return <div className="akis-sayfa akis-sayfa-ileti"><p>Bu film için akış adımı bulunamadı.</p></div>;
  }

  const sira = Math.max(0, adimlar.findIndex((a) => a.id === seciliId));
  const adim = adimlar[sira];
  const hazirlik = adim.faz === 'hazirlik';
  const simdi = veri.adimlar.find((a) => a.id === veri.simdi) ?? null;

  /** PUT sonucu yalnız istek başladığındaki film hâlâ açıksa uygulanır (s = istekten önce yakalanan slug). */
  const kilitSonrasi = async (s: string, yeni: AkisSayfa) => {
    if (slugRef.current !== s) return;
    karar(veri, yeni, adim.id, s);
    uygula(yeni);
    goster(yeni);
    const son = await yenile();
    if (son && slugRef.current === s) goster(son);
  };

  const kilitAc = async (neden: string) => { const s = slug; await kilitSonrasi(s, await akisKilitYaz(s, adim.id, true, neden)); };

  const kilitKapat = async () => { const s = slug; await kilitSonrasi(s, await akisKilitKapat(s, adim.id)); };

  const kaydedildi = () => {
    onSaved();
    // Kayıtla tamamlanan adımda eski kilit kaydı kalmasın (en iyi çaba; ilerleme mantığını etkilemez).
    void akisKilitTemizle(slug).catch(() => undefined);
    void eylemBitti();
  };

  const onaylandi = () => {
    void eylemBitti();
    onEylemBitti();
  };

  return (
    <div className="akis-sayfa">
      <UstCubuk slug={slug} simdiAd={simdi?.ad ?? null} ekranlar={uretimEkranlari} />
      <AdimMenusu adimlar={adimlar} seciliId={adim.id} onSec={sec} />
      <BaslikSatiri adim={adim} sira={sira + 1} toplam={hazirlik ? veri.toplam : adimlar.length} simdiMi={adim.id === veri.simdi} />
      <div className="akis-kaydirma">
        {hazirlik && durumDegisti && gelen && (
          <div className="akis-serit s-eskimis akis-durum-degisti" role="status" data-testid="akis-durum-degisti">
            <p>Durum değişti.</p>
            <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => goster(gelen)}>Yenile</button>
          </div>
        )}
        {hata && (
          <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>
        )}
        <CalismaAlani slug={slug} adim={adim} simdi={simdi} sekmeAdlari={sekmeAdlari} onKilitAc={kilitAc} onKilitKapat={kilitKapat}
          notify={notify} refreshTick={refreshTick} onKirli={kirliBildir} onPilotChanged={onPilotChanged} onSaved={kaydedildi} onOnaylandi={onaylandi} onYenile={() => { void yenile(); }}
          projectState={projectState ?? null} telemetry={telemetry} onJobStarted={onJobStarted} />
      </div>
      {yonlendirme && (
        <div className="akis-serit s-yapildi akis-yonlendirme" role="status" data-testid="akis-yonlendirme">
          <p>{yonlendirme.metin}</p>
          {yonlendirme.oncekiId && (
            <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => sec(yonlendirme.oncekiId ?? '')}>
              Geri dön: {yonlendirme.oncekiAd}
            </button>
          )}
        </div>
      )}
      <AksiyonCubugu onceki={adimlar[sira - 1] ?? null} sonraki={adimlar[sira + 1] ?? null}
        simdi={simdi} simdiSecili={adim.id === veri.simdi} onSec={sec}
        sonrakiEkran={veri.sonraki_ekran} bitti={veri.simdi === null} hazirlikSecili={hazirlik} />
    </div>
  );
}
