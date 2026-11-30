import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../api';

interface Beat { id: string; tur: string; metin: string; ortulu: boolean }
interface CoverageScene { sahne_id: string; baslik: string; toplam_beat: number; ortulu_beat: number; kapsama_orani: number; beatler: Beat[] }
interface CoverageMap {
  toplam_beat: number; ortulu_beat: number; eksik_beat_sayisi: number; kapsama_orani: number;
  sahneler: CoverageScene[]; uyarilar: string[];
}

interface Props { slug: string; refreshKey: string; notify: (msg: string) => void }

/** Coverage Map: GET yalnız okur, "Kaydet" POST ile 03_previz/coverage_map.json yazar. */
export function CoverageMapCard({ slug, refreshKey, notify }: Props) {
  const [map, setMap] = useState<CoverageMap | null>(null);
  const [saving, setSaving] = useState(false);
  const url = `/api/projects/${slug}/story/coverage-map`;
  const load = useCallback(async () => {
    try { setMap(await apiFetch<CoverageMap>(url)); } catch { setMap(null); }
  }, [url]);
  useEffect(() => { void load(); }, [load, refreshKey]);

  const save = async () => {
    setSaving(true);
    try {
      setMap(await apiFetch<CoverageMap>(url, { method: 'POST' }));
      notify('Kapsama haritası coverage_map.json olarak kaydedildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kapsama haritası kaydedilemedi');
    } finally { setSaving(false); }
  };

  if (!map || map.sahneler.length === 0) return null;
  const pct = Math.round(map.kapsama_orani * 100);
  const tamam = map.eksik_beat_sayisi === 0 && map.uyarilar.length === 0;
  const Kap = tamam ? 'details' : 'article';
  return (
    <Kap className="link-card">
      {tamam
        ? <summary>Kapsama: {map.ortulu_beat}/{map.toplam_beat} beat (%{pct}), eksik yok</summary>
        : <><h4>Kapsama haritası</h4>
          <span className="hint">{map.ortulu_beat}/{map.toplam_beat} beat planla örtülü (%{pct}); {map.eksik_beat_sayisi} eksik.</span></>}
      <div className="plan-chips">
        {map.sahneler.map((s) => (
          <span key={s.sahne_id} className={`plan-chip${s.ortulu_beat < s.toplam_beat ? ' warn' : ''}`}
            title={s.beatler.filter((b) => !b.ortulu).map((b) => `${b.id}: ${b.metin}`).join('\n') || 'Tüm beat\'ler örtülü'}>
            {s.sahne_id} · {s.ortulu_beat}/{s.toplam_beat}
          </span>
        ))}
      </div>
      {map.uyarilar.length > 0 && <span className="hint warn-text">{map.uyarilar.slice(0, 3).join(' · ')}{map.uyarilar.length > 3 ? ` (+${map.uyarilar.length - 3})` : ''}</span>}
      <span className="actions-row"><button type="button" className="btn btn-sm" disabled={saving} onClick={save}>{saving ? 'Kaydediliyor...' : 'Haritayı kaydet'}</button></span>
    </Kap>
  );
}
