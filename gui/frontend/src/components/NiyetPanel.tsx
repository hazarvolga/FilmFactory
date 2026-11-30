import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import type { IntentCard, IntentOverview, IntentShot } from '../types';
import { Select } from './ui/Select';

const PLAN_TURLERI = ['duragan', 'takip', 'yaklasma', 'acilis', 'darbe', 'zirve', 'kalabalik'];
const ALANLAR: { key: keyof IntentCard; label: string }[] = [
  { key: 'plan_turu', label: 'Plan turu' },
  { key: 'asil_an', label: 'Asil an' },
  { key: 'baslangic', label: 'Ilk kare' },
  { key: 'bitis', label: 'Son kare' },
  { key: 'ses_olayi', label: 'Ses' },
  { key: 'kesilemez', label: 'Kesilemez' },
];
const DURUM: Record<string, { text: string; cls: string }> = {
  yok: { text: 'Kart yok', cls: 'flag' },
  eksik: { text: 'Bir soru var', cls: 'flag' },
  onaysiz: { text: 'Onay bekliyor', cls: 'flag' },
  bayat: { text: 'Kart degisti · yeniden onay', cls: 'flag' },
  ok: { text: 'Onayli', cls: 'pass' },
};

interface Props {
  slug: string;
  shot: IntentShot;
  notify: (msg: string) => void;
  onChange: (overview: IntentOverview) => void;
  /** True while the panel holds typed text that has not been sent (closing would lose it). */
  onDirty?: (dirty: boolean) => void;
}

/** One shot's intent card: the director's sentence, what the model understood, the one question, approval. */
export function NiyetPanel({ slug, shot, notify, onChange, onDirty }: Props) {
  const [soz, setSoz] = useState('');
  const [answer, setAnswer] = useState('');
  const [note, setNote] = useState('');
  const [editing, setEditing] = useState<{ key: string; value: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const base = `/api/projects/${slug}`;
  const dirty = Boolean(soz.trim() || answer.trim() || note.trim() || editing);
  useEffect(() => {
    onDirty?.(dirty);
  }, [dirty, onDirty]);

  const call = async (label: string, url: string, init: RequestInit, done?: string) => {
    setBusy(label);
    try {
      const res = await apiFetch<IntentOverview | { intent: IntentOverview }>(url, init);
      onChange('intent' in res ? res.intent : res);
      if (done) notify(done);
      return true;
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Islem basarisiz');
      return false;
    } finally {
      setBusy(null);
    }
  };

  const write = async (yeniden: boolean) => {
    const ok = await call('yaz', `${base}/shots/${shot.id}/intent`,
      { method: 'POST', body: JSON.stringify({ soz, yeniden }) }, `${shot.id}: kart yazildi.`);
    if (ok) setSoz('');
  };
  const correctSentence = async () => {
    const ok = await call('duzelt', `${base}/shots/${shot.id}/intent/correct`,
      { method: 'POST', body: JSON.stringify({ soz: answer }) }, `${shot.id}: kart guncellendi.`);
    if (ok) setAnswer('');
  };
  const saveField = async () => {
    if (!editing) return;
    const ok = await call('alan', `${base}/shots/${shot.id}/intent/correct`,
      { method: 'POST', body: JSON.stringify({ alan: editing.key, deger: editing.value }) });
    if (ok) setEditing(null);
  };
  const approve = async () => {
    const ok = await call('onay', `${base}/approvals/niyet`,
      { method: 'POST', body: JSON.stringify({ shot_id: shot.id, note }) }, `${shot.id}: niyet onaylandi.`);
    if (ok) setNote('');
  };
  const revoke = () => call('geri', `${base}/approvals/niyet/${shot.id}`, { method: 'DELETE' }, `${shot.id}: onay geri alindi.`);

  const card = shot.card;
  const durum = DURUM[shot.state] || null;

  return (
    <section className="panel niyet-panel" aria-label={`${shot.id} plan niyeti`}>
      <div className="panel-title">
        <span>Plan niyeti</span>
        {durum && <span className={`gate-badge ${durum.cls}`}>{durum.text}</span>}
      </div>

      {!card || busy === 'yaz' ? (
        <div className="niyet-write">
          <label className="sidebar-label" htmlFor={`soz-${shot.id}`}>Bu plani kendi cumlenizle anlatin</label>
          <textarea id={`soz-${shot.id}`} className="input-field" rows={3} value={soz}
            onChange={(e) => setSoz(e.target.value)}
            placeholder="Ornek: Cekic kalkar ve civinin basina tek darbeyle iner; metal sesi duyulur." />
          <div className="actions-row">
            <button className="btn btn-primary" disabled={!soz.trim() || busy !== null} onClick={() => write(Boolean(card))}>
              {busy === 'yaz' ? 'Dil modeli okuyor...' : 'Karti yaz'}
            </button>
            <span className="hint">Yerel dil modeli (Gemma) kullanilir; bir plan yaklasik 2-10 sn.</span>
          </div>
        </div>
      ) : (
        <>
          <blockquote className="niyet-soz">"{card.soz}"</blockquote>
          <dl className="niyet-fields">
            {ALANLAR.map(({ key, label }) => {
              const value = card[key];
              const source = card.kaynak?.[key as string] || '';
              const shown = key === 'kesilemez' ? (value ? 'evet' : 'hayir') : String(value || '-');
              const isEditing = editing?.key === key;
              return (
                <div key={key} className="niyet-row">
                  <dt>{label}</dt>
                  <dd>
                    {isEditing ? (
                      <span className="niyet-edit">
                        {key === 'plan_turu' ? (
                          <Select className="input-field" value={editing.value}
                            onChange={(v) => setEditing({ key, value: v })}>
                            {PLAN_TURLERI.map((t) => <option key={t} value={t}>{t}</option>)}
                          </Select>
                        ) : key === 'kesilemez' ? (
                          <Select className="input-field" value={editing.value}
                            onChange={(v) => setEditing({ key, value: v })}>
                            <option value="evet">evet</option>
                            <option value="hayir">hayir</option>
                          </Select>
                        ) : (
                          <input className="input-field" value={editing.value} autoFocus
                            onChange={(e) => setEditing({ key, value: e.target.value })} />
                        )}
                        <button className="btn btn-sm btn-primary" disabled={busy !== null} onClick={saveField}>Kaydet</button>
                        <button className="btn btn-sm btn-ghost" onClick={() => setEditing(null)}>Vazgec</button>
                      </span>
                    ) : (
                      <button className="niyet-value" title="Duzeltmek icin tiklayin" aria-label={`${label}: ${shown} (duzelt)`}
                        onClick={() => setEditing({ key, value: key === 'kesilemez' ? (value ? 'evet' : 'hayir') : String(value || '') })}>
                        {shown}
                      </button>
                    )}
                    {source && <span className={`source-tag ${source}`}>{source === 'yonetmen' ? 'siz' : 'model'}</span>}
                  </dd>
                </div>
              );
            })}
          </dl>

          {shot.question && (
            <div className="banner-warn niyet-question">
              <strong>{shot.question}</strong>
              <div className="actions-row">
                <input className="input-field" style={{ flex: 1 }} value={answer}
                  onChange={(e) => setAnswer(e.target.value)} placeholder="Yanitiniz (kendi cumlenizle)"
                  aria-label="Sorunun yaniti" />
                <button className="btn btn-primary" disabled={!answer.trim() || busy !== null} onClick={correctSentence}>
                  {busy === 'duzelt' ? 'Okunuyor...' : 'Yanitla'}
                </button>
              </div>
            </div>
          )}

          {!shot.question && shot.state !== 'ok' && (
            <div className="actions-row niyet-approve">
              <input className="input-field" style={{ flex: 1 }} value={note}
                onChange={(e) => setNote(e.target.value)} placeholder="Onay notunuz (ornek: kart dogru, cekime gecsin)"
                aria-label="Niyet onay notu" />
              <button className="btn btn-primary" disabled={!note.trim() || busy !== null} onClick={approve}>Niyeti onayla</button>
            </div>
          )}
          {(shot.state === 'ok' || shot.state === 'bayat') && (
            <div className="actions-row">
              <button className="btn btn-sm btn-ghost" disabled={busy !== null} onClick={revoke}>Onayi geri al</button>
            </div>
          )}

          <details className="niyet-more">
            <summary>Bastan yeniden yaz</summary>
            <textarea className="input-field" rows={2} value={soz} onChange={(e) => setSoz(e.target.value)}
              placeholder="Yeni cumle; mevcut kartin yerine gecer" aria-label="Yeni plan cumlesi" />
            <button className="btn btn-sm" disabled={!soz.trim() || busy !== null} onClick={() => write(true)}>Yeniden yaz</button>
          </details>
        </>
      )}
    </section>
  );
}
