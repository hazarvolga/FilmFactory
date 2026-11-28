import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../../api';
import { SkeletonPanel } from './SkeletonPanel';
import { KISA_TARIF_KELIME, MAKS_KART_OGE, TUR_ETIKET, type EnrichSuggestion, type RealismData, type StructureItem } from '../../lib/cast';

interface Props {
  slug: string;
  id: string;
  busy: string | null;
  notify: (msg: string) => void;
  onChanged: () => Promise<void>;
  /** Her işlemden önce formdaki kaydedilmemiş değişiklikleri yazar. */
  onBefore?: () => Promise<unknown>;
  onFromPhoto: (dosya: string) => Promise<void>;
  /** Onaylanan İngilizce tarif sunucuya yazıldıktan sonra formun kopyası da aynı değerle güncellenir (iki kopya tutarlı kalır). */
  onApplyDescription?: (en: string) => void;
}

const KARAR = { model: 'otomatik', yonetmen: 'yönetmen', '': 'otomatik' } as const;
const KART_KAYNAK = { kaynak: 'kaynak görselden', model: 'model', yonetmen: 'yönetmen', '': '' } as const;

/** Gerçekçilik kritik nesne: kritik işareti, gerçek kaynak adayları (lisans + gerekçe), yapı kartı. Her otomatik karar değiştirilebilir. */
export function RealismPanel({ slug, id, busy, notify, onChanged, onBefore, onFromPhoto, onApplyDescription }: Props) {
  const base = `/api/projects/${slug}/cast/objects/${id}`;
  const [data, setData] = useState<RealismData | null>(null);
  const [work, setWork] = useState<string | null>(null);
  const [sorgu, setSorgu] = useState('');
  const [rows, setRows] = useState<StructureItem[]>([]);
  const [oneri, setOneri] = useState<EnrichSuggestion | null>(null);
  const [taslak, setTaslak] = useState('');

  const load = useCallback(async () => {
    try {
      const d = await apiFetch<RealismData>(`${base}/realism`);
      setData(d);
      setRows(d.yapi_karti.ogeler);
    } catch {
      setData(null);
    }
  }, [base]);
  useEffect(() => { load(); }, [load]);

  const run = async (name: string, fn: () => Promise<RealismData>, ok?: string) => {
    setWork(name);
    try {
      await onBefore?.();
      const d = await fn();
      setData(d);
      setRows(d.yapi_karti.ogeler);
      if (ok) notify(ok);
      await onChanged();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'İşlem tamamlanamadı');
    } finally {
      setWork(null);
    }
  };
  const call = (path: string, method: string, body?: unknown) =>
    apiFetch<RealismData>(`${base}/${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

  const zenginlestir = async () => {
    setWork('zengin');
    try {
      await onBefore?.();
      const r = await apiFetch<EnrichSuggestion>(`${base}/enrich`, { method: 'POST' });
      setOneri(r);
      setTaslak(r.oneri);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Tarif zenginleştirilemedi');
    } finally {
      setWork(null);
    }
  };
  const uygula = () => run('tarif', async () => {
    const d = await call('description', 'PUT', { en: taslak.trim() });
    onApplyDescription?.(taslak.trim());
    setOneri(null);
    return d;
  }, 'Tarif güncellendi. Yeni bir aday üretin ya da kaynaktan referans türetin.');

  if (!data) return null;
  const kilit = !!busy || !!work;
  const adlar = new Set(rows.map((r) => r.ad));
  const eksikAlanlar = (data.muhendislik?.alanlar ?? []).filter((a) => !a.var && !adlar.has(a.id)).slice(0, Math.max(0, MAKS_KART_OGE - rows.length));
  const doluSatirlar = rows.filter((r) => r.ad.trim() && r.deger.trim());
  const dirty = JSON.stringify(rows) !== JSON.stringify(data.yapi_karti.ogeler);
  const setRow = (i: number, patch: Partial<StructureItem>) => setRows(rows.map((r, k) => (k === i ? { ...r, ...patch } : r)));

  return (
    <section className="drawer-row realism-panel" aria-label="Gerçekçilik">
      <label className="realism-toggle">
        <input type="checkbox" checked={data.kritik} disabled={kilit}
          onChange={(e) => {
            const kritik = e.target.checked;   // await'ten ÖNCE oku: kontrollü kutu olay bitince eski değerine döner
            run('kritik', () => call('critical', 'PUT', { kritik }));
          }} />
        <span><strong>Gerçekçilik kritik nesne</strong>
          {data.tur && <> · {TUR_ETIKET[data.tur] || data.tur}</>} · karar: {KARAR[data.kritik_kaynak as keyof typeof KARAR] || 'yönetmen'}</span>
      </label>
      <span className="hint">Gemi, araç, yapı, silah ve dönem eşyası gibi nesnelerde model yapıyı bilmez; sıfırdan çizince karikatür çıkar.
        İşaretliyse referans gerçek bir kaynak görselden türetilir. Sıradan nesneler (tablet, kalem) için kapalı kalmalı.</span>

      {data.kritik && (
        <>
          {data.iskelet && (
            <SkeletonPanel info={data.iskelet} kilit={kilit}
              onYol={(yol) => run('yol', () => call('reference-path', 'PUT', { yol }), 'Referans yolu güncellendi.')}
              onParam={(param) => run('iskelet', () => call('skeleton', 'PUT', { param }), 'İskelet parametreleri kaydedildi. Yeni bir aday üretin.')} />
          )}
          <div className="realism-desc">
            {data.tarif_kelime < KISA_TARIF_KELIME && (
              <p className="hint warn-text">Tarif kısa ({data.tarif_kelime} kelime): görsel model yapıyı bilmediği için ayrıntı vermezseniz referans maket gibi çıkar.</p>
            )}
            {!oneri && (
              <button className="btn btn-sm" disabled={kilit} onClick={zenginlestir}>
                {work === 'zengin' ? 'Hazırlanıyor…' : 'Tarifi zenginleştir'}
              </button>
            )}
            {oneri && (
              <div className="struct-card">
                <strong>Önerilen görsel şartname</strong>
                <span className="hint">{oneri.onceki_kelime} → {oneri.kelime} kelime · İngilizce; kaydetmeden önce düzenleyebilirsiniz</span>
                <textarea className="input-field" rows={5} value={taslak} aria-label="Önerilen tarif" onChange={(e) => setTaslak(e.target.value)} />
                <div className="cast-actions">
                  <button className="btn btn-sm btn-primary" disabled={kilit || !taslak.trim()} onClick={uygula}>Uygula ve kaydet</button>
                  <button className="btn btn-sm btn-ghost" disabled={kilit} onClick={() => setOneri(null)}>Vazgeç</button>
                </div>
              </div>
            )}
          </div>
          <details className="realism-internet" open={data.kaynaklar.length > 0 || !data.iskelet}>
            <summary>İsteğe bağlı: internetten gerçek kaynak bul (çevrimiçi gerekir)</summary>
          <div className="realism-search">
            <input className="input-field" value={sorgu} placeholder="İngilizce arama (boş: otomatik), örn. galleon ship painting"
              aria-label="Kaynak arama sorgusu" onChange={(e) => setSorgu(e.target.value)} />
            <button className="btn btn-sm btn-primary" disabled={kilit}
              onClick={() => run('ara', () => call('sources/search', 'POST', { sorgu: sorgu.trim() || null }), 'Kaynak adayları hazır.')}>
              {work === 'ara' ? 'Aranıyor…' : data.kaynaklar.length ? 'Yeniden ara' : 'Gerçek kaynak ara'}
            </button>
          </div>
          {data.kaynak_yok && !data.kaynak_secili && <p className="hint warn-text">Kaynak seçilmedi: {data.kaynak_yok}. Fotoğraf ekleyebilir ya da yeniden arayabilirsiniz.</p>}

          <div className="src-list">
            {data.kaynaklar.map((k) => (
              <article key={k.dosya} className={`src-card ${k.dosya === data.kaynak_secili ? 'on' : ''}`}>
                <img src={mediaUrl(slug, k.dosya)} alt={k.baslik} loading="lazy" />
                <div className="src-meta">
                  <a href={k.sayfa_url} target="_blank" rel="noopener noreferrer">{k.baslik}</a>
                  <span className="mono">{k.lisans}{k.yazar ? ` · ${k.yazar}` : ''}</span>
                  <span><span className="cast-chip">{k.puan}/10</span> {k.gerekce}</span>
                  {k.dosya === data.kaynak_secili
                    ? <span className="cast-chip st-locked">Seçili ({KARAR[data.kaynak_secim as keyof typeof KARAR] || 'yönetmen'})</span>
                    : <button className="btn btn-sm" disabled={kilit}
                        onClick={() => run(`sec:${k.dosya}`, () => call('sources/select', 'POST', { dosya: k.dosya }), 'Kaynak seçildi; yapı kartı hazırlandı.')}>
                        {work === `sec:${k.dosya}` ? 'Hazırlanıyor…' : 'Bunu kullan'}
                      </button>}
                </div>
              </article>
            ))}
          </div>
          </details>

          {(data.kaynak_secili || rows.length > 0) && (
            <div className="struct-card">
              <strong>Yapı kartı</strong> <span className="hint">{KART_KAYNAK[data.yapi_karti.kaynak as keyof typeof KART_KAYNAK] || 'henüz yok'} · İngilizce yazın; kareler bu maddelere göre denetlenir</span>
              {rows.map((r, i) => (
                <div key={i} className="struct-row">
                  <input className="input-field mono" value={r.ad} aria-label="Madde adı" onChange={(e) => setRow(i, { ad: e.target.value })} />
                  <input className="input-field" value={r.deger} aria-label="Madde değeri" onChange={(e) => setRow(i, { deger: e.target.value })} />
                  <button className="btn btn-sm btn-ghost" aria-label="Maddeyi sil" onClick={() => setRows(rows.filter((_, k) => k !== i))}>Sil</button>
                </div>
              ))}
              {eksikAlanlar.length > 0 && (
                <div className="struct-missing">
                  <span className="hint warn-text">Eksik mühendislik alanları ({data.muhendislik?.ad}): kare bu maddelere göre denetlenir</span>
                  <div className="cast-actions">
                    {eksikAlanlar.map((a) => (
                      <button key={a.id} className="btn btn-sm btn-ghost" title={a.soru} onClick={() => setRows([...rows, { ad: a.id, deger: '' }])}>+ {a.id}</button>
                    ))}
                  </div>
                </div>
              )}
              <div className="cast-actions">
                <button className="btn btn-sm btn-ghost" onClick={() => setRows([...rows, { ad: '', deger: '' }])}>+ Madde ekle</button>
                <button className="btn btn-sm" disabled={kilit || !dirty || !doluSatirlar.length}
                  onClick={() => run('kart', () => call('structure', 'PUT', { ogeler: doluSatirlar }), 'Yapı kartı kaydedildi.')}>Kartı kaydet</button>
              </div>
            </div>
          )}
          {data.kaynak_secili && (
            <button className="btn btn-primary" disabled={kilit}
              onClick={async () => { setWork('uret'); try { await onFromPhoto(data.kaynak_secili as string); } finally { setWork(null); } }}>
              {work === 'uret' ? 'Üretiliyor…' : 'Seçili kaynaktan referans üret'}
            </button>
          )}
          <span className="hint">Kaynak görseller Wikimedia Commons'tan, yalnız Public Domain / CC0 / CC BY / CC BY-SA lisanslı olanlardan gelir; künye görselin yanında saklanır.</span>
        </>
      )}
    </section>
  );
}
