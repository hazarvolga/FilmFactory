import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import type { EkranDurumu } from '../ekranlar';
import { HubUstSerit } from './HubUstSerit';

vi.mock('../TelemetriBandi', () => ({ TelemetriBandi: () => <div>telemetri</div> }));

const EKRANLAR: EkranDurumu[] = Array.from({ length: 10 }, (_, i) => ({
  no: i + 1, ad: `Ekran ${i + 1}`, durum: i === 0 ? 'simdi' : 'gelecek', oran: 0, neden: null,
}));

function cizer(ek: Partial<Parameters<typeof HubUstSerit>[0]> = {}) {
  const props = {
    slug: 'deneme', aktifSayfa: 'projeler' as const, ozetAcik: false, ekranlar: EKRANLAR, gozdeki: null,
    serbestGezinme: true, pilotDurum: 'duraklatildi' as const, isSayisi: null as number | null,
    onSayfaSec: vi.fn(), onOzetAc: vi.fn(), onEkranSec: vi.fn(), onIsKuyrugu: vi.fn(), ...ek,
  };
  return { ...render(<HubUstSerit {...props} />), props };
}

afterEach(() => vi.clearAllMocks());

describe('HubUstSerit', () => {
  it('on adımlık şeridi ve Proje özeti öğesini çizer', () => {
    const { props } = cizer();
    expect(screen.getByText('Cinema Studio Hub')).toBeInTheDocument();
    expect(screen.getByText('deneme')).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Ekranlar' });
    expect(within(nav).getAllByRole('button')).toHaveLength(10);
    fireEvent.click(screen.getByRole('button', { name: 'Proje özeti' }));
    expect(props.onOzetAc).toHaveBeenCalledTimes(1);
  });

  it('özet açıkken Proje özeti öğesi aria-current alır', () => {
    cizer({ ozetAcik: true });
    expect(screen.getByRole('button', { name: 'Proje özeti' })).toHaveAttribute('aria-current', 'page');
  });

  it('isSayisi null iken sayaç yok', () => {
    cizer({ isSayisi: null });
    expect(screen.queryByText(/iş sırada/)).toBeNull();
  });

  it("isSayisi 3 iken '3 iş sırada' düğmesi onIsKuyrugu çağırır", () => {
    const { props } = cizer({ isSayisi: 3 });
    fireEvent.click(screen.getByRole('button', { name: '3 iş sırada' }));
    expect(props.onIsKuyrugu).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['calisiyor', 'Çalışıyor'], ['duraklatildi', 'Duraklatıldı'], ['karar_bekliyor', 'Karar bekliyor'],
    ['hata', 'Hata'], ['bitti', 'Bitti'], ['bosta', 'Boşta'],
  ] as const)('pilot durumu %s için %s rozeti', (durum, metin) => {
    cizer({ pilotDurum: durum });
    expect(screen.getByLabelText('Pilot durumu')).toHaveTextContent(metin);
  });

  it('pilot durumu bilinmiyorken rozet çizilmez ve çökmez', () => {
    cizer({ pilotDurum: null });
    expect(screen.queryByLabelText('Pilot durumu')).toBeNull();
  });

  it('Pano sekmesine geçiş onSayfaSec çağırır', () => {
    const { props } = cizer();
    fireEvent.click(screen.getByRole('button', { name: 'Pano' }));
    expect(props.onSayfaSec).toHaveBeenCalledWith('pano');
  });
});
