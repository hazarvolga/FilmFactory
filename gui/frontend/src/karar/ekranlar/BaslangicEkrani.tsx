import { useCallback, useEffect, useState } from 'react';
import { FIELDS, parseBrief, serializeBrief, type ProjectAspect } from '../../lib/brief';
import { sosyalUygulamaMetni, TUR_SECENEKLERI } from '../../lib/briefTemel';
import { briefKaydet, briefOku, formatKaydet, type BriefVerisi } from '../api';
import { CalismaMesaji, CalismaSekmeleri } from '../CalismaBilesenleri';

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
const bolgeleriCoz = (metin: string) =>
  Array.from(new Set(metin.toUpperCase().split(/[,;\s]+/).filter(Boolean)));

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

  const uygula = useCallback((gelen: BriefVerisi) => {
    setVeri(gelen);
    setMd(gelen.brief_md ?? '');
    setBolge(gelen.territory.join(', '));
    setLisans(gelen.h3_lisans_kabul);
    setFormat(gelen.aspect || '16:9');
  }, []);

  const yukle = useCallback(async () => {
    setMesgul(true);
    setHata(null);
    try {
      uygula(await briefOku(slug));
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

  const satirlar = parseBrief(md);
  const alan = ([key, etiket]: readonly [string, string]) => {
    const value = satirlar.find((r) => r.key === key)?.value ?? '';
    const meta = FIELDS.find((f) => f.key === key);
    return (
      <label key={key} className={key === 'amac' ? 'brief-tam-satir' : undefined}>
        <span className="alan-etiket">{etiket}</span>
        {key === 'tur' ? (
          <select className="giris" disabled={saltOkunur} value={value} onChange={(e) => setMd(alanYaz(md, key, etiket, e.target.value))}>
            <option value="">Tür seçin</option>
            {value && !TUR_SECENEKLERI.some((tur) => tur === value) && <option>{value}</option>}
            {TUR_SECENEKLERI.map((tur) => <option key={tur}>{tur}</option>)}
          </select>
        ) : (
          <input className="giris" value={value} readOnly={saltOkunur}
            placeholder={meta?.placeholder} onChange={(e) => setMd(alanYaz(md, key, etiket, e.target.value))} />
        )}
      </label>
    );
  };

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
                {veri.brief_gate_error && <p className="muted">{veri.brief_gate_error}</p>}
                <div className="brief-alanlari">
                  {TEMEL.map(alan)}
                  <label>
                    <span className="alan-etiket">Film en-boy oranı</span>
                    <select className="giris" disabled={saltOkunur} value={format} onChange={(e) => setFormat(e.target.value)}>
                      {!FORMATLAR.some((f) => f === format) && <option>{format}</option>}
                      {FORMATLAR.map((f) => <option key={f}>{f}</option>)}
                    </select>
                  </label>
                  <span className="muted">{veri.fps} fps · {veri.content_line_count} dolu brief satırı</span>
                </div>
                <details>
                  <summary>Yaratıcı ve teknik ayrıntılar</summary>
                  <div className="brief-alanlari">{AYRINTILAR.map(alan)}</div>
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
    </section>
  );
}
