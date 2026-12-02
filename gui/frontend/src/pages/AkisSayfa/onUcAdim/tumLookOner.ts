import { apiFetch } from '../../../api';
import { parseBrief, serializeBrief } from '../../../lib/brief';
import { setBriefLine, type BriefLineKey } from '../../../lib/briefTemel';
import { DNA_FIELDS, readField, readProfilId, writeField, type Dna, type LookDnaState } from '../../../lib/lookDna';

export type SekmeYuklemeDurum = 'calisiyor' | 'tamam' | 'hata';

const BRIEF_ANAHTARLAR = ['ton', 'kurgu', 'izleyici', 'referans', 'zorunlu', 'yasak', 'ses', 'muzik'] as const;
const EKLE_ANAHTARLAR: ReadonlySet<string> = new Set(['ton', 'izleyici', 'referans']);

/**
 * Tek tıkla tüm Look önerilerini doğru sırayla (1. Ton & Kurgu -> 2. Görsel Kilitler -> 3. Look DNA) üretir.
 * Yönetmenin yazdığı dolu alanları ASLA ezmez; yalnız boş alanları doldurur ve her adımda sekme şeridine canlı durum bildirir.
 */
export async function tumLookOner(
  slug: string,
  onDurum: (guncelle: Record<string, SekmeYuklemeDurum>) => void,
): Promise<{ dolan: number; hatalar: string[] }> {
  let dolan = 0;
  const hatalar: string[] = [];

  // 1) Anayasa + Kurallar & Ses + Yasaklar (brief.md)
  onDurum({ 'look:anayasa': 'calisiyor', 'look:kurallar': 'calisiyor', 'look:yasak': 'calisiyor' });
  try {
    const [briefRes, draftRes] = await Promise.all([
      apiFetch<{ brief_md: string; territory: string[]; h3_lisans_kabul: boolean }>(`/api/projects/${slug}/brief`),
      apiFetch<{ fields: Record<string, string> }>(`/api/projects/${slug}/brief/draft-from-script`, { method: 'POST' }),
    ]);
    let md = briefRes.brief_md || '';
    const rows = parseBrief(md);
    const fills: Record<number, string> = {};
    const mevcut = new Set<string>();
    for (const r of rows) {
      mevcut.add(r.key);
      if (!(BRIEF_ANAHTARLAR as readonly string[]).includes(r.key)) continue;
      const v = (draftRes.fields?.[r.key] || '').trim();
      if (v && !r.value.trim()) fills[r.index] = v;
    }
    let eklendi = Object.keys(fills).length;
    if (eklendi > 0) md = serializeBrief(md, fills);
    for (const k of BRIEF_ANAHTARLAR) {
      if (mevcut.has(k) || !EKLE_ANAHTARLAR.has(k)) continue;
      const v = (draftRes.fields?.[k] || '').trim();
      if (v) {
        md = setBriefLine(md, k as BriefLineKey, v);
        eklendi += 1;
      }
    }
    if (eklendi > 0) {
      await apiFetch(`/api/projects/${slug}/brief`, {
        method: 'PUT',
        body: JSON.stringify({
          brief_md: md,
          territory: briefRes.territory ?? [],
          h3_lisans_kabul: Boolean(briefRes.h3_lisans_kabul),
        }),
      });
      dolan += eklendi;
    }
    onDurum({ 'look:anayasa': 'tamam', 'look:kurallar': 'tamam', 'look:yasak': 'tamam' });
  } catch (err: unknown) {
    hatalar.push(err instanceof Error ? err.message : 'Anayasa önerisi başarısız');
    onDurum({ 'look:anayasa': 'hata', 'look:kurallar': 'hata', 'look:yasak': 'hata' });
  }

  // 2) Çekim dili & Görsel kilitler (continuity.json -> yalnız capture_lock, grade_lock, donem)
  onDurum({ 'look:cekim': 'calisiyor' });
  try {
    const [contRes, sugRes] = await Promise.all([
      apiFetch<{ continuity: Record<string, unknown> }>(`/api/projects/${slug}/continuity`),
      apiFetch<{ oneri: Record<string, unknown> }>(`/api/projects/${slug}/continuity/draft`, { method: 'POST' }),
    ]);
    const cont = { ...(contRes.continuity || {}) };
    const oneri = sugRes.oneri || {};
    let kilitDolan = 0;
    for (const alan of ['capture_lock', 'grade_lock', 'donem'] as const) {
      const yeni = String(oneri[alan] || '').trim();
      const eski = String(cont[alan] || '').trim();
      if (yeni && !eski) {
        cont[alan] = yeni;
        kilitDolan += 1;
      }
    }
    if (kilitDolan > 0) {
      await apiFetch(`/api/projects/${slug}/continuity`, {
        method: 'PUT',
        body: JSON.stringify({ continuity: cont }),
      });
      dolan += kilitDolan;
    }
    onDurum({ 'look:cekim': 'tamam' });
  } catch (err: unknown) {
    hatalar.push(err instanceof Error ? err.message : 'Görsel kilit önerisi başarısız');
    onDurum({ 'look:cekim': 'hata' });
  }

  // 3) Look DNA (look_dna.json -> kilitli değilse yalnız boş alanlar)
  onDurum({ 'look:dna': 'calisiyor' });
  try {
    const base = `/api/projects/${encodeURIComponent(slug)}/look-dna`;
    const mevcutDna = await apiFetch<LookDnaState>(base);
    if (!mevcutDna.kilitli) {
      const sug = await apiFetch<{ dna: Dna }>(`${base}/suggest`, { method: 'POST' });
      let next: Dna = (mevcutDna.dna && typeof mevcutDna.dna === 'object' ? { ...mevcutDna.dna } : {}) as Dna;
      let dnaDolan = 0;
      const oneriProfil = readProfilId(sug.dna);
      if (oneriProfil && !readProfilId(next)) {
        const yd = next.yonetmen_dili && typeof next.yonetmen_dili === 'object' ? (next.yonetmen_dili as Dna) : {};
        next = { ...next, yonetmen_dili: { ...yd, referans_etiket: oneriProfil } };
        dnaDolan += 1;
      }
      for (const f of DNA_FIELDS) {
        const v = readField(sug.dna, f).trim();
        if (v && !readField(next, f).trim()) {
          next = writeField(next, f, v);
          dnaDolan += 1;
        }
      }
      if (dnaDolan > 0) {
        await apiFetch<LookDnaState>(base, { method: 'PUT', body: JSON.stringify({ dna: next }) });
        dolan += dnaDolan;
      }
    }
    onDurum({ 'look:dna': 'tamam' });
  } catch (err: unknown) {
    hatalar.push(err instanceof Error ? err.message : 'Look DNA önerisi başarısız');
    onDurum({ 'look:dna': 'hata' });
  }

  return { dolan, hatalar };
}
