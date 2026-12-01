import { useId, useState } from 'react';
import type { DailiesData, PickupListesi } from '../../../types';
import type { CekmeceBildir } from './bildirim';
import { ekCekimIste, seedOnerisi } from './eksikIstemcisi';
import { coverageAdi, oncelikAdi } from './pickupEtiketleri';
import { YenidenCek } from './YenidenCek';

interface Props {
  slug: string;
  planId: string;
  dailies: DailiesData;
  pickup: PickupListesi | undefined;
  notify: CekmeceBildir;
  onBitti: () => void;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : String(e));

function varsayilanOncelik(oncelikler: string[]): string {
  return oncelikler.includes('onemli') ? 'onemli' : oncelikler[0] ?? '';
}

interface FormProps { turler: string[]; oncelikler: string[]; mesgul: boolean; onGonder: (g: { tur: string; oncelik: string; gerekce: string }) => void; onVazgec: () => void }

function EkCekimFormu({ turler, oncelikler, mesgul, onGonder, onVazgec }: FormProps) {
  const id = useId();
  const [tur, setTur] = useState(turler[0]);
  const [oncelik, setOncelik] = useState(varsayilanOncelik(oncelikler));
  const [gerekce, setGerekce] = useState('');
  return (
    <div className="akis-eksik-form" role="group" aria-label="Ek çekim isteği">
      <label htmlFor={`${id}-t`}>Kapsama türü</label>
      <select id={`${id}-t`} value={tur} onChange={(e) => setTur(e.target.value)}>{turler.map((t) => <option key={t} value={t}>{coverageAdi(t)}</option>)}</select>
      <label htmlFor={`${id}-o`}>Öncelik</label>
      <select id={`${id}-o`} value={oncelik} onChange={(e) => setOncelik(e.target.value)}>{oncelikler.map((o) => <option key={o} value={o}>{oncelikAdi(o)}</option>)}</select>
      <label htmlFor={`${id}-g`}>Gerekçe</label>
      <textarea id={`${id}-g`} rows={2} value={gerekce} onChange={(e) => setGerekce(e.target.value)} />
      <span className="akis-eksik-satir">
        <button type="button" className="akis-dugme akis-dugme-kucuk akis-dugme-ana" disabled={!gerekce.trim() || mesgul}
          onClick={() => onGonder({ tur, oncelik, gerekce: gerekce.trim() })}>Ek çekimi kuyruğa ekle</button>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onVazgec}>Vazgeç</button>
      </span>
    </div>
  );
}

/** "Ek çekim iste": mevcut pickup ucu. Seçenekler `GET /pickup`'tan; okunamadıysa form açılmaz (boş tür gönderilmez). */
function EkCekim({ slug, planId, pickup, notify, onBitti }: Omit<Props, 'dailies'>) {
  const turler = pickup?.gecerli_coverage_turleri ?? [];
  const oncelikler = pickup?.gecerli_oncelikler ?? [];
  const [acik, setAcik] = useState(false);
  const [mesgul, setMesgul] = useState(false);
  if (turler.length === 0 || oncelikler.length === 0) return <p className="akis-not">Ek çekim: kapsama türleri okunamadı.</p>;
  const gonder = async (g: { tur: string; oncelik: string; gerekce: string }) => {
    setMesgul(true);
    try {
      await ekCekimIste(slug, { kaynak_shot: planId, coverage_turu: g.tur, gerekce: g.gerekce, oncelik: g.oncelik, hedef_sure_s: 3 });
      notify('Ek çekim kuyruğa eklendi; bir sonraki çekim koşusuna sunucu ekler.');
      setAcik(false);
      onBitti();
    } catch (e: unknown) {
      notify(hataMetni(e), 'hata');
    } finally { setMesgul(false); }
  };
  if (!acik) return <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setAcik(true)}>Ek çekim iste</button>;
  return <EkCekimFormu turler={turler} oncelikler={oncelikler} mesgul={mesgul} onGonder={(g) => { void gonder(g); }} onVazgec={() => setAcik(false)} />;
}

function SeedOnerisi({ slug, planId, notify }: Pick<Props, 'slug' | 'planId' | 'notify'>) {
  const [seed, setSeed] = useState<string | null | undefined>(undefined);
  const iste = async () => {
    try { setSeed(await seedOnerisi(slug, planId)); } catch (e: unknown) { notify(hataMetni(e), 'hata'); }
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
      <YenidenCek slug={props.slug} planId={props.planId} dailies={props.dailies} notify={props.notify} onBitti={props.onBitti} />
      <EkCekim slug={props.slug} planId={props.planId} pickup={props.pickup} notify={props.notify} onBitti={props.onBitti} />
      <SeedOnerisi slug={props.slug} planId={props.planId} notify={props.notify} />
    </section>
  );
}
