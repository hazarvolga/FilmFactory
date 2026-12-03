import { useState, type JSX, type ReactNode } from 'react';
import type { KayitSatiri, OmurgaAdim } from './api';

const BITMIS_DURUMLAR = new Set(['gecti', 'onayli', 'uygulanmaz']);

export function GecmisEkran({
  no,
  ad,
  adimlar,
  gecmis,
  uyarilar,
  gonderiliyor,
  onDon,
  onDegistir,
  icerik,
  gecmisiDuzenle,
  kilitli,
  kirli,
}: {
  no: number;
  ad: string;
  adimlar: OmurgaAdim[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  gonderiliyor?: boolean;
  onDon: () => void;
  onDegistir: (ilkAdim: string) => void;
  icerik?: ReactNode;
  gecmisiDuzenle?: () => void;
  kilitli?: boolean;
  kirli?: boolean;
}): JSX.Element {
  const ekranAdimlari = adimlar.filter((a) => a.ekran === no);
  const ilkAdim = ekranAdimlari[0]?.id ?? '';
  const [onay, setOnay] = useState(false);

  return (
    <section>
      <h2>{ad}</h2>
      <p className="sub">
        {icerik ? (gecmisiDuzenle ? 'Tamamlanmış aşama · Kaydedilmiş içerik' : 'Tamamlanmış aşama · Düzenleme') : 'Bu ekran tamamlandı. Değiştirirseniz sonraki adımlar bayat olur ve pilot buradan yeniden ilerler.'}
      </p>
      {icerik}
      <ul className="adimlar">
        {ekranAdimlari.map((a) => {
          const karar = gecmis.find((g) => g.adim === a.id);
          const uyari = uyarilar.find((u) => u.adim === a.id);

          let metin: string;
          let sinif = 'muted';

          if (karar) {
            if (karar.kaynak === 'otomatik') {
              metin = `Pilot, ${karar.soz ?? karar.ad ?? 'otomatik geçti'}`;
            } else {
              metin = `Kararınız: ${karar.soz ?? karar.ad ?? 'onaylandı'}`;
            }
          } else if (uyari) {
            metin = uyari.metin ?? uyari.soz ?? uyari.ad ?? 'Uyarı';
            sinif = 'bad';
          } else if (BITMIS_DURUMLAR.has(a.durum)) {
            metin = 'Tamam';
          } else {
            metin = a.neden ?? 'Bekliyor';
          }

          return (
            <li key={a.id}>
              <span>{a.ad}</span>
              <span className={sinif}>{metin}</span>
            </li>
          );
        })}
      </ul>
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={gonderiliyor || kirli}
          onClick={onDon}
        >
          Pilota dön
        </button>
        {(!icerik || gecmisiDuzenle) && <button
          className="btn"
          type="button"
          disabled={gonderiliyor || !ilkAdim || kilitli}
          onClick={() => {
            if (gecmisiDuzenle) gecmisiDuzenle();
            else if (ilkAdim) onDegistir(ilkAdim);
          }}
        >
          Değiştir
        </button>}
        {icerik && !gecmisiDuzenle && (
          <button className="btn" type="button" disabled={gonderiliyor || !ilkAdim || kirli || kilitli}
            onClick={() => setOnay(true)}>Bu aşamadan yeniden ilerle</button>
        )}
      </div>
      {kilitli && icerik && <p className="muted">Çalışan Pilot işi bitince bu aşama düzenlenebilir.</p>}
      {onay && (
        <div className="uyari-kutu calisma-form" role="group" aria-label="Yeniden ilerleme onayı">
          <p>Bu aşamadan sonraki kararlar etkilenebilir. Pilot bu aşamadan yeniden ilerleyecek.</p>
          <div className="row">
            <button className="btn" type="button" onClick={() => setOnay(false)}>Vazgeç</button>
            <button className="btn main" type="button" disabled={gonderiliyor || kirli || kilitli}
              onClick={() => onDegistir(ilkAdim)}>Onayla ve yeniden ilerle</button>
          </div>
        </div>
      )}
    </section>
  );
}
