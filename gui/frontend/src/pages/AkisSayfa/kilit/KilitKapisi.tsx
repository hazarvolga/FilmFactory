import { useEffect, useId, useRef, type Ref } from 'react';
import type { UretimDurum } from '../../../lib/uretimDurum';
import type { AdimDurumu } from '../onUcAdim/durumTipleri';
import { BOS_NOT, KILIT_METINLERI, kayitAyrintisi, kayitDurumu, type KilitTuru } from './kilitTanimlari';
import { useKilitYazimi, type KilitYazimi } from './useKilitYazimi';

interface Props {
  tur: KilitTuru;
  slug: string;
  /** Şeritteki beş durum (eskime nedeni dahil). */
  durum: AdimDurumu | null;
  ud: UretimDurum | null;
  udHata: string | null;
  /** `uretim-durum`u hemen yeniden okur (yazım sonrası ve "Yeniden dene"). */
  onUdYenile: () => void;
  /** Başarılı yazımdan sonra proje durumunu (`gui_stages`: Storyboard durumu, `besteci` yönü) salt okunur yeniden okur. */
  onDurumOku?: () => void;
  notify: (m: string) => void;
  /** Alt eylem "Onaya git → …" odağı buraya taşır (R12: düğme yazmaz). */
  notRef?: Ref<HTMLTextAreaElement>;
}

function Bilinmiyor({ udHata, onUdYenile }: Pick<Props, 'udHata' | 'onUdYenile'>) {
  return (
    <div className="akis-kapi-bilinmiyor" role="status">
      <p>Kilit durumu bilinmiyor{udHata ? ` (${udHata})` : ''}. Durum okunmadan kayıt yazılamaz.</p>
      <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onUdYenile}>Yeniden dene</button>
    </div>
  );
}

function KaldirmaSorusu({ tur, y }: { tur: KilitTuru; y: KilitYazimi }) {
  const m = KILIT_METINLERI[tur];
  const metinId = useId();
  return (
    <div className="akis-kapi-soru" role="alertdialog" aria-label={m.kaldir} aria-describedby={metinId}>
      <p id={metinId}>{m.soru}</p>
      <button type="button" className="akis-dugme" disabled={y.gonderiliyor} onClick={() => { void y.kaldir(); }}>{m.evet}</button>
      {/* Güvenli varsayılan: soru açılınca odak Vazgeç'te. */}
      <button type="button" className="akis-dugme" autoFocus disabled={y.gonderiliyor} onClick={() => y.setSoruAcik(false)}>Vazgeç</button>
    </div>
  );
}

function Form({ tur, y, verilebilir, kaldirilabilir, notRef }: { tur: KilitTuru; y: KilitYazimi; verilebilir: boolean; kaldirilabilir: boolean; notRef?: Ref<HTMLTextAreaElement> }) {
  const m = KILIT_METINLERI[tur];
  const notId = useId();
  const nedenId = useId();
  const bos = !y.not.trim();
  // Soru kapanınca (Vazgeç) odak kaldırma düğmesine döner; body'ye düşmez.
  const kaldirRef = useRef<HTMLButtonElement>(null);
  const soruAcikti = useRef(false);
  useEffect(() => {
    if (soruAcikti.current && !y.soruAcik) kaldirRef.current?.focus();
    soruAcikti.current = y.soruAcik;
  }, [y.soruAcik]);
  return (
    <div className="akis-kapi-form">
      {verilebilir && (
        <>
          <label htmlFor={notId}>Yönetmenin sözü</label>
          <textarea id={notId} ref={notRef} rows={2} value={y.not} disabled={y.gonderiliyor} onChange={(e) => y.setNot(e.target.value)} />
          {bos && <p id={nedenId} className="akis-not">{BOS_NOT}</p>}
        </>
      )}
      <div className="akis-kapi-dugmeler">
        {verilebilir && (
          <button type="button" className="akis-dugme akis-dugme-ana" disabled={bos || y.gonderiliyor}
            aria-describedby={bos ? nedenId : undefined} onClick={() => { void y.ver(); }}>{m.ver}</button>
        )}
        {kaldirilabilir && !y.soruAcik && (
          <button type="button" className="akis-dugme" ref={kaldirRef} disabled={y.gonderiliyor} onClick={() => y.setSoruAcik(true)}>{m.kaldir}</button>
        )}
        {y.gonderiliyor && <span role="status">Gönderiliyor…</span>}
      </div>
      {y.soruAcik && <KaldirmaSorusu tur={tur} y={y} />}
    </div>
  );
}

/**
 * Kilit kapısı (K1 storyboard onayı, K2 picture lock): neyi kilitlediği, `uretim-durum`daki kaydı, yönetmenin notu ve
 * açık düğmeler. Hiçbir şey düğme tıklaması olmadan yazılmaz; kaldırma önce neyin eskimiş görüneceğini sorar. Durum
 * okunamazsa "bilinmiyor" der ve yazma düğmesi sunmaz.
 */
export function KilitKapisi({ tur, slug, durum, ud, udHata, onUdYenile, onDurumOku, notify, notRef }: Props) {
  const m = KILIT_METINLERI[tur];
  const y = useKilitYazimi(tur, slug, { onDegisti: onUdYenile, onBasari: onDurumOku }, notify);
  // Okuma hatasında (önceki veri dursa da) bilinmiyor: eski kayda göre yazma sunulmaz.
  const k = kayitDurumu(tur, udHata ? null : ud);
  const ayrinti = kayitAyrintisi(k.kayit);
  return (
    <section className="akis-kapi-paneli akis-kilit-kapisi" aria-label={m.baslik}>
      <h3>{m.baslik}</h3>
      <p>{m.kilitler}</p>
      <p className={`akis-kapi-durum s13-${durum?.durum ?? 'bos'}`}>
        Kayıt: <b>{k.etiket}</b>{ayrinti ? ` · ${ayrinti}` : ''}{durum?.neden ? ` · ${durum.neden}` : ''}
      </p>
      {k.kayit?.not && <p className="akis-not">Yönetmenin sözü: {k.kayit.not}</p>}
      {k.kayit?.durum === 'otomatik' && <p className="akis-not">Pilot ön-onayladı; yönetmen onayı bekleniyor.</p>}
      <p className="akis-not"><b>{m.ek}</b></p>
      <p className="akis-not">{m.pilot}</p>
      {k.kayit ? <Form tur={tur} y={y} verilebilir={k.verilebilir} kaldirilabilir={k.kaldirilabilir} notRef={notRef} />
        : <Bilinmiyor udHata={udHata} onUdYenile={onUdYenile} />}
      {y.hata && <p className="akis-kapi-hata" role="alert">{y.hata}</p>}
      {y.uyari && <p className="akis-kapi-uyari" role="status">{y.uyari}</p>}
      {y.bilgi && !y.hata && <p className="akis-not" role="status">{y.bilgi}</p>}
    </section>
  );
}
