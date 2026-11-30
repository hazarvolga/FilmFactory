import { useState } from 'react';
import { apiFetch } from '../../api';
import { PROMOTE_ALL_BODY, buildPromoteBody, suggestionKey } from '../../lib/promote';
import type { Suggestion } from '../../lib/story';

interface PromoteResult { eklenen: unknown[]; atlanan: unknown[]; yazildi: boolean; yedek?: string }

interface Props {
  slug: string;
  suggestions: Suggestion[];
  notify: (msg: string) => void;
  onDone: () => void;
}

/** Senaryoda geçen ama süreklilikte olmayan öğeleri seçerek terfi ettirir. Boş seçim istek göndermez; "Hepsini" açıkça tumu=true yollar. */
export function PromoteSuggestions({ slug, suggestions, notify, onDone }: Props) {
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  if (suggestions.length === 0) return null;

  const toggle = (key: string) =>
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key); else next.add(key);
      return next;
    });

  const send = async (body: unknown, label: string) => {
    setBusy(true);
    try {
      const res = await apiFetch<PromoteResult>(`/api/projects/${slug}/story/promote-suggestions`, { method: 'POST', body: JSON.stringify(body) });
      notify(res.yazildi
        ? `${res.eklenen.length} öğe ${label} ve süreklilik dosyasına yazıldı${res.atlanan.length ? `, ${res.atlanan.length} atlandı` : ''}.`
        : 'Hiçbir öğe terfi etmedi.');
      setPicked(new Set());
      onDone();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Terfi başarısız');
    } finally {
      setBusy(false);
    }
  };

  const promoteSelected = () => {
    const body = buildPromoteBody(picked);
    if (!body) { notify('Önce terfi edilecek öğeleri seçin.'); return; }
    void send(body, 'terfi etti');
  };
  const promoteAll = () => {
    if (!window.confirm(`${suggestions.length} öğenin tamamı süreklilik dosyasına eklensin mi? (Yedek alınır.)`)) return;
    void send(PROMOTE_ALL_BODY, 'terfi etti');
  };

  return (
    <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }} aria-label="Toplu terfi">
      <span className="hint">Seçip toplu terfi:</span>
      {suggestions.map((s) => {
        const key = suggestionKey(s);
        return (
          <label key={`${s.tur}-${key}`} className={`ent ent-${s.tur}`} style={{ cursor: 'pointer' }}>
            <input type="checkbox" checked={picked.has(key)} disabled={busy} onChange={() => toggle(key)} aria-label={`${s.ad} seç`} /> {s.ad}
          </label>
        );
      })}
      <button type="button" className="btn btn-sm btn-primary" disabled={busy || picked.size === 0} onClick={promoteSelected}>
        Seçilileri terfi et ({picked.size})
      </button>
      <button type="button" className="btn btn-sm" disabled={busy} onClick={promoteAll}>Hepsini terfi et</button>
    </div>
  );
}
