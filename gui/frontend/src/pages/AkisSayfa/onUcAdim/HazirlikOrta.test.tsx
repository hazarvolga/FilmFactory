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
    ud: udYap(), udHata: null, onUdYenile: YOK, simdi: null, onKilitAc: vi.fn(async () => undefined), onKilitKapat: vi.fn(async () => undefined),
    notify: YOK, refreshTick: 0, onKirli: YOK, onPilotChanged: YOK, onSaved: YOK, onOnaylandi: YOK, onYenile: YOK, onAracaGit: YOK,
    notRef: { current: null }, ...ek,
  };
}
const ciz = (ek: Partial<HazirlikOrtaProps> = {}) => render(<HazirlikOrta {...prop(ek)} />);

describe('HazirlikOrta: bölüm hata sınırları ve kapıda sıra kilidi metni', () => {
  it('kapı çizimde çökerse uyarı çıkar; durum şeridi ve Kapılar formu kullanılır kalır, form yeniden bağlanmaz', async () => {
    bozuk.evet = true;
    baglanma.n = 0;
    const { rerender } = ciz();
    expect(screen.getByRole('alert')).toHaveTextContent('Kilit kapısı açılamadı: bozuk kapı');
    const form = screen.getByLabelText('Gösterim bölgesi');
    await userEvent.type(form, 'TR');
    expect(form).toHaveValue('TR');
    await userEvent.click(screen.getByRole('button', { name: 'Kapılar adımının sırasını aç' }));
    expect(screen.getByRole('button', { name: 'Gerekçeyle sırasını aç' })).toBeInTheDocument();
    bozuk.evet = false;
    rerender(<HazirlikOrta {...prop({ ud: udYap({ tahta_sayisi: 1 }) })} />);
    // Yeni uretim-durum gelince kapı yeniden denenir; form aynı örnek (yazılan metin duruyor).
    expect(screen.getByRole('region', { name: 'KİLİT 1 · Ön prodüksiyon onayı' })).toBeInTheDocument();
    expect(screen.getByLabelText('Gösterim bölgesi')).toHaveValue('TR');
    expect(baglanma.n).toBe(1);
  });

  it('kapı adımında sıra kilidi "Kapılar adımının sırası"dır ("Kilidi aç" yok); açılmış kilitte geri kapatma da öyle', () => {
    bozuk.evet = false;
    const { unmount } = ciz();
    const serit = screen.getByText(/Bu adım sırada bekliyor/).closest('div') as HTMLElement;
    expect(within(serit).getByRole('button', { name: 'Kapılar adımının sırasını aç' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Kilidi aç' })).toBeNull();
    unmount();
    ciz({ adim: { ...kapilar, kilit: 'acik' } });
    expect(screen.getByRole('button', { name: 'Kapılar adımının sırasını geri kapat' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Kilidi geri kapat' })).toBeNull();
  });
});
