import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { sonrakiHedef, type Akis, type AkisHedef } from '../lib/akis';

interface Props {
  slug: string;
  /** Şu an açık sayfa (workspace sekmesi). Rehber, hedefi bu sayfaysa "git" yerine adımın kendi eylemini sunar. */
  stage?: string;
  onGit: (hedef: AkisHedef) => void;
  /** Tüm adımların listesi (Akış sayfası). */
  onTumAdimlar: () => void;
  /** Onay verilince (diğer göstergeler de tazelensin). */
  onOnay?: () => void;
  notify?: (msg: string) => void;
  refreshTick?: number;
  /** Açık sayfada kaydedilmemiş değişiklik var: onay diskteki eski değeri onaylar, bu yüzden engellenir. */
  kirli?: boolean;
}

/** Her ekranın üstündeki tek rehber: "Şimdi" ve "Sonra". Hedef sayfadaysanız ana eylem adımın kendisidir (örn. kararı onaylamak); değilseniz oraya götürür. */
export function RehberSeridi({ slug, stage, onGit, onTumAdimlar, onOnay, notify, refreshTick = 0, kirli = false }: Props) {
  const [akis, setAkis] = useState<Akis | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let iptal = false;
    apiFetch<Akis>(`/api/projects/${slug}/akis`).then((a) => { if (!iptal) setAkis(Array.isArray(a?.adimlar) ? a : null); }).catch(() => { if (!iptal) setAkis(null); });
    return () => { iptal = true; };
  }, [slug, refreshTick]);

  if (!akis) return null;
  const simdi = akis.adimlar.find((a) => a.id === akis.simdi) ?? null;
  const sonra = akis.adimlar.find((a) => a.id === akis.sonra) ?? null;
  const sira = simdi ? akis.adimlar.indexOf(simdi) + 1 : akis.adimlar.length;
  const sayfada = Boolean(simdi && stage && simdi.hedef.sekme === stage);

  const onayla = async () => {
    if (!simdi) return;
    if (/şablon/i.test(simdi.ozet) && !window.confirm('Kurallar hâlâ şablon. Yine de onaylansın mı?')) return;
    setBusy(true);
    try {
      const r = await apiFetch<{ akis: Akis }>(`/api/projects/${slug}/akis/onay`, { method: 'POST', body: JSON.stringify({ adim: simdi.id }) });
      setAkis(r.akis);
      notify?.(`${simdi.ad} onaylandı.`);
      onOnay?.();
    } catch (err: unknown) {
      notify?.(err instanceof Error ? err.message : 'Onay verilemedi');
    } finally { setBusy(false); }
  };

  const anaEylem = () => {
    if (akis.bitti) return <button type="button" className="btn btn-sm btn-primary" onClick={() => onGit(sonrakiHedef(akis))}>{akis.sonraki_ekran.ad} →</button>;
    if (!simdi) return null;
    if (sayfada && simdi.onay && kirli) {
      return <span className="hint warn-text" data-testid="rehber-kirli" role="status">Önce kaydedin: ekrandaki değişiklikler henüz yazılmadı, onay eski değeri onaylardı.</span>;
    }
    if (sayfada && simdi.onay) {
      return <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => { void onayla(); }}>{simdi.onay_eylem || 'Onayla'}</button>;
    }
    if (sayfada) return <span className="hint">Bu sayfadasınız. Tamamlanınca rehber kendiliğinden ilerler.</span>;
    return <button type="button" className="btn btn-sm btn-primary" onClick={() => onGit(simdi.hedef)}>{simdi.eylem} →</button>;
  };

  return (
    <section className="rehber-seridi" data-testid="rehber-seridi" aria-label="Sıradaki adım">
      <div className="rehber-metin">
        {akis.bitti ? (
          <>
            <span className="rehber-ust">Hepsi tamam</span>
            <b>Hikâye ve görsel dünya hazır</b>
          </>
        ) : (
          <>
            <span className="rehber-ust">Adım {sira} / {akis.ilerleme.toplam}{sonra ? ` · Sonra: ${sonra.ad}` : ''}</span>
            <b>Şimdi: {simdi?.ad}</b>
            {sayfada && simdi?.ozet && <span className="rehber-ust">{simdi.ozet}</span>}
          </>
        )}
      </div>
      <div className="rehber-eylem">
        {anaEylem()}
        <button type="button" className="btn btn-sm btn-ghost" onClick={onTumAdimlar}>Tüm adımlar</button>
      </div>
    </section>
  );
}
