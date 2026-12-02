import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { BlenderCallStatus } from './BlenderCallStatus';
import { useBlenderCall } from './useBlenderCall';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  locations: string[];
  notify: (msg: string) => void;
}

interface PolyAsset { id: string; ad: string; tur: string; kategoriler?: string[]; indirme_sayisi?: number }
interface PolySearch { sonuclar: PolyAsset[]; toplam: number }

const TURLER = [['hdri', 'HDRI'], ['texture', 'Doku'], ['model', '3B model']] as const;

/** Mimari sekmesi: mekân Master Set, sahne kat planı ve Poly Haven (CC0) arama/indirme. İki sütun, sekmesiz. */
export function Blender3DPanel({ slug, locations, notify }: Props) {
  const base = `/api/projects/${encodeURIComponent(slug)}`;
  const [location, setLocation] = useState('');
  const [scenes, setScenes] = useState<string[]>([]);
  const [scene, setScene] = useState('');
  const [tur, setTur] = useState<'hdri' | 'texture' | 'model'>('hdri');
  const [query, setQuery] = useState('');
  const [res, setRes] = useState('2k');
  const [found, setFound] = useState<PolyAsset[] | null>(null);
  const [searching, setSearching] = useState(false);
  const setCall = useBlenderCall<Record<string, unknown>>('Master 3B set kurulamadı');
  const planCall = useBlenderCall<Record<string, unknown>>('Kat planı üretilemedi');
  const importCall = useBlenderCall<Record<string, unknown>>('Poly Haven indirmesi başarısız');
  const [topluSet, setTopluSet] = useState<string | null>(null);
  const [topluPlan, setTopluPlan] = useState<string | null>(null);
  const selectedLocation = location || locations[0] || '';
  const selectedScene = scene || scenes[0] || '';

  useEffect(() => {
    let alive = true;
    apiFetch<{ sahneler?: { id: string }[] }>(`${base}/story`)
      .then((s) => { if (alive) setScenes((s.sahneler || []).map((x) => x.id).filter(Boolean)); })
      .catch(() => { if (alive) setScenes([]); });
    return () => { alive = false; };
  }, [base]);

  const buildSet = async () => {
    const r = await setCall.run(`${base}/locations/${encodeURIComponent(selectedLocation)}/blender-set`);
    if (r) notify(`${selectedLocation}: Master 3B set kuruldu.`);
  };
  const buildAllSets = async () => {
    let ok = 0;
    for (let i = 0; i < locations.length; i += 1) {
      const loc = locations[i];
      setTopluSet(`${i + 1}/${locations.length}: ${loc} kuruluyor...`);
      const r = await setCall.run(`${base}/locations/${encodeURIComponent(loc)}/blender-set`);
      if (!r) break;
      ok += 1;
    }
    setTopluSet(null);
    if (ok > 0) notify(`${ok}/${locations.length} mekân için Master 3B set kuruldu.`);
  };
  const floorplan = async (withBlend: boolean) => {
    const r = await planCall.run(`${base}/scenes/${encodeURIComponent(selectedScene)}/floorplan`, { svg: true, blend: withBlend });
    if (r) notify(`${selectedScene}: kat planı hazır.`);
  };
  const floorplanAll = async () => {
    let ok = 0;
    for (let i = 0; i < scenes.length; i += 1) {
      const s = scenes[i];
      setTopluPlan(`${i + 1}/${scenes.length}: ${s} üretiliyor...`);
      const r = await planCall.run(`${base}/scenes/${encodeURIComponent(s)}/floorplan`, { svg: true, blend: true });
      if (!r) break;
      ok += 1;
    }
    setTopluPlan(null);
    if (ok > 0) notify(`${ok}/${scenes.length} sahne için SVG + Blender kat planı hazır.`);
  };
  const search = async () => {
    setSearching(true);
    try {
      const q = new URLSearchParams({ tur, sorgu: query, limit: '12' });
      const r = await apiFetch<PolySearch>(`/api/polyhaven/search?${q.toString()}`);
      setFound(r.sonuclar || []);
      if (!r.sonuclar?.length) notify('Poly Haven aramasında sonuç yok.');
    } catch (err: unknown) {
      setFound(null);
      notify(err instanceof Error ? err.message : 'Poly Haven araması başarısız');
    } finally { setSearching(false); }
  };
  const importAsset = async (asset: PolyAsset) => {
    const r = await importCall.run(`${base}/polyhaven/import`, { asset_id: asset.id, tur, cozunurluk: res });
    if (r) notify(`${asset.ad || asset.id} projeye indirildi (CC0, haklar kaydına işlendi).`);
  };

  return (
    <section className="panel" aria-label="3B set ve Poly Haven">
      <div className="panel-title"><span>3B Set, Kat Planı ve Poly Haven</span></div>
      <div className="two-col" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))' }}>
        <div className="link-card">
          <h4>Mekân Master 3B Seti</h4>
          <span className="hint">Süreklilik + Look DNA + HDRI ile .blend kurar. Eşzamanlı çalışır; GPU meşgulse beklemeden uyarır.</span>
          <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <Select className="input-field" aria-label="Mekân" style={{ width: 'auto' }} value={selectedLocation} onChange={(v) => setLocation(v)}>
              {locations.length === 0 && <option value="">Kayıtlı mekân yok</option>}
              {locations.map((l) => <option key={l} value={l}>{l}</option>)}
            </Select>
            <button type="button" className="btn btn-sm btn-accent" disabled={!selectedLocation || setCall.running || Boolean(topluSet)} onClick={buildSet}>
              {setCall.running && !topluSet ? 'Set kuruluyor...' : 'Master Seti Kur'}
            </button>
            {locations.length > 1 && (
              <button type="button" className="btn btn-sm" disabled={setCall.running || Boolean(topluSet)} onClick={buildAllSets}>
                {topluSet ? topluSet : `Tüm mekânları kur (${locations.length})`}
              </button>
            )}
          </div>
          <BlenderCallStatus call={setCall} runningText={topluSet || `${selectedLocation} seti kuruluyor.`} doneText="Master set hazır." />

          <h4 style={{ marginTop: 8 }}>Sahne Kat Planı</h4>
          <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <Select className="input-field" aria-label="Sahne" style={{ width: 'auto' }} value={selectedScene} onChange={(v) => setScene(v)}>
              {scenes.length === 0 && <option value="">Sahne yok</option>}
              {scenes.map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
            <button type="button" className="btn btn-sm" disabled={!selectedScene || planCall.running || Boolean(topluPlan)} onClick={() => floorplan(false)}>SVG kat planı</button>
            <button type="button" className="btn btn-sm" disabled={!selectedScene || planCall.running || Boolean(topluPlan)} onClick={() => floorplan(true)}>SVG + Blender</button>
            {scenes.length > 1 && (
              <button type="button" className="btn btn-sm btn-accent" disabled={planCall.running || Boolean(topluPlan)} onClick={floorplanAll}>
                {topluPlan ? topluPlan : `Tüm sahneler (${scenes.length})`}
              </button>
            )}
          </div>
          <BlenderCallStatus call={planCall} runningText={topluPlan || 'Kat planı üretiliyor.'} doneText="Kat planı hazır." />
        </div>

        <div className="link-card">
          <h4>Poly Haven (CC0)</h4>
          <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <Select className="input-field" aria-label="Varlık türü" style={{ width: 'auto' }} value={tur}
              onChange={(v) => { setTur(v as typeof tur); setFound(null); }}>
              {TURLER.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
            <input className="input-field" aria-label="Arama" placeholder="ara: gece, sokak, beton..." style={{ flex: 1, minWidth: 120 }}
              value={query} onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void search(); }} />
            <Select className="input-field" aria-label="Çözünürlük" style={{ width: 'auto' }} value={res} onChange={(v) => setRes(v)}>
              {['1k', '2k', '4k'].map((r) => <option key={r} value={r}>{r}</option>)}
            </Select>
            <button type="button" className="btn btn-sm" disabled={searching} onClick={search}>{searching ? 'Aranıyor...' : 'Ara'}</button>
          </div>
          {found && found.length > 0 && (
            <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 220, overflow: 'auto' }}>
              {found.map((a) => (
                <li key={a.id} className="link-row">
                  <span className="mono">{a.id}</span>
                  <span className="hint">{a.ad}{a.kategoriler?.length ? ` · ${a.kategoriler.slice(0, 2).join(', ')}` : ''}</span>
                  <button type="button" className="btn btn-sm" disabled={importCall.running} onClick={() => importAsset(a)}>İndir</button>
                </li>
              ))}
            </ul>
          )}
          <BlenderCallStatus call={importCall} runningText="Varlık indiriliyor." doneText="Varlık projeye eklendi." />
        </div>
      </div>
    </section>
  );
}
