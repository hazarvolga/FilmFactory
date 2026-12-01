import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';
import { onTablistKeyDown, rovingTabIndex } from './tabKeys';

function Grup({ ilk = 'b' }: { ilk?: string }) {
  const [sec, setSec] = useState<string | null>(ilk);
  const idler = ['a', 'b', 'c', 'd'];
  return (
    <>
      <button>önce</button>
      <div role="tablist" aria-label="deneme" onKeyDown={onTablistKeyDown}>
        {idler.map((id, i) => (
          <button key={id} role="tab" aria-selected={sec === id} tabIndex={rovingTabIndex(sec === id, sec !== null, i === 0)} disabled={id === 'c'}
            onClick={() => setSec(id)}>{id}</button>
        ))}
      </div>
      <button>sonra</button>
    </>
  );
}

describe('sekme grubu klavyesi', () => {
  it('Tab sekme grubuna yalnız seçili sekmeden girer, sonra gruptan çıkar (roving tabindex)', async () => {
    render(<Grup />);
    await userEvent.tab();                      // "önce"
    await userEvent.tab();                      // grup: yalnız seçili "b"
    expect(screen.getByRole('tab', { name: 'b' })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'sonra' })).toHaveFocus();
  });

  it('ArrowRight/ArrowLeft odağı ve seçimi taşır, devre dışı sekmeyi atlar, uçlarda sarar', async () => {
    render(<Grup ilk="b" />);
    screen.getByRole('tab', { name: 'b' }).focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'd' })).toHaveFocus();        // c devre dışı: atlandı
    expect(screen.getByRole('tab', { name: 'd', selected: true })).toBeInTheDocument();
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'a' })).toHaveFocus();        // sarma
    await userEvent.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: 'd' })).toHaveFocus();
  });

  it('Home ve End ilk ve son sekmeye gider', async () => {
    render(<Grup ilk="b" />);
    screen.getByRole('tab', { name: 'b' }).focus();
    await userEvent.keyboard('{End}');
    expect(screen.getByRole('tab', { name: 'd', selected: true })).toHaveFocus();
    await userEvent.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: 'a', selected: true })).toHaveFocus();
  });

  it('hiçbir sekme seçili değilse ilk sekme Tab ile ulaşılabilir kalır', async () => {
    function Bos() {
      return (
        <div role="tablist" aria-label="bos" onKeyDown={onTablistKeyDown}>
          {['x', 'y'].map((id, i) => <button key={id} role="tab" aria-selected={false} tabIndex={rovingTabIndex(false, false, i === 0)}>{id}</button>)}
        </div>
      );
    }
    render(<Bos />);
    await userEvent.tab();
    expect(screen.getByRole('tab', { name: 'x' })).toHaveFocus();
  });
});
