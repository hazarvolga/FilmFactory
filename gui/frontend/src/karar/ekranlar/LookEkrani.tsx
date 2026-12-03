import { useCallback, useEffect, useRef, useState, type JSX } from 'react';
import {
  applyProfil,
  DNA_FIELDS,
  GORSEL_PROFILLER,
  profilBul,
  readField,
  readProfilId,
  writeField,
  type Dna,
  type DnaField,
  type LookDnaState,
} from '../../lib/lookDna';
import type { OneriSonucu } from './KimliklerEkrani';
import { OneriPenceresi, type OneriCakisma } from '../../components/OneriPenceresi';
import { EskiUyum } from '../eskiUyum';

/** Hikâye ekranındaki Look sekmeleri; verilmezse dört bölüm birlikte gösterilir. */
export type LookBolum = 'profil' | 'kamera' | 'lens' | 'isik';
export interface LookApi {
  /** Look DNA önerisini YALNIZ boş alanlara taslak olarak ekler; kaydetmez. Kilitliyse adet 0, atlandi true. */
  oneriIste: () => Promise<OneriSonucu & { atlandi?: boolean }>;
}

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

const HEX_RENK_RE = /^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;

async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  });
  if (resp.ok) {
    return (await resp.json()) as T;
  }
  let detail: string | null = null;
  try {
    const veri = (await resp.json()) as { detail?: unknown };
    if (typeof veri?.detail === 'string' && veri.detail.trim()) {
      detail = veri.detail.trim();
    }
  } catch {
    // JSON olmayan hata govdesi yoksayilir
  }
  throw new Error(detail || `HTTP ${resp.status}`);
}

function paletOku(dna: Dna): string[] {
  const aday = dna.renk_paleti ?? dna.palet;
  if (Array.isArray(aday)) {
    return aday
      .map((x) => String(x).trim())
      .filter((x) => HEX_RENK_RE.test(x));
  }
  return [];
}

function listeOku(deger: unknown): string {
  if (!Array.isArray(deger)) return '';
  return deger.map((x) => String(x)).join(', ');
}

function metinListeCoz(ham: string): string[] {
  return ham
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

function sayiListeCoz(ham: string): number[] {
  return ham
    .split(/[,;\s]+/)
    .map((s) => Number(s.trim()))
    .filter((n) => Number.isFinite(n) && n > 0);
}

const GRUP_BASLIKLARI: { id: string; bolum: LookBolum; baslik: string; alanlar: DnaField[] }[] = [
  {
    id: 'yonetmen_dili',
    bolum: 'kamera',
    baslik: 'Kamera Dili ve Ritim',
    alanlar: DNA_FIELDS.filter((f) => f.group === 'yonetmen_dili'),
  },
  {
    id: 'dp_lens_kilidi',
    bolum: 'lens',
    baslik: 'Lens, Kadraj ve Renk Nötrlüğü',
    alanlar: DNA_FIELDS.filter((f) => f.group === 'dp_lens_kilidi'),
  },
  {
    id: 'isik_profili',
    bolum: 'isik',
    baslik: 'Işık Profili',
    alanlar: DNA_FIELDS.filter((f) => f.group === 'isik_profili'),
  },
];

export function LookEkrani({ slug, onDegisti, bolum, onKirli, onHazir, onKaydedildi, enBoyIpucu = '' }: EkranBilesenProps & {
  /** Projenin brief'teki en-boy oranı: boş en-boy alanında "(brief'ten)" ipucu olur. */
  enBoyIpucu?: string;
  bolum?: LookBolum;
  onKirli?: (kirli: boolean) => void;
  onHazir?: (api: LookApi) => void;
  onKaydedildi?: () => void;
}): JSX.Element {
  const goster = (b: LookBolum) => !bolum || bolum === b;
  const base = `/api/projects/${encodeURIComponent(slug)}/look-dna`;
  const [durum, setDurum] = useState<LookDnaState | null>(null);
  const [taslak, setTaslak] = useState<Dna>({});
  const [yeniRenk, setYeniRenk] = useState('#e8a13a');
  const [kilitNotu, setKilitNotu] = useState('');
  const [acmaNedeni, setAcmaNedeni] = useState('');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const uygula = useCallback((s: LookDnaState) => {
    setDurum(s);
    setTaslak(s.var ? s.dna : s.sablon);
  }, []);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const veri = await istekJson<LookDnaState>(base);
      uygula(veri);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Look DNA okunamadı');
    } finally {
      setYukleniyor(false);
    }
  }, [base, uygula]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const calistir = async (
    anahtar: string,
    fn: () => Promise<LookDnaState>,
    mesaj: string,
    degisti = true,
  ): Promise<boolean> => {
    setMesgul(anahtar);
    setHata(null);
    setBildirim(null);
    try {
      const sonuc = await fn();
      uygula(sonuc);
      setBildirim(mesaj);
      if (degisti) onDegisti?.();
      return true;
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Look DNA işlemi başarısız');
      return false;
    } finally {
      setMesgul(null);
    }
  };

  const sonDurum = useRef(durum);
  sonDurum.current = durum;
  const sonTaslak = useRef(taslak);
  sonTaslak.current = taslak;
  /** Öneriyi en güncel taslağa yazar (model çalışırken yapılan düzenleme ezilmesin): `ez` değilse yalnız boş alanlar. */
  const oneriUygula = useCallback((res: { dna: Dna }, ez: boolean): number => {
    const onceki = sonTaslak.current;
    let sonraki: Dna = { ...onceki };
    let adet = 0;
    const profil = readProfilId(res.dna);
    if (profil && (ez || !readProfilId(onceki))) {
      const yd = sonraki.yonetmen_dili && typeof sonraki.yonetmen_dili === 'object' ? (sonraki.yonetmen_dili as Dna) : {};
      sonraki = { ...sonraki, yonetmen_dili: { ...yd, referans_etiket: profil } };
      adet += 1;
    }
    for (const f of DNA_FIELDS) {
      const val = readField(res.dna, f).trim();
      if (val && (ez || !readField(onceki, f).trim())) {
        sonraki = writeField(sonraki, f, val);
        adet += 1;
      }
    }
    const oneriPalet = paletOku(res.dna);
    if (oneriPalet.length > 0 && (ez || paletOku(onceki).length === 0)) {
      sonraki = { ...sonraki, renk_paleti: oneriPalet };
      adet += 1;
    }
    sonTaslak.current = sonraki;
    setTaslak(sonraki);
    return adet;
  }, []);
  /** Eski Studio: tüm alanlar doluyken öneri farklıysa yönetmene sorulur (Mevcutları koru / Önerilerle değiştir). */
  const [bekleyenOneri, setBekleyenOneri] = useState<{ dna: Dna; cakismalar: OneriCakisma[] } | null>(null);

  const oneriIste = useCallback(async (): Promise<OneriSonucu & { atlandi?: boolean }> => {
    if (sonDurum.current?.kilitli) return { ok: true, adet: 0, atlandi: true };
    setMesgul('oner');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ dna: Dna; uyarilar: string[] }>(`${base}/suggest`, {
        method: 'POST',
      });
      const adet = oneriUygula(res, false);
      setBildirim('Look DNA önerisi taslağa eklendi. Kontrol edip kaydedin.');
      return { ok: true, adet };
    } catch (err: unknown) {
      const neden = err instanceof Error ? err.message : 'Look DNA önerisi hazırlanamadı';
      setHata(neden);
      return { ok: false, adet: 0, hata: neden };
    } finally {
      setMesgul(null);
    }
  }, [base, oneriUygula]);
  const oner = async () => {
    if (sonDurum.current?.kilitli) return;
    const bosVar = DNA_FIELDS.some((f) => !readField(sonTaslak.current, f).trim());
    if (bosVar) { void oneriIste(); return; }
    setMesgul('oner');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ dna: Dna; uyarilar: string[] }>(`${base}/suggest`, { method: 'POST' });
      const cakismalar = DNA_FIELDS
        .map((f) => ({ etiket: f.label, mevcut: readField(sonTaslak.current, f).trim(), onerilen: readField(res.dna, f).trim() }))
        .filter((c) => c.onerilen && c.onerilen !== c.mevcut);
      if (cakismalar.length > 0) setBekleyenOneri({ dna: res.dna, cakismalar });
      else setBildirim('Mevcut dolu alanlara dokunulmadı.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Look DNA önerisi hazırlanamadı');
    } finally {
      setMesgul(null);
    }
  };

  const hazirBildirildi = useRef(false);
  useEffect(() => {
    if (!durum || hazirBildirildi.current) return;
    hazirBildirildi.current = true;
    onHazir?.({ oneriIste });
  }, [durum, onHazir, oneriIste]);

  const kirli = durum !== null && JSON.stringify(taslak) !== JSON.stringify(durum.var ? durum.dna : durum.sablon);
  useEffect(() => { onKirli?.(kirli || mesgul !== null); }, [kirli, mesgul, onKirli]);

  const kaydet = () =>
    calistir(
      'kaydet',
      () =>
        istekJson<LookDnaState>(base, {
          method: 'PUT',
          body: JSON.stringify({ dna: taslak }),
        }),
      'Look DNA kaydedildi.',
    ).then((ok) => { if (ok) onKaydedildi?.(); });

  const kilitle = () =>
    calistir(
      'kilitle',
      async () => {
        const s = await istekJson<LookDnaState>(`${base}/lock`, {
          method: 'POST',
          body: JSON.stringify({ not_: kilitNotu.trim() }),
        });
        setKilitNotu('');
        return s;
      },
      'Look DNA kilitlendi.',
    );

  const kilidiAc = () =>
    calistir(
      'ac',
      async () => {
        const s = await istekJson<LookDnaState>(`${base}/unlock`, {
          method: 'POST',
          body: JSON.stringify({ neden: acmaNedeni.trim() }),
        });
        setAcmaNedeni('');
        return s;
      },
      'Look DNA kilidi açıldı.',
    );

  if (yukleniyor && !durum) {
    return (
      <div className="card">
        <p className="muted">Look DNA yükleniyor...</p>
      </div>
    );
  }

  const kilitli = Boolean(durum?.kilitli);
  const palet = paletOku(taslak);
  const profilId = readProfilId(taslak);
  const seciliProfil = profilBul(profilId);
  const dpLens =
    taslak.dp_lens_kilidi && typeof taslak.dp_lens_kilidi === 'object'
      ? (taslak.dp_lens_kilidi as Dna)
      : {};
  const isikProfili =
    taslak.isik_profili && typeof taslak.isik_profili === 'object'
      ? (taslak.isik_profili as Dna)
      : {};

  const renkEkle = () => {
    const temiz = yeniRenk.trim();
    if (!HEX_RENK_RE.test(temiz) || palet.includes(temiz)) return;
    setTaslak((onceki) => ({ ...onceki, renk_paleti: [...palet, temiz] }));
  };

  const renkSil = (renk: string) => {
    setTaslak((onceki) => ({
      ...onceki,
      renk_paleti: palet.filter((r) => r !== renk),
    }));
  };

  return (
    <section className="studyo-bolum" aria-label="Look DNA çalışma ekranı">
      <div className="card panel-baslik">
        <div className="row">
          <strong>Look DNA</strong>
          <span
            className={`rozet${kilitli ? ' ok' : durum?.var ? ' vurgu' : ''}`}
          >
            {kilitli ? 'Kilitli' : durum?.var ? 'Taslak' : 'Henüz yok'}
          </span>
          {seciliProfil && <span className="chip">{seciliProfil.ad}</span>}
        </div>
        <div className="row">
          {!kilitli && (
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null}
              onClick={() => void oner()}
            >
              {mesgul === 'oner' ? 'Öneriliyor...' : 'Brief & Kurallardan öner'}
            </button>
          )}
          <button
            type="button"
            className="btn small"
            disabled={yukleniyor || mesgul !== null}
            onClick={() => void yukle()}
          >
            Yenile
          </button>
        </div>
      </div>

      {hata && (
        <div className="uyari-kutu bad-kutu" role="alert">
          {hata}
        </div>
      )}
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      {durum && durum.uyarilar.length > 0 && (
        <div className="uyari-kutu" role="status">
          {durum.uyarilar.map((u) => (
            <div key={u}>{u}</div>
          ))}
        </div>
      )}

      {goster('profil') && <div className="card calisma-form">
        <div className="panel-baslik">
          <strong>Görsel Anlatı Profili & Renk Paleti</strong>
          <span className="kucuk muted">{palet.length} renk örneği</span>
        </div>

        <div>
          <label className="alan-etiket" htmlFor="look-profil-sec">
            Görsel anlatı profili
          </label>
          <select
            id="look-profil-sec"
            className="giris"
            aria-label="Görsel anlatı profili"
            value={profilId}
            disabled={kilitli || mesgul !== null}
            onChange={(e) => setTaslak((onceki) => applyProfil(onceki, e.target.value))}
          >
            <option value="">Profil seçin (boş alanları ön-doldurur)</option>
            {GORSEL_PROFILLER.map((p) => (
              <option key={p.id} value={p.id}>
                {p.ad}
              </option>
            ))}
          </select>
          {seciliProfil && <p className="kucuk muted ust-bosluk">{seciliProfil.ozet}</p>}
        </div>

        <div>
          <span className="alan-etiket">Renk paleti</span>
          {palet.length > 0 ? (
            <>
              <div className="sw" aria-label="Renk paleti swatch şeridi">
                {palet.map((renk) => (
                  <span key={renk} style={{ backgroundColor: renk }} title={renk} />
                ))}
              </div>
              <div className="row">
                {palet.map((renk) => (
                  <span key={`tag-${renk}`} className="chip mono">
                    {renk}
                    {!kilitli && (
                      <button
                        type="button"
                        className="btn ghost small"
                        style={{ padding: '0 4px', marginLeft: 4 }}
                        aria-label={`${renk} rengini kaldır`}
                        onClick={() => renkSil(renk)}
                      >
                        ×
                      </button>
                    )}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <p className="kucuk muted">Henüz renk paleti tanımlanmadı.</p>
          )}
          {!kilitli && (
            <div className="row ust-bosluk">
              <input
                className="giris mono"
                style={{ maxWidth: 160 }}
                aria-label="Yeni palet rengi"
                placeholder="#e8a13a"
                value={yeniRenk}
                onChange={(e) => setYeniRenk(e.target.value)}
              />
              <button
                type="button"
                className="btn small"
                disabled={!HEX_RENK_RE.test(yeniRenk.trim()) || mesgul !== null}
                onClick={renkEkle}
              >
                + Renk ekle
              </button>
            </div>
          )}
        </div>
      </div>}

      <div className={bolum ? undefined : 'look3'}>
        {GRUP_BASLIKLARI.filter((grup) => goster(grup.bolum)).map((grup) => (
          <div key={grup.id} className="card calisma-form">
            <strong>{grup.baslik}</strong>
            {grup.alanlar.map((f) => (
              <div key={`${f.group}.${f.key}`}>
                <label className="alan-etiket" htmlFor={`dna-${f.group}-${f.key}`}>
                  {f.label}
                </label>
                <input
                  id={`dna-${f.group}-${f.key}`}
                  className="giris"
                  value={readField(taslak, f)}
                  placeholder={f.key === 'en_boy_orani' && enBoyIpucu ? `${enBoyIpucu} (brief'ten)` : f.placeholder}
                  disabled={kilitli || mesgul !== null}
                  onChange={(e) => setTaslak((onceki) => writeField(onceki, f, e.target.value))}
                />
              </div>
            ))}
          </div>
        ))}
      </div>

      <div className="card grid2">
        {goster('lens') && <div>
          <label className="alan-etiket" htmlFor="dna-odak-mm">
            Odak aralığı (mm, virgülle)
          </label>
          <input
            id="dna-odak-mm"
            className="giris mono"
            placeholder="35, 50, 85"
            disabled={kilitli || mesgul !== null}
            value={listeOku(dpLens.odak_araligi_mm)}
            onChange={(e) =>
              setTaslak((onceki) => ({
                ...onceki,
                dp_lens_kilidi: { ...dpLens, odak_araligi_mm: sayiListeCoz(e.target.value) },
              }))
            }
          />
        </div>}
        {goster('isik') && <div>
          <label className="alan-etiket" htmlFor="dna-pratik-isik">
            Pratik ışık kaynakları (virgülle)
          </label>
          <input
            id="dna-pratik-isik"
            className="giris"
            placeholder="örn. fener, masa lambası, pencere"
            disabled={kilitli || mesgul !== null}
            value={listeOku(isikProfili.pratik_kaynaklar)}
            onChange={(e) =>
              setTaslak((onceki) => ({
                ...onceki,
                isik_profili: {
                  ...isikProfili,
                  pratik_kaynaklar: metinListeCoz(e.target.value),
                },
              }))
            }
          />
        </div>}
        {goster('profil') && <div>
          <label className="alan-etiket" htmlFor="dna-doku-token">
            Doku ve değişmez görsel tokenlar
          </label>
          <input
            id="dna-doku-token"
            className="giris"
            placeholder="örn. ince 35mm film dokusu, mat yüzeyler"
            disabled={kilitli || mesgul !== null}
            value={typeof taslak.degismez_tokenlar === 'string' ? taslak.degismez_tokenlar : ''}
            onChange={(e) =>
              setTaslak((onceki) => ({ ...onceki, degismez_tokenlar: e.target.value }))
            }
          />
        </div>}
        {goster('profil') && <div>
          <label className="alan-etiket" htmlFor="dna-yasakli">
            Yasaklı terimler (virgülle)
          </label>
          <input
            id="dna-yasakli"
            className="giris mono"
            placeholder="arri, neon glow, 5600k"
            disabled={kilitli || mesgul !== null}
            value={listeOku(taslak.yasakli_terimler)}
            onChange={(e) =>
              setTaslak((onceki) => ({
                ...onceki,
                yasakli_terimler: metinListeCoz(e.target.value),
              }))
            }
          />
        </div>}
      </div>

      <div className="card">
        {kilitli ? (
          <div className="calisma-form">
            <div>
              <strong className="ok">Look DNA kilitli</strong>
              {typeof taslak.kilit_notu === 'string' && taslak.kilit_notu && (
                <p className="kucuk muted">Kilit notu: {taslak.kilit_notu}</p>
              )}
            </div>
            <div>
              <label className="alan-etiket" htmlFor="look-acma-nedeni">
                Kilidi açma gerekçesi
              </label>
              <input
                id="look-acma-nedeni"
                className="not"
                aria-label="Kilidi açma gerekçesi"
                placeholder="Gerekçe (yönetmenin kendi sözleri)"
                value={acmaNedeni}
                onChange={(e) => setAcmaNedeni(e.target.value)}
              />
            </div>
            <div className="row">
              <button
                type="button"
                className="btn tehlike"
                disabled={!acmaNedeni.trim() || mesgul !== null}
                onClick={() => void kilidiAc()}
              >
                {mesgul === 'ac' ? 'Açılıyor...' : 'Kilidi aç'}
              </button>
            </div>
          </div>
        ) : (
          <div className="calisma-form">
            <div className="row">
              <button
                type="button"
                className="btn main"
                disabled={mesgul !== null}
                onClick={() => void kaydet()}
              >
                {mesgul === 'kaydet' ? 'Kaydediliyor...' : 'Look DNA kaydet'}
              </button>
            </div>
            {durum?.var && (
              <div className="alt-kutu">
                <label className="alan-etiket" htmlFor="look-kilit-notu">
                  Yönetmen kilit notu
                </label>
                <input
                  id="look-kilit-notu"
                  className="not"
                  aria-label="Kilit notu"
                  placeholder="Kilit notu (yönetmenin kendi sözleri)"
                  value={kilitNotu}
                  onChange={(e) => setKilitNotu(e.target.value)}
                />
                <button
                  type="button"
                  className="btn"
                  disabled={!kilitNotu.trim() || mesgul !== null}
                  onClick={() => void kilitle()}
                >
                  {mesgul === 'kilitle' ? 'Kilitleniyor...' : 'Look DNA kilitle'}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
      <EskiUyum>
        <OneriPenceresi acik={bekleyenOneri !== null} baslik="Look DNA önerilerini uygula"
          aciklama="Tüm Look DNA alanları zaten dolu. Mevcut değerlerinizi koruyabilir veya önerilen değerlerle güncelleyebilirsiniz."
          cakismalar={bekleyenOneri?.cakismalar ?? []}
          onKoru={() => { setBekleyenOneri(null); setBildirim('Mevcut dolu alanlara dokunulmadı.'); }}
          onDegistir={() => {
            const b = bekleyenOneri;
            setBekleyenOneri(null);
            if (b) { oneriUygula(b, true); setBildirim('Look DNA önerileri taslağa yazıldı. Kontrol edip kaydedin.'); }
          }} />
      </EskiUyum>
    </section>
  );
}
