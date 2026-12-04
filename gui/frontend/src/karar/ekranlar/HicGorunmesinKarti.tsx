import type { JSX } from 'react';
import { AutoText } from '../../components/AutoText';
import type { Json } from '../../lib/cast';
import { istekJson } from './hikayeYardimci';

interface Props {
  slug: string;
  continuity: Json;
  /** En güncel süreklilik (çeviri dönerken yapılan düzenleme ezilmesin). */
  sonContinuity: () => Json;
  emit: (next: Json) => void;
  onHata: (m: string) => void;
}

/** Eski Studio "Bu filmde hiç görünmemesi gerekenler" kartı: Türkçe liste, odak kaybında `neg2en` ile İngilizce olmasın listesi. */
export function HicGorunmesinKarti({ slug, continuity, sonContinuity, emit, onHata }: Props): JSX.Element {
  const enCevir = async (tr: string) => {
    if (!tr.trim()) { emit({ ...sonContinuity(), kacinilacaklar: '', kacinilacaklar_en: '' }); return; }
    try {
      const r = await istekJson<{ text: string }>(`/api/projects/${encodeURIComponent(slug)}/cast/translate`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: tr, mode: 'neg2en', kind: 'karakter' }),
      });
      emit({ ...sonContinuity(), kacinilacaklar: tr, kacinilacaklar_en: r.text });
    } catch (err: unknown) {
      onHata(err instanceof Error ? err.message : 'Çeviri yapılamadı');
    }
  };
  const en = String(continuity.kacinilacaklar_en ?? '');
  return (
    <section className="panel never-card">
      <div className="panel-title"><span id="hic-gorunmesin-baslik">Bu filmde hiç görünmemesi gerekenler</span></div>
      <p className="hint">
        Önizleme üretiminde &quot;olmasın&quot; listesine eklenir (örn. kale, elektrik kablosu, modern bina). Yazı, filigran, çift yüz ve fazladan
        baş gibi genel hatalar zaten otomatik engellenir.
      </p>
      <AutoText aria-labelledby="hic-gorunmesin-baslik" value={String(continuity.kacinilacaklar ?? '')}
        placeholder="örnek: kale, mazgal, elektrik kablosu, modern sokak lambası"
        onChange={(e) => emit({ ...sonContinuity(), kacinilacaklar: e.target.value })}
        onBlur={(e) => void enCevir(e.target.value)} />
      {en && (
        <div className="tag-row" aria-label="Uygulanan liste">
          {en.split(',').map((t) => t.trim()).filter(Boolean).map((t) => <span key={t} className="tag">{t}</span>)}
        </div>
      )}
    </section>
  );
}
