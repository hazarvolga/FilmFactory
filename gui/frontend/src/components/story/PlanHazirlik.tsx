import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { hazirlikOzetMetni, planChipleri, type Hazirlik, type PlanHazirlik } from '../../lib/hazirlik';

/** Plan hazırlığı (salt okunur): okunamazsa null; arayüz eski görünümüne döner. */
export function usePlanHazirlik(slug: string, anahtar: string): Hazirlik | null {
  const [h, setH] = useState<Hazirlik | null>(null);
  useEffect(() => {
    let iptal = false;
    apiFetch<Hazirlik>(`/api/projects/${slug}/story/hazirlik`).then((v) => { if (!iptal) setH(Array.isArray(v?.planlar) && v.ozet ? v : null); }).catch(() => { if (!iptal) setH(null); });
    return () => { iptal = true; };
  }, [slug, anahtar]);
  return h;
}

/** Sahneler sekmesinin üstü: neyin kaç planda eksik olduğu + film düzeyi uyarılar. */
export function HazirlikOzeti({ h }: { h: Hazirlik }) {
  return (
    <div className="hazirlik-ozet" role="status">
      <span>{hazirlikOzetMetni(h)}</span>
      {h.film_kilitleri_sablon && (
        <span className="warn-text">Film kilitleri hâlâ şablon: kamera ve renk dili bu film için belirlenmedi (Görsel kurallar).</span>
      )}
      {h.olcek?.uyari && <span className="warn-text">{h.olcek.uyari}</span>}
    </div>
  );
}

/** Sahne kartındaki küçük durum çipleri: her biri tamam (dolu) ya da eksik. */
export function PlanCipleri({ plan }: { plan: PlanHazirlik }) {
  return (
    <div className="plan-cipleri" data-testid="plan-cipleri" aria-label="Plan hazırlığı">
      {planChipleri(plan).map((c) => <span key={c.ad} className={`plan-cip ${c.tamam ? 'tamam' : 'eksik'}`}>{c.etiket}</span>)}
    </div>
  );
}

const ISARET = (v: boolean) => (v ? '✓' : '·');

/** Kontroller sekmesi: her plan için tek satır. */
export function HazirlikTablosu({ h }: { h: Hazirlik }) {
  return (
    <div className="hazirlik-tablo-sarma">
      <HazirlikOzeti h={h} />
      <table className="hazirlik-tablo" aria-label="Plan hazırlığı">
        <thead><tr><th>Plan</th><th>Süre</th><th>Mekân</th><th>Saat</th><th>Kişi</th><th>Işık</th><th>Kamera</th><th>Ses</th><th>Niyet</th></tr></thead>
        <tbody>
          {h.planlar.map((p) => (
            <tr key={p.id}>
              <td className="mono" title={p.baslik}>{p.id}</td>
              <td className={p.sure.varsayilan ? 'eksik' : 'tamam'}>{String(p.sure.sn).replace('.', ',')}{p.sure.varsayilan ? ' (v)' : ''}</td>
              <td className={p.kimlik.mekan ? 'tamam' : 'eksik'}>{ISARET(p.kimlik.mekan)}</td>
              <td className={p.kimlik.saat ? 'tamam' : 'eksik'}>{ISARET(p.kimlik.saat)}</td>
              <td className={p.kimlik.kisi ? 'tamam' : 'eksik'}>{ISARET(p.kimlik.kisi)}</td>
              <td className={p.isik ? 'tamam' : 'eksik'}>{ISARET(p.isik)}</td>
              <td className={p.kamera === 'taslak' ? 'eksik' : 'tamam'}>{p.kamera === 'taslak' ? 'taslak' : '✓'}</td>
              <td className={p.ses ? 'tamam' : 'eksik'}>{ISARET(p.ses)}</td>
              <td className={p.niyet ? 'tamam' : 'eksik'}>{ISARET(p.niyet)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">✓ dolu · eksik, (v) varsayılan süre. Kişi her plan için gerekmeyebilir.</p>
    </div>
  );
}
