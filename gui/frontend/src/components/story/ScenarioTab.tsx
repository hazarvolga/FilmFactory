import { useEffect, useMemo, useState } from 'react';
import { apiFetch } from '../../api';
import { DURUM_ETIKET, durumClass, type Scene, type Story, type Suggestion } from '../../lib/story';
import { AutoText } from '../AutoText';
import { HazirlikOzeti, PlanCipleri, usePlanHazirlik } from './PlanHazirlik';
import { SahneZenginlestir } from './SahneZenginlestir';

interface Props {
  slug: string;
  story: Story;
  apply: (s: Story) => void;
  notify: (msg: string) => void;
  onAddEntity: (s: Suggestion) => void | Promise<void>;
  /** Akış tek sayfa içinde gömülü: onay arayüzü sayfanın OnayKutusu'dur, burada gösterilmez. */
  gomulu?: boolean;
}

const TURLER: [keyof Scene, string][] = [['mekan', 'mekan'], ['saat', 'saat'], ['karakterler', 'karakter'], ['nesneler', 'nesne']];

/** Screenplay as scene cards: linked entities as chips, the sound notes, a Turkish note to rewrite one scene. */
export function ScenarioTab({ slug, story, apply, notify, onAddEntity, gomulu = false }: Props) {
  const [scenes, setScenes] = useState<Scene[]>(story.sahneler);
  const hazirlik = usePlanHazirlik(slug, `${story.senaryo.zaman}|${story.senaryo.sahne}`);
  const planHaritasi = useMemo(() => new Map((hazirlik?.planlar ?? []).map((p) => [p.id, p])), [hazirlik]);
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [rewrite, setRewrite] = useState<number | null>(null);
  const [approveNote, setApproveNote] = useState('');
  const [preview, setPreview] = useState<{ sahne: number } | null>(null);
  const base = `/api/projects/${slug}/story`;
  useEffect(() => { setScenes(story.sahneler); }, [story.sahneler]);

  const dirty = JSON.stringify(scenes) !== JSON.stringify(story.sahneler);
  const d = story.senaryo.durum;
  // Sunucu doğrudan yolu "atlandi (<tur>)" olarak bildirir (hikaye.py durum_hesapla); onay aranmaz.
  const sinDurum: string = story.sinopsis.durum;
  const sinOk = sinDurum === 'onayli' || sinDurum.startsWith('atlandi');
  const run = async (key: string, fn: () => Promise<Story>, ok: string) => {
    setBusy(key);
    try { apply(await fn()); notify(ok); } catch (err: unknown) { notify(err instanceof Error ? err.message : 'İşlem başarısız'); } finally { setBusy(null); }
  };
  const post = (path: string, body: unknown) => apiFetch<Story>(`${base}${path}`, { method: 'POST', body: JSON.stringify(body) });

  const patch = (i: number, p: Partial<Scene>) => setScenes(scenes.map((s, j) => (j === i ? { ...s, ...p } : s)));
  const move = (i: number, by: number) => {
    const j = i + by;
    if (j < 0 || j >= scenes.length) return;
    const c = [...scenes];
    [c[i], c[j]] = [c[j], c[i]];
    setScenes(c.map((s, k) => ({ ...s, no: k + 1 })));
  };

  const dryImport = async () => {
    setBusy('import');
    try {
      const r = await apiFetch<{ sahne: number }>(`${base}/ice-aktar`, { method: 'POST', body: JSON.stringify({}) });
      setPreview({ sahne: r.sahne });
    } catch (err: unknown) { notify(err instanceof Error ? err.message : 'İçe aktarılamadı'); } finally { setBusy(null); }
  };

  if (!scenes.length) {
    return (
      <div className="empty-state col">
        <span className="hint">
          Henüz senaryo yok. Onaylı sinopsisten sahne listesi yazılır; her sahne yalnız kayıtlı karakter, mekân, saat ve nesnelerle bağlanır.
          Planları zaten olan bir filmse mevcut planlardan sahne kurabilirsiniz.
        </span>
        {!sinOk && <span className="hint warn-text">Önce Sinopsis sekmesinde sinopsisi onaylayın.</span>}
        <div className="actions-row">
          <button className="btn btn-primary btn-sm" disabled={!sinOk || !!busy}
            onClick={() => run('liste', () => post('/sahneler', {}), 'Sahne listesi yazıldı. Gözden geçirip ayrıntıları yazdırın.')}>
            {busy === 'liste' ? 'Yazılıyor...' : 'Sahne listesini yaz'}
          </button>
          <button className="btn btn-sm" disabled={!!busy} onClick={dryImport}>Mevcut plandan içe aktar</button>
        </div>
        {preview && (
          <div className="banner-safe">
            <span>{preview.sahne} plandan {preview.sahne} sahne kurulabilir (anlatımdaki pik satırlarından Türkçe başlık alınır). Yazılsın mı?</span>
            <button className="btn btn-sm btn-primary" disabled={!!busy}
              onClick={() => run('import', () => apiFetch<Story>(`${base}/ice-aktar`, { method: 'POST', body: JSON.stringify({ yaz: true }) }), 'Sahneler içe aktarıldı.')}>Yaz</button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="scenario">
      <div className="scenario-head">
        <span className={`cast-chip ${durumClass(d)}`}>{DURUM_ETIKET[d]}</span>
        <span className="hint">{story.senaryo.detayli}/{story.senaryo.sahne} sahne metni yazılı{story.senaryo.kaynak === 'shotlist' ? ' · içe aktarıldı' : ''}</span>
        <span className="actions-row" style={{ marginLeft: 'auto' }}>
          {story.senaryo.detayli < story.senaryo.sahne && (
            <button className="btn btn-primary btn-sm" disabled={!!busy || !sinOk}
              onClick={() => run('detay', () => post('/senaryo', {}), 'Sahne ayrıntıları yazıldı.')}>{busy === 'detay' ? 'Yazılıyor...' : 'Ayrıntıları yaz'}</button>
          )}
          <button className="btn btn-sm" disabled={!dirty || !!busy}
            onClick={() => run('kaydet', () => apiFetch<Story>(`${base}/senaryo`, { method: 'PUT', body: JSON.stringify({ sahneler: scenes }) }), 'Senaryo taslak olarak kaydedildi.')}>Kaydet</button>
        </span>
      </div>
      {scenes.some((x) => x.zenginlestirildi === false) && (
        <SahneZenginlestir slug={slug} kirli={dirty} notify={notify} onYazildi={(s) => apply(s)} />
      )}
      {hazirlik && <HazirlikOzeti h={hazirlik} />}
      {d === 'bayat' && <div className="banner-warn"><span>Sinopsis değişti, senaryo bayat. Sahneleri gözden geçirip "Kaydet" deyin ya da yeniden yazın.</span></div>}
      {story.senaryo.detayli < story.senaryo.sahne && (
        <p className="hint">Senaryoyu onaylamak için önce &apos;Ayrıntıları yaz&apos;ı çalıştırın.</p>
      )}
      {busy === 'detay' && <p className="hint working-line">Sahneler tek tek yazılıyor… sahne başına birkaç saniye.</p>}

      <div className="scene-list">
        {scenes.map((s, i) => (
          <article key={s.id} className={`scene-card ${s.detay ? '' : 'pending'}`}>
            <div className="scene-top">
              <span className="scene-no">{s.no}</span>
              <input className="input-field scene-title" value={s.baslik} aria-label={`Sahne ${s.no} başlığı`} onChange={(e) => patch(i, { baslik: e.target.value })} />
              <span className="actions-row">
                <button className="btn btn-ghost btn-sm" aria-label="Yukarı" disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
                <button className="btn btn-ghost btn-sm" aria-label="Aşağı" disabled={i === scenes.length - 1} onClick={() => move(i, 1)}>↓</button>
                <button className="btn btn-ghost btn-sm" aria-label="Sahneyi sil" onClick={() => setScenes(scenes.filter((_, j) => j !== i).map((x, k) => ({ ...x, no: k + 1 })))}>Sil</button>
              </span>
            </div>
            {(() => { const pl = planHaritasi.get((s.planlar || [])[0] || ''); return pl ? <PlanCipleri plan={pl} /> : null; })()}
            <div className="tag-row ent-row">
              {TURLER.flatMap(([k, tur]) => {
                const v = s[k] as string | string[] | undefined;
                return (Array.isArray(v) ? v : v ? [v] : []).map((x) => <span key={`${tur}-${x}`} className={`ent ent-${tur}`} title={tur}>{x.replace(/_/g, ' ')}</span>);
              })}
              {(s.yeni_oneriler || []).map((y) => (
                <button key={`${y.tur}-${y.ad}`} className="ent ent-yeni" title={`Kayıtlı değil (${y.tur}): ${y.neden || ''}`} onClick={() => onAddEntity(y)}>+ {y.ad}</button>
              ))}
            </div>
            {s.detay ? (
              <>
                <AutoText value={s.olay || ''} aria-label={`Sahne ${s.no} olayı`} onChange={(e) => patch(i, { olay: e.target.value })} />
                {(s.replik || []).length > 0 && (
                  <ul className="replik">{s.replik!.map((r, k) => <li key={k}><b>{r.kim}</b>: {r.soz}</li>)}</ul>
                )}
                <details className="ses-detay" open={Boolean(s.ses?.ortam || s.ses?.muzik || s.ses?.efekt)}>
                  <summary>{s.ses?.ortam || s.ses?.muzik || s.ses?.efekt ? 'Ses notu' : 'Ses notu ekle'}</summary>
                  <div className="ses-grid">
                    {(['ortam', 'muzik', 'efekt'] as const).map((k) => (
                      <label key={k}>
                        <span className="hint">{{ ortam: 'Ortam sesi', muzik: 'Müzik', efekt: 'Efekt' }[k]}</span>
                        <input className="input-field" value={s.ses?.[k] || ''} onChange={(e) => patch(i, { ses: { ortam: '', muzik: '', efekt: '', ...s.ses, [k]: e.target.value } })} />
                      </label>
                    ))}
                  </div>
                </details>
              </>
            ) : <p className="hint">{s.ozet || 'Ayrıntı henüz yazılmadı.'}</p>}
            {rewrite === s.no ? (
              <div className="approve-row">
                <AutoText value={note} placeholder="Türkçe not: örn. 'bu sahnede diyalog olmasın, fırtına daha erken başlasın'" aria-label="Yeniden yazma notu" onChange={(e) => setNote(e.target.value)} />
                <span className="actions-row">
                  <button className="btn btn-primary btn-sm" disabled={!!busy || !note.trim()}
                    onClick={() => run(`s${s.no}`, () => post('/senaryo', { sahne: s.no, not_: note }), `Sahne ${s.no} yeniden yazıldı.`).then(() => { setRewrite(null); setNote(''); })}>
                    {busy === `s${s.no}` ? 'Yazılıyor...' : 'Notla yeniden yaz'}
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => setRewrite(null)}>Vazgeç</button>
                </span>
              </div>
            ) : (
              <button className="link-btn scene-rewrite" disabled={!!busy || !sinOk || dirty} onClick={() => { setRewrite(s.no); setNote(''); }}>Notla yeniden yaz</button>
            )}
          </article>
        ))}
      </div>

      {!gomulu && d !== 'onayli' && d !== 'bayat' && !dirty && story.senaryo.detayli === story.senaryo.sahne && (
        <div className="approve-row">
          <AutoText value={approveNote} placeholder="Onay notu (kendi sözlerinizle): örn. 'akış ve sahneler doğru'" aria-label="Senaryo onay notu" onChange={(e) => setApproveNote(e.target.value)} />
          <button className="btn btn-primary btn-sm" disabled={!approveNote.trim() || !!busy}
            onClick={() => run('onay', () => post('/senaryo/approve', { not_: approveNote }), 'Senaryo onaylandı.').then(() => setApproveNote(''))}>Senaryoyu onayla</button>
        </div>
      )}
      {d === 'onayli' && story.senaryo.onay && <p className="hint">Onay notu: {story.senaryo.onay.not}</p>}
    </div>
  );
}
