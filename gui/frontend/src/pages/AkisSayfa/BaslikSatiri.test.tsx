import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BaslikSatiri } from './BaslikSatiri';
import type { Adim13 } from './onUcAdim/adim13';
import { hAdim } from './onUcAdim/testVerisi';
import type { CozulmusSecim } from './useAdimSecimi';

const SENARYO: Adim13 = { id: 'senaryo', no: 2, ad: 'Senaryo', faz: 'gelistirme', kapi: false, altlar: ['sahneler', 'senaryo'], varsayilanAlt: 'sahneler', sekansAlti: true };
const SEKANS: CozulmusSecim = { adim: SENARYO, alt: 'sekanslar', birlesik: null, anahtar: 'sekanslar' };
const YOK = () => undefined;
const ciz = (ek: Partial<Parameters<typeof BaslikSatiri>[0]>) => render(
  <BaslikSatiri secim={SEKANS} durum={{ durum: 'bos', etiket: 'boş', neden: null, izlenmiyor: false }} simdiMi={false} simdi={null}
    onKilitAc={async () => undefined} onYenile={YOK} {...ek} />,
);

describe('BaslikSatiri: Sekanslar sekmesi', () => {
  it('durum Senaryo alt adımından gelir ("Sırada"), adım düzeyindeki "boş" yazılmaz; kilit düğmesi çıkmaz', () => {
    ciz({ sekansKaynak: hAdim('senaryo', 'Senaryo', 'brief', 'sirada') });
    const b = screen.getByTestId('akis-baslik');
    expect(b).toHaveTextContent('2 Senaryo · Sekanslar');
    expect(b).toHaveTextContent('Sırada · adım 2/13');
    expect(b).not.toHaveTextContent(/boş/i);
    expect(screen.queryByRole('button', { name: 'Kilidi aç' })).toBeNull();
  });

  it('Senaryo şimdiki adımsa "Şimdi" yazar', () => {
    ciz({ sekansKaynak: hAdim('senaryo', 'Senaryo', 'brief', 'bekleniyor'), simdiMi: true });
    expect(screen.getByTestId('akis-baslik')).toHaveTextContent('Şimdi · adım 2/13');
  });
});
