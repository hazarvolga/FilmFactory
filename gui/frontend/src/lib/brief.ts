/** brief.md <-> form rows. Line labels are kept exactly (the skill's brief gate reads them by root word);
 *  only the values change. A value written as "(...)" in the template counts as empty, as in the gate. */

export interface BriefRow {
  index: number;
  prefix: string;
  label: string;
  key: string;
  value: string;
  hint?: string;
}

export interface FieldMeta {
  key: string;
  required: boolean;
  help: string;
  placeholder: string;
  options?: string[];
  long?: boolean;
}

const sade = (s: string) =>
  s.toLowerCase().replace(/\u0307/g, '').replace(/[çğıöşüâî]/g, (c) => ({ ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u', â: 'a', î: 'i' }[c] || c));

export const FIELDS: FieldMeta[] = [
  { key: 'amac', required: true, help: 'Bu film ne işe yarayacak?', placeholder: 'örnek: kısa, sakin bir atmosfer filmi', long: true },
  { key: 'izleyici', required: false, help: 'Kimler izleyecek?', placeholder: 'örnek: sosyal medya takipçileri' },
  { key: 'sure', required: true, help: 'Hedef süre. Bağlayıcı değil: toplam süreyi planlar belirler; fragmandan uzun metraja kadar yazabilirsiniz.',
    placeholder: 'örnek: 10 sn, 3 dk, 90 dk', options: ['10 sn', '30 sn', '1 dk', '3 dk', '10 dk', '30 dk', '90 dk'] },
  { key: 'platform', required: true, help: 'Nerede gösterilecek, hangi en-boy oranında?', placeholder: 'örnek: YouTube 16:9',
    options: ['YouTube 16:9', 'Instagram Reels 9:16', 'TikTok 9:16', 'Sinema 21:9'] },
  { key: 'bolge', required: true, help: 'Hangi ülkelerde gösterilecek? (Yayın ve lisans bölümünden alınır)', placeholder: 'TR' },
  { key: 'ton', required: false, help: 'Filmin duygusu ve havası', placeholder: 'örnek: sakin, umutlu' },
  { key: 'kurgu', required: false, help: 'Kurgu tarzı: boş bırakırsanız düz kurgu yapılır; "otomatik" ton ve süreden bir kurgucu stili önerir.',
    placeholder: 'boş = düz kurgu',
    options: ['otomatik', 'murch', 'schoonmaker', 'kahn', 'menke', 'lee-smith', 'sixel', 'walker', 'machliss', 'allen', 'eisenstein', 'godard', 'tarkovsky', 'kurosawa', 'fragman-evi'] },
  { key: 'referans', required: false, help: 'Benzemesini istediğiniz işler ve her birinden alınacak tek nitelik', placeholder: 'yok', long: true },
  { key: 'zorunlu', required: false, help: 'Mutlaka görünmesi gerekenler (marka, mesaj, jenerik)', placeholder: 'yok', long: true },
  { key: 'yasak', required: false, help: 'Filmde asla olmaması gerekenler', placeholder: 'örnek: insan figürü, logo', long: true },
  { key: 'ses', required: false, help: 'Anlatım, seslendirme, diyalog var mı?', placeholder: 'örnek: anlatım yok', long: true },
  { key: 'muzik', required: false, help: 'Müziğin karakteri (çalgı ve duygu, parça adı değil)', placeholder: 'örnek: sakin piyano', long: true },
  { key: 'teslim', required: false, help: 'Hangi biçimde ve ne zaman teslim edilecek?', placeholder: 'örnek: MP4, bu hafta' },
  { key: 'gpu', required: true, help: 'Bilgisayar en fazla ne kadar süre üretim yapsın?', placeholder: 'örnek: 1 saat',
    options: ['30 dk', '1 saat', '2 saat', '4 saat'] },
];

const ROOTS: [string, string][] = [
  ['amac', 'amac'], ['izleyici', 'izleyici'], ['sure', 'sure'], ['platform', 'platform'], ['bolge', 'bolge'],
  ['ton', 'ton'], ['kurgu', 'kurgu'], ['referans', 'referans'], ['zorunlu', 'zorunlu'], ['yasak', 'yasak'], ['ses', 'ses'],
  ['muzik', 'muzik'], ['teslim', 'teslim'], ['gpu', 'gpu'],
];

/** Temel Bilgiler'in yeni satırları (Tür, Yayın hedefi, Tahmini plan sayısı): form alanı değil, kendi bileşenleriyle düzenlenir. */
export const TEMEL_EK_ANAHTAR: ReadonlySet<string> = new Set(['tur', 'yayin', 'plan']);

function keyOf(label: string): string {
  const s = sade(label.split('(')[0]).trim();
  if (s === 'tur') return 'tur';
  if (s.startsWith('yayin hedefi')) return 'yayin';
  if (s.startsWith('tahmini plan')) return 'plan';
  return ROOTS.find(([, root]) => s.includes(root))?.[0] || '';
}

export function parseBrief(md: string): BriefRow[] {
  const rows: BriefRow[] = [];
  md.split('\n').forEach((line, index) => {
    if (!line.startsWith('- ')) return;
    const bold = line.indexOf(':**');
    const cut = bold >= 0 ? bold + 3 : line.indexOf(':') + 1;
    if (cut <= 0) return;
    const prefix = line.slice(0, cut);
    // Sondaki boşluk korunur: form her tuşta değeri buradan geri okur, kırpılırsa yazılan boşluk kaybolur.
    const raw = line.slice(cut).trimStart();
    const trimmed = raw.trimEnd();
    const isParenHint = /^\(.*\)$/.test(trimmed);
    const isTemplateHint = trimmed.endsWith(':');
    const value = isParenHint || isTemplateHint ? '' : raw;
    const hint = isTemplateHint ? trimmed.slice(0, -1).trim() : undefined;
    const label = prefix.replace(/^- /, '').replace(/\*\*/g, '').replace(/:$/, '').trim();
    rows.push({ index, prefix, label, key: keyOf(label), value, hint });
  });
  return rows;
}

export function serializeBrief(md: string, values: Record<number, string>): string {
  const lines = md.split('\n');
  for (const row of parseBrief(md)) {
    if (!(row.index in values)) continue;
    // Satır sonu brief satırını böler: boşluğa çevrilir. Sondaki boşluk yazım sürerken korunur.
    const deger = values[row.index].replace(/\r?\n/g, ' ').trimStart();
    lines[row.index] = deger.trim() ? `${row.prefix} ${deger}` : row.prefix;
  }
  return lines.join('\n');
}

export type ProjectAspect = '16:9' | '21:9' | '9:16';

/** Aspect ratio named on the brief's platform line, or null when the line is empty or unrecognized. */
export function aspectFromBrief(md: string): ProjectAspect | null {
  const platform = parseBrief(md).find((r) => r.key === 'platform');
  const value = platform?.value ?? '';
  if (value.includes('21:9')) return '21:9';
  if (value.includes('9:16')) return '9:16';
  if (value.includes('16:9')) return '16:9';
  return null;
}

/** Older briefs lack the editing-style line: add the empty template line (after "Ton / duygu", else at the end)
 *  so the form can offer it. Nothing is saved until the user presses "Brief'i kaydet". */
export function ensureKurguLine(md: string): string {
  if (parseBrief(md).some((r) => r.key === 'kurgu')) return md;
  const satir = '- Kurgu / yönetmen tarzı:';
  const lines = md.split('\n');
  const ton = lines.findIndex((l) => l.startsWith('- ') && keyOf(l.slice(2).split(':')[0]) === 'ton');
  if (ton >= 0) lines.splice(ton + 1, 0, satir);
  else lines.push(satir);
  return lines.join('\n');
}
