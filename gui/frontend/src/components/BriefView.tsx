import { useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch } from '../api';
import { FIELDS, parseBrief, serializeBrief } from '../lib/brief';
import { BriefForm } from './BriefForm';
import { ContinuityForm } from './ContinuityForm';
import { ModelsCard } from './ModelsCard';
import { StoryPanel } from './StoryPanel';
import { slugify, uniqueId } from '../lib/cast';
import type { Suggestion } from '../lib/story';

interface Props {
  slug: string;
  mode: 'brief' | 'mimari';
  refreshTick?: number;
  onMode: (mode: 'brief' | 'mimari') => void;
  onSaved: () => void;
  notify: (msg: string) => void;
}

interface BriefPayload {
  brief_md: string;
  anlatim?: string;
  content_line_count: number;
  territory: string[];
  h3_lisans_kabul: boolean;
  brief_gate_error: string;
  h3_gate_error: string;
}

export function BriefView({ slug, mode, refreshTick = 0, onMode, onSaved, notify }: Props) {
  const [briefMd, setBriefMd] = useState('');
  const [territoryText, setTerritoryText] = useState('TR');
  const [h3Accepted, setH3Accepted] = useState(false);
  const [briefErr, setBriefErr] = useState('');
  const [h3Err, setH3Err] = useState('');
  const [continuityText, setContinuityText] = useState('{}');
  const [saving, setSaving] = useState(false);
  const [suggestCont, setSuggestCont] = useState(false);
  const [anlatim, setAnlatim] = useState('');
  const [storyToken, setStoryToken] = useState(0);
  const [saved, setSaved] = useState({ brief: '', territory: 'TR', h3: false, cont: '{}' });
  const dirtyRef = useRef({ brief: false, cont: false });
  const lastSlug = useRef(slug);
  dirtyRef.current = {
    brief: briefMd !== saved.brief || territoryText !== saved.territory || h3Accepted !== saved.h3,
    cont: continuityText !== saved.cont,
  };

  useEffect(() => {
    let cancelled = false;
    const slugChanged = lastSlug.current !== slug;
    lastSlug.current = slug;
    Promise.all([
      apiFetch<BriefPayload>(`/api/projects/${slug}/brief`),
      apiFetch<{ continuity: Record<string, unknown> }>(`/api/projects/${slug}/continuity`),
    ])
      .then(([b, c]) => {
        if (cancelled) return;
        const cont = JSON.stringify(c.continuity || {}, null, 2);
        const ter = (b.territory || ['TR']).join(', ');
        if (slugChanged || !dirtyRef.current.brief) {
          setBriefMd(b.brief_md);
          setTerritoryText(ter);
          setH3Accepted(b.h3_lisans_kabul);
          setAnlatim(b.anlatim || '');
        }
        setBriefErr(b.brief_gate_error);
        setH3Err(b.h3_gate_error);
        if (slugChanged || !dirtyRef.current.cont) {
          setContinuityText(cont);
        }
        setSaved((prev) => ({
          brief: slugChanged || !dirtyRef.current.brief ? b.brief_md : prev.brief,
          territory: slugChanged || !dirtyRef.current.brief ? ter : prev.territory,
          h3: slugChanged || !dirtyRef.current.brief ? b.h3_lisans_kabul : prev.h3,
          cont: slugChanged || !dirtyRef.current.cont ? cont : prev.cont,
        }));
      })
      .catch((err) => notify(String(err.message || err)));
    return () => {
      cancelled = true;
    };
  }, [slug, refreshTick, notify]);

  const handleSaveBrief = async () => {
    setSaving(true);
    try {
      const territory = territoryText
        .split(/[,;\s]+/)
        .map((x) => x.trim().toUpperCase())
        .filter(Boolean);
      const bolge = parseBrief(briefMd).find((r) => r.key === 'bolge');
      const md = bolge ? serializeBrief(briefMd, { [bolge.index]: territory.join(', ') }) : briefMd;
      setBriefMd(md);
      const res = await apiFetch<{ brief: BriefPayload }>(`/api/projects/${slug}/brief`, {
        method: 'PUT',
        body: JSON.stringify({
          brief_md: md,
          territory,
          h3_lisans_kabul: h3Accepted,
        }),
      });
      setBriefErr(res.brief.brief_gate_error);
      setH3Err(res.brief.h3_gate_error);
      setSaved((p) => ({ ...p, brief: md, territory: territory.join(', '), h3: h3Accepted }));
      notify('Brief kaydedildi (.bak yedeği alındı).');
      try {
        const c = JSON.parse(continuityText) as Record<string, Record<string, unknown> | undefined>;
        setSuggestCont(['characters', 'locations', 'time_of_day'].every((g) => !Object.keys(c[g] || {}).length));
      } catch {
        setSuggestCont(false);
      }
      onSaved();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kayit hatasi');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveContinuity = async (): Promise<boolean> => {
    setSaving(true);
    try {
      const parsed = JSON.parse(continuityText);
      await apiFetch(`/api/projects/${slug}/continuity`, {
        method: 'PUT',
        body: JSON.stringify({ continuity: parsed }),
      });
      setSaved((p) => ({ ...p, cont: continuityText }));
      notify('Görünüm ve süreklilik kilidi (continuity.json) güncellendi.');
      onSaved();
      return true;
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Gecersiz JSON veya kayit hatasi');
      return false;
    } finally {
      setSaving(false);
    }
  };

  /** Re-reads continuity.json from disk (after the server wrote a reference) and treats it as saved. */
  const reloadContinuity = async () => {
    const c = await apiFetch<{ continuity: Record<string, unknown> }>(`/api/projects/${slug}/continuity`);
    const cont = JSON.stringify(c.continuity || {}, null, 2);
    setContinuityText(cont);
    setSaved((p) => ({ ...p, cont }));
  };

  /** An entity the screenplay mentions: added to the continuity form (unsaved until "Sürekliliği kaydet"). */
  const addEntity = (s: Suggestion) => {
    const group = { karakter: 'characters', mekan: 'locations', saat: 'time_of_day', nesne: 'objects' }[s.tur];
    try {
      const c = JSON.parse(continuityText) as Record<string, Record<string, unknown> | undefined>;
      const cur = c[group] || {};
      const id = uniqueId(slugify(s.ad), Object.keys(cur));
      setContinuityText(JSON.stringify({ ...c, [group]: { ...cur, [id]: { tr: `${s.ad}${s.neden ? `: ${s.neden}` : ''}`.slice(0, 200) } } }, null, 2));
      notify(`${s.ad} süreklilik formuna eklendi. Görsel süreklilik sekmesinde tarifini yazıp kaydedin.`);
    } catch {
      notify('Süreklilik dosyası okunamadı; önce Görsel süreklilik sekmesini kontrol edin.');
    }
  };

  const briefDirty = briefMd !== saved.brief || territoryText !== saved.territory || h3Accepted !== saved.h3;
  const contDirty = continuityText !== saved.cont;

  const todo = useMemo(() => {
    const items: { text: string; target: string }[] = [];
    for (const r of parseBrief(briefMd)) {
      const m = FIELDS.find((f) => f.key === r.key);
      if (m?.required && r.key !== 'bolge' && !r.value.trim()) items.push({ text: `${r.label} alanını doldurun`, target: `brief-${r.index}` });
    }
    if (!territoryText.split(/[,;\s]+/).some(Boolean)) items.push({ text: 'Gösterim bölgesini yazın', target: 'brief-bolge' });
    if (!h3Accepted) items.push({ text: 'MiniMax H3 lisansını okuyup onaylayın', target: 'brief-h3' });
    return items;
  }, [briefMd, territoryText, h3Accepted]);

  const goTo = (id: string) => {
    const el = document.getElementById(id);
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    (el as HTMLElement | null)?.focus();
  };

  if (mode === 'mimari') {
    return (
      <div>
        <div className="view-header sticky-head">
          <div>
            <h1 className="view-title">Görsel süreklilik</h1>
            <p className="view-subtitle">
              Filmde hep aynı kalması gerekenler: kim, nerede, günün hangi saati ve nasıl bir kamera.
            </p>
          </div>
          <div className="actions-row">
            {contDirty && <span className="hint warn-text">Kaydedilmemiş değişiklik var</span>}
            <button className="btn btn-primary" onClick={() => { void handleSaveContinuity(); }} disabled={saving || !contDirty}>
              {saving ? 'Kaydediliyor...' : 'Sürekliliği kaydet'}
            </button>
          </div>
        </div>
        <ContinuityForm slug={slug} text={continuityText} onChange={setContinuityText} notify={notify}
          hasBrief={!!briefMd.trim()} onGoBrief={() => onMode('brief')} onSave={handleSaveContinuity} onReload={reloadContinuity} />
      </div>
    );
  }

  const license = (
    <section className="panel">
      <div className="panel-title"><span>3. Yayın ve lisans</span></div>
      <div className="license-grid">
        <div className="brief-field">
          <label htmlFor="brief-bolge">Gösterim bölgesi <span className="req" aria-label="zorunlu">*</span></label>
          <span className="hint">Film hangi ülkelerde gösterilecek? Ülke kodlarını virgülle yazın. AB, UK, KR ve ABD, MiniMax H3 lisansı gereği seçilemez.</span>
          <input id="brief-bolge" className="input-field mono" value={territoryText} aria-invalid={!territoryText.trim()}
            onChange={(e) => setTerritoryText(e.target.value)} placeholder="TR" />
        </div>
        <label className="check-card" htmlFor="brief-h3">
          <input id="brief-h3" type="checkbox" checked={h3Accepted} onChange={(e) => setH3Accepted(e.target.checked)} />
          <span>
            <b>MiniMax H3 Community License V.4</b> koşullarını okudum ve kabul ediyorum.
            <span className="hint"> Video çekimi bu onay olmadan başlamaz.</span>
          </span>
        </label>
      </div>
    </section>
  );

  return (
    <div>
      <div className="view-header sticky-head">
        <div>
          <h1 className="view-title">Filminizi tanımlayın</h1>
          <p className="view-subtitle">Önce filmi anlatın, sonra alanları kontrol edin, en sonda kaydedin.</p>
        </div>
        <div className="actions-row">
          {briefDirty && <span className="hint warn-text">Kaydedilmemiş değişiklik var</span>}
          <button className="btn btn-primary" onClick={handleSaveBrief} disabled={saving || !briefDirty}>
            {saving ? 'Kaydediliyor...' : "Brief'i kaydet"}
          </button>
        </div>
      </div>

      {suggestCont && (
        <div className="banner-safe">
          <span>Sırada görsel süreklilik var: brief'inizden karakter, mekân ve ışık önerisi hazırlanabilir.</span>
          <button className="btn btn-sm btn-primary" onClick={() => onMode('mimari')}>Görsel sürekliliğe geç</button>
        </div>
      )}

      {todo.length > 0 ? (
        <div className="banner-warn todo-list" role="status">
          <b>Çekime geçmek için {todo.length} adım kaldı:</b>
          <ul>
            {todo.map((t) => (
              <li key={t.target}><button className="link-btn" onClick={() => goTo(t.target)}>{t.text}</button></li>
            ))}
          </ul>
        </div>
      ) : briefDirty ? (
        <div className="banner-safe"><span>Her şey dolu. "Brief'i kaydet" dediğinizde çekim kapısı yeniden kontrol edilir.</span></div>
      ) : (briefErr || h3Err) ? (
        <div className="banner-warn"><span>Çekim kapısı kapalı: {briefErr || h3Err}</span></div>
      ) : (
        <div className="banner-safe"><span>Brief ve MiniMax H3 bölge kapısı açık. Çekim ve keyframe üretimi hazır.</span></div>
      )}

      <div className="brief-split">
      <div className="brief-flow">
        <BriefForm slug={slug} briefMd={briefMd} anlatim={anlatim} onChange={setBriefMd} onAnlatim={setAnlatim}
          notify={notify} onDrafted={() => setStoryToken((n) => n + 1)} afterRequired={<>{license}<ModelsCard notify={notify} /></>} />
        <details className="panel detail-only-block">
          <summary>Ham metin (00_brief/brief.md)</summary>
          <textarea className="input-field" rows={14} value={briefMd} onChange={(e) => setBriefMd(e.target.value)}
            aria-label="Brief ham metni" />
        </details>
      </div>
      <aside className="story-col"><StoryPanel slug={slug} anlatim={anlatim} refreshTick={refreshTick} notify={notify} trigger={storyToken} onAddEntity={addEntity} onGoContinuity={() => onMode('mimari')} onChanged={onSaved} /></aside>
      </div>
    </div>
  );
}
