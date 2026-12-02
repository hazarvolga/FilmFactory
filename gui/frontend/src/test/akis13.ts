import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

/** Akış sayfası testleri: 13 adımlık şeritte gezinme yardımcıları (yalnız tıklama; istek göndermez). */
export const serit = () => screen.findByRole('navigation', { name: 'Üretim adımları' });
export const seritAl = () => screen.getByRole('navigation', { name: 'Üretim adımları' });

/** Eski 16 adımın adı → şerit öğesi (+ gerekiyorsa orta kolondaki alt sekme). */
const YER: Record<string, [RegExp, string?]> = {
  'Temel bilgiler': [/^1 Başlangıç/, 'Temel bilgiler'], Anlatım: [/^2 Senaryo/, 'Brief'],
  'Ton ve stil': [/^3 Look/], Sahneler: [/^2 Senaryo/, 'Sahneler'], Senaryo: [/^2 Senaryo/, 'Senaryo'],
  'Kadro ve mekânlar': [/^4 Süreklilik/, 'Kadro ve mekânlar'], 'Önizleme ve kilit': [/^4 Süreklilik/, 'Önizleme ve kilit'],
  Kapılar: [/^K1 /], 'Niyet & Storyboard': [/^5 Storyboard/], Animatik: [/^6 Animatik/], Skor: [/^10 Skor/],
  'Ses & Miks': [/^11 Ses/], Çekim: [/^7 Çekim/], Dailies: [/^8 Dailies/], Kurgu: [/^9 Kurgu/], '4K Master': [/^12 Master/],
  Lisans: [/^13 Teslim/], 'KİLİT 2': [/^K2 /],
};

/** Şerit öğesini tıklar; daraltılmış fazdaysa önce fazı açar. */
export async function adimaGit(ad: RegExp): Promise<void> {
  const nav = await serit();
  let dugme = within(nav).queryByRole('button', { name: ad });
  if (!dugme) {
    for (const f of within(nav).queryAllByRole('button', { expanded: false })) {
      await userEvent.click(f);
      dugme = within(nav).queryByRole('button', { name: ad });
      if (dugme) break;
    }
  }
  if (!dugme) throw new Error(`Şeritte yok: ${String(ad)}`);
  await userEvent.click(dugme);
}

/** Eski adım adıyla gezinme: şerit öğesi + (çok altlı adımda) alt sekme. */
export async function git(eski: string): Promise<void> {
  const yer = YER[eski];
  if (!yer) throw new Error(`Bilinmeyen eski adım: ${eski}`);
  await adimaGit(yer[0]);
  const alt = yer[1];
  if (!alt) return;
  const sekme = screen.queryByRole('tab', { name: alt });
  if (sekme && sekme.getAttribute('aria-selected') !== 'true') await userEvent.click(sekme);
}

/** Şeritte seçili öğenin erişilebilir adı ("3 Look, boş, sizden bekleniyor"). */
export const seciliAdim = (): string => seritAl().querySelector('[aria-current="step"]')?.getAttribute('aria-label') ?? '';

/** Başlık satırının metni ("3 Look · Ton ve stil … Şimdi · adım 3/13"): seçili adım ve alt sekme. */
export const baslikMetni = (): string => screen.getByTestId('akis-baslik').textContent ?? '';
