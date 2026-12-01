import { useId, useState } from 'react';
import type { DailiesData, PickupListesi } from '../../../types';
import { ekCekimIste, redYapilacaklar, seedOnerisi, yenidenCekIste } from './eksikIstemcisi';
import { seciliVar } from './planHesaplari';

interface Props {
  slug: string;
  planId: string;
  dailies: DailiesData;
  pickup: PickupListesi | undefined;
  notify: (m: string) => void;
  onBitti: () => void;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : String(e));

function yenidenCekEngeli(dailies: DailiesData, planId: string, adet: number): string | null {
  const grup = (Array.isArray(dailies?.groups) ? dailies.groups : []).find((g) => g.shot_id === planId);
  if (!grup || !Array.isArray(grup.takes) || grup.takes.length === 0) return 'Bu planın take\'i yok.';
  if (seciliVar(grup)) return 'Planın seçili take\'i var: Çekim\'e dönmesi için önce Dailies\'te seçimi kaldırın.';
  if (adet === 0) return 'Bütün take\'ler zaten RED: plan Çekim\'e dönenler listesinde.';
  return null;
}

/** "Yeniden çek": onay kutusundan sonra yalnız RED oyları; çekim başlamaz. */
function YenidenCek({ slug, planId, dailies, notify, onBitti }: Omit<Props, 'pickup'>) {
  const [soruluyor, setSoruluyor] = useState(false);
  const [mesgul, setMesgul] = useState(false);
  const takeler = redYapilacaklar(dailies, planId);
  const engel = yenidenCekEngeli(dailies, planId, takeler.length);
  const onayla = async () => {
    setMesgul(true);
    try {
      await yenidenCekIste(slug, takeler);
      notify(`${takeler.length} take RED işaretlendi; ${planId} Çekim'e dönenler listesinde.`);
      setSoruluyor(false);
      onBitti();
    } catch (e: unknown) {
      notify(hataMetni(e));
    } finally { setMesgul(false); }
  };
  return (
    <div className="akis-eksik-satir">
      <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={engel !== null || mesgul} onClick={() => setSoruluyor(true)}>Yeniden çek</button>
      {engel && <span className="akis-not">{engel}</span>}
      {soruluyor && !engel && (
        <div className="akis-eksik-onay" role="group" aria-label="Yeniden çek onayı">
          <p>{takeler.length} take RED olarak işaretlenecek. Çekim başlamaz.</p>
          <button type="button" className="akis-dugme akis-dugme-kucuk akis-dugme-ana" disabled={mesgul} onClick={() => { void onayla(); }}>Onayla</button>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setSoruluyor(false)}>Vazgeç</button>
        </div>
      )}
    </div>
  );
}

/** "Ek çekim iste": coverage, öncelik ve zorunlu gerekçe; mevcut pickup ucu. Seçimler yerel <select> (dialog içinde). */
function EkCekim({ slug, planId, pickup, notify, onBitti }: Omit<Props, 'dailies'>) {
  const id = useId();
  const turler = pickup?.gecerli_coverage_turleri ?? [];
  const oncelikler = pickup?.gecerli_oncelikler ?? [];
  const [acik, setAcik] = useState(false);
  const [tur, setTur] = useState('');
  const [oncelik, setOncelik] = useState('');
  const [gerekce, setGerekce] = useState('');
  const [mesgul, setMesgul] = useState(false);
  const gonder = async () => {
    setMesgul(true);
    try {
      await ekCekimIste(slug, { kaynak_shot: planId, coverage_turu: tur || turler[0] || '', gerekce: gerekce.trim(),
        oncelik: oncelik || (oncelikler.includes('onemli') ? 'onemli' : oncelikler[0] || 'onemli'), hedef_sure_s: 3 });
      notify('Ek çekim kuyruğa eklendi; bir sonraki çekim koşusuna sunucu ekler.');
      setGerekce('');
      setAcik(false);
      onBitti();
    } catch (e: unknown) {
      notify(hataMetni(e));
    } finally { setMesgul(false); }
  };
  if (!acik) return <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setAcik(true)}>Ek çekim iste</button>;
  return (
    <div className="akis-eksik-form" role="group" aria-label="Ek çekim isteği">
      <label htmlFor={`${id}-t`}>Kapsama türü</label>
      <select id={`${id}-t`} value={tur || turler[0] || ''} onChange={(e) => setTur(e.target.value)}>{turler.map((t) => <option key={t} value={t}>{t}</option>)}</select>
      <label htmlFor={`${id}-o`}>Öncelik</label>
      <select id={`${id}-o`} value={oncelik || (oncelikler.includes('onemli') ? 'onemli' : oncelikler[0] || '')} onChange={(e) => setOncelik(e.target.value)}>
        {oncelikler.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
      <label htmlFor={`${id}-g`}>Gerekçe</label>
      <textarea id={`${id}-g`} rows={2} value={gerekce} onChange={(e) => setGerekce(e.target.value)} />
      <span className="akis-eksik-satir">
        <button type="button" className="akis-dugme akis-dugme-kucuk akis-dugme-ana" disabled={!gerekce.trim() || mesgul} onClick={() => { void gonder(); }}>Ek çekimi kuyruğa ekle</button>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setAcik(false)}>Vazgeç</button>
      </span>
    </div>
  );
}

function SeedOnerisi({ slug, planId, notify }: Pick<Props, 'slug' | 'planId' | 'notify'>) {
  const [seed, setSeed] = useState<string | null | undefined>(undefined);
  const iste = async () => {
    try { setSeed(await seedOnerisi(slug, planId)); } catch (e: unknown) { notify(hataMetni(e)); }
  };
  return (
    <div className="akis-eksik-satir">
      <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => { void iste(); }}>Seed önerisi</button>
      {seed !== undefined && (
        <span className="akis-not">{seed ? `Aynı seed ile koşu "var, atlandı" der; öneri: seed ${seed} (Çekim'in seed alanına siz girersiniz).` : 'Seed önerisi yok.'}</span>
      )}
    </div>
  );
}

/** Dailies'te eksik plan için iki eylem (spec §9): yeniden çek (RED oyu) ve ek çekim (pickup). Hiçbiri çekim başlatmaz. */
export function EksikEylemleri(props: Props) {
  return (
    <section className="akis-eksik" aria-label="Eksik plan">
      <h3>Eksik mi?</h3>
      <YenidenCek {...props} />
      <EkCekim {...props} />
      <SeedOnerisi slug={props.slug} planId={props.planId} notify={props.notify} />
    </section>
  );
}
