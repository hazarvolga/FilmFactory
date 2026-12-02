import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { Adim13 } from './adim13';
import { HazirlikOrta, type HazirlikOrtaProps } from './HazirlikOrta';
import { hAdim, udYap } from './testVerisi';

// Kapı çizimde çöker; gömülü araç (Kapılar formu) hafif sahte: bağlanma sayısı izlenir.
const { bozuk, baglanma } = vi.hoisted(() => ({ bozuk: { evet: true }, baglanma: { n: 0 } }));
vi.mock('../kilit/KilitKapisi', async (asil) => {
  const m = await asil<typeof import('../kilit/KilitKapisi')>();
  return { KilitKapisi: (p: Parameters<typeof m.KilitKapisi>[0]) => { if (bozuk.evet) throw new Error('bozuk kapı'); return m.KilitKapisi(p); } };
});
vi.mock('../AdimIcerigi', async () => {
  const { createElement, useEffect } = await import('react');
  return {
    AdimIcerigi: () => {
      useEffect(() => { baglanma.n += 1; }, []);
      return createElement('label', null, 'Gösterim bölgesi', createElement('input', { type: 'text' }));
    },
  };
});

const K1: Adim13 = { id: 'kilit-1', no: null, ad: 'Ön prodüksiyon onayı', faz: null, kapi: true, altlar: ['kapilar'], varsayilanAlt: 'kapilar' };
const kapilar = { ...hAdim('kapilar', 'Kapılar', 'brief', 'sirada'), sert_kapi: false };

function prop(ek: Partial<HazirlikOrtaProps> = {}): HazirlikOrtaProps {
  const YOK = () => undefined;
  return {
    slug: 'f', adim13: K1, alt: 'kapilar', adim: kapilar, altlar: [{ id: 'kapilar', ad: 'Kapılar' }], onAltSec: YOK, durum: null,
    ud: udYap(), udHata: null, onUdYenile: YOK, simdi: null, onKilitKapat: vi.fn(async () => undefined),
    notify: YOK, refreshTick: 0, onKirli: YOK, onPilotChanged: YOK, onSaved: YOK, onOnaylandi: YOK, onYenile: YOK, onAracaGit: YOK,
    notRef: { current: null }, ...ek,
  };
}
const ciz = (ek: Partial<HazirlikOrtaProps> = {}) => render(<HazirlikOrta {...prop(ek)} />);

describe('HazirlikOrta: bölüm hata sınırları ve kapıda sıra kilidi metni', () => {
  it('kapı çizimde çökerse uyarı çıkar; Kapılar formu kullanılır kalır, form yeniden bağlanmaz', async () => {
    bozuk.evet = true;
    baglanma.n = 0;
    const { rerender } = ciz();
    expect(screen.getByRole('alert')).toHaveTextContent('Kilit kapısı açılamadı: bozuk kapı');
    const form = screen.getByLabelText('Gösterim bölgesi');
    await userEvent.type(form, 'TR');
    expect(form).toHaveValue('TR');
    bozuk.evet = false;
    rerender(<HazirlikOrta {...prop({ ud: udYap({ tahta_sayisi: 1 }) })} />);
    // Yeni uretim-durum gelince kapı yeniden denenir; form aynı örnek (yazılan metin duruyor).
    expect(screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' })).toBeInTheDocument();
    expect(screen.getByLabelText('Gösterim bölgesi')).toHaveValue('TR');
    expect(baglanma.n).toBe(1);
  });

  it('sıra kilidi bilgisi ve "aç" düğmesi başlık satırındadır (BaslikKilit); orta kolonda yalnız açılmış kilidin geri kapatması kalır', () => {
    bozuk.evet = false;
    const { unmount } = ciz();
    expect(screen.queryByText(/Bu adım sırada bekliyor/)).toBeNull();
    expect(screen.queryByRole('button', { name: /sırasını aç|Kilidi aç/ })).toBeNull();
    unmount();
    ciz({ adim: { ...kapilar, kilit: 'acik' } });
    expect(screen.getByRole('button', { name: 'Kapılar adımının sırasını geri kapat' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Kilidi geri kapat' })).toBeNull();
  });
});

describe('HazirlikOrta: Look adımında yönetmen kararı yan sütunda', () => {
  const LOOK: Adim13 = { id: 'look', no: 3, ad: 'Look', faz: 'on_produksiyon', kapi: false, altlar: ['gorsel_kurallar'], varsayilanAlt: 'gorsel_kurallar' };
  const SENARYO: Adim13 = { id: 'senaryo', no: 2, ad: 'Senaryo', faz: 'gelistirme', kapi: false, altlar: ['senaryo'], varsayilanAlt: 'senaryo' };
  const kural = { ...hAdim('gorsel_kurallar', 'Ton ve stil', 'mimari', 'bekleniyor', true), ozet: 'Kurallar belirlendi, onayınızı bekliyor' };

  it('Look: özet ve onay kutusu tek "Yönetmen kararı" yan sütununda; gömülü araç dışarıda kalır', () => {
    bozuk.evet = false;
    const { container } = ciz({ adim13: LOOK, alt: 'gorsel_kurallar', adim: kural, altlar: [{ id: 'gorsel_kurallar', ad: 'Ton ve stil' }] });
    const kok = container.querySelector('.akis-hazirlik-orta') as HTMLElement;
    expect(kok).toHaveClass('yan-onay');
    const yan = screen.getByRole('complementary', { name: 'Yönetmen kararı' });
    expect(yan).toHaveTextContent('Kurallar belirlendi, onayınızı bekliyor');
    expect(within(yan).getByRole('button', { name: /Onayla/ })).toBeInTheDocument();
    expect(within(yan).queryByLabelText('Gösterim bölgesi')).toBeNull();
    expect(screen.getByLabelText('Gösterim bölgesi')).toBeInTheDocument();
  });

  it('Senaryo gibi diğer onaylı adımlarda düzen değişmez (yan sütun yok)', () => {
    bozuk.evet = false;
    const sen = hAdim('senaryo', 'Senaryo', 'brief', 'bekleniyor', true);
    const { container } = ciz({ adim13: SENARYO, alt: 'senaryo', adim: sen, altlar: [{ id: 'senaryo', ad: 'Senaryo' }] });
    expect(container.querySelector('.akis-hazirlik-orta')).not.toHaveClass('yan-onay');
    expect(screen.queryByRole('complementary', { name: 'Yönetmen kararı' })).toBeNull();
    expect(screen.getByRole('button', { name: /Onayla/ })).toBeInTheDocument();
  });
});
