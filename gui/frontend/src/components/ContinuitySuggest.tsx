import { useState } from 'react';
import { createPortal } from 'react-dom';
import { apiFetch, isBusyConflictError } from '../api';
import { InfoTip } from './InfoTip';

type Json = Record<string, unknown>;
type Group = 'characters' | 'locations' | 'objects' | 'time_of_day';

interface Link { shot: string; location: string; time: string; characters: string[] }
interface Oneri {
  characters: Record<string, string>;
  locations: Record<string, string>;
  objects?: Record<string, string>;
  time_of_day: Record<string, string>;
  capture_lock: string;
  grade_lock: string;
  donem?: string;
  gorsel_kurallar?: Record<string, string>;
  kacinilacaklar?: string;
  kacinilacaklar_en?: string;
  kurallar_tr?: Record<string, string>;
  plan_baglari: Link[];
}

const TEMPLATE_LOCK_MARKERS = [
  'single consistent photographic style',
  'natural filmic tones',
  'shot on a large-format digital cinema camera',
  'neutral natural color, soft contrast',
];

function isTemplateLock(val: string): boolean {
  const low = val.trim().toLowerCase();
  return !low || TEMPLATE_LOCK_MARKERS.some((m) => low.includes(m));
}

interface Props {
  slug: string;
  data: Json;
  onApply: (next: Json) => void;
  notify: (msg: string) => void;
  hasBrief: boolean;
  onGoBrief: () => void;
  onAcceptAll?: () => void;
  /** True (3 Süreklilik): yalnız karakter/mekân/nesne/saat önerir ve uygular; onaylı Ton ve stil kilitlerine dokunmaz. */
  yalnizKimlikler?: boolean;
  /** Sekme şeridinde canlı altın -> yeşil yükleme animasyonu için durum geri çağrısı. */
  onYukleme?: (durum: 'calisiyor' | 'tamam' | 'hata') => void;
  /** Verilirse öneri düğmesi bu yuvaya (sekme satırının en sağına) taşınır ve boştayken üst kart çizilmez. */
  dugmeHedef?: HTMLElement | null;
}

const GROUPS: Group[] = ['characters', 'locations', 'objects', 'time_of_day'];
const GROUP_LABEL: Record<Group, string> = { characters: 'Karakter', locations: 'Mekân', objects: 'Nesne', time_of_day: 'Günün saati' };
type LockKey = 'capture_lock' | 'grade_lock' | 'donem';
const LOCK_KEYS: LockKey[] = ['capture_lock', 'grade_lock', 'donem'];
const LOCK_LABEL: Record<LockKey, string> = { capture_lock: 'Kamera dili', grade_lock: 'Renk dili', donem: 'Dönem ve dünya' };

/** "Brief'ten oner": the local model proposes continuity from the brief and shots; the director accepts each item. */
export function ContinuitySuggest({ slug, data, onApply, notify, hasBrief, onGoBrief, onAcceptAll, yalnizKimlikler = false, onYukleme, dugmeHedef = null }: Props) {
  const [oneri, setOneri] = useState<Oneri | null>(null);
  const [uyarilar, setUyarilar] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [linking, setLinking] = useState(false);
  const groupOf = (g: Group) => (data[g] as Record<string, unknown>) || {};
  const empty = GROUPS.every((g) => !Object.keys(groupOf(g)).length);

  const ask = async () => {
    setBusyNotice(null);
    setHata(null);
    setBusy(true);
    onYukleme?.('calisiyor');
    try {
      const res = await apiFetch<{ oneri: Oneri; uyarilar: string[] }>(`/api/projects/${slug}/continuity/draft`, { method: 'POST' });
      setOneri(res.oneri);
      setUyarilar(res.uyarilar);
      onYukleme?.('tamam');
    } catch (err: unknown) {
      onYukleme?.('hata');
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        const mesaj = err instanceof Error ? err.message : 'Öneri hazırlanamadı';
        setHata(mesaj);
        notify(mesaj);
      }
    } finally {
      setBusy(false);
    }
  };

  const drop = (g: Group, id: string) => oneri && setOneri({ ...oneri, [g]: Object.fromEntries(Object.entries(oneri[g] || {}).filter(([k]) => k !== id)) });
  const accept = (g: Group, id: string) => {
    if (!oneri) return;
    const bag = oneri[g] || {};
    if (id in groupOf(g)) {
      notify(`${id} zaten var; mevcut tarif korundu.`);
    } else {
      onApply({ ...data, [g]: { ...groupOf(g), [id]: bag[id] } });
    }
    drop(g, id);
  };
  const acceptLock = (k: LockKey) => {
    if (!oneri) return;
    onApply({ ...data, [k]: oneri[k] ?? '' });
    setOneri({ ...oneri, [k]: '' });
  };
  const acceptAll = () => {
    if (!oneri) return;
    let next: Json = { ...data };
    for (const g of GROUPS) {
      next = { ...next, [g]: { ...(oneri[g] || {}), ...((next[g] as Json) || {}) } };
    }
    if (!yalnizKimlikler) {
      for (const k of ['capture_lock', 'grade_lock'] as const) {
        if (oneri[k] && isTemplateLock(String(next[k] || ''))) next = { ...next, [k]: oneri[k] };
      }
      if (oneri.donem && !String(next.donem || '').trim()) next = { ...next, donem: oneri.donem };
      if (oneri.gorsel_kurallar && Object.keys(oneri.gorsel_kurallar).length > 0) {
        next = { ...next, gorsel_kurallar: { ...((next.gorsel_kurallar as Json) || {}), ...oneri.gorsel_kurallar } };
      }
      if (oneri.kacinilacaklar && !String(next.kacinilacaklar || '').trim()) {
        next = { ...next, kacinilacaklar: oneri.kacinilacaklar };
      }
      if (oneri.kacinilacaklar_en && !String(next.kacinilacaklar_en || '').trim()) {
        next = { ...next, kacinilacaklar_en: oneri.kacinilacaklar_en };
      }
      if (oneri.kurallar_tr && Object.keys(oneri.kurallar_tr).length > 0) {
        next = { ...next, kurallar_tr: { ...oneri.kurallar_tr, ...((next.kurallar_tr as Json) || {}) } };
      }
    }
    onApply(next);
    setOneri({
      ...oneri,
      characters: {},
      locations: {},
      objects: {},
      time_of_day: {},
      capture_lock: '',
      grade_lock: '',
      donem: '',
      gorsel_kurallar: {},
      kacinilacaklar: '',
      kacinilacaklar_en: '',
      kurallar_tr: {},
    });
    notify('Öneriler forma eklendi; mevcut tarifler korundu. Türkçe karşılıklar ve önizlemeler hazırlanıyor.');
    onAcceptAll?.();
  };

  const link = async () => {
    if (!oneri) return;
    setBusyNotice(null);
    setLinking(true);
    try {
      const res = await apiFetch<{ updated: string[] }>(`/api/projects/${slug}/shots/links`, {
        method: 'PUT', body: JSON.stringify({ links: oneri.plan_baglari }),
      });
      notify(`${res.updated.length} plan mekân ve saat kimliklerine bağlandı.`);
      setOneri({ ...oneri, plan_baglari: [] });
    } catch (err: unknown) {
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? `${err.message} (önce "Sürekliliği kaydet" deyin)` : 'Planlar bağlanamadı');
      }
    } finally {
      setLinking(false);
    }
  };

  const pending = oneri ? GROUPS.flatMap((g) =>
    Object.entries(oneri[g] || {}).map(([id, tarif]) => ({ g, id, tarif }))) : [];
  const locks = oneri && !yalnizKimlikler ? LOCK_KEYS.filter((k) => oneri[k]) : [];

  const dugme = (
    <button type="button" className="btn btn-sm btn-primary" disabled={busy || !hasBrief} onClick={ask}>
      {busy ? 'Hazırlanıyor...' : oneri ? 'Yeniden öner' : yalnizKimlikler ? "Brief'ten kadro & mekân öner" : "Brief'ten görsel kilit öner"}
    </button>
  );
  const icerikVar = Boolean(
    (!oneri && !hasBrief) || busyNotice || hata || uyarilar.length > 0 || pending.length > 0 || locks.length > 0
    || (oneri && pending.length === 0 && locks.length === 0 && oneri.plan_baglari.length > 0),
  );
  if (dugmeHedef && !icerikVar) {
    return createPortal(dugme, dugmeHedef);
  }

  return (
    <>
    {dugmeHedef ? createPortal(dugme, dugmeHedef) : null}
    <section className={`panel suggest-panel ${empty && !oneri ? 'suggest-empty' : ''}`} aria-label="Brief'ten öneri">
      {!dugmeHedef && (
      <div className="panel-title">
        <span className="suggest-baslik">
          {empty && !oneri ? "Hızlı başlangıç: Brief'inizden öneri hazırlansın mı?" : "Brief'ten öneri"}
          <InfoTip label="Brief'ten öneri açıklaması" prose
            text="Yerel dil modeli brief'inizden (ve varsa anlatımınızdan) karakterleri, mekânları, günün saatlerini ve kamera kurallarını önerir. Her kartın tarifi senaryodaki sahnelerine göre kendi alanlarıyla (karakterde yaş, yüz, kıyafet; mekânda mimari, malzeme, ölçek) zenginleştirilir; bu yüzden kart başına 6-10 saniye, toplamda birkaç dakika sürebilir. Hiçbir şey kendiliğinden kaydedilmez; her öneriyi siz kabul edersiniz." />
        </span>
        {dugme}
      </div>
      )}
      {!oneri && !hasBrief && (
        <p className="hint">Önce <button className="link-btn" onClick={onGoBrief}>Brief'i doldurun</button>.</p>
      )}
      {busyNotice && (
        <div className="banner-warn" role="status" style={{ marginTop: 8, marginBottom: 8 }}>
          <span>{busyNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBusyNotice(null)}>
            Kapat
          </button>
        </div>
      )}
      {hata && (
        <div className="banner-warn" role="alert" style={{ marginTop: 8, marginBottom: 8 }}>
          <span>Öneri hazırlanamadı: {hata}</span>
          <button type="button" className="btn btn-sm" disabled={busy} onClick={ask}>Yeniden dene</button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setHata(null)}>Kapat</button>
        </div>
      )}
      {uyarilar.length > 0 && <p className="hint warn-text">{uyarilar.join(' · ')}</p>}
      {(pending.length > 0 || locks.length > 0) && (
        <>
          <ul className="suggest-list">
            {pending.map(({ g, id, tarif }) => (
              <li key={`${g}-${id}`}>
                <span className="source-tag model">{GROUP_LABEL[g]}</span>
                <span className="mono">{id}</span>
                <span className="suggest-text">{tarif}</span>
                <button className="btn btn-sm" onClick={() => accept(g, id)}>Kabul</button>
                <button className="btn btn-sm btn-ghost" onClick={() => drop(g, id)}>Sil</button>
              </li>
            ))}
            {locks.map((k) => (
              <li key={k}>
                <span className="source-tag model">{LOCK_LABEL[k]}</span>
                <span />
                <span className="suggest-text">{oneri![k]}</span>
                <button className="btn btn-sm" onClick={() => acceptLock(k)}>Kullan</button>
                <button className="btn btn-sm btn-ghost" onClick={() => setOneri({ ...oneri!, [k]: '' })}>Sil</button>
              </li>
            ))}
          </ul>
          <div className="actions-row"><button className="btn btn-sm btn-primary" onClick={acceptAll}>Tümünü kabul et</button></div>
        </>
      )}
      {oneri && pending.length === 0 && locks.length === 0 && oneri.plan_baglari.length > 0 && (
        <div className="suggest-links">
          <p className="hint">Kaydettikten sonra planları bu kimliklere bağlayın; keyframe istemleri tarifleri doğrudan kullanır:</p>
          <ul className="plain-list">
            {oneri.plan_baglari.map((b) => (
              <li key={b.shot} className="mono">{b.shot}: {[b.location, b.time, ...b.characters].filter(Boolean).join(', ') || '-'}</li>
            ))}
          </ul>
          <button className="btn btn-sm" disabled={linking} onClick={link}>{linking ? 'Bağlanıyor...' : 'Planlara bağla'}</button>
        </div>
      )}
    </section>
    </>
  );
}
