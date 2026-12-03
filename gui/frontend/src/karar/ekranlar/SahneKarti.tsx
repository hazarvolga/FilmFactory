import type { JSX } from 'react';
import type { Scene } from '../../lib/story';
import { perdeBasligi } from './hikayeYardimci';

/** Senaryo sekmesindeki tek sahne kartı: başlık, sıra, olay, replikler ve notla yeniden yazma. */
export function SahneKarti({
  sahne: s, sira: idx, toplam, mesgul, yenidenYazilabilir, notAcik, not,
  onGuncelle, onTasi, onSil, onNot, onNotAc, onNotKapat, onYenidenYaz,
}: {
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

      <div className="row">
        {s.perde !== undefined && s.perde !== '' && (
          <span className="rozet vurgu">{perdeBasligi(s.perde)}</span>
        )}
        {s.mekan && <span className="rozet">Mekân: {s.mekan}</span>}
        {s.saat && <span className="rozet">Saat: {s.saat}</span>}
        {(s.karakterler ?? []).map((k) => (
          <span key={`k-${k}`} className="rozet">
            {k}
          </span>
        ))}
        {(s.nesneler ?? []).map((n) => (
          <span key={`n-${n}`} className="rozet">
            {n}
          </span>
        ))}
      </div>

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
