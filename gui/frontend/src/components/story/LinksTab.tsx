import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { Links, Suggestion } from '../../lib/story';

interface Props { slug: string; refreshKey: string; onAddEntity: (s: Suggestion) => void }

const SAYI_ETIKET: Record<string, string> = { sahne: 'sahne', plan: 'plan', karakter: 'karakter', mekan: 'mekân', saat: 'saat', nesne: 'nesne' };

/** Consistency check as cards: what the screenplay mentions that is not registered, what is unused, what is not linked. */
export function LinksTab({ slug, refreshKey, onAddEntity }: Props) {
  const [links, setLinks] = useState<Links | null>(null);
  const load = useCallback(async () => {
    try { setLinks(await apiFetch<Links>(`/api/projects/${slug}/story/baglanti`)); } catch { setLinks(null); }
  }, [slug]);
  useEffect(() => { void load(); }, [load, refreshKey]);
  if (!links) return <p className="hint">Bağlantılar okunuyor…</p>;

  const unused = Object.entries(links.kullanilmayan).filter(([, v]) => v.length);
  const clean = !links.eksik_kayit.length && !unused.length && !links.planlar_sahnesiz.length && !links.sahne_planisiz.length && !links.sahne_sessiz.length;
  return (
    <div className="links">
      <div className="cast-stats">
        {Object.entries(links.sayilar).map(([k, v]) => <div key={k}><b>{v}</b><span>{SAYI_ETIKET[k] || k}</span></div>)}
      </div>
      {!links.sayilar.sahne && <p className="hint">Henüz sahne yok: önce Senaryo sekmesinde sahneleri yazın ya da içe aktarın.</p>}
      {clean && links.sayilar.sahne > 0 && <div className="banner-safe"><span>Bağlantılarda eksik görünmüyor: her kayıt kullanılıyor, her plan bir sahneye bağlı.</span></div>}

      {links.eksik_kayit.length > 0 && (
        <article className="link-card warn">
          <h4>Senaryoda geçiyor, süreklilikte yok</h4>
          {links.eksik_kayit.map((e) => (
            <div key={`${e.tur}-${e.ad}`} className="link-row">
              <span className={`ent ent-${e.tur}`}>{e.ad}</span>
              <span className="hint">{e.tur} · sahne {(e.sahneler || []).join(', ')}{e.neden ? ` · ${e.neden}` : ''}</span>
              <button className="btn btn-sm" onClick={() => onAddEntity(e)}>Süreklilik'e ekle</button>
            </div>
          ))}
        </article>
      )}
      {unused.length > 0 && (
        <article className="link-card">
          <h4>Süreklilikte var, hiçbir sahnede kullanılmıyor</h4>
          {unused.map(([tur, ids]) => (
            <div key={tur} className="tag-row"><span className="hint">{SAYI_ETIKET[tur] || tur}:</span>{ids.map((x) => <span key={x} className={`ent ent-${tur}`}>{x.replace(/_/g, ' ')}</span>)}</div>
          ))}
        </article>
      )}
      {links.planlar_sahnesiz.length > 0 && (
        <article className="link-card warn"><h4>Sahneye bağlı olmayan planlar</h4>
          <div className="plan-chips">{links.planlar_sahnesiz.map((p) => <span key={p} className="plan-chip">{p}</span>)}</div></article>
      )}
      {links.sahne_planisiz.length > 0 && (
        <article className="link-card"><h4>Planı olmayan sahneler</h4>
          <div className="plan-chips">{links.sahne_planisiz.map((p) => <span key={p} className="plan-chip">{p}</span>)}</div></article>
      )}
      {links.sahne_sessiz.length > 0 && (
        <article className="link-card"><h4>Ses notu olmayan sahneler</h4>
          <div className="plan-chips">{links.sahne_sessiz.map((p) => <span key={p} className="plan-chip">{p}</span>)}</div></article>
      )}
    </div>
  );
}
