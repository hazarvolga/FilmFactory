import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

/** Akış sayfası testleri: 13 adımlık şeritte gezinme yardımcıları (yalnız tıklama; istek göndermez). */
export const serit = () => screen.findByRole('navigation', { name: 'Üretim adımları' });
export const seritAl = () => screen.getByRole('navigation', { name: 'Üretim adımları' });

/** Eski 16 adımın adı → şerit öğesi (+ gerekiyorsa orta kolondaki alt sekme). */
const YER: Record<string, [RegExp, string?]> = {
  'Temel bilgiler': [/^1 Başlangıç/, 'Temel bilgiler'], Anlatım: [/^2 Senaryo & Look/, 'Brief'],
  'Ton ve stil': [/^2 Senaryo & Look/, 'Anayasa'], Sahneler: [/^2 Senaryo & Look/, 'Sinopsis'], Senaryo: [/^2 Senaryo & Look/, 'Senaryo'],
  'Kadro ve mekânlar': [/^3 Süreklilik/, 'Kadro ve mekânlar'], 'Önizleme ve kilit': [/^3 Süreklilik/, 'Önizleme ve kilit'],
  Kapılar: [/^K1 /], 'Niyet & Storyboard': [/^4 Storyboard/], Animatik: [/^5 Animatik/], Skor: [/^9 Skor/],
  'Ses & Miks': [/^10 Ses/], Çekim: [/^6 Çekim/], Dailies: [/^7 Dailies/], Kurgu: [/^8 Kurgu/], '4K Master': [/^11 Master/],
  Lisans: [/^12 Teslim/], 'KİLİT 2': [/^K2 /],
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
