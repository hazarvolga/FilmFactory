import type { JSX } from 'react';
import type { OlayAdi, PilotDurum, PilotYaniti } from '../api';
import { Rozet, type RozetDurum } from '../hub/Rozet';
import { useIsSayaci } from '../hub/useIsSayaci';
import { akisGruplari, kilitDurumu, type AkisSatiri, type KilitDurum } from './akis';
import { IsKuyruguSekmesi } from './IsKuyruguSekmesi';
import { KararlarSekmesi } from './KararlarSekmesi';

export type OzetSekme = 'ozet' | 'kararlar' | 'is-kuyrugu';

const SEKMELER: ReadonlyArray<{ id: OzetSekme; ad: string }> = [
  { id: 'ozet', ad: 'Proje özeti' },
  { id: 'kararlar', ad: 'Kararlar' },
  { id: 'is-kuyrugu', ad: 'İş kuyruğu' },
];

const SATIR_ROZET: Record<AkisSatiri['durum'], { durum: RozetDurum; metin?: string }> = {
  bitti: { durum: 'hazir' },
  simdi: { durum: 'secili', metin: 'Şimdi' },
  bekliyor: { durum: 'bekliyor' },
  bayat: { durum: 'hata', metin: 'Bayat' },
};

const PILOT_ROZET: Record<PilotDurum, { durum: RozetDurum; metin?: string }> = {
  bosta: { durum: 'bekliyor', metin: 'Beklemede' },
  calisiyor: { durum: 'secili', metin: 'Çalışıyor' },
  karar_bekliyor: { durum: 'bekliyor', metin: 'Karar bekliyor' },
  duraklatildi: { durum: 'bekliyor', metin: 'Duraklatıldı' },
  hata: { durum: 'hata' },
  bitti: { durum: 'hazir', metin: 'Tamamlandı' },
};

const KILIT_METNI: Record<KilitDurum, string> = { onayli: 'Onaylı', acik: 'Açık', bilinmiyor: 'Bilinmiyor' };

function ekranNoBul(ekranlar: Record<string, string>, ad: string): number | null {
  const bulunan = Object.entries(ekranlar).find(([, a]) => a === ad);
  return bulunan ? Number(bulunan[0]) : null;
}

function OzetIcerik({
  veri,
  onEkranAc,
  onBaslangicAc,
  onKarariAc,
  serbestGezinme,
}: {
  veri: PilotYaniti;
  onEkranAc: (no: number) => void;
  onBaslangicAc: () => void;
  onKarariAc?: () => void;
  serbestGezinme: boolean;
}): JSX.Element {
  const { pilot, omurga, ekranlar } = veri;
  const gruplar = akisGruplari(omurga.adimlar, ekranlar);
  const kilit = kilitDurumu(omurga.adimlar);
  const isSayisi = useIsSayaci();
  const briefEksik = gruplar.flatMap((g) => g.satirlar).find((s) => s.ad === 'Başlangıç')?.durum !== 'bitti';
  const rozet = PILOT_ROZET[pilot.durum];
  return (
    <div className="hub-ozet">
      <div className="hub-ozet-durum">
        <Rozet durum={rozet.durum}>{rozet.metin}</Rozet>
        {pilot.durum === 'hata' && pilot.son_hata ? (
          <p role="alert" className="hub-ozet-hata">{pilot.son_hata}</p>
        ) : null}
        {pilot.durum === 'hata' && onKarariAc ? (
          <button type="button" className="btn small" onClick={onKarariAc}>
            Hatayı aç
          </button>
        ) : null}
      </div>
      {briefEksik ? (
        <div className="hub-ozet-uyari" role="status">
          <strong>Brief eksik</strong>
          <button type="button" className="btn small main" onClick={onBaslangicAc}>
            Başlangıç&apos;ı aç
          </button>
        </div>
      ) : null}
      <section aria-label="Üretim akışı" className="hub-ozet-akis">
        {gruplar.map((g) => (
          <div key={g.ad} className="hub-ozet-grup">
            <h3>{g.ad}</h3>
            <ul>
              {g.satirlar.map((s) => {
                const r = SATIR_ROZET[s.durum];
                const no = ekranNoBul(ekranlar, s.ad);
                return (
                  <li key={s.ad}>
                    <button type="button" className="hub-ozet-satir" disabled={no === null || (!serbestGezinme && s.durum === 'bekliyor')} onClick={() => no !== null && onEkranAc(no)}>
                      <span className="hub-ozet-satir__ad">{s.ad}</span>
                      <span className="hub-ozet-satir__ozet">{s.ozet}</span>
                      <Rozet durum={r.durum}>{r.metin}</Rozet>
                      <span aria-hidden="true">›</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </section>
      <section aria-label="Kilitler" className="hub-ozet-kilitler">
        <ul>
          <li><span>{`Ön prodüksiyon kilidi · ${KILIT_METNI[kilit.onProduksiyon]}`}</span></li>
          <li><span>{`Görüntü kilidi · ${KILIT_METNI[kilit.goruntu]}`}</span></li>
        </ul>
      </section>
      <div className="hub-ozet-kartlar">
        <section aria-label="Karar bekleyenler" className="hub-ozet-kart">
          <h3>Karar bekleyenler</h3>
          {pilot.durum === 'karar_bekliyor' && pilot.karar ? (
            <ul>
              <li>{omurga.adimlar.find((a) => a.id === pilot.karar)?.ad ?? pilot.karar}</li>
            </ul>
          ) : (
            <p className="hub-ozet-bos">Bekleyen karar yok.</p>
          )}
          {pilot.durum === 'karar_bekliyor' && pilot.karar && onKarariAc ? (
            <button type="button" className="btn small main" onClick={onKarariAc}>
              Kararı aç
            </button>
          ) : null}
        </section>
        <section aria-label="İş kuyruğu özeti" className="hub-ozet-kart">
          <h3>İş kuyruğu</h3>
          <p className="hub-ozet-bos">{isSayisi === null ? 'Kuyruk bilgisi alınamadı.' : `${isSayisi} iş sırada`}</p>
        </section>
      </div>
    </div>
  );
}

export function ProjeOzetiEkrani({
  slug,
  veri,
  gonderiliyor,
  onGonder,
  onEkranAc,
  onBaslangicAc,
  onKarariAc,
  serbestGezinme = true,
  sekme,
  onSekme,
}: {
  slug: string;
  veri: PilotYaniti;
  gonderiliyor: boolean;
  onGonder: (ad: OlayAdi, veri?: Record<string, unknown>) => Promise<boolean>;
  onEkranAc: (no: number) => void;
  onBaslangicAc: () => void;
  onKarariAc?: () => void;
  /** Şeritle aynı kural: kapalıyken henüz sırası gelmemiş ekranlar açılamaz (pilot sessizce duraklamasın). */
  serbestGezinme?: boolean;
  sekme: OzetSekme;
  onSekme: (sekme: OzetSekme) => void;
}): JSX.Element {
  return (
    <section className="hub-ozet-ekran" aria-label="Proje özeti">
      <h2 className="hub-ozet-baslik">{slug}</h2>
      <div role="tablist" aria-label="Proje bölümleri" className="hub-sekmeler">
        {SEKMELER.map((s) => (
          <button
            key={s.id}
            type="button"
            role="tab"
            aria-selected={sekme === s.id}
            className={sekme === s.id ? 'on' : ''}
            onClick={() => onSekme(s.id)}
          >
            {s.ad}
          </button>
        ))}
      </div>
      <div role="tabpanel">
        {sekme === 'ozet' && <OzetIcerik veri={veri} onEkranAc={onEkranAc} onBaslangicAc={onBaslangicAc} onKarariAc={onKarariAc} serbestGezinme={serbestGezinme} />}
        {sekme === 'kararlar' && <KararlarSekmesi veri={veri} gonderiliyor={gonderiliyor} onGonder={onGonder} />}
        {sekme === 'is-kuyrugu' && <IsKuyruguSekmesi />}
      </div>
    </section>
  );
}
