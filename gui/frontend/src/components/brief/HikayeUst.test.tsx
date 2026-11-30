import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { Story } from '../../lib/story';
import { HikayeUst } from './HikayeUst';

function hikaye(bayat: boolean): Story {
  return {
    anlatim: { var: true, karakter: 100 },
    anlatim_tur: { tur: 'plan_listesi', otomatik: true, kanit: { kelime: 1, pik_satir: 17, kimlikli: 17, slugline: 0 } },
    sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: 'taslak', sahne: 17, detayli: 17, model: '', zaman: '', onay: null, kaynak: '' },
    sinopsis_metin: '', sahneler: [], yeni_oneriler: [],
    temel_hash: bayat ? 'a' : 'b', temel_kaynak: 'b',
  };
}

describe('HikayeUst', () => {
  it('bayat uyarısı eyleme dönüşür: gözden geçir ve şimdilik yoksay', async () => {
    const onGozdenGecir = vi.fn();
    render(<HikayeUst story={hikaye(true)} briefMd="" projeEnBoy="" anlatimVar onAdim={vi.fn()} onGozdenGecir={onGozdenGecir} />);
    expect(screen.getByTestId('temel-bayat')).toHaveTextContent('Temel bilgiler değişti');
    await userEvent.click(screen.getByRole('button', { name: 'Gözden geçir' }));
    expect(onGozdenGecir).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole('button', { name: 'Şimdilik yoksay' }));
    expect(screen.queryByTestId('temel-bayat')).toBeNull();
  });

  it('adım şeridindeki adımlar tıklanabilir', async () => {
    const onAdim = vi.fn();
    render(<HikayeUst story={hikaye(false)} briefMd="" projeEnBoy="" anlatimVar onAdim={onAdim} onGozdenGecir={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: /Senaryo/ }));
    expect(onAdim).toHaveBeenCalledWith('senaryo');
  });
});
