import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { UcKolon } from './UcKolon';
import { SagPanel } from './SagPanel';
import { YerTutucu } from './YerTutucu';
import { Rozet } from './Rozet';

describe('UcKolon', () => {
  it('sol verilmezse iki bölge çizer', () => {
    const { rerender } = render(<UcKolon orta={<p>orta</p>} sag={<p>sag</p>} />);
    expect(screen.getAllByRole('region')).toHaveLength(2);
    rerender(<UcKolon sol={<p>sol</p>} orta={<p>orta</p>} sag={<p>sag</p>} />);
    expect(screen.getAllByRole('region')).toHaveLength(3);
  });

  it('bölgelere Türkçe aria-label verir', () => {
    render(<UcKolon sol={<p>s</p>} orta={<p>o</p>} sag={<p>g</p>} />);
    expect(screen.getByRole('region', { name: 'Liste' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Çalışma alanı' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Ayrıntı paneli' })).toBeInTheDocument();
  });

  it('özel başlıkları kullanır', () => {
    render(<UcKolon sol={<p>s</p>} solBaslik="Planlar" orta={<p>o</p>} ortaBaslik="Önizleme" sag={<p>g</p>} />);
    expect(screen.getByRole('region', { name: 'Planlar' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Önizleme' })).toBeInTheDocument();
  });
});

describe('SagPanel', () => {
  it('varsayılan olarak Ayrıntı sekmesini gösterir ve Gelişmiş sekmesine tıklayınca içerik değişir', () => {
    render(<SagPanel ayrinti={<p>ayrinti icerik</p>} gelismis={<p>gelismis icerik</p>} />);
    expect(screen.getByRole('tab', { name: 'Ayrıntı' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByText('ayrinti icerik')).toBeInTheDocument();
    expect(screen.queryByText('gelismis icerik')).toBeNull();
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('tab', { name: 'Gelişmiş' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByText('gelismis icerik')).toBeInTheDocument();
    expect(screen.queryByText('ayrinti icerik')).toBeNull();
    expect(screen.getByRole('tabpanel')).toBeInTheDocument();
  });

  it('gelismis verilmezse Gelişmiş sekmesi yoktur', () => {
    render(<SagPanel ayrinti={<p>a</p>} />);
    expect(screen.queryByRole('tab', { name: 'Gelişmiş' })).toBeNull();
  });

  it('eylem alanını sekmeden bağımsız gösterir', () => {
    render(<SagPanel ayrinti={<p>a</p>} gelismis={<p>g</p>} eylem={<button>Kilidi onayla</button>} />);
    fireEvent.click(screen.getByRole('tab', { name: 'Gelişmiş' }));
    expect(screen.getByRole('button', { name: 'Kilidi onayla' })).toBeInTheDocument();
  });
});

describe('YerTutucu', () => {
  it('eylem düğmesi tıklanınca onClick çağrılır ve devreDisi iken çağrılmaz', () => {
    const onClick = vi.fn();
    const { rerender } = render(<YerTutucu baslik="Önizleme yok" eylem={{ etiket: 'Üret', onClick }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Üret' }));
    expect(onClick).toHaveBeenCalledTimes(1);
    rerender(<YerTutucu baslik="Önizleme yok" eylem={{ etiket: 'Üret', onClick, devreDisi: true }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Üret' }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it('başlık ve açıklamayı gösterir', () => {
    render(<YerTutucu baslik="Henüz çıktı yok" aciklama="Çekim bitince burada görünür" />);
    expect(screen.getByText('Henüz çıktı yok')).toBeInTheDocument();
    expect(screen.getByText('Çekim bitince burada görünür')).toBeInTheDocument();
  });
});

describe('Rozet', () => {
  it('durum metnini ve sınıfını verir', () => {
    render(<Rozet durum="hazir" />);
    const r = screen.getByText('Hazır');
    expect(r).toHaveClass('hub-rozet', 'hub-rozet--hazir');
  });

  it('dört durumun varsayılan metni vardır, children üstüne yazar', () => {
    render(
      <>
        <Rozet durum="secili" />
        <Rozet durum="bekliyor" />
        <Rozet durum="hata" />
        <Rozet durum="hazir">Onaylı</Rozet>
      </>,
    );
    expect(screen.getByText('Seçili')).toBeInTheDocument();
    expect(screen.getByText('Bekliyor')).toBeInTheDocument();
    expect(screen.getByText('Hata')).toBeInTheDocument();
    expect(screen.getByText('Onaylı')).toHaveClass('hub-rozet--hazir');
  });
});
