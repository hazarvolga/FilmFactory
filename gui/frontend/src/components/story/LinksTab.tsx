import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { Links, Suggestion } from '../../lib/story';
import { CoverageMapCard } from './CoverageMapCard';
import { HazirlikTablosu, usePlanHazirlik } from './PlanHazirlik';
import { PromoteSuggestions } from './PromoteSuggestions';

interface Props {
  slug: string;
  refreshKey: string;
  /** Gömülü kipte sunucuya yazar (Promise); bitince bağlantılar yeniden okunur. */
  onAddEntity: (s: Suggestion) => void | Promise<void>;
  senaryoDurum: string;
  onGoContinuity: () => void;
  notify: (msg: string) => void;
}

interface PlanDraft { planlar: { id: string; purpose: string; duration_s: number }[]; yazildi: boolean }
interface SoundDraft { sahne: number; cue: number; toplam_sn: number; yazildi: boolean; uygulandi: boolean }

const SAYI_ETIKET: Record<string, string> = { sahne: 'sahne', plan: 'plan', karakter: 'karakter', mekan: 'mekân', saat: 'saat', nesne: 'nesne' };

/** Consistency check as cards: what the screenplay mentions that is not registered, what is unused, what is not linked. */
export function LinksTab({ slug, refreshKey, onAddEntity, senaryoDurum, onGoContinuity, notify }: Props) {
  const [links, setLinks] = useState<Links | null>(null);
  const [plan, setPlan] = useState<PlanDraft | null>(null);
  const [sound, setSound] = useState<SoundDraft | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const hazirlik = usePlanHazirlik(slug, refreshKey);
  const base = `/api/projects/${slug}/story`;
  const post = <T,>(path: string, body: unknown) => apiFetch<T>(`${base}${path}`, { method: 'POST', body: JSON.stringify(body) });
  const load = useCallback(async () => {
    try {
      const l = await apiFetch<Partial<Links>>(`/api/projects/${slug}/story/baglanti`);
      // Eksik alanlı yanıt (eski sunucu, kısmi hata) ekranı düşürmesin: her liste en az boş gelir.
      setLinks({ sayilar: {}, kullanilmayan: {}, eksik_kayit: [], planlar_sahnesiz: [], sahne_planisiz: [], sahne_sessiz: [], detaysiz: [], ...l } as Links);
    } catch { setLinks(null); }
  }, [slug]);
  const loadDrafts = useCallback(async () => {
    try { setPlan(await post<PlanDraft>('/plan-taslagi', {})); setSound(await post<SoundDraft>('/ses-taslagi', {})); } catch { setPlan(null); setSound(null); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);
  useEffect(() => { void load(); void loadDrafts(); }, [load, loadDrafts, refreshKey]);

  const act = async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key);
    try { await fn(); notify(ok); await load(); await loadDrafts(); } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'İşlem başarısız');
    } finally { setBusy(null); }
  };
  const approved = senaryoDurum === 'onayli';
  if (!links) return <p className="hint">Bağlantılar okunuyor…</p>;

  const unused = Object.entries(links.kullanilmayan).filter(([, v]) => v.length);
  const clean = !links.eksik_kayit.length && !unused.length && !links.planlar_sahnesiz.length && !links.sahne_planisiz.length && !links.sahne_sessiz.length;
  return (
    <div className="links">
      {hazirlik && hazirlik.planlar.length > 0 && <HazirlikTablosu h={hazirlik} />}
      <div className="cast-stats">
        {Object.entries(links.sayilar).map(([k, v]) => <div key={k}><b>{v}</b><span>{SAYI_ETIKET[k] || k}</span></div>)}
      </div>
      {!links.sayilar.sahne && <p className="hint">Henüz sahne yok: önce Senaryo adımında sahneleri yazın ya da içe aktarın.</p>}
      {links.sayilar.sahne > 0 && ['karakter', 'mekan', 'saat', 'nesne'].every((k) => !links.sayilar[k]) && (
        <div className="banner-info" role="status">
          <span>Karakter, mekân, saat ve nesne henüz tanımlı değil. Sonraki adımda metninizden çıkarılır.</span>
          <button type="button" className="btn btn-sm" onClick={onGoContinuity}>Kadro ve mekânlar adımına geç</button>
        </div>
      )}
      {clean && links.sayilar.sahne > 0 && <div className="banner-safe"><span>Bağlantılarda eksik görünmüyor: her kayıt kullanılıyor, her plan bir sahneye bağlı.</span></div>}

      {links.eksik_kayit.length > 0 && (
        <article className="link-card warn">
          <h4>Senaryoda geçiyor, süreklilikte yok</h4>
          {links.eksik_kayit.map((e) => (
            <div key={`${e.tur}-${e.ad}`} className="link-row">
              <span className={`ent ent-${e.tur}`}>{e.ad}</span>
              <span className="hint">{e.tur} · sahne {(e.sahneler || []).join(', ')}{e.neden ? ` · ${e.neden}` : ''}</span>
              <button className="btn btn-sm" onClick={() => { void Promise.resolve(onAddEntity(e)).then(load); }}>Süreklilik'e ekle</button>
            </div>
          ))}
          <PromoteSuggestions slug={slug} suggestions={links.eksik_kayit} notify={notify} onDone={() => { void load(); void loadDrafts(); }} />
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
        <details className="link-card">
          <summary>Ses notu olmayan sahneler: {links.sahne_sessiz.length} (zorunlu değil, sonra yazılabilir)</summary>
          <div className="plan-chips">{links.sahne_sessiz.map((p) => <span key={p} className="plan-chip">{p}</span>)}</div>
        </details>
      )}

      {links.sayilar.sahne > 0 && <CoverageMapCard slug={slug} refreshKey={refreshKey} notify={notify} />}

      {links.sayilar.sahne > 0 && (
        <>
          <h4 className="rule-group">Aşağı akış: senaryodan devam</h4>
          {!approved && <p className="hint warn-text">Plan ve ses taslağı yazmak için önce Senaryo adımında senaryoyu onaylayın. Önizleme her zaman görünür.</p>}
          <article className="link-card">
            <h4>Süreklilik önerisi</h4>
            <span className="hint">Karakter, mekân, saat ve nesne önerisi artık senaryo sahnelerinden hazırlanır (anlatımın yanında).</span>
            <button className="btn btn-sm" onClick={onGoContinuity}>Kadro ve mekânlar adımına geç</button>
          </article>
          <article className="link-card">
            <h4>Plan taslağı</h4>
            {plan && plan.planlar.length === 0 && <span className="hint">Planı olmayan sahne yok: her sahne bir plana bağlı.</span>}
            {plan && plan.planlar.length > 0 && (
              <>
                <span className="hint">{plan.planlar.length} sahnenin planı yok. İskelet: kimlikler, süre, ses. Plan cümlesini sonra Niyet &amp; Storyboard'da yazarsınız.</span>
                <div className="plan-chips">{plan.planlar.map((p) => <span key={p.id} className="plan-chip" title={p.purpose}>{p.id} · {p.duration_s}s</span>)}</div>
                <button className="btn btn-sm btn-primary" disabled={!approved || !!busy}
                  onClick={() => act('plan', () => post('/plan-taslagi', { yaz: true }), `${plan.planlar.length} plan iskeleti shotlist'e eklendi (yedek: shotlist.json.bak).`)}>
                  Plansız {plan.planlar.length} sahne için plan ekle
                </button>
              </>
            )}
          </article>
          <article className="link-card">
            <h4>Ses ve müzik taslağı</h4>
            {sound && (
              <>
                <span className="hint">{sound.sahne} sahne, {sound.toplam_sn} sn, {sound.cue} müzik cue'su (sahne notlarından). Mevcut cue sheet'e dokunulmaz; taslak <span className="mono">06_ses/</span> altına yazılır.</span>
                <span className="actions-row">
                  <button className="btn btn-sm btn-primary" disabled={!approved || !!busy}
                    onClick={() => act('ses', () => post('/ses-taslagi', { yaz: true }), 'Ses planı ve cue taslağı 06_ses/ altına yazıldı.')}>Taslağı yaz</button>
                  <button className="btn btn-sm" disabled={!approved || !!busy || sound.cue === 0}
                    onClick={() => act('cue', () => post('/ses-taslagi', { yaz: true, cue_uygula: true }), 'Cue taslağı cue_sheet.json olarak uygulandı.')}>Cue sheet olarak uygula (yoksa)</button>
                </span>
                {sound.cue === 0 && <span className="hint">Sahnelerde müzik notu yazılı değil; önce Senaryo adımında "Müzik" alanlarını doldurun.</span>}
              </>
            )}
          </article>
        </>
      )}
    </div>
  );
}
