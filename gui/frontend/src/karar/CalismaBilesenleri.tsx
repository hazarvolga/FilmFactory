import { useId, type ReactNode } from 'react';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';
import type { OmurgaAdim } from './api';

import { BITMIS_DURUMLAR } from './ekranlar';

export function ilkEksikAdim(adimlar: OmurgaAdim[]) {
  return adimlar.find((adim) => !BITMIS_DURUMLAR.has(adim.durum));
}

export function AsamaBasligi({ ad, adimlar, onEngeliAc }: {
  ad: string;
  adimlar: OmurgaAdim[];
  onEngeliAc?: () => void;
}) {
  const eksik = ilkEksikAdim(adimlar);
  const durum = eksik?.durum === 'sirada' ? 'Sıradaki iş' : 'Bekliyor';
  // Ekran adı ve adım durumu üstteki durum satırında (bar-note) zaten yazılı: başlık yalnız ekran okuyucu için kalır,
  // görünür satır yalnız "Engeli çöz" gerektiğinde çıkar.
  return (
    <div className="asama-basligi">
      <h2 tabIndex={-1} className="ekran-okuyucu">{ad}</h2>
      {adimlar.length > 0 && <span className="ekran-okuyucu">{eksik ? `${eksik.id === 'anlatim' ? 'Anlatım' : eksik.ad}: ${eksik.neden || durum}` : 'Aşama tamamlandı'}</span>}
      {eksik && onEngeliAc && (
        <div className="row">
          <span className="muted">{eksik.ad}: {eksik.neden || durum}</span>
          <button className="btn small" type="button" onClick={onEngeliAc}>Engeli çöz</button>
        </div>
      )}
    </div>
  );
}

export function AsamaGecisi({ onceki, sonraki, onOnceki, onSonraki, engel, mesgul, donus, onDon }: {
  onceki?: string;
  sonraki?: string;
  onOnceki?: () => void;
  onSonraki?: () => void;
  engel?: string;
  mesgul?: boolean;
  donus?: string;
  onDon?: () => void;
}) {
  return (
    <nav className="asama-gecisi" aria-label="Aşama geçişi">
      <div>{onceki && <button type="button" className="btn" disabled={mesgul} onClick={onOnceki}>← {onceki}</button>}</div>
      <div className="row">
        {donus && <button type="button" className="btn" disabled={mesgul} onClick={onDon}>Kaldığım adıma dön · {donus}</button>}
        {engel && <span className="muted">{engel}</span>}
        {sonraki && <button type="button" className="btn main" disabled={!!engel || mesgul} onClick={onSonraki}>{sonraki} →</button>}
      </div>
    </nav>
  );
}

export function CalismaMesaji({ hata, bildirim }: { hata?: string | null; bildirim?: string | null }) {
  return (
    <>
      {hata && <div className="uyari-kutu bad-kutu" role="alert">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu" role="status">{bildirim}</div>}
    </>
  );
}

export function CalismaSekmeleri<T extends string>({ ad, sekmeler, secili, onSec, yanIslem, kalici = [] }: {
  ad: string;
  sekmeler: ReadonlyArray<readonly [T, string, ReactNode]>;
  secili: T;
  onSec: (id: T) => void;
  yanIslem?: ReactNode;
  /** Birden çok sekmenin paylaştığı, sekme değişince sökülmeyen içerik (kaydedilmemiş taslak kaybolmasın). */
  kalici?: ReadonlyArray<readonly [ReadonlyArray<T>, ReactNode]>;
}) {
  const uid = useId();
  const kaliciNo = (id: T) => kalici.findIndex(([ids]) => ids.includes(id));
  const panelId = (id: T) => (kaliciNo(id) >= 0 ? `${uid}-kalici-${kaliciNo(id)}` : `${uid}-panel-${id}`);
  return (
    <div className="calisma-sekmeleri">
      <div className="panel-baslik">
        <div className="sekme-seridi" role="tablist" aria-label={ad} onKeyDown={onTablistKeyDown}>
          {sekmeler.map(([id, etiket], i) => (
            <button id={`${uid}-tab-${id}`} key={id} type="button" role="tab"
              aria-selected={secili === id} aria-controls={panelId(id)}
              tabIndex={rovingTabIndex(secili === id, true, i === 0)}
              className={`nav-sekme${secili === id ? ' aktif' : ''}`} onClick={() => onSec(id)}>
              {etiket}
            </button>
          ))}
        </div>
        {yanIslem}
      </div>
      {sekmeler.filter(([id]) => kaliciNo(id) < 0).map(([id, , icerik]) => (
        <div id={`${uid}-panel-${id}`} key={id} role="tabpanel" tabIndex={0}
          aria-labelledby={`${uid}-tab-${id}`} hidden={secili !== id}>
          {secili === id && icerik}
        </div>
      ))}
      {kalici.map(([ids, icerik], i) => (
        <div id={`${uid}-kalici-${i}`} key={`kalici-${ids.join('-')}`} role="tabpanel" tabIndex={0}
          aria-labelledby={`${uid}-tab-${ids.includes(secili) ? secili : ids[0]}`} hidden={!ids.includes(secili)}>
          {icerik}
        </div>
      ))}
    </div>
  );
}

