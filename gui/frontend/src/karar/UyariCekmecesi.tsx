import { useRef, type JSX } from 'react';
import type { KayitSatiri } from './api';

export function UyariCekmecesi({
  uyarilar,
  gecmis,
}: {
  uyarilar: KayitSatiri[];
  gecmis: KayitSatiri[];
}): JSX.Element {
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  const ac = () => {
    const el = dialogRef.current;
    if (!el) return;
    if (typeof el.showModal === 'function') {
      if (!el.open) el.showModal();
    } else {
      el.setAttribute('open', '');
    }
  };

  const kapat = () => {
    const el = dialogRef.current;
    if (!el) return;
    if (typeof el.close === 'function') {
      if (el.open) el.close();
    } else {
      el.removeAttribute('open');
    }
  };

  const butonMetni =
    uyarilar.length > 0
      ? `Uyarılar (${uyarilar.length}) ve karar günlüğü`
      : 'Uyarılar ve karar günlüğü';

  return (
    <>
      <button className="btn small" type="button" onClick={ac}>
        {butonMetni}
      </button>
      <dialog ref={dialogRef}>
        <h2>Teknik uyarılar</h2>
        <ul>
          {uyarilar.length === 0 ? (
            <li>Henüz uyarı yok.</li>
          ) : (
            uyarilar.map((u, i) => (
              <li key={`${u.adim}-${i}`}>
                {u.metin ?? u.soz ?? u.ad ?? u.adim}
              </li>
            ))
          )}
        </ul>
        <h2>Karar günlüğü</h2>
        {gecmis.length === 0 ? (
          <p className="muted" style={{ fontSize: 14 }}>
            Henüz karar yok.
          </p>
        ) : (
          <div>
            {gecmis.map((g, i) => {
              const onek = g.kaynak === 'otomatik' ? 'Pilot: ' : '';
              const baslik = g.ad ?? g.adim;
              const notKismi = g.soz ? `: "${g.soz}"` : '';
              return (
                <p key={`${g.adim}-${i}`} className="logline">
                  {onek}
                  {baslik}
                  {notKismi}
                </p>
              );
            })}
          </div>
        )}
        <div className="row" style={{ marginTop: 18 }}>
          <button className="btn" type="button" onClick={kapat}>
            Kapat
          </button>
        </div>
      </dialog>
    </>
  );
}
