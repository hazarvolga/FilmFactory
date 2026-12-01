import { useCallback, useState } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';

/** Görünen durumun imzası: her adımın `id:durum`u ve `simdi`. Aynı imza = aynı durum. */
export function durumImzasi(sayfa: AkisSayfa): string {
  return [...sayfa.adimlar.map((a) => `${a.id}:${a.durum}`), `simdi:${sayfa.simdi ?? ''}`].join('|');
}

interface Gosterilen { slug: string; sayfa: AkisSayfa }

/**
 * Ekranda gösterilen veri. Form temizken gelen veri doğrudan uygulanır. Form kirliyken durumu
 * (imzası) farklı gelen veri bekletilir: ekran eski veride kalır, `durumDegisti` true olur.
 * Form temizlenince ya da gelen veri gösterilenle aynı duruma dönünce bekletilen veri kendiliğinden
 * uygulanır. `goster()`: kullanıcının kendi eyleminin sonucunu ya da "Yenile"yi hemen uygular.
 */
export function useGosterilenVeri(slug: string, gelen: AkisSayfa | null, kirli: boolean) {
  const [gosterilen, setGosterilen] = useState<Gosterilen | null>(null);
  const onceki = gosterilen && gosterilen.slug === slug ? gosterilen.sayfa : null;
  const uygulanir = !gelen || !onceki || !kirli || gelen === onceki || durumImzasi(gelen) === durumImzasi(onceki);
  // Render sırasında türetilmiş durum: efekt gecikmesi yok, eski veriyle bir kare çizilmez.
  if (uygulanir && gelen && onceki !== gelen) setGosterilen({ slug, sayfa: gelen });
  const goster = useCallback((sayfa: AkisSayfa) => setGosterilen({ slug, sayfa }), [slug]);
  return { veri: uygulanir ? gelen : onceki, durumDegisti: !uygulanir, goster };
}
