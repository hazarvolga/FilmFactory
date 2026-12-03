import type { JSX } from 'react';
import { PlanCipleri } from '../../components/story/PlanHazirlik';
import type { PlanHazirlik } from '../../lib/hazirlik';
import type { Scene, Suggestion } from '../../lib/story';
import { EskiUyum } from '../eskiUyum';
import { perdeBasligi } from './hikayeYardimci';

/** Eski Studio sahne kartındaki varlık türleri: alan, çip sınıfı (ent-…), ekran adı. */
const TURLER: ReadonlyArray<readonly [keyof Scene, string]> = [['mekan', 'mekan'], ['saat', 'saat'], ['karakterler', 'karakter'], ['nesneler', 'nesne']];
const SES_ALANLARI = [['ortam', 'Ortam sesi'], ['muzik', 'Müzik'], ['efekt', 'Efekt']] as const;

/** Sahnedeki kayıtlı kimlikler (türüne göre renkli) ve senaryoda geçip süreklilikte olmayan öğeler (+ ad: sürekliliğe ekler). */
function VarlikCipleri({ s, onKayitsizEkle }: { s: Scene; onKayitsizEkle?: (o: Suggestion) => void }) {
  const kayitli = TURLER.flatMap(([k, tur]) => {
    const v = s[k] as string | string[] | undefined;
    return (Array.isArray(v) ? v : v ? [v] : []).map((x) => (
      <span key={`${tur}-${x}`} className={`ent ent-${tur}`} title={tur}>{x.replace(/_/g, ' ')}</span>
    ));
  });
  const yeni = s.yeni_oneriler ?? [];
  if (kayitli.length === 0 && yeni.length === 0) return null;
  return (
    <EskiUyum>
      <div className="tag-row ent-row">
        {kayitli}
        {yeni.map((y) => (
          <button key={`${y.tur}-${y.ad}`} type="button" className="ent ent-yeni" disabled={!onKayitsizEkle}
            title={`Kayıtlı değil (${y.tur}): ${y.neden || ''}`} onClick={() => onKayitsizEkle?.(y)}>+ {y.ad}</button>
        ))}
      </div>
    </EskiUyum>
  );
}

/** Sahnenin ses notu: ortam, müzik, efekt (doluysa açık gelir). */
function SesNotu({ s, onGuncelle }: { s: Scene; onGuncelle: (yama: Partial<Scene>) => void }) {
  const dolu = Boolean(s.ses?.ortam || s.ses?.muzik || s.ses?.efekt);
  return (
    <details className="alt-kutu" open={dolu}>
      <summary>{dolu ? 'Ses notu' : 'Ses notu ekle'}</summary>
      <div className="row">
        {SES_ALANLARI.map(([k, etiket]) => (
          <label key={k} className="alan-etiket">
            {etiket}
            <input className="giris" aria-label={`Sahne ${s.no} ${etiket}`} value={s.ses?.[k] || ''}
              onChange={(e) => onGuncelle({ ses: { ortam: '', muzik: '', efekt: '', ...s.ses, [k]: e.target.value } })} />
          </label>
        ))}
      </div>
    </details>
  );
}

/** Senaryo sekmesindeki tek sahne kartı: başlık, sıra, varlıklar, plan hazırlığı, olay, replikler, ses notu ve notla yeniden yazma. */
export function SahneKarti({
  sahne: s, sira: idx, toplam, mesgul, yenidenYazilabilir, notAcik, not, plan,
  onGuncelle, onTasi, onSil, onNot, onNotAc, onNotKapat, onYenidenYaz, onKayitsizEkle,
}: {
  /** Sahnenin ilk planının hazırlık durumu (varsa). */
  plan?: PlanHazirlik;
  onKayitsizEkle?: (oneri: Suggestion) => void;
  sahne: Scene;
  sira: number;
  toplam: number;
  mesgul: string | null;
  yenidenYazilabilir: boolean;
  notAcik: boolean;
  not: string;
  onGuncelle: (yama: Partial<Scene>) => void;
  onTasi: (yon: -1 | 1) => void;
  onSil: () => void;
  onNot: (metin: string) => void;
  onNotAc: () => void;
  onNotKapat: () => void;
  onYenidenYaz: () => void;
}): JSX.Element {
  return (
    <article className="card calisma-form">
      <div className="panel-baslik">
        <div className="row" style={{ flex: 1 }}>
          <span className="chip mono">#{s.no}</span>
          <input
            className="giris"
            style={{ flex: 1, minWidth: 200 }}
            aria-label={`Sahne ${s.no} başlığı`}
            value={s.baslik}
            onChange={(e) => onGuncelle({ baslik: e.target.value })}
          />
        </div>
        <div className="row">
          <button
            type="button"
            className="btn small"
            aria-label={`Sahne ${s.no} yukarı`}
            disabled={idx === 0 || mesgul !== null}
            onClick={() => onTasi(-1)}
          >
            ↑
          </button>
          <button
            type="button"
            className="btn small"
            aria-label={`Sahne ${s.no} aşağı`}
            disabled={idx === toplam - 1 || mesgul !== null}
            onClick={() => onTasi(1)}
          >
            ↓
          </button>
          <button
            type="button"
            className="btn small tehlike"
            aria-label={`Sahne ${s.no} sil`}
            disabled={mesgul !== null}
            onClick={onSil}
          >
            Sil
          </button>
        </div>
      </div>

      {s.perde !== undefined && s.perde !== '' && (
        <div className="row"><span className="rozet vurgu">{perdeBasligi(s.perde)}</span></div>
      )}
      {plan && <EskiUyum><PlanCipleri plan={plan} /></EskiUyum>}
      <VarlikCipleri s={s} onKayitsizEkle={onKayitsizEkle} />

      {s.detay ? (
        <>
          <label className="alan-etiket" htmlFor={`sahne-olay-${s.no}`}>
            Sahne olayı
          </label>
          <textarea
            id={`sahne-olay-${s.no}`}
            className="calisma-metin"
            rows={3}
            aria-label={`Sahne ${s.no} olayı`}
            value={s.olay ?? ''}
            onChange={(e) => onGuncelle({ olay: e.target.value })}
          />
          {(s.replik ?? []).length > 0 && (
            <ul className="adimlar">
              {(s.replik ?? []).map((r, ri) => (
                <li key={`${s.no}-r-${ri}`}>
                  <strong>{r.kim}</strong>
                  <span>{r.soz}</span>
                </li>
              ))}
            </ul>
          )}
          <SesNotu s={s} onGuncelle={onGuncelle} />
        </>
      ) : (
        <p className="kucuk muted">{s.ozet || 'Sahne ayrıntısı henüz yazılmadı.'}</p>
      )}

      {notAcik ? (
        <div className="alt-kutu">
          <input
            className="not"
            aria-label={`Sahne ${s.no} yeniden yazma notu`}
            placeholder="Örn. Diyalogsuz olsun, gerilim daha erken başlasın"
            value={not}
            onChange={(e) => onNot(e.target.value)}
          />
          <div className="row">
            <button
              type="button"
              className="btn main small"
              disabled={!not.trim() || mesgul !== null}
              onClick={onYenidenYaz}
            >
              {mesgul === `sahne-${s.no}` ? 'Yazılıyor...' : 'Notla yeniden yaz'}
            </button>
            <button
              type="button"
              className="btn small"
              onClick={onNotKapat}
            >
              Vazgeç
            </button>
          </div>
        </div>
      ) : (
        <div className="row">
          <button
            type="button"
            className="btn small"
            disabled={!yenidenYazilabilir || mesgul !== null}
            onClick={onNotAc}
          >
            Notla yeniden yaz
          </button>
        </div>
      )}
    </article>
  );
}
