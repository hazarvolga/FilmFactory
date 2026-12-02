import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { BaslikKilit } from './BaslikKilit';
import { hAdim } from './onUcAdim/testVerisi';

const sirada = { ...hAdim('senaryo', 'Senaryo', 'brief', 'sirada'), sert_kapi: false };
const simdi = hAdim('brief', 'Temel bilgiler', 'brief', 'bekleniyor');

describe('BaslikKilit', () => {
  it('kısa "Önce: …" bilgisi (tam cümle ipucunda; "Sırada" aynı satırda yazılı) ve Kilidi aç düğmesi; gerekçeyle açar', async () => {
    const onKilitAc = vi.fn(async () => undefined);
    render(<BaslikKilit adim={sirada} simdi={simdi} kapida={false} onKilitAc={onKilitAc} onYenile={() => undefined} />);
    expect(screen.getByText('Önce: Temel bilgiler')).toHaveAttribute('title', 'Bu adım sırada bekliyor. Önce: Temel bilgiler. İçeriği görebilirsiniz.');
    await userEvent.click(screen.getByRole('button', { name: 'Kilidi aç' }));
    await userEvent.type(screen.getByLabelText('Kilidi açma gerekçesi'), 'önceden görmek istiyorum');
    await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle aç' }));
    expect(onKilitAc).toHaveBeenCalledWith('önceden görmek istiyorum');
  });

  it('gerekçesiz gönderim sunucuya gitmez; kapı adımında etiketler Kapılar adımının sırasını söyler', async () => {
    const onKilitAc = vi.fn(async () => undefined);
    render(<BaslikKilit adim={sirada} simdi={null} kapida onKilitAc={onKilitAc} onYenile={() => undefined} />);
    expect(screen.getByText('Sırada bekliyor')).toHaveAttribute('title', 'Bu adım sırada bekliyor. İçeriği görebilirsiniz.');
    await userEvent.click(screen.getByRole('button', { name: 'Kapılar adımının sırasını aç' }));
    await userEvent.click(screen.getByRole('button', { name: 'Gerekçeyle sırasını aç' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Kilidi açmak için bir gerekçe yazın.');
    expect(onKilitAc).not.toHaveBeenCalled();
  });
});
