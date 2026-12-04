import { useEffect, useState, type JSX } from 'react';
import {
  projeDiskOku,
  projeTemizle,
  type ProjeDiskBilgisi,
  type ProjeOzeti,
} from './api';

export function boyutBicimle(bytes: number | undefined | null): string {
  const b = Math.max(0, Number(bytes) || 0);
  if (b >= 1024 ** 3) return `${(b / 1024 ** 3).toFixed(2)} GB`;
  if (b >= 1024 ** 2) return `${(b / 1024 ** 2).toFixed(b >= 100 * 1024 ** 2 ? 0 : 1)} MB`;
  if (b >= 1024) return `${(b / 1024).toFixed(0)} KB`;
  return `${b} B`;
}

export function projeFiltrele(projeler: ProjeOzeti[], sorgu: string): ProjeOzeti[] {
  const terim = sorgu.trim().toLowerCase();
  if (!terim) return projeler;
  return projeler.filter(
    (p) =>
      p.slug.toLowerCase().includes(terim) ||
      (p.title || '').toLowerCase().includes(terim) ||
      (p.display_title || '').toLowerCase().includes(terim) ||
      (p.current_stage || '').toLowerCase().includes(terim),
  );
}

interface Props {
  proje: ProjeOzeti;
  onKapat: () => void;
  onTamam: (mesaj: string) => void;
}

export function ProjeTemizleDialog({ proje, onKapat, onTamam }: Props): JSX.Element {
  const [disk, setDisk] = useState<ProjeDiskBilgisi | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [mod, setMod] = useState<'ara_dosyalar' | 'tum_proje'>('ara_dosyalar');
  const [copKullan, setCopKullan] = useState(true);
  const [onaySlug, setOnaySlug] = useState('');
  const [mesgul, setMesgul] = useState(false);

  useEffect(() => {
    let aktif = true;
    setYukleniyor(true);
    setHata(null);
    projeDiskOku(proje.slug)
      .then((bilgi) => {
        if (aktif) setDisk(bilgi);
      })
      .catch((err: unknown) => {
        if (aktif) setHata(err instanceof Error ? err.message : 'Disk bilgisi okunamadı');
      })
      .finally(() => {
        if (aktif) setYukleniyor(false);
      });
    return () => {
      aktif = false;
    };
  }, [proje.slug]);

  const slugUygun = onaySlug.trim() === proje.slug;
  const gonderilebilir =
    !mesgul &&
    !yukleniyor &&
    (mod === 'ara_dosyalar' ? Boolean(disk && disk.temizlenebilir_bayt > 0) : slugUygun);

  const onayla = async () => {
    if (!gonderilebilir) return;
    setMesgul(true);
    setHata(null);
    try {
      const permanent = mod === 'tum_proje' ? !copKullan : false;
      const res = await projeTemizle(proje.slug, {
        mode: mod,
        confirm_slug: mod === 'tum_proje' ? onaySlug.trim() : '',
        permanent,
      });
      const acilan =
        res.temizlenen_bayt ??
        res.silinen_bayt ??
        res.kazanilan_bayt ??
        (mod === 'ara_dosyalar' ? disk?.temizlenebilir_bayt : disk?.toplam_bayt) ??
        0;
      const nereye = permanent ? 'kalıcı olarak silindi' : "Çöp Sepeti'ne taşındı";
      const mesaj =
        mod === 'ara_dosyalar'
          ? `${proje.slug}: ${boyutBicimle(acilan)} ara dosya temizlendi (${nereye}).`
          : `${proje.slug} projesi ${nereye} (${boyutBicimle(acilan)} açıldı).`;
      onTamam(mesaj);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Temizleme işlemi başarısız');
    } finally {
      setMesgul(false);
    }
  };

  return (
    <div className="modal-ortu" role="dialog" aria-modal="true" aria-label={`${proje.slug} temizle veya sil`}>
      <div className="modal-kutu">
        <div className="panel-baslik">
          <div>
            <strong>Temizle / Sil: {proje.display_title || proje.title || proje.slug}</strong>
            <div className="kucuk mono">
              {proje.slug} · Toplam {boyutBicimle(disk?.toplam_bayt ?? proje.disk_bytes)}
            </div>
          </div>
          <button className="btn small ghost" type="button" disabled={mesgul} onClick={onKapat}>
            Kapat
          </button>
        </div>

        {yukleniyor && <p className="muted">Disk kullanımı hesaplanıyor...</p>}
        {hata && <p className="bad">{hata}</p>}

        <div className="secenek" role="radiogroup" aria-label="Temizleme yöntemi">
          <button
            type="button"
            role="radio"
            aria-checked={mod === 'ara_dosyalar'}
            className="pick"
            onClick={() => setMod('ara_dosyalar')}
          >
            <div className="cap">
              <div className="panel-baslik">
                <span className="name">1. Final ürünü bırak, ara dosyaları temizle</span>
                <span className="rozet ok">Güvenli</span>
              </div>
              {disk ? (
                <div className="kucuk mono">
                  {boyutBicimle(disk.temizlenebilir_bayt)} temizlenecek · {boyutBicimle(disk.korunacak_bayt)} korunacak
                </div>
              ) : (
                <div className="kucuk muted">Ara çekimler, keyframe&apos;ler ve geçici sesler Çöp Sepeti&apos;ne taşınır.</div>
              )}
              {disk && !disk.final_var && (
                <div className="kucuk uyari-metin">Dikkat: Bu projede henüz final teslim videosu (08_teslim) yok.</div>
              )}
              {disk && disk.temizlenebilir_bayt === 0 && (
                <div className="kucuk muted">Temizlenecek ara dosya bulunmuyor.</div>
              )}
            </div>
          </button>

          <button
            type="button"
            role="radio"
            aria-checked={mod === 'tum_proje'}
            className="pick"
            onClick={() => setMod('tum_proje')}
          >
            <div className="cap">
              <div className="panel-baslik">
                <span className="name">2. Tüm projeyi sil</span>
                <span className="rozet bad">Tüm klasör</span>
              </div>
              <div className="kucuk muted">
                Tüm film klasörü ({boyutBicimle(disk?.toplam_bayt ?? proje.disk_bytes)}) kaldırılır.
              </div>
            </div>
          </button>
        </div>

        {mod === 'tum_proje' && (
          <div className="card alt-kutu">
            <label className="onay-satir">
              <input
                type="checkbox"
                checked={copKullan}
                onChange={(e) => setCopKullan(e.target.checked)}
              />
              <span>Çöp Sepeti&apos;ne taşı (geri alınabilir)</span>
            </label>
            {!copKullan && <p className="kucuk bad">Kalıcı olarak silinir, geri alınamaz.</p>}
            <label className="alan-etiket" htmlFor="temizle-slug-giris">
              Onay için klasör adını yazın: <span className="mono">{proje.slug}</span>
            </label>
            <input
              id="temizle-slug-giris"
              className="giris mono"
              placeholder={proje.slug}
              value={onaySlug}
              onChange={(e) => setOnaySlug(e.target.value)}
              autoComplete="off"
            />
          </div>
        )}

        <div className="row sag-hiza">
          <button className="btn ghost" type="button" disabled={mesgul} onClick={onKapat}>
            Vazgeç
          </button>
          <button
            className={`btn ${mod === 'tum_proje' ? 'tehlike' : 'main'}`}
            type="button"
            disabled={!gonderilebilir}
            onClick={() => void onayla()}
          >
            {mesgul
              ? 'İşleniyor...'
              : mod === 'ara_dosyalar'
                ? 'Ara Dosyaları Temizle'
                : copKullan
                  ? "Projeyi Çöp Sepeti'ne Taşı"
                  : 'Kalıcı Olarak Sil'}
          </button>
        </div>
      </div>
    </div>
  );
}
