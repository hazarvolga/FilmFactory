import { useMemo, useState, type JSX } from 'react';
import { LinksTab } from '../../components/story/LinksTab';
import { HazirlikOzeti, usePlanHazirlik } from '../../components/story/PlanHazirlik';
import { SahneZenginlestir } from '../../components/story/SahneZenginlestir';
import type { PlanIceAktarSonuc, Scene, Story, Suggestion } from '../../lib/story';
import { EskiUyum } from '../eskiUyum';
import { SahneKarti } from './SahneKarti';
import { durumEtiketi } from './hikayeYardimci';

export interface SenaryoPaneliProps {
  slug: string;
  story: Story;
  sahneler: Scene[];
  mesgul: string | null;
  kirli: boolean;
  senaryoKirli: boolean;
  anlatimKirli: boolean;
  dogrudan: boolean;
  sinopsisHazir: boolean;
  aktarim: PlanIceAktarSonuc | null;
  yenidenYazNo: number | null;
  yenidenYazNotu: string;
  senaryoOnayNotu: string;
  /** Kontroller ve kayıtsız öğe eklendiğinde Kimlikler sekmesinin yeniden okunması için. */
  onSurekliligeEklendi: () => void;
  onBildirim: (m: string) => void;
  onSekme: (s: 'anlatim' | 'sinopsis' | 'karakterler') => void;
  onHikaye: (s: Story) => void;
  onPlanAktar: (yaz: boolean) => void;
  onShotlistAktar: (yaz: boolean) => Promise<number | null>;
  onSahneListesi: () => void;
  onAyrinti: (yeniden: boolean) => void;
  onKaydet: () => void;
  onOnayla: () => void;
  onOnayNotu: (m: string) => void;
  onSahneGuncelle: (i: number, yama: Partial<Scene>) => void;
  onSahneTasi: (i: number, yon: -1 | 1) => void;
  onSahneSil: (i: number) => void;
  onYenidenYazNotu: (m: string) => void;
  onYenidenYazNo: (no: number | null) => void;
  onYenidenYaz: (no: number) => void;
  onKayitsizEkle: (o: Suggestion) => void | Promise<void>;
}

/** Sahneler ve Senaryo sekmesi: eski Studio'nun Senaryo kartları (zenginleştirme, hazırlık, içe aktarma) ve altta Kontroller. */
export function SenaryoPaneli(p: SenaryoPaneliProps): JSX.Element {
  const { story, sahneler, mesgul, kirli } = p;
  const senaryoDurum = story.senaryo?.durum ?? 'yok';
  const senRozet = durumEtiketi(senaryoDurum);
  const hazirlik = usePlanHazirlik(p.slug, `${story.senaryo.zaman}|${story.senaryo.sahne}`);
  const planHaritasi = useMemo(() => new Map((hazirlik?.planlar ?? []).map((x) => [x.id, x])), [hazirlik]);
  const [shotlistOnizleme, setShotlistOnizleme] = useState<number | null>(null);
  const [kontrolAcik, setKontrolAcik] = useState(false);

  const ust = (
    <div className="card panel-baslik">
      <div>
        <strong>Senaryo sahneleri</strong>
        <div className="kucuk muted">
          {`${story.senaryo.detayli}/${story.senaryo.sahne} sahne metni yazılı`}
          {story.senaryo.kaynak === 'shotlist' ? ' · içe aktarıldı' : ''}
        </div>
      </div>
      <div className="row">
        <span className={`rozet${senRozet.sinif ? ` ${senRozet.sinif}` : ''}`}>{senRozet.metin}</span>
        {sahneler.length === 0 && p.dogrudan ? (
          <button type="button" className="btn main small" disabled={kirli || mesgul !== null}
            onClick={() => p.onPlanAktar(false)}>Plan ve sahneleri önizle</button>
        ) : sahneler.length === 0 ? (
          <>
            <button type="button" className="btn main small" disabled={kirli || !p.sinopsisHazir || mesgul !== null}
              onClick={p.onSahneListesi}>
              {mesgul === 'sahneler-uret' ? 'Üretiliyor...' : 'Sahne listesi üret'}
            </button>
            <button type="button" className="btn small" disabled={mesgul !== null}
              onClick={() => void p.onShotlistAktar(false).then(setShotlistOnizleme)}>Mevcut plandan içe aktar</button>
          </>
        ) : (
          <>
            {(story.senaryo.detayli < story.senaryo.sahne || senaryoDurum === 'bayat') && (
              <button type="button" className="btn main small" disabled={kirli || !p.sinopsisHazir || mesgul !== null}
                onClick={() => p.onAyrinti(senaryoDurum === 'bayat')}>
                {mesgul === 'senaryo-uret' ? 'Üretiliyor…' : senaryoDurum === 'bayat' ? 'İlk geçişi yeniden üret' : 'İlk geçiş ayrıntılarını üret'}
              </button>
            )}
            <button type="button" className="btn small" disabled={!p.senaryoKirli || mesgul !== null} onClick={p.onKaydet}>
              {mesgul === 'senaryo-kaydet' ? 'Kaydediliyor...' : 'Senaryoyu kaydet'}
            </button>
          </>
        )}
      </div>
    </div>
  );

  return (
    <div className="studyo-bolum">
      {ust}
      {sahneler.length === 0 && !p.dogrudan && (
        <p className="kucuk muted">
          Henüz senaryo yok. Onaylı sinopsisten sahne listesi yazılır; her sahne yalnız kayıtlı karakter, mekân, saat ve nesnelerle bağlanır.
          Planları zaten olan bir filmse mevcut planlardan sahne kurabilirsiniz.
        </p>
      )}
      {shotlistOnizleme !== null && (
        <div className="card calisma-form" role="status">
          <span>{shotlistOnizleme} plandan {shotlistOnizleme} sahne kurulabilir (anlatımdaki pik satırlarından Türkçe başlık alınır). Yazılsın mı?</span>
          <div className="row">
            <button type="button" className="btn main small" disabled={mesgul !== null}
              onClick={() => void p.onShotlistAktar(true).then(() => setShotlistOnizleme(null))}>Yaz</button>
            <button type="button" className="btn small" onClick={() => setShotlistOnizleme(null)}>Vazgeç</button>
          </div>
        </div>
      )}
      {!p.sinopsisHazir && sahneler.length === 0 && (
        <div className="uyari-kutu row">
          <span>{p.anlatimKirli || !story.anlatim.var ? 'Önce anlatımı kaydedin.' : 'Sahne listesi için sinopsisi onaylayın.'}</span>
          <button type="button" className="btn small" onClick={() => p.onSekme(p.anlatimKirli || !story.anlatim.var ? 'anlatim' : 'sinopsis')}>
            {p.anlatimKirli || !story.anlatim.var ? 'Anlatım’ı aç' : 'Sinopsis’i aç'}
          </button>
        </div>
      )}
      {p.aktarim && (
        <div className="card calisma-form" role="status">
          <strong>Önizleme · {p.aktarim.planlar.length} plan, {p.aktarim.sahneler} sahne</strong>
          {p.aktarim.planlar.length > 0 && <p className="mono">{p.aktarim.planlar.join(', ')}</p>}
          {p.aktarim.atlanan.map((a) => <p key={a.id}>{a.id} · {a.neden}</p>)}
          {p.aktarim.planlar.length || p.aktarim.sahneler ? (
            <div><button className="btn main" type="button" disabled={kirli || mesgul !== null}
              onClick={() => p.onPlanAktar(true)}>Plan ve sahneleri aktar</button></div>
          ) : <p>Aktarılacak yeni plan veya sahne yok.</p>}
        </div>
      )}
      {sahneler.some((x) => x.zenginlestirildi === false) && (
        <EskiUyum>
          <SahneZenginlestir slug={p.slug} kirli={p.senaryoKirli} notify={p.onBildirim} onYazildi={p.onHikaye}
            onKimliklereGit={() => p.onSekme('karakterler')} />
        </EskiUyum>
      )}
      {hazirlik && sahneler.length > 0 && <EskiUyum><HazirlikOzeti h={hazirlik} /></EskiUyum>}
      {senaryoDurum === 'bayat' && (
        <div className="uyari-kutu">Sinopsis değişti, senaryo bayat. Sahneleri gözden geçirip kaydedin ya da yeniden üretin.</div>
      )}
      {sahneler.length > 0 && story.senaryo.detayli < story.senaryo.sahne && (
        <p className="kucuk muted">Senaryoyu onaylamak için önce &apos;İlk geçiş ayrıntılarını üret&apos;i çalıştırın.</p>
      )}
      {mesgul === 'senaryo-uret' && <p className="kucuk muted" role="status">Sahneler tek tek yazılıyor… sahne başına birkaç saniye.</p>}

      {sahneler.length > 0 && (
        <div className="adim-kart-listesi">
          {sahneler.map((s, idx) => (
            <SahneKarti key={s.id || `sahne-${s.no}-${idx}`} sahne={s} sira={idx} toplam={sahneler.length}
              mesgul={mesgul} yenidenYazilabilir={p.sinopsisHazir && !p.senaryoKirli}
              notAcik={p.yenidenYazNo === s.no} not={p.yenidenYazNotu}
              plan={planHaritasi.get((s.planlar || [])[0] || '')}
              onKayitsizEkle={(o) => void p.onKayitsizEkle(o)}
              onGuncelle={(yama) => p.onSahneGuncelle(idx, yama)} onTasi={(yon) => p.onSahneTasi(idx, yon)}
              onSil={() => p.onSahneSil(idx)} onNot={p.onYenidenYazNotu}
              onNotAc={() => { p.onYenidenYazNo(s.no); p.onYenidenYazNotu(''); }}
              onNotKapat={() => { p.onYenidenYazNo(null); p.onYenidenYazNotu(''); }}
              onYenidenYaz={() => p.onYenidenYaz(s.no)} />
          ))}
        </div>
      )}

      {sahneler.length > 0 && senaryoDurum !== 'onayli' && !kirli && story.senaryo.detayli === story.senaryo.sahne && (
        <details className="card">
          <summary>Senaryoyu ayrıca onayla</summary>
          <label className="alan-etiket" htmlFor="hikaye-senaryo-onay">Senaryo yönetmen onay notu</label>
          <input id="hikaye-senaryo-onay" className="not" placeholder="Örn. Sahneler ve tempo onaylı"
            value={p.senaryoOnayNotu} onChange={(e) => p.onOnayNotu(e.target.value)} />
          <button type="button" className="btn main" disabled={!p.senaryoOnayNotu.trim() || mesgul !== null} onClick={p.onOnayla}>
            {mesgul === 'senaryo-onayla' ? 'Onaylanıyor...' : 'Senaryoyu onayla'}
          </button>
        </details>
      )}
      {senaryoDurum === 'onayli' && story.senaryo?.onay?.not && (
        <p className="kucuk ok">Senaryo onay notu: {story.senaryo.onay.not}</p>
      )}

      <details className="card" onToggle={(e) => setKontrolAcik(e.currentTarget.open)}>
        <summary>Kontroller (bağlantı denetimi)</summary>
        {kontrolAcik && (
          <EskiUyum>
            <LinksTab slug={p.slug} refreshKey={`${story.senaryo.zaman}|${story.senaryo.sahne}|${story.senaryo.durum}`}
              onAddEntity={async (o) => { await p.onKayitsizEkle(o); }} senaryoDurum={senaryoDurum}
              onGoContinuity={() => p.onSekme('karakterler')}
              notify={(m) => { p.onBildirim(m); p.onSurekliligeEklendi(); }} />
          </EskiUyum>
        )}
      </details>
    </div>
  );
}
