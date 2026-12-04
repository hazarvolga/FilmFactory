// Gercek render yardimcisi (yalniz tmp klasor): host HTML'i yazar, cinecode capture.mjs'i calistirir.
// Testlerde FF_KOD_TESTS=1 ile kullanilir; capture yolu FF_CAPTURE ile degistirilebilir.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
import { hostHtml } from './html_kur.mjs';

export const CAPTURE = process.env.FF_CAPTURE || join(homedir(), '.claude/skills/cinecode/scripts/capture.mjs');
export const FFMPEG_KLASOR = '/opt/homebrew/bin';

export function renderHazirMi() {
  return existsSync(CAPTURE) && existsSync(join(FFMPEG_KLASOR, 'ffmpeg'));
}

export function tmpKlasor(ad = 'ff-kod') {
  return mkdtempSync(join(tmpdir(), `${ad}-`));
}

/** "0,mid,last" -> "0,24,47". */
export function kareListesi(frames, ifade = '0,mid,last') {
  return ifade.split(',').map((p) => (p === 'mid' ? Math.floor(frames / 2) : p === 'last' ? frames - 1 : +p)).join(',');
}

function capture(argv, klasor) {
  const env = { ...process.env, PATH: `${FFMPEG_KLASOR}:${process.env.PATH}` };
  const r = spawnSync(process.execPath, [CAPTURE, ...argv], { cwd: klasor, env, encoding: 'utf8', timeout: 600000 });
  return { kod: r.status, cikti: `${r.stdout}\n${r.stderr}` };
}

/**
 * @param {object} cfg S2 cfg
 * @param {{klasor?:string, verify?:boolean, kareler?:string|null, video?:string|null, params?:string}} [s]
 */
export function renderEt(cfg, s = {}) {
  const klasor = s.klasor ?? tmpKlasor();
  const html = join(klasor, 'sahne.html');
  writeFileSync(html, hostHtml(cfg));
  const sonuc = { klasor, html, verify: null, kareler: [], video: null };
  if (s.verify) sonuc.verify = capture(['--url', html, '--verify'], klasor);
  if (s.kareler) {
    const out = join(klasor, 'kareler');
    const r = capture(['--url', html, '--out', out, '--format', 'png', '--fresh',
      '--frames', kareListesi(cfg.frames, s.kareler), ...(s.params ? ['--params', s.params] : [])], klasor);
    sonuc.kareCikti = r;
    if (existsSync(out)) sonuc.kareler = readdirSync(out).filter((a) => a.endsWith('.png')).sort().map((a) => join(out, a));
  }
  if (s.video) {
    const r = capture(['--url', html, '--video', join(klasor, s.video), '--crf', '18'], klasor);
    sonuc.video = { ...r, yol: join(klasor, s.video) };
  }
  return sonuc;
}

/** ffmpeg -f framemd5 satirlari (yorumlar haric). */
export function framemd5(video) {
  const r = spawnSync(join(FFMPEG_KLASOR, 'ffmpeg'), ['-v', 'error', '-i', video, '-f', 'framemd5', '-'], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`framemd5 basarisiz: ${r.stderr}`);
  return r.stdout.split('\n').filter((s) => s && !s.startsWith('#'));
}

/** PNG kareyi RGBA ham piksel olarak okur (bindirme alfa denetimi). Boyut verilen cfg boyutudur. */
export function kareRgba(png, w, h) {
  const r = spawnSync(join(FFMPEG_KLASOR, 'ffmpeg'), ['-v', 'error', '-i', png, '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
    { maxBuffer: 1 << 28 });
  if (r.status !== 0 || r.stdout.length !== w * h * 4) throw new Error(`RGBA kare okunamadi: ${png}`);
  return { w, h, px: r.stdout };
}

/** PNG karenin gri ortalama ve standart sapmasi (0..255); bos/siyah kare denetimi icin. */
export function kareIstatistik(png) {
  const r = spawnSync(join(FFMPEG_KLASOR, 'ffmpeg'), ['-v', 'error', '-i', png, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
    { maxBuffer: 1 << 28 });
  if (r.status !== 0) throw new Error(`kare okunamadi: ${png}`);
  const b = r.stdout;
  let t = 0, t2 = 0;
  for (let i = 0; i < b.length; i++) { t += b[i]; t2 += b[i] * b[i]; }
  const ort = t / b.length;
  return { ort, std: Math.sqrt(Math.max(0, t2 / b.length - ort * ort)) };
}
