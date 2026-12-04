import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useLightbox } from '../Lightbox';
import {
  enOf, lightboxItems, patchEntry, refOf, slugify, titleOf, trOf, uniqueId,
  type CastData, type CastGroup, type Json,
} from '../../lib/cast';
import type { ContinuitySuggestion } from '../../types';
import { AutoText } from '../AutoText';
import { CastCard } from './CastCard';
import { CastDrawer } from './CastDrawer';
import { useJobSubscriptions } from '../../hooks/useJob';

const GlbViewerModal = lazy(() => import('./GlbViewerModal'));

interface Props {
  slug: string;
  data: Json;
  emit: (next: Json) => void;
  notify: (msg: string) => void;
  onSave: () => Promise<boolean>;
  onReload: () => Promise<void>;
  /** Increases after "accept all" in the brief suggestions: fills Turkish text and starts previews. */
  autoToken: number;
  /** Which part of the cast is on screen; the gallery stays mounted so running previews are not interrupted. */
  tab: CastGroup;
  /** Karar Odası: kaydedilmemiş öneri kayıtları (`grup:id`), kartta "Taslaktan" rozeti. */
  taslakIdler?: ReadonlySet<string>;
  /** Karar Odası: kartta İngilizce tarif alanı. */
  enDuzenle?: boolean;
}

const GROUP_LABEL: Record<CastGroup, { title: string; add: string; kind: 'karakter' | 'mekan' | 'nesne' | 'saat'; ph: string; help: string }> = {
  characters: { title: 'Karakterler', add: '+ Karakter ekle', kind: 'karakter', ph: 'örnek: Yaşlı balıkçı',
    help: 'Filmde görünen kişi ve yaratıklar. Tarif her karede aynı kalır; önizleme üç görünümlü bir karttır.' },
  locations: { title: 'Mekânlar', add: '+ Mekân ekle', kind: 'mekan', ph: 'örnek: Mutfak penceresi',
    help: 'Filmin geçtiği yerler. Gerçek bir yerse kendi fotoğrafınızı ekleyin, üretim ona göre yapılır.' },
  objects: { title: 'Nesneler', add: '+ Nesne ekle', kind: 'nesne', ph: 'örnek: AMAT kalyonu',
    help: 'Tekrar eden büyük nesneler (gemi, araç, kritik eşya). Hangi planlarda göründüğünü seçin; kareler referansı kullanır.' },
  time_of_day: { title: 'Günün saatleri', add: '+ Saat ekle', kind: 'saat', ph: 'örnek: Yağmurlu sabah',
    help: 'Işığın ve havanın hâli. Önizleme, boş bir dekorun bu ışıkla çekilmiş hâlidir; aynı saatteki planlar aynı ışığı paylaşır.' },
};
const GROUPS: CastGroup[] = ['characters', 'locations', 'objects', 'time_of_day'];
const key = (g: string, id: string) => `${g}/${id}`;

export function CastGallery({ slug, data, emit, notify, onSave, onReload, autoToken, tab, taslakIdler, enDuzenle = false }: Props) {
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const lb = useLightbox();
  const [cast, setCast] = useState<CastData | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [locking, setLocking] = useState(false);
  const [glbBusyKey, setGlbBusyKey] = useState<string | null>(null);
  const [suggestingKey, setSuggestingKey] = useState<string | null>(null);
  const [suggestionsByKey, setSuggestionsByKey] = useState<Record<string, ContinuitySuggestion[]>>({});
  const [open, setOpen] = useState<{ group: CastGroup; id: string } | null>(null);
  const [glbInspect, setGlbInspect] = useState<{ title: string; glbRelPath: string } | null>(null);
  const [adding, setAdding] = useState<CastGroup | null>(null);
  const [draft, setDraft] = useState({ ad: '', tr: '' });
  const [queue, setQueue] = useState<{ done: number; total: number } | null>(null);
  const dataRef = useRef(data);
  const emitRef = useRef(emit);
  dataRef.current = data;
  emitRef.current = emit;
  const stop = useRef(false);
  const serial = useRef<Promise<unknown>>(Promise.resolve());
  const translated = useRef<Record<string, string>>({});
  const seeded = useRef(false);

  const grp = (g: string): Json => (dataRef.current[g] as Json) || {};
  const loadCast = useCallback(async () => {
    try {
      setCast(await apiFetch<CastData>(`/api/projects/${slug}/cast`));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kadro adayları okunamadı');
    }
  }, [slug, notify]);
  useEffect(() => { loadCast(); }, [loadCast]);

  // Entries that already have both texts count as translated, so only edits trigger a translation.
  useEffect(() => {
    if (seeded.current) return;
    seeded.current = true;
    for (const g of GROUPS) {
      for (const [id, v] of Object.entries(grp(g))) if (trOf(v) && enOf(v)) translated.current[key(g, id)] = trOf(v);
    }
  }, []);

  /** Backend calls share one GPU and one model slot: run them one after another. */
  const enqueue = <T,>(fn: () => Promise<T>): Promise<T> => {
    const next = serial.current.then(fn, fn);
    serial.current = next.catch(() => undefined);
    return next;
  };

  const setEntry = (g: string, id: string, patch: Parameters<typeof patchEntry>[1]) =>
    emitRef.current({ ...dataRef.current, [g]: { ...grp(g), [id]: patchEntry(grp(g)[id], patch) } });

  const kindOf = (g: string) => (g === 'characters' ? 'karakter' : g === 'locations' ? 'mekan' : g === 'objects' ? 'nesne' : 'saat');
  const post = async <T,>(path: string, body?: unknown): Promise<T> => {
    for (let i = 0; ; i += 1) {
      try {
        return await apiFetch<T>(`/api/projects/${slug}${path}`, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
      } catch (err: unknown) {
        // A shooting job (sd-cli) may hold the GPU for a moment: wait and retry a few times before giving up.
        if (i < 3 && err instanceof Error && err.message.includes('sd-cli')) {
          await new Promise((r) => setTimeout(r, 5000));
          continue;
        }
        throw err;
      }
    }
  };

  /** Turkish -> English description when the Turkish text changed. */
  const syncEnglish = async (g: string, id: string, text: string): Promise<void> => {
    if (!text.trim() || translated.current[key(g, id)] === text) return;
    try {
      const r = await enqueue(() => post<{ text: string }>('/cast/translate', { text, mode: 'tr2en', kind: kindOf(g) }));
      translated.current[key(g, id)] = text;
      setEntry(g, id, { en: r.text });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Çeviri yapılamadı');
    }
  };

  const fillTurkish = async () => {
    const todo = GROUPS.flatMap((g) =>
      Object.entries(grp(g)).filter(([, v]) => !trOf(v) && enOf(v)).map(([id, v]) => ({ g, id, en: enOf(v) })));
    for (const t of todo) {
      try {
        const r = await enqueue(() => post<{ text: string }>('/cast/translate', { text: t.en, mode: 'en2tr', kind: kindOf(t.g) }));
        translated.current[key(t.g, t.id)] = r.text;
        setEntry(t.g, t.id, { tr: r.text });
      } catch (err: unknown) {
        notify(err instanceof Error ? err.message : 'Türkçe karşılık üretilemedi');
        return;
      }
    }
    if (todo.length) notify(`${todo.length} kayıt için Türkçe karşılık hazırlandı. Kontrol edip kaydedin.`);
  };

  const previewOne = async (g: CastGroup, id: string): Promise<boolean> => {
    const v = grp(g)[id];
    if (!trOf(v).trim() && !enOf(v).trim()) { notify(`${id}: önce bir tarif yazın.`); return false; }
    setBusy(key(g, id));
    try {
      await syncEnglish(g, id, trOf(v));
      await onSave();
      const en = enOf(grp(g)[id]).trim();
      const govde = { tr: trOf(v), en, aday: 2, negatif: String(dataRef.current.kacinilacaklar_en || '') };
      // Faz E4: önce ön kontrol (çeviri + onay belirteci), sonra dönen `en` ve belirteçle üretim
      const dry = await enqueue(() => post<{ en: string; confirm_token: string }>(`/cast/${g}/${id}/preview`, { ...govde, dry_run: true }));
      const r = await enqueue(() => post<{ en: string }>(`/cast/${g}/${id}/preview`, {
        ...govde, en: dry.en, confirm_token: dry.confirm_token,
      }));
      if (r.en && r.en !== en) setEntry(g, id, { en: r.en });
      await loadCast();
      return true;
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Önizleme üretilemedi');
      return false;
    } finally {
      setBusy(null);
    }
  };

  const previewAll = async () => {
    const todo = GROUPS.flatMap((g) => Object.entries(grp(g)).map(([id, v]) => ({ g, id, v })))
      .filter(({ g, id, v }) => !refOf(v) && !(cast?.adaylar[g]?.[id]?.length) && (trOf(v) || enOf(v)));
    if (!todo.length) { notify('Önizlemesi eksik kayıt yok.'); return; }
    stop.current = false;
    setQueue({ done: 0, total: todo.length });
    for (let i = 0; i < todo.length; i += 1) {
      if (stop.current) break;
      if (!(await previewOne(todo[i].g, todo[i].id))) break;
      setQueue({ done: i + 1, total: todo.length });
    }
    setQueue(null);
  };

  const lastToken = useRef(autoToken);
  useEffect(() => {
    if (autoToken === lastToken.current) return;
    lastToken.current = autoToken;
    (async () => { await fillTurkish(); await previewAll(); })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoToken]);

  const revise = async (g: CastGroup, id: string, dosya: string, note: string) => {
    setBusy(key(g, id));
    try {
      const r = await enqueue(() => post<{ talimat: string }>(`/cast/${g}/${id}/revise`, { dosya, not_tr: note }));
      notify(`Revize isteği uygulandı: ${r.talimat}`);
      await loadCast();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Revize yapılamadı');
    } finally {
      setBusy(null);
    }
  };

  const fromPhoto = async (g: CastGroup, id: string, dosya: string) => {
    setBusy(key(g, id));
    try {
      await onSave();
      await enqueue(() => post(`/cast/${g}/${id}/from-photo`, { dosya }));
      await loadCast();
      notify('Fotoğraf referans alınarak yeni aday üretildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Fotoğraftan üretilemedi');
    } finally {
      setBusy(null);
    }
  };

  const lock = async (g: CastGroup, id: string, dosya: string) => {
    setLocking(true);
    try {
      if (!(await onSave())) return;
      const r = await post<{ uyari: string }>(`/cast/${g}/${id}/lock`, { dosya });
      await onReload();
      await loadCast();
      notify(`${id} kilitlendi.${r.uyari ? ` ${r.uyari.split('\n').slice(-1)[0]}` : ''}`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kilitlenemedi');
    } finally {
      setLocking(false);
    }
  };

  const unlock = async (g: CastGroup, id: string) => {
    setLocking(true);
    try {
      await post(`/cast/${g}/${id}/unlock`);
      await onReload();
      await loadCast();
      notify(`${id} kilidi açıldı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kilit açılamadı');
    } finally {
      setLocking(false);
    }
  };

  const remove = (g: CastGroup, id: string) => {
    const rest = Object.fromEntries(Object.entries(grp(g)).filter(([k]) => k !== id));
    emit({ ...data, [g]: rest });
    setOpen(null);
  };

  const addEntry = async (g: CastGroup) => {
    const id = uniqueId(slugify(draft.ad), Object.keys(grp(g)));
    emit({ ...data, [g]: { ...grp(g), [id]: { tr: draft.tr.trim() || draft.ad.trim() } } });
    setAdding(null);
    const text = draft.tr.trim() || draft.ad.trim();
    setDraft({ ad: '', tr: '' });
    await syncEnglish(g, id, text);
  };

  const suggestOne = async (g: CastGroup, id: string) => {
    const k = key(g, id);
    const v = grp(g)[id];
    setSuggestingKey(k);
    try {
      const res = await apiFetch<{ ok: boolean; suggestions: ContinuitySuggestion[] }>(
        `/api/projects/${slug}/continuity/suggest`,
        {
          method: 'POST',
          body: JSON.stringify({
            group: g,
            item_id: id,
            current_text: trOf(v) || enOf(v) || id,
          }),
        },
      );
      const list = Array.isArray(res.suggestions) ? res.suggestions : [];
      if (list.length === 0) {
        notify('AI öneri döndürmedi.');
      } else {
        setSuggestionsByKey((prev) => ({ ...prev, [k]: list }));
      }
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'AI önerisi alınamadı');
    } finally {
      setSuggestingKey((cur) => (cur === k ? null : cur));
    }
  };

  const applySuggestion = (g: CastGroup, id: string, s: ContinuitySuggestion) => {
    const k = key(g, id);
    translated.current[k] = s.desc_tr;
    setEntry(g, id, { tr: s.desc_tr, en: s.desc_en });
    setSuggestionsByKey((prev) => {
      const next = { ...prev };
      delete next[k];
      return next;
    });
    notify(`${id}: "${s.title_tr}" önerisi uygulandı.`);
  };

  const updateLocationSourceObject = async (id: string, kaynakNesne: string, bolge: string) => {
    try {
      await apiFetch(`/api/projects/${slug}/cast/locations/${encodeURIComponent(id)}/source-object`, {
        method: 'PUT',
        body: JSON.stringify({ kaynak_nesne: kaynakNesne, bolge }),
      });
      await loadCast();
      await onReload();
      notify(kaynakNesne ? `${id} → ${kaynakNesne} (${bolge || 'varsayılan'}) 3B kaynağına bağlandı.` : `${id}: kaynak nesne bağlantısı kaldırıldı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kaynak nesne bağlanamadı');
    }
  };

  const generateAssetGlb = async (group: CastGroup, id: string) => {
    const k = key(group, id);
    const v = grp(group)[id];
    const lockedRef = refOf(v);
    const imageRel = lockedRef || undefined;
    setGlbBusyKey(k);
    try {
      if (trOf(v).trim() && !enOf(v).trim()) {
        await syncEnglish(group, id, trOf(v));
      }
      await onSave();
      const res = await apiFetch<{ ok: boolean; job_id: string; stream_url: string }>(
        `/api/projects/${slug}/cast/object-glb`,
        {
          method: 'POST',
          body: JSON.stringify({ name: id, group, image_rel_path: imageRel }),
        },
      );
      notify(
        imageRel
          ? `${id} için kilitli 2D referanstan 3D .glb üretimi başlatıldı...`
          : `${id} için temiz 1:1 stüdyo kaynağı + 3D .glb üretimi başlatıldı...`,
      );
      isAbone(res.job_id, (ev) => {
        if (ev.type === 'done' || ev.type === 'error') {
          setGlbBusyKey((cur) => (cur === k ? null : cur));
          void loadCast();
          void onReload();
          if (ev.type === 'error' || (ev.exit_code != null && ev.exit_code !== 0)) {
            notify(ev.line || `${id} 3D .glb üretimi hata ile sonlandı.`);
          } else {
            notify(`${id} 3D .glb işi tamamlandı.`);
          }
        }
      });
    } catch (err: unknown) {
      setGlbBusyKey((cur) => (cur === k ? null : cur));
      notify(err instanceof Error ? err.message : '3D .glb başlatılamadı');
    }
  };

  const all = GROUPS.flatMap((g) => Object.entries(grp(g)).map(([id, v]) => ({ g, id, v })));
  const locked = all.filter((x) => refOf(x.v)).length;
  const withPrev = all.filter((x) => !refOf(x.v) && (cast?.adaylar[x.g]?.[x.id]?.length || 0) > 0).length;
  const missingTr = all.filter((x) => !trOf(x.v) && enOf(x.v)).length;
  const missingPrev = all.filter((x) => !refOf(x.v) && !(cast?.adaylar[x.g]?.[x.id]?.length)).length;

  const blenderIslemi = async (group: CastGroup, id: string, islem: 'blender-ac' | 'blender-al') => {
    const k = key(group, id);
    setGlbBusyKey(k);
    try {
      const res = await apiFetch<{ mesaj?: string; glb?: string }>(
        `/api/projects/${encodeURIComponent(slug)}/cast/${group}/${encodeURIComponent(id)}/${islem}`,
        { method: 'POST' },
      );
      notify(res.mesaj || (islem === 'blender-al' ? `${id}: Blender çıkışı karta kilitlendi.` : `${id}: Blender açıldı.`));
      if (islem === 'blender-al') await Promise.all([loadCast(), onReload()]);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Blender işlemi başarısız');
    } finally {
      setGlbBusyKey((cur) => (cur === k ? null : cur));
    }
  };

  const uploadAssetGlb = async (group: CastGroup, id: string, file: File) => {
    const k = key(group, id);
    setGlbBusyKey(k);
    try {
      const res = await fetch(
        `/api/projects/${encodeURIComponent(slug)}/cast/upload-glb?group=${encodeURIComponent(group)}&name=${encodeURIComponent(id)}`,
        { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file },
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `GLB yükleme hatası (${res.status})`);
      }
      notify(`${id} için 3D .glb modeli yüklendi (3B Sahne motorunda hazır).`);
      await Promise.all([loadCast(), onReload()]);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'GLB yüklenemedi');
    } finally {
      setGlbBusyKey((cur) => (cur === k ? null : cur));
    }
  };

  return (
    <>
      {lb.node}
      <section className="panel cast-summary">
        <div className="cast-stats">
          <div><b>{GROUPS.reduce((n, g) => n + Object.keys(grp(g)).length, 0)}</b><span>kayıt</span></div>
          <div><b>{locked}</b><span>kilitli</span></div>
          <div><b>{withPrev}</b><span>seçim bekliyor</span></div>
          <div><b>{missingPrev}</b><span>önizlemesiz</span></div>
        </div>
        <div className="cast-progress" role="progressbar" aria-valuenow={locked} aria-valuemax={all.length}>
          <span style={{ width: `${all.length ? (locked / all.length) * 100 : 0}%` }} />
        </div>
        <div className="actions-row">
          {queue ? (
            <>
              <span className="hint">Önizleme üretiliyor: {queue.done}/{queue.total}</span>
              <button className="btn btn-sm" onClick={() => { stop.current = true; }}>Durdur</button>
            </>
          ) : (
            <button className="btn btn-primary" disabled={!!busy || missingPrev === 0} onClick={previewAll}>
              Tüm önizlemeleri üret ({missingPrev})
            </button>
          )}
          {missingTr > 0 && !queue && (
            <button className="btn btn-sm" disabled={!!busy} onClick={fillTurkish}>Türkçe karşılıkları üret ({missingTr})</button>
          )}
        </div>
      </section>

      {GROUPS.filter((g) => g === tab).map((g) => {
        const entries = Object.entries(grp(g));
        const meta = GROUP_LABEL[g];
        return (
          <section key={g} className="panel">
            <div className="panel-title">
              <span>{meta.title} ({entries.length})</span>
              <button className="btn btn-sm" onClick={() => setAdding(adding === g ? null : g)}>{meta.add}</button>
            </div>
            {adding === g && (
              <div className="add-form">
                <input className="input-field" placeholder={meta.ph} value={draft.ad} aria-label="Ad"
                  onChange={(e) => setDraft({ ...draft, ad: e.target.value })} />
                <AutoText value={draft.tr} placeholder="Türkçe tarif (boş bırakırsanız ad kullanılır)" aria-label="Türkçe tarif"
                  onChange={(e) => setDraft({ ...draft, tr: e.target.value })} />
                <button className="btn btn-primary btn-sm" disabled={!draft.ad.trim()} onClick={() => addEntry(g)}>Ekle</button>
              </div>
            )}
            <p className="hint">{meta.help}</p>
            {entries.length === 0 && adding !== g && (
              <p className="hint">Henüz yok. Yukarıdaki "Brief'ten öner" ile doldurabilir ya da "{meta.add}" diyebilirsiniz.</p>
            )}
            <div className="cast-grid">
              {entries.map(([id, v]) => {
                const objMeta = g === 'objects' ? cast?.objects?.find((o) => o.id === id) : undefined;
                const charMeta = g === 'characters' ? cast?.characters?.find((c) => c.id === id) : undefined;
                const locMeta = g === 'locations' ? cast?.locations?.find((l) => l.id === id) : undefined;
                const k = key(g, id);
                const canGlb = g === 'objects' || g === 'characters' || g === 'locations';
                const glbRel = objMeta?.glb_rel_path || charMeta?.glb_rel_path || locMeta?.glb_rel_path || null;
                const cutoutUrl = objMeta?.cutout_url || charMeta?.cutout_url || locMeta?.cutout_url || null;
                const hasBlenderExport = Boolean(
                  objMeta?.blender_cikis_var || charMeta?.blender_cikis_var || locMeta?.blender_cikis_var,
                );
                const cardCandidates = cast?.adaylar[g]?.[id] || [];
                const openLightbox = (focusCutout = false) => {
                  const items = lightboxItems(slug, refOf(v), cardCandidates, cutoutUrl);
                  const idx = focusCutout && cutoutUrl ? Math.max(0, items.length - 1) : 0;
                  lb.open(items, idx, titleOf(id, v));
                };
                return (
                  <CastCard
                    key={id}
                    slug={slug}
                    id={id}
                    value={v}
                    candidates={cardCandidates}
                    kritik={objMeta?.kritik}
                    tur={g === 'objects' ? objMeta?.tur : charMeta?.tur}
                    isObject={g === 'objects'}
                    sourceObjectOptions={g === 'locations' ? (cast?.objects || []).map((o) => o.id) : undefined}
                    kaynakNesne={locMeta?.kaynak_nesne}
                    bolge={locMeta?.bolge}
                    onSourceObjectChange={g === 'locations' ? (kn, b) => void updateLocationSourceObject(id, kn, b) : undefined}
                    glbRelPath={glbRel}
                    glbPreviews={objMeta?.glb_previews?.length ? objMeta.glb_previews : (charMeta?.glb_previews?.length ? charMeta.glb_previews : locMeta?.glb_previews)}
                    cutoutUrl={cutoutUrl}
                    glbWorking={glbBusyKey === k}
                    onGenerateGlb={canGlb ? () => generateAssetGlb(g, id) : undefined}
                    onUploadGlb={canGlb ? (file) => uploadAssetGlb(g, id, file) : undefined}
                    onZoom={() => openLightbox(false)}
                    onInspectGlb={glbRel ? () => setGlbInspect({ title: titleOf(id, v), glbRelPath: glbRel }) : undefined}
                    onInspectCutout={cutoutUrl ? () => openLightbox(true) : undefined}
                    onOpenBlender={canGlb && glbRel ? () => blenderIslemi(g, id, 'blender-ac') : undefined}
                    onTakeBlender={canGlb && glbRel && hasBlenderExport ? () => blenderIslemi(g, id, 'blender-al') : undefined}
                    suggesting={suggestingKey === k}
                    suggestions={suggestionsByKey[k]}
                    onSuggest={() => suggestOne(g, id)}
                    onApplySuggestion={(s) => applySuggestion(g, id, s)}
                    onDismissSuggestions={() =>
                      setSuggestionsByKey((prev) => {
                        const next = { ...prev };
                        delete next[k];
                        return next;
                      })
                    }
                    busy={busy}
                    working={busy === k}
                    onTr={(t) => setEntry(g, id, { tr: t })}
                    onTrBlur={(t) => syncEnglish(g, id, t)}
                    taslak={taslakIdler?.has(`${g}:${id}`)}
                    onEn={enDuzenle ? (t) => { translated.current[k] = trOf(v); setEntry(g, id, { en: t }); } : undefined}
                    onOpen={() => setOpen({ group: g, id })}
                    onPreview={() => previewOne(g, id)}
                    onDelete={() => remove(g, id)}
                  />
                );
              })}
            </div>
          </section>
        );
      })}

      {open && (
        <CastDrawer slug={slug} group={open.group} id={open.id} notify={notify} onChanged={loadCast}
          onRealismChanged={loadCast} onBeforeRealism={onSave}
          onApplyDescription={(en) => {
            translated.current[key(open.group, open.id)] = trOf(grp(open.group)[open.id]);   // Türkçe metin aynıysa İngilizce yeniden çevrilip ezilmesin
            setEntry(open.group, open.id, { en });
          }}
          onFromPhoto={(d) => fromPhoto(open.group, open.id, d)} value={grp(open.group)[open.id]} busy={busy} locking={locking}
          karakter={open.group === 'characters' ? (() => { const k = cast?.characters?.find((c) => c.id === open.id); return k ? { tur: k.tur, acik: k.tur_acik } : undefined; })() : undefined}
          sourceObjectOptions={open.group === 'locations' ? (cast?.objects || []).map((o) => o.id) : undefined}
          kaynakNesne={open.group === 'locations' ? cast?.locations?.find((l) => l.id === open.id)?.kaynak_nesne : undefined}
          bolge={open.group === 'locations' ? cast?.locations?.find((l) => l.id === open.id)?.bolge : undefined}
          onSourceObjectChange={open.group === 'locations' ? (kn, b) => void updateLocationSourceObject(open.id, kn, b) : undefined}
          candidates={cast?.adaylar[open.group]?.[open.id] || []} onClose={() => setOpen(null)}
          onPreview={() => previewOne(open.group, open.id)}
          onRevise={(d, n) => revise(open.group, open.id, d, n)}
          onLock={(d) => lock(open.group, open.id, d)} onUnlock={() => unlock(open.group, open.id)}
          onDelete={() => remove(open.group, open.id)}
          onTr={(t) => setEntry(open.group, open.id, { tr: t })} onTrBlur={(t) => syncEnglish(open.group, open.id, t)} />
      )}

      {glbInspect && (
        <Suspense fallback={<div className="muted" role="status">3B gorunum yukleniyor...</div>}>
          <GlbViewerModal
            slug={slug}
            title={glbInspect.title}
            glbRelPath={glbInspect.glbRelPath}
            onClose={() => setGlbInspect(null)}
          />
        </Suspense>
      )}
    </>
  );
}

