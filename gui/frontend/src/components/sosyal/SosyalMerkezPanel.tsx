import { useCallback, useEffect, useState } from 'react';
import {
  SosyalHata,
  sosyalFetch,
  type SosyalHazirlik,
  type SosyalHesap,
  type SosyalKind,
  type TaslakSonuc,
} from './sosyalApi';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  notify?: (msg: string) => void;
}

const KINDLER: { id: SosyalKind; label: string }[] = [
  { id: 'post', label: 'Gönderi (post)' },
  { id: 'video', label: 'Video' },
  { id: 'reel', label: 'Reel (dikey)' },
  { id: 'short', label: 'Short (dikey)' },
];

const ONAY_METNI = "Bu taslağı Sosyal Merkez'e göndermeyi onaylıyorum (yönetmen)";

function hataMetni(err: unknown): { mesaj: string; engeller: string[] } {
  if (err instanceof SosyalHata) return { mesaj: err.message, engeller: err.onKosullar };
  return { mesaj: err instanceof Error ? err.message : 'Beklenmeyen hata', engeller: [] };
}

/** Lisans ve Teslim aşaması: Sosyal Merkez'de YALNIZCA taslak oluşturur; yayın orada yapılır. */
export function SosyalMerkezPanel({ slug, notify }: Props) {
  const [hazirlik, setHazirlik] = useState<SosyalHazirlik | null>(null);
  const [hazirlikHata, setHazirlikHata] = useState<string | null>(null);
  const [hesaplar, setHesaplar] = useState<SosyalHesap[] | null>(null);
  const [hesapYukleniyor, setHesapYukleniyor] = useState(false);
  const [hesapHata, setHesapHata] = useState<string | null>(null);
  const [hesapId, setHesapId] = useState('');
  const [kind, setKind] = useState<string>('post');
  const [govde, setGovde] = useState('');
  const [zaman, setZaman] = useState('');
  const [onay, setOnay] = useState(false);
  const [mesgul, setMesgul] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [hataEngeller, setHataEngeller] = useState<string[]>([]);
  const [sonuc, setSonuc] = useState<{ baslik: string; veri: unknown } | null>(null);

  // Yalnız hazırlık (güvenli, salt okunur). Hesaplar özel uygulamaya dokunur: burada ÇAĞRILMAZ.
  useEffect(() => {
    let iptal = false;
    setHazirlik(null);
    setHazirlikHata(null);
    sosyalFetch<SosyalHazirlik>(`/api/projects/${slug}/sosyal/hazirlik`)
      .then((h) => {
        if (iptal) return;
        setHazirlik(h);
        setKind(h.onerilen_kind || 'post');
        setGovde(h.govde || '');
      })
      .catch((err: unknown) => {
        if (!iptal) setHazirlikHata(hataMetni(err).mesaj);
      });
    return () => { iptal = true; };
  }, [slug]);

  const hesaplariGetir = useCallback(async () => {
    setHesapYukleniyor(true);
    setHesapHata(null);
    try {
      const r = await sosyalFetch<{ hesaplar: SosyalHesap[] }>('/api/sosyal/hesaplar');
      setHesaplar(r.hesaplar || []);
      if (r.hesaplar?.length) setHesapId(String(r.hesaplar[0].id));
    } catch (err: unknown) {
      setHesapHata(hataMetni(err).mesaj);
    } finally {
      setHesapYukleniyor(false);
    }
  }, []);

  const engeller = hazirlik?.on_kosullar ?? [];
  const hazir = hazirlik !== null && engeller.length === 0;
  const govdeBos = govde.trim() === '';
  const hesapSecili = hesapId !== '';

  const dryNeden = !hazirlik ? 'Hazırlık durumu yükleniyor.'
    : !hazir ? 'Önce kırmızı ön koşulları giderin.'
    : !hesapSecili ? "Önce 'Hesapları getir' ile hesapları alıp bir hesap seçin."
    : govdeBos ? 'Açıklama metni boş olamaz.'
    : null;
  const olusturNeden = dryNeden ?? (!onay ? 'Yönetmen onay kutusunu işaretleyin.' : null);

  const gonder = async (dry: boolean) => {
    setMesgul(true);
    setHata(null);
    setHataEngeller([]);
    setSonuc(null);
    const body: Record<string, unknown> = {
      hesap_id: Number(hesapId),
      kind,
      govde,
      dry_run: dry,
      onay: dry ? false : true,
    };
    if (zaman.trim()) body.planli_zaman = zaman.trim();
    try {
      const r = await sosyalFetch<TaslakSonuc>(`/api/projects/${slug}/sosyal/taslak`, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      if (dry) {
        setSonuc({ baslik: 'Plan doğrulandı (deneme, hiçbir şey oluşturulmadı)', veri: r.plan });
      } else {
        setSonuc({ baslik: "Taslak Sosyal Merkez'de oluşturuldu (yayınlanmadı)", veri: r.taslak });
        notify?.("Sosyal Merkez'de taslak oluşturuldu. Yayın ve onay orada yapılır.");
        setOnay(false);
      }
    } catch (err: unknown) {
      const h = hataMetni(err);
      setHata(h.mesaj);
      setHataEngeller(h.engeller);
    } finally {
      setMesgul(false);
    }
  };

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }} aria-label="Sosyal Merkez">
      <div className="panel-title"><span>Sosyal Merkez&apos;e taslak gönder</span></div>
      <div className="banner-safe">
        <span>Yayınlanmaz. Yalnızca Sosyal Merkez&apos;de taslak oluşturulur; yayın ve onay orada yapılır.</span>
      </div>

      <div>
        <div className="sidebar-label">Hazırlık</div>
        {hazirlikHata && <div role="alert" style={{ color: 'var(--danger, #c0392b)' }}>{hazirlikHata}</div>}
        {!hazirlik && !hazirlikHata && <div className="hint">Yükleniyor...</div>}
        {hazirlik && engeller.length === 0 && (
          <div style={{ color: 'var(--ok, #2e8b57)' }}>Hazır{hazirlik.master ? ` · ${hazirlik.master}` : ''}</div>
        )}
        {engeller.map((e) => (
          <div key={e} style={{ color: 'var(--danger, #c0392b)' }}>✕ {e}</div>
        ))}
      </div>

      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <button type="button" className="btn btn-sm" onClick={() => void hesaplariGetir()} disabled={hesapYukleniyor}>
          {hesapYukleniyor ? 'Getiriliyor...' : 'Hesapları getir'}
        </button>
        {hesaplar === null && !hesapHata && (
          <span className="hint">Hesaplar yalnızca bu düğmeye basınca Sosyal Merkez uygulamasından okunur.</span>
        )}
        {hesaplar !== null && hesaplar.length === 0 && (
          <span className="hint">Sosyal Merkez&apos;de hesap bulunamadı.</span>
        )}
        {hesaplar !== null && hesaplar.length > 0 && (
          <Select
            className="input-field mono"
            aria-label="Hesap"
            value={hesapId}
            onChange={(v) => setHesapId(v)}
          >
            {hesaplar.map((h) => (
              <option key={h.id} value={String(h.id)}>{h.platform} · {h.ad}</option>
            ))}
          </Select>
        )}
      </div>
      {hesapHata && <div role="alert" style={{ color: 'var(--danger, #c0392b)' }}>{hesapHata}</div>}

      <div>
        <label className="sidebar-label" htmlFor="sosyal-kind" style={{ display: 'block' }}>Tür</label>
        <Select id="sosyal-kind" className="input-field mono" value={kind} onChange={(v) => setKind(v)}>
          {KINDLER.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}
        </Select>
      </div>

      <div>
        <label className="sidebar-label" htmlFor="sosyal-govde" style={{ display: 'block' }}>Açıklama</label>
        <textarea
          id="sosyal-govde"
          className="input-field"
          rows={5}
          value={govde}
          onChange={(e) => setGovde(e.target.value)}
        />
      </div>

      <div>
        <label className="sidebar-label" htmlFor="sosyal-zaman" style={{ display: 'block' }}>Planlanan zaman (isteğe bağlı)</label>
        <input
          id="sosyal-zaman"
          className="input-field mono"
          type="datetime-local"
          value={zaman}
          onChange={(e) => setZaman(e.target.value)}
        />
      </div>

      <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <input type="checkbox" checked={onay} onChange={(e) => setOnay(e.target.checked)} />
        {ONAY_METNI}
      </label>

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <button
          type="button"
          className="btn"
          disabled={mesgul || dryNeden !== null}
          title={dryNeden ?? undefined}
          onClick={() => void gonder(true)}
        >
          Planı doğrula (deneme)
        </button>
        <button
          type="button"
          className="btn btn-primary"
          disabled={mesgul || olusturNeden !== null}
          title={olusturNeden ?? undefined}
          onClick={() => void gonder(false)}
        >
          Taslağı oluştur
        </button>
      </div>
      {olusturNeden && <div className="hint" data-testid="sosyal-neden">Neden devre dışı: {olusturNeden}</div>}

      {hata && (
        <div role="alert" style={{ color: 'var(--danger, #c0392b)' }}>
          {hata}
          {hataEngeller.map((e) => <div key={e}>✕ {e}</div>)}
        </div>
      )}
      {sonuc && (
        <div>
          <div className="sidebar-label">{sonuc.baslik}</div>
          <pre className="log-console" style={{ maxHeight: 240 }}>{JSON.stringify(sonuc.veri, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
