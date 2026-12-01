import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MuzikModuAnahtari } from './MuzikModuAnahtari';
import { udYap } from './testVerisi';

const apiFetch = vi.fn();
vi.mock('../../../api', () => ({ apiFetch: (...a: unknown[]) => apiFetch(...a) }));

beforeEach(() => { apiFetch.mockReset(); });

const ciz = (notify = vi.fn(), onDegisti = vi.fn()) => {
  render(<MuzikModuAnahtari slug="film a" mod="music_first" onDegisti={onDegisti} notify={notify} />);
  return { notify, onDegisti, grup: screen.getByRole('radiogroup', { name: 'Müzik sırası' }) };
};

describe('MuzikModuAnahtari', () => {
  it('iki seçenek ve açıklamaları; açılışta hiçbir istek gitmez', () => {
    ciz();
    expect(screen.getByRole('radio', { name: /Music-First/ })).toBeChecked();
    expect(screen.getByRole('radio', { name: /Picture-First/ })).not.toBeChecked();
    expect(screen.getByText(/tema ve tempo çekimden önce, Skor'da kesime göre son ayar/)).toBeInTheDocument();
    expect(screen.getByText(/Animatik'te geçici müzik, skor picture lock'tan sonra/)).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it('Picture-First seçilince PUT /muzik-modu {mod:"picture_first"} ve onDegisti', async () => {
    apiFetch.mockResolvedValue(udYap({ muzik_modu: 'picture_first' }));
    const { onDegisti } = ciz();
    await userEvent.click(screen.getByRole('radio', { name: /Picture-First/ }));
    await waitFor(() => expect(onDegisti).toHaveBeenCalledTimes(1));
    expect(apiFetch).toHaveBeenCalledTimes(1);
    const [yol, init] = apiFetch.mock.calls[0] as [string, RequestInit];
    expect(yol).toBe('/api/projects/film%20a/muzik-modu');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({ mod: 'picture_first' });
    expect(screen.getByRole('radio', { name: /Picture-First/ })).toBeChecked();
  });

  it('hata → notify sunucu metniyle, seçim eski değere döner', async () => {
    apiFetch.mockRejectedValue(new Error('yazılamadı'));
    const { notify, onDegisti } = ciz();
    await userEvent.click(screen.getByRole('radio', { name: /Picture-First/ }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith('yazılamadı'));
    expect(screen.getByRole('radio', { name: /Music-First/ })).toBeChecked();
    expect(onDegisti).not.toHaveBeenCalled();
  });

  it('zaten seçili olan seçeneğe tıklamak yazmaz', async () => {
    ciz();
    await userEvent.click(screen.getByRole('radio', { name: /Music-First/ }));
    expect(apiFetch).not.toHaveBeenCalled();
  });
});
