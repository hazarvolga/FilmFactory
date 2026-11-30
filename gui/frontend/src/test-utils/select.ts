import { screen, within } from '@testing-library/react';
import type { UserEvent } from '@testing-library/user-event';

type Clicker = Pick<UserEvent, 'click'>;

/**
 * Ozel Select'te secim yapar: combobox'i (ad veya eleman) acar, listbox icinden
 * `optionText` (gorunen etiket ya da, etiket bulunamazsa, option degeri) ile eslesen option'a tiklar.
 */
export async function secimYap(
  user: Clicker,
  nameOrElement: string | RegExp | HTMLElement,
  optionText: string | RegExp,
): Promise<void> {
  const trigger =
    nameOrElement instanceof HTMLElement
      ? nameOrElement
      : screen.getByRole('combobox', { name: nameOrElement });
  await user.click(trigger);
  const listbox = await screen.findByRole('listbox');
  const options = within(listbox).getAllByRole('option');
  const byValue = typeof optionText === 'string'
    ? options.find((o) => o.getAttribute('data-value') === optionText && !within(listbox).queryByRole('option', { name: optionText }))
    : undefined;
  await user.click(byValue ?? within(listbox).getByRole('option', { name: optionText }));
}

/** Combobox'in gosterdigi secili etiket metni. */
export function secili(trigger: HTMLElement): string {
  return (trigger.textContent ?? '').trim();
}
