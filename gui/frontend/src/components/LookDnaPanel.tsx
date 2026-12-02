import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { applyProfil, DNA_FIELDS, GORSEL_PROFILLER, profilBul, readField, readProfilId, writeField, type Dna, type LookDnaState } from '../lib/lookDna';
import { OneriPenceresi, type OneriCakisma } from './OneriPenceresi';

interface Props { slug: string; notify: (msg: string) => void; aspectHint?: string }

/** Look DNA (01_bible/look_dna.json): düzenle, kaydet, yönetmen sözleriyle kilitle. Kilitliyken salt okunur. */
export function LookDnaPanel({ slug, notify, aspectHint }: Props) {
  const base = `/api/projects/${encodeURIComponent(slug)}/look-dna`;
  const [state, setState] = useState<LookDnaState | null>(null);
  const [draft, setDraft] = useState<Dna>({});
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [suggesting, setSuggesting] = useState(false);
  const [oneriUyarilar, setOneriUyarilar] = useState<string[]>([]);
  const [bekleyenDna, setBekleyenDna] = useState<{ dna: Dna; uyarilar: string[]; cakismalar: OneriCakisma[] } | null>(null);

  const apply = (s: LookDnaState) => { setState(s); setDraft(s.var ? s.dna : s.sablon); setOneriUyarilar([]); };
  const load = useCallback(async () => {
    try { apply(await apiFetch<LookDnaState>(base)); } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Look DNA okunamadı');
    }
  }, [base, notify]);
  useEffect(() => { void load(); }, [load]);

  const act = async (fn: () => Promise<LookDnaState>, ok: string) => {
    setBusy(true);
    try { apply(await fn()); notify(ok); } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Look DNA işlemi başarısız');
    } finally { setBusy(false); }
  };
  const uygulaDnaOneri = (res: { dna: Dna; uyarilar: string[] }, ez: boolean) => {
    let dolan = 0;
    setDraft((prev) => {
      let next = prev;
      const oneriProfil = readProfilId(res.dna);
      if (oneriProfil && (ez || !readProfilId(prev))) {
        const yd = next.yonetmen_dili && typeof next.yonetmen_dili === 'object' ? (next.yonetmen_dili as Dna) : {};
        next = { ...next, yonetmen_dili: { ...yd, referans_etiket: oneriProfil } };
      }
      for (const f of DNA_FIELDS) {
        const oneri = readField(res.dna, f).trim();
        if (!oneri) continue;
        if (ez || !readField(prev, f).trim()) {
          next = writeField(next, f, oneri);
          dolan += 1;
        }
      }
      return next;
    });
    setOneriUyarilar(res.uyarilar || []);
    notify(dolan > 0
      ? `Look DNA için ${dolan} alan önerildi. Kontrol edip Kaydet deyin.`
      : 'Mevcut dolu alanlara dokunulmadı.');
  };
  const suggest = async () => {
    setBusy(true);
    setSuggesting(true);
    try {
      const res = await apiFetch<{ dna: Dna; uyarilar: string[] }>(`${base}/suggest`, { method: 'POST' });
      const bosVar = DNA_FIELDS.some((f) => !readField(draft, f).trim());
      if (!bosVar) {
        const cakismalar: OneriCakisma[] = DNA_FIELDS
          .map((f) => ({ etiket: f.label, mevcut: readField(draft, f).trim(), onerilen: readField(res.dna, f).trim() }))
          .filter((c) => c.onerilen && c.onerilen !== c.mevcut);
        if (cakismalar.length > 0) {
          setBekleyenDna({ dna: res.dna, uyarilar: res.uyarilar || [], cakismalar });
          return;
        }
      }
      uygulaDnaOneri(res, false);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Look DNA önerisi hazırlanamadı');
    } finally {
      setBusy(false);
      setSuggesting(false);
    }
  };
  const save = () => act(() => apiFetch<LookDnaState>(base, { method: 'PUT', body: JSON.stringify({ dna: draft }) }), 'Look DNA kaydedildi.');
  const [acmaNedeni, setAcmaNedeni] = useState('');
  const unlock = () => act(
    async () => { const s = await apiFetch<LookDnaState>(`${base}/unlock`, { method: 'POST', body: JSON.stringify({ neden: acmaNedeni.trim() }) }); setAcmaNedeni(''); return s; },
    'Look DNA kilidi açıldı; değerler düzenlenebilir.',
  );
  const lock = () => act(
    async () => { const s = await apiFetch<LookDnaState>(`${base}/lock`, { method: 'POST', body: JSON.stringify({ not_: note.trim() }) }); setNote(''); return s; },
    'Look DNA kilitlendi.',
  );

  if (!state) return <section className="panel"><p className="hint">Look DNA okunuyor...</p></section>;
  const locked = state.kilitli;
  const uyarilar = oneriUyarilar.length > 0 ? oneriUyarilar : state.uyarilar;
  const profilId = readProfilId(draft);
  const seciliProfil = profilBul(profilId);
  return (
    <section className="panel" aria-label="Look DNA">
      <div className="panel-title">
        <span className="actions-row" style={{ gap: 8 }}>
          <span>Look DNA</span>
          {seciliProfil && (
            <span className="cast-chip" title={seciliProfil.ozet} data-testid="look-dna-profil-rozet">
              Görsel dil: {seciliProfil.ad}
            </span>
          )}
        </span>
        <span className="actions-row" style={{ gap: 8 }}>
          {!locked && (
            <button type="button" className="btn btn-sm" disabled={busy} onClick={() => { void suggest(); }}>
              {suggesting ? 'Öneriliyor...' : 'Brief & Kurallardan öner'}
            </button>
          )}
          <span className={`cast-chip ${locked ? 'st-locked' : state.var ? 'st-pending' : ''}`}>{locked ? 'Kilitli' : state.var ? 'Taslak' : 'Henüz yok'}</span>
        </span>
      </div>
      {!state.var && <p className="hint">Henüz look_dna.json yok; aşağıdaki şablonu doldurup kaydedin. Yönetmen/DP adı yazmayın, gözlenebilir nitelik yazın.</p>}
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginBottom: 10 }}>
        <label className="hint" style={{ display: 'flex', alignItems: 'center', gap: 8, margin: 0 }}>
          <span>Görsel anlatı profili</span>
          <select
            className="input-field"
            aria-label="Görsel anlatı profili"
            value={profilId}
            disabled={locked || busy}
            onChange={(e) => setDraft((d) => applyProfil(d, e.target.value))}
          >
            <option value="">Profil seçin (isteğe bağlı — boş alanları ön-doldurur)</option>
            {GORSEL_PROFILLER.map((p) => (
              <option key={p.id} value={p.id}>{p.ad}</option>
            ))}
          </select>
        </label>
        {seciliProfil && <span className="hint" style={{ margin: 0 }}>{seciliProfil.ozet}</span>}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 8 }}>
        {DNA_FIELDS.map((f) => (
          <label key={`${f.group}.${f.key}`} className="hint" style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            {f.label}
            <input className="input-field" value={readField(draft, f)} placeholder={f.key === 'en_boy_orani' && aspectHint ? `${aspectHint} (brief'ten)` : f.placeholder} disabled={locked || busy}
              onChange={(e) => setDraft((d) => writeField(d, f, e.target.value))} />
          </label>
        ))}
      </div>
      {uyarilar.length > 0 && (
        <div className="banner-warn" role="status" style={{ marginTop: 10, marginBottom: 0, flexDirection: 'column', alignItems: 'flex-start' }}>
          {uyarilar.map((u) => <span key={u}>{u}</span>)}
        </div>
      )}
      {locked ? (
        <div className="actions-row" style={{ gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
          <span className="hint">Kilitli: değiştirmek için gerekçeyle kilidi açın (kilit geçmişi saklanır).</span>
          <input className="input-field" aria-label="Kilidi açma gerekçesi" placeholder="Gerekçe (yönetmenin kendi sözleri)" style={{ flex: 1, minWidth: 180 }}
            value={acmaNedeni} onChange={(e) => setAcmaNedeni(e.target.value)} />
          <button type="button" className="btn btn-sm" disabled={busy || !acmaNedeni.trim()} onClick={unlock}>Kilidi aç</button>
        </div>
      ) : (
        <div className="actions-row" style={{ gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={save}>Kaydet</button>
          {state.var && (
            <>
              <input className="input-field" aria-label="Kilit notu" placeholder="Kilit notu (yönetmenin kendi sözleri)" style={{ flex: 1, minWidth: 180 }}
                value={note} onChange={(e) => setNote(e.target.value)} />
              <button type="button" className="btn btn-sm" disabled={busy || !note.trim()} onClick={lock}>Kilitle</button>
            </>
          )}
        </div>
      )}
      <OneriPenceresi
        acik={bekleyenDna !== null}
        baslik="Look DNA önerilerini uygula"
        aciklama="Tüm Look DNA alanları zaten dolu. Mevcut değerlerinizi koruyabilir veya önerilen değerlerle güncelleyebilirsiniz."
        cakismalar={bekleyenDna?.cakismalar ?? []}
        onKoru={() => {
          if (!bekleyenDna) return;
          const b = bekleyenDna;
          setBekleyenDna(null);
          uygulaDnaOneri(b, false);
        }}
        onDegistir={() => {
          if (!bekleyenDna) return;
          const b = bekleyenDna;
          setBekleyenDna(null);
          uygulaDnaOneri(b, true);
        }}
      />
    </section>
  );
}
