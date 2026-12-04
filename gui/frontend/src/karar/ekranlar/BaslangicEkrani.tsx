import { useCallback, useEffect, useRef, useState } from 'react';
import { parseBrief, serializeBrief, type ProjectAspect } from '../../lib/brief';
import {
  dramaturjiPaketi, ondalikTr, sosyalUygulamaMetni, tempoDurumu, TUR_SECENEKLERI, turSecimi,
} from '../../lib/briefTemel';
import {
  briefKaydet, briefOku, briefTaslakIste, formatKaydet, oneriTazeligiOku, senaryodanOneriIste,
  type BriefVerisi, type OneriKaynagi, type SenaryodanOneri,
} from '../api';
import { CalismaMesaji, CalismaSekmeleri } from '../CalismaBilesenleri';
import { BriefAlani } from './BriefAlani';
import { BriefOneriPenceresi } from './BriefOneriPenceresi';
import { degerleriYaz, oneriPlani, taslakUygula, type OneriPlani } from './briefTaslak';

export type BaslangicSekme = 'temel' | 'lisans';
const TEMEL = [
  ['tur', 'Tür'], ['yayin', 'Yayın hedefi'], ['amac', 'Amaç'], ['sure', 'Süre hedefi'],
  ['plan', 'Tahmini plan sayısı'], ['platform', 'Platform ve en-boy oranı'], ['gpu', 'GPU bütçesi'],
] as const;
const AYRINTILAR = [
  ['izleyici', 'İzleyici'], ['ton', 'Ton / duygu'], ['kurgu', 'Kurgu / yönetmen tarzı'],
  ['referans', 'Referanslar'], ['zorunlu', 'Zorunlu içerik'], ['yasak', 'Yasaklar'],
  ['ses', 'Ses'], ['muzik', 'Müzik'], ['teslim', 'Teslim'],
] as const;
const FORMATLAR = ['16:9', '21:9', '9:16'] as const;
const MAX_ANLATIM = 30000;
const bolgeleriCoz = (metin: string) =>
  Array.from(new Set(metin.toUpperCase().split(/[,;\s]+/).filter(Boolean)));

const BRIEF_ALAN_SAYISI = 5;

/** Arka ucun "Brief eksik (n/5 satir)" cümlesini sade Türkçeye çevirir; arka uç metni değişmez. */
export function briefEksikCumlesi(ham: string): string {
  const eslesme = /\((\d+)\s*\/\s*(\d+)/.exec(ham);
  if (!eslesme) return "Brief'te temel bilgiler eksik; çekimden önce doldurun.";
  const eksik = Math.max(Number(eslesme[2] ?? BRIEF_ALAN_SAYISI) - Number(eslesme[1]), 1);
  return `Brief'te ${eksik} temel bilgi eksik; çekimden önce doldurun.`;
}

function alanYaz(md: string, key: string, etiket: string, deger: string) {
  const satir = parseBrief(md).find((r) => r.key === key);
  if (satir) return serializeBrief(md, { [satir.index]: deger });
  const temiz = deger.trim();
  return temiz ? `${md.trimEnd()}\n- ${etiket}: ${temiz}\n` : md;
}

export function BaslangicEkrani({ slug, sekme, onSekme, onDegisti, onKirli, saltOkunur = false }: {
  slug: string;
  sekme: BaslangicSekme;
  onSekme: (sekme: BaslangicSekme) => void;
  onDegisti?: () => void;
  onKirli?: (kirli: boolean) => void;
  saltOkunur?: boolean;
}) {
  const [veri, setVeri] = useState<BriefVerisi | null>(null);
  const [md, setMd] = useState('');
  const [bolge, setBolge] = useState('');
  const [lisans, setLisans] = useState(false);
  const [format, setFormat] = useState('16:9');
  const [ham, setHam] = useState(false);
  const [mesgul, setMesgul] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [taslaklar, setTaslaklar] = useState<ReadonlySet<string>>(new Set());
  const [dayanaklar, setDayanaklar] = useState<Record<string, string>>({});
  const [oneriUyari, setOneriUyari] = useState<string[]>([]);
  const [taslakMesgul, setTaslakMesgul] = useState<'taslak' | 'oneri' | null>(null);
  const [bekleyen, setBekleyen] = useState<{ plan: OneriPlani; yanit: SenaryodanOneri } | null>(null);
  const [tazelik, setTazelik] = useState<{ hash?: string; kaynak?: OneriKaynagi | null }>({});
  const [ayrintiAcik, setAyrintiAcik] = useState(false);
  // Uzun model çağrısı sürerken yapılan düzenlemeler ezilmesin: sonuç en güncel metne uygulanır.
  const mdRef = useRef(md);
  mdRef.current = md;
  const taslakRef = useRef(taslaklar);
  taslakRef.current = taslaklar;

  const uygula = useCallback((gelen: BriefVerisi) => {
    setVeri(gelen);
    setMd(gelen.brief_md ?? '');
    setBolge(gelen.territory.join(', '));
    setLisans(gelen.h3_lisans_kabul);
    setFormat(gelen.aspect || '16:9');
    setTaslaklar(new Set());
  }, []);

  const yukle = useCallback(async () => {
    setMesgul(true);
    setHata(null);
    try {
      uygula(await briefOku(slug));
      oneriTazeligiOku(slug)
        .then((st) => setTazelik({ hash: st.senaryo_hash, kaynak: st.oneri_kaynak }))
        .catch(() => setTazelik({}));
    } catch (err) {
      setHata(err instanceof Error ? err.message : 'Brief okunamadı.');
    } finally {
      setMesgul(false);
    }
  }, [slug, uygula]);

  useEffect(() => { void yukle(); }, [yukle]);
  const briefKirli = !!veri && md !== veri.brief_md;
  const lisansKirli = !!veri && (bolge !== veri.territory.join(', ') || lisans !== veri.h3_lisans_kabul);
  const formatKirli = !!veri && format !== veri.aspect;
  const kirli = briefKirli || lisansKirli || formatKirli;
  useEffect(() => { onKirli?.(kirli || (mesgul && !!veri)); }, [kirli, mesgul, onKirli, veri]);

  const kaydet = async () => {
    if (mesgul || saltOkunur || !veri) return;
    setMesgul(true);
    setHata(null);
    setBildirim(null);
    let briefKaydedildi = false;
    try {
      const territory = bolgeleriCoz(bolge);
      let guncel = veri;
      let sosyal = false;
      if (briefKirli || lisansKirli) {
        const brief_md = alanYaz(md, 'bolge', 'Gösterim bölgesi', territory.join(', '));
        const yanit = await briefKaydet(slug, { brief_md, territory, h3_lisans_kabul: lisans });
        guncel = yanit.brief ?? await briefOku(slug);
        uygula(guncel);
        briefKaydedildi = true;
        sosyal = Boolean(yanit.sosyal_uygulama);
        setBildirim(['Brief kaydedildi.', sosyalUygulamaMetni(yanit.sosyal_uygulama)].filter(Boolean).join(' '));
      }
      if (!sosyal && formatKirli && format !== guncel.aspect) {
        setFormat(format);
        const sonuc = await formatKaydet(slug, format as ProjectAspect);
        setVeri({ ...guncel, aspect: sonuc.aspect });
        setFormat(sonuc.aspect);
        setBildirim(briefKaydedildi ? 'Brief ve film formatı kaydedildi.' : 'Film formatı kaydedildi.');
      }
      onDegisti?.();
    } catch (err) {
      const neden = err instanceof Error ? err.message : 'Kayıt başarısız.';
      setHata(briefKaydedildi ? `Brief kaydedildi. Film formatı değiştirilemedi. ${neden}` : neden);
      if (briefKaydedildi) onDegisti?.();
    } finally {
      setMesgul(false);
    }
  };

  const alanDegis = (key: string, etiket: string, deger: string) => {
    setMd(alanYaz(md, key, etiket, deger));
    if (taslaklar.has(key)) setTaslaklar(new Set([...taslaklar].filter((k) => k !== key)));
  };

  const taslakDoldur = async () => {
    if (!veri?.anlatim.trim() || taslakMesgul) return;
    setTaslakMesgul('taslak');
    setHata(null);
    setBildirim(null);
    try {
      const yanit = await briefTaslakIste(slug, veri.anlatim);
      const sonuc = taslakUygula(mdRef.current, yanit.fields ?? {});
      setMd(sonuc.md);
      setTaslaklar(new Set([...taslakRef.current, ...sonuc.anahtarlar]));
      if (sonuc.anahtarlar.length) setAyrintiAcik(true);
      setBildirim(`${sonuc.anahtarlar.length} alan dolduruldu; dolu alanlara dokunulmadı.`);
    } catch (err) {
      setHata(err instanceof Error ? err.message : 'Taslak hazırlanamadı.');
    } finally {
      setTaslakMesgul(null);
    }
  };

  const oneriUygula = (degerler: Record<string, string>, yanit: SenaryodanOneri) => {
    const anahtarlar = Object.keys(degerler);
    if (anahtarlar.length) {
      setMd(degerleriYaz(mdRef.current, degerler));
      setTaslaklar(new Set([...taslakRef.current, ...anahtarlar]));
      setAyrintiAcik(true);
    }
    setDayanaklar(yanit.dayanaklar ?? {});
    setOneriUyari(yanit.uyarilar ?? []);
    if (yanit.kaynak) setTazelik((t) => ({ ...t, kaynak: yanit.kaynak }));
    setBildirim(anahtarlar.length
      ? `${anahtarlar.length} alan senaryodan önerildi. Kontrol edip "Brief'i kaydet" deyin.`
      : 'Senaryodan yeni bir öneri çıkmadı; dolu alanlara dokunulmadı.');
  };

  const senaryodanOner = async () => {
    if (taslakMesgul) return;
    setTaslakMesgul('oneri');
    setHata(null);
    setBildirim(null);
    try {
      const yanit = await senaryodanOneriIste(slug);
      const plan = oneriPlani(mdRef.current, yanit.fields ?? {}, taslakRef.current);
      if (plan.cakismalar.length) setBekleyen({ plan, yanit });
      else oneriUygula(plan.doldur, yanit);
    } catch (err) {
      setHata(err instanceof Error ? err.message : 'Senaryodan öneri hazırlanamadı.');
    } finally {
      setTaslakMesgul(null);
    }
  };

  const bekleyeniKapat = (degistir: boolean) => {
    if (!bekleyen) return;
    const { plan, yanit } = bekleyen;
    setBekleyen(null);
    const ezilen = degistir ? Object.fromEntries(plan.cakismalar.map((c) => [c.anahtar, c.onerilen])) : {};
    oneriUygula({ ...plan.doldur, ...ezilen }, yanit);
  };

  const satirlar = parseBrief(md);
  const ekSatirlar = satirlar.filter((r) => !r.key && r.label);
  const degerOf = (key: string) => satirlar.find((r) => r.key === key)?.value ?? '';
  const oneriBayat = Boolean(tazelik.kaynak && tazelik.hash && tazelik.kaynak.hash !== tazelik.hash);
  const tempo = tempoDurumu(degerOf('sure'), degerOf('plan'));
  const alan = ([key, etiket]: readonly [string, string]) => {
    const value = degerOf(key);
    if (key === 'tur') {
      return (
        <div key={key} className="brief-alan brief-tam-satir">
          <span id="baslangic-tur-etiket" className="alan-etiket">{etiket}</span>
          <div className="row tur-cipleri" role="group" aria-labelledby="baslangic-tur-etiket">
            {TUR_SECENEKLERI.map((tur) => (
              <button key={tur} type="button" className={`btn small${value === tur ? ' secili' : ''}`} aria-pressed={value === tur}
                disabled={saltOkunur} onClick={() => alanDegis(key, etiket, tur)}>{tur}</button>
            ))}
          </div>
          {value && !TUR_SECENEKLERI.some((tur) => tur === value) && (
            <span className="kucuk muted">Kayıtlı tür: &quot;{value}&quot; (listede yok). Bir çip seçerseniz değişir.</span>
          )}
        </div>
      );
    }
    return (
      <BriefAlani key={key} anahtar={key} etiket={etiket} deger={value} saltOkunur={saltOkunur}
        taslak={taslaklar.has(key)} dayanak={dayanaklar[key]} tamSatir={key === 'amac'}
        onDegis={(v) => alanDegis(key, etiket, v)} />
    );
  };

  const anlatimVar = Boolean(veri?.anlatim.trim());
  const taslakSatiri = !saltOkunur && (
    <div className="row brief-taslak-satiri">
      {anlatimVar ? (
        <>
          <span className="muted">Anlatımınızdan Başlangıç'ın yalnızca boş alanları doldurulur; dolu alanlara dokunulmaz. Hiçbir şey siz kaydedene kadar yazılmaz.</span>
          <button className="btn small" type="button" disabled={!!taslakMesgul || (veri?.anlatim.length ?? 0) > MAX_ANLATIM}
            onClick={() => void taslakDoldur()}>
            {taslakMesgul === 'taslak' ? 'Hazırlanıyor…' : "Brief'ten Başlangıç alanlarını doldur"}
          </button>
        </>
      ) : <span className="muted">Önce Hikâye ekranında filmi anlatın; taslak oradaki anlatımdan hazırlanır.</span>}
      <button className="btn small" type="button" disabled={!!taslakMesgul} onClick={() => void senaryodanOner()}>
        {taslakMesgul === 'oneri' ? 'Öneriler hazırlanıyor…' : 'Senaryodan ton & kurgu öner'}
      </button>
    </div>
  );

  const yenile = (
    <button className="btn small" type="button" disabled={mesgul || kirli} onClick={() => void yukle()}>
      Yenile
    </button>
  );

  if (!veri) {
    return <div className="card calisma-form"><CalismaMesaji hata={hata} />{mesgul ? <p role="status">Brief yükleniyor…</p> : yenile}</div>;
  }

  return (
    <section aria-label="Başlangıç çalışma alanı" className="studyo-bolum">
      <CalismaMesaji hata={hata} bildirim={bildirim} />
      <fieldset className="calisma-fieldset" disabled={mesgul}>
        <CalismaSekmeleri ad="Başlangıç bölümleri" secili={sekme} onSec={onSekme}
          sekmeler={[
            ['temel', 'Temel Bilgiler', (
              <div className="card calisma-form">
                {veri.brief_gate_error && <p className="muted">{briefEksikCumlesi(veri.brief_gate_error)}</p>}
                {taslakSatiri}
                {oneriUyari.length > 0 && <ul className="muted" role="status">{oneriUyari.map((u) => <li key={u}>{u}</li>)}</ul>}
                {oneriBayat && !saltOkunur && (
                  <div className="row uyari-kutu" role="status">
                    <span>Senaryo değişti, önerileri güncelle?</span>
                    <button className="btn small" type="button" disabled={!!taslakMesgul} onClick={() => void senaryodanOner()}>Güncelle</button>
                  </div>
                )}
                <div className="brief-alanlari">
                  {TEMEL.map(alan)}
                  <label>
                    <span className="alan-etiket">Film en-boy oranı</span>
                    <select className="giris" disabled={saltOkunur} value={format} onChange={(e) => setFormat(e.target.value)}>
                      {!FORMATLAR.some((f) => f === format) && <option>{format}</option>}
                      {FORMATLAR.map((f) => <option key={f}>{f}</option>)}
                    </select>
                  </label>
                  <span className="muted brief-tam-satir">{veri.fps} fps · {veri.content_line_count} dolu brief satırı</span>
                </div>
                <div className="muted">
                  {tempo && (
                    <p data-testid="tempo-ipucu">
                      Ortalama plan süresi {ondalikTr(tempo.ortalamaSn)} sn · {tempo.tutarli ? 'tempo tutarlı' : 'tempo sıra dışı, süreyi ya da plan sayısını gözden geçirin'}
                    </p>
                  )}
                  <p>Dramaturji paketi: <span className="mono">{dramaturjiPaketi(turSecimi(md))}</span></p>
                </div>
                <details open={ayrintiAcik} onToggle={(e) => setAyrintiAcik(e.currentTarget.open)}>
                  <summary>Yaratıcı ve teknik ayrıntılar</summary>
                  <div className="brief-alanlari">{AYRINTILAR.map(alan)}</div>
                  {ekSatirlar.length > 0 && (
                    <div className="brief-alanlari" aria-label="Bu filme özel notlar">
                      <span className="alan-etiket brief-tam-satir">Bu filme özel notlar (brief dosyasındaki ek satırlar)</span>
                      {ekSatirlar.map((r) => (
                        <label key={r.index}>
                          <span className="alan-etiket">{r.label}</span>
                          <input className="giris" value={r.value} readOnly={saltOkunur}
                            onChange={(e) => setMd(serializeBrief(md, { [r.index]: e.target.value }))} />
                        </label>
                      ))}
                    </div>
                  )}
                </details>
                <details onToggle={(e) => setHam(e.currentTarget.open)}>
                  <summary>Brief metni</summary>
                  {ham && <textarea className="calisma-metin mono" aria-label="Brief metni" rows={8}
                    value={md} readOnly={saltOkunur} onChange={(e) => setMd(e.target.value)} />}
                </details>
                {saltOkunur && veri.anlatim && <details><summary>Kaydedilmiş anlatım</summary><p className="kayitli-metin">{veri.anlatim}</p></details>}
              </div>
            )],
            ['lisans', 'Bölge ve Lisans', (
              <div className="card calisma-form">
                {veri.h3_gate_error && <p className="muted">{veri.h3_gate_error}</p>}
                <label>
                  <span className="alan-etiket">Gösterim bölgesi</span>
                  <input className="giris mono" placeholder="TR, DE" value={bolge}
                    readOnly={saltOkunur} onChange={(e) => setBolge(e.target.value)} />
                </label>
                {veri.h3_gerekli && (
                  <label className="onay-satir">
                    <input type="checkbox" disabled={saltOkunur} checked={lisans} onChange={(e) => setLisans(e.target.checked)} />
                    MiniMax H3 lisans koşullarını kabul ediyorum
                  </label>
                )}
              </div>
            )],
          ]}
        />
      </fieldset>
      {!saltOkunur && <div className="row">
        <button className="btn main" type="button" disabled={mesgul || !kirli} onClick={() => void kaydet()}>
          {mesgul ? 'Kaydediliyor…' : "Brief'i kaydet"}
        </button>
        {yenile}
      </div>}
      {bekleyen && <BriefOneriPenceresi cakismalar={bekleyen.plan.cakismalar}
        onKoru={() => bekleyeniKapat(false)} onDegistir={() => bekleyeniKapat(true)} />}
    </section>
  );
}
