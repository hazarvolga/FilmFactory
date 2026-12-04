#!/usr/bin/env node
// Sahne modulu statik denetleyicisi (S7). stdin: modul kaynagi; argv: --mod serbest|set.
// stdout: {"ok":bool,"ihlaller":[{"kural","satir","sutun","mesaj"}]}; cikis 0 = ok, 1 = ihlal, 2 = ayristirma hatasi.
// Yasak global adlar (ag, zamanlayici, eval, sayfa disi, look0 kimlikleri) kapsama bakilmadan her referansta ihlaldir:
// ayni adla yerel tanim (parametre, degisken, fonksiyon) hem kendisi ihlaldir hem de baska yerdeki global kullanimi
// aklamaz. Ad golgelemesi yalniz TSL dugum adlari (film, hue...) icin dikkate alinir; onlar yerelde sik kullanilir.
import { readFileSync, realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { parse } from 'acorn';
import { fullAncestor } from 'acorn-walk';

const K = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), 'kurallar.json'), 'utf8'));
const GLOBAL_ADLAR = new Set(['window', 'globalThis', 'self']);
const ZAMAN_GLOBAL = { 'Math.random': 'math_random', 'Date.now': 'date_now', 'performance.now': 'performance_now' };
const UYE_ZAMANLAYICI = new Set(['setAnimationLoop', 'Clock', 'Timer']);
const MESAJ = {
  math_random: 'Math.random yasak; ctx.rand() ya da ctx.prng(ad) kullanin',
  date_now: 'Date.now, argumansiz new Date()/Date(), Intl.DateTimeFormat ve Temporal yasak; zaman yalniz renderAt(t) argumanindan',
  performance_now: 'performance.now yasak; zaman yalniz renderAt(t) argumanindan',
  ag_erisimi: 'ag erisimi yasak',
  dis_import: 'dis adres ya da dinamik import() yasak',
  import_disi: 'izinli liste disi import',
  zamanlayici: 'zamanlayici/saat zaman kaynagi yasak; zaman yalniz t',
  eval: 'eval/Function yasak',
  dom_disi: 'sayfa disi erisim (cerez, depo, ust pencere, postMessage) yasak',
  look0: 'LOOK=0: renk tonu/grade/ton esleme yok; bloom/DOF yalniz ctx.post ile',
  sozlesme: 'sozlesme: export const duration = <sayi 0.5..60>, init(ctx) ve renderAt(t) gerekli',
  boyut: `modul en fazla ${K.modul_maks_bayt} bayt`,
  kripto: 'crypto yasak; rastgelelik yalniz ctx.rand() ya da ctx.prng(ad)',
  kacis: 'kacis yolu yasak (constructor zinciri, global nesnede hesaplanmis anahtar, Image/Worker/location/Reflect/Proxy, URL ile yukleyici); varlik yalniz ctx.varlik',
};

/** Kural kimlikleri (scripts/_kod_serbest.py KURALLAR ile ayni; test_kod_sozlesme). */
export const KURAL_KIMLIKLERI = Object.freeze(Object.keys(MESAJ));

function ihlalYap(kural, node, ek = '') {
  const loc = node?.loc?.start ?? { line: 1, column: 0 };
  return { kural, satir: loc.line, sutun: loc.column + 1, mesaj: ek ? `${MESAJ[kural] || kural}: ${ek}` : (MESAJ[kural] || kural) };
}

// Post zinciri disi kullanim (bloom/DOF/pass ctx.post disinda): kutuphane kipinde serbest, modulde look0.
function postIhlal(node, ek) {
  return { ...ihlalYap('look0', node, ek), _post: true };
}

function desenAdlari(desen, kume) {
  if (!desen) return;
  switch (desen.type) {
    case 'Identifier': kume.add(desen.name); break;
    case 'ObjectPattern': for (const p of desen.properties) desenAdlari(p.type === 'RestElement' ? p.argument : p.value, kume); break;
    case 'ArrayPattern': for (const e of desen.elements) desenAdlari(e, kume); break;
    case 'RestElement': desenAdlari(desen.argument, kume); break;
    case 'AssignmentPattern': desenAdlari(desen.left, kume); break;
    default: break;
  }
}

function tanimliAdlar(ast) {
  const kume = new Set();
  fullAncestor(ast, (n) => {
    if (n.type === 'VariableDeclarator') desenAdlari(n.id, kume);
    else if (/Function/.test(n.type)) { if (n.id) kume.add(n.id.name); for (const p of n.params) desenAdlari(p, kume); }
    else if (n.type === 'ClassDeclaration' && n.id) kume.add(n.id.name);
    else if (n.type === 'CatchClause') desenAdlari(n.param, kume);
    else if (/^Import(Default|Namespace)?Specifier$/.test(n.type)) kume.add(n.local.name);
  });
  return kume;
}

// Statik uye zinciri: a.b['c'] -> ['a','b','c']; statik degilse null.
function zincir(n) {
  if (n.type === 'Identifier') return [n.name];
  if (n.type === 'ThisExpression') return ['this'];
  if (n.type !== 'MemberExpression') return null;
  const sol = zincir(n.object);
  if (!sol) return null;
  if (!n.computed) return [...sol, n.property.name];
  if (n.property.type === 'Literal' && typeof n.property.value === 'string') return [...sol, n.property.value];
  return null;
}

function globalSoy(adlar) {
  let i = 0;
  while (i < adlar.length - 1 && GLOBAL_ADLAR.has(adlar[i])) i++;
  return adlar.slice(i);
}

function referansMi(node, ebeveyn) {
  if (!ebeveyn) return true;
  if (ebeveyn.type === 'MemberExpression' && ebeveyn.property === node && !ebeveyn.computed) return false;
  if ((ebeveyn.type === 'Property' || ebeveyn.type === 'MethodDefinition' || ebeveyn.type === 'PropertyDefinition')
    && ebeveyn.key === node && !ebeveyn.computed && !ebeveyn.shorthand) return false;
  if (/^(Import|Export)/.test(ebeveyn.type) && ebeveyn.type !== 'ExportDefaultDeclaration') return false;
  if (/Label/.test(ebeveyn.type) || ebeveyn.type === 'BreakStatement' || ebeveyn.type === 'ContinueStatement') return false;
  return true;
}

function importDenetle(kaynak, node, ihlaller) {
  if (K.dis_import_onek.some((o) => kaynak.startsWith(o))) { ihlaller.push(ihlalYap('dis_import', node, kaynak)); return; }
  const onekli = K.import_izinli_onek.some((o) => kaynak.startsWith(o)) && !kaynak.includes('..');
  if (!K.import_izinli.includes(kaynak) && !onekli) ihlaller.push(ihlalYap('import_disi', node, kaynak));
}

function sozlesmeDenetle(ast, mod, ihlaller) {
  const disa = new Map();
  for (const d of ast.body) {
    if (d.type !== 'ExportNamedDeclaration' || !d.declaration) continue;
    const dec = d.declaration;
    if (dec.type === 'FunctionDeclaration') disa.set(dec.id.name, { tur: 'fonksiyon', node: dec });
    else if (dec.type === 'VariableDeclaration') {
      for (const v of dec.declarations) if (v.id.type === 'Identifier') disa.set(v.id.name, { tur: dec.kind, node: v });
    }
  }
  for (const ad of ['init', 'renderAt']) {
    if (!disa.has(ad)) ihlaller.push(ihlalYap('sozlesme', ast, `${ad} disa aktarilmamis`));
  }
  const d = disa.get('duration');
  if (!d) {
    if (mod === 'serbest') ihlaller.push(ihlalYap('sozlesme', ast, 'duration disa aktarilmamis'));
    return;
  }
  const deger = d.node.init;
  const [alt, ust] = K.duration_aralik;
  if (d.tur !== 'const' || !deger || deger.type !== 'Literal' || typeof deger.value !== 'number') {
    ihlaller.push(ihlalYap('sozlesme', d.node, 'duration sayi literali olmali'));
  } else if (deger.value < alt || deger.value > ust) {
    ihlaller.push(ihlalYap('sozlesme', d.node, `duration ${alt} ile ${ust} arasinda olmali`));
  }
}

function denetleAst(ast, ihlaller) {
  const tanimli = tanimliAdlar(ast);
  const serbest = (ad) => !tanimli.has(ad);
  const takma = new Map(); // yerel ad -> Math|Date|performance|TSL
  const tslMi = (adlar) => adlar && (adlar[adlar.length - 1] === 'TSL' || takma.get(adlar[0]) === 'TSL');
  const kokCoz = (adlar) => {
    if (!adlar) return null;
    const s = globalSoy(adlar);
    return takma.has(s[0]) ? [takma.get(s[0]), ...s.slice(1)] : s;
  };
  // Takma adlar: const M = Math; const T = ctx.TSL; const { random } = Math;
  fullAncestor(ast, (n) => {
    if (n.type !== 'VariableDeclarator' || !n.init) return;
    const kok = kokCoz(zincir(n.init));
    if (!kok) return;
    const ad = kok.length === 1 && ['Math', 'Date', 'performance'].includes(kok[0]) ? kok[0] : (kok[kok.length - 1] === 'TSL' ? 'TSL' : null);
    if (!ad) return;
    if (n.id.type === 'Identifier') takma.set(n.id.name, ad);
    else if (n.id.type === 'ObjectPattern') {
      for (const p of n.id.properties) {
        const anahtar = p.key?.name ?? p.key?.value;
        const kural = ZAMAN_GLOBAL[`${ad}.${anahtar}`];
        if (kural) ihlaller.push(ihlalYap(kural, p));
        if (ad === 'TSL' && K.zamanlayici_tsl.includes(anahtar)) ihlaller.push(ihlalYap('zamanlayici', p, `TSL ${anahtar}`));
        if (ad === 'TSL' && K.look0_tsl.includes(anahtar)) ihlaller.push(ihlalYap('look0', p, `TSL ${anahtar}`));
      }
    }
  });

  fullAncestor(ast, (n, _s, atalar) => {
    const ebeveyn = atalar[atalar.length - 2];
    switch (n.type) {
      case 'ImportDeclaration':
        importDenetle(n.source.value, n, ihlaller);
        if (/^three(\/tsl|\/webgpu)?$/.test(n.source.value)) {
          for (const s of n.specifiers) {
            const ad = s.imported?.name ?? s.imported?.value;
            if (UYE_ZAMANLAYICI.has(ad)) ihlaller.push(ihlalYap('zamanlayici', s, ad));
            if (K.zamanlayici_tsl.includes(ad)) ihlaller.push(ihlalYap('zamanlayici', s, `TSL ${ad}`));
            if (K.look0_tsl.includes(ad)) ihlaller.push(ihlalYap('look0', s, ad));
            if (K.look0_post_disi.includes(ad)) ihlaller.push(postIhlal(s, ad));
          }
        }
        break;
      case 'ExportNamedDeclaration':
      case 'ExportAllDeclaration':
        if (n.source) importDenetle(n.source.value, n, ihlaller);
        break;
      case 'ImportExpression':
        ihlaller.push(ihlalYap('dis_import', n, 'dinamik import()'));
        break;
      case 'Identifier': identifierDenetle(n, ebeveyn, ihlaller); break;
      case 'WithStatement': ihlaller.push(ihlalYap('kacis', n, 'with')); break;
      case 'VariableDeclarator':
        // const { Math: M } = globalThis: global nesneden desenle ad cekmek hesaplanmis anahtar gibidir.
        if (n.id.type !== 'Identifier' && n.init?.type === 'Identifier' && GLOBAL_ADLAR.has(n.init.name)) {
          ihlaller.push(ihlalYap('kacis', n, `${n.init.name} deseni`));
        }
        break;
      case 'MemberExpression': uyeDenetle(n, kokCoz, tslMi, ihlaller); break;
      case 'CallExpression': cagriDenetle(n, serbest, ihlaller); tarihDenetle(n, kokCoz, ihlaller); break;
      case 'NewExpression': tarihDenetle(n, kokCoz, ihlaller); break;
      case 'AssignmentExpression':
        if (n.left.type === 'MemberExpression') {
          const adlar = zincir(n.left);
          const son = adlar?.[adlar.length - 1];
          if (son && K.look0_atama.includes(son)) ihlaller.push(ihlalYap('look0', n, `${son} atamasi`));
        }
        break;
      default: break;
    }
  });
}

function identifierDenetle(n, ebeveyn, ihlaller) {
  if (!referansMi(n, ebeveyn)) return;
  const ad = n.name;
  if (K.ag_erisimi.includes(ad)) ihlaller.push(ihlalYap('ag_erisimi', n, ad));
  if (K.zamanlayici.includes(ad)) ihlaller.push(ihlalYap('zamanlayici', n, ad));
  if (K.eval.includes(ad)) ihlaller.push(ihlalYap('eval', n, ad));
  if (K.dom_disi_serbest.includes(ad)) ihlaller.push(ihlalYap('dom_disi', n, ad));
  if (K.look0_tanimlayici.includes(ad)) ihlaller.push(ihlalYap('look0', n, ad));
  if (K.kacis.includes(ad) || K.kacis_yukleyici.includes(ad)) ihlaller.push(ihlalYap('kacis', n, ad));
  if (K.kripto.includes(ad)) ihlaller.push(ihlalYap('kripto', n, ad));
  if (K.date_global.includes(ad)) ihlaller.push(ihlalYap('date_now', n, ad));
}

// Date() her zaman o anki saati verir; new Date() yalniz argumansizken. Takma ad (const D = Date) dahil.
function tarihDenetle(n, kokCoz, ihlaller) {
  const kok = kokCoz(zincir(n.callee));
  if (!kok || kok.length !== 1 || kok[0] !== 'Date') return;
  if (n.type === 'CallExpression') ihlaller.push(ihlalYap('date_now', n, 'Date()'));
  else if (n.arguments.length === 0) ihlaller.push(ihlalYap('date_now', n, 'new Date()'));
}

const yukleyiciAdiMi = (ad) => typeof ad === 'string' && /Loader$/.test(ad);

// new X.YLoader().load(url), loader.load(url): yukleyici URL ile calismaz (yalniz ctx.varlik ve parseAsync).
function yukleyiciNesnesiMi(obje) {
  if (obje.type === 'NewExpression') {
    const c = obje.callee;
    return yukleyiciAdiMi(c.type === 'Identifier' ? c.name : (c.type === 'MemberExpression' && !c.computed ? c.property.name : null));
  }
  const z = zincir(obje);
  return Boolean(z) && yukleyiciAdiMi(z[z.length - 1]);
}

function uyeDenetle(n, kokCoz, tslMi, ihlaller) {
  const ham = zincir(n);
  const prop = !n.computed ? n.property.name : (n.property.type === 'Literal' ? String(n.property.value) : null);
  if (ham && GLOBAL_ADLAR.has(ham[0]) && ham.length >= 2) {
    const uye = K.dom_disi_uye.window;
    if (uye.includes(ham[ham.length - 1]) && ham.slice(0, -1).every((a) => GLOBAL_ADLAR.has(a))) {
      ihlaller.push(ihlalYap('dom_disi', n, ham.join('.')));
    }
  }
  if (n.computed && n.property.type !== 'Literal' && n.object.type === 'Identifier' && GLOBAL_ADLAR.has(n.object.name)) {
    ihlaller.push(ihlalYap('kacis', n, `${n.object.name}[hesaplanmis]`));
  }
  const adlar = kokCoz(ham);
  if (adlar) {
    const anahtar = adlar.slice(-2).join('.');
    if (adlar.length === 2 && ZAMAN_GLOBAL[anahtar]) ihlaller.push(ihlalYap(ZAMAN_GLOBAL[anahtar], n));
    if (adlar.length === 2 && adlar[0] === 'document' && K.dom_disi_uye.document.includes(adlar[1])) {
      ihlaller.push(ihlalYap('dom_disi', n, adlar.join('.')));
    }
    if (adlar.length === 1 && ham.length > 1) {
      // window.fetch, globalThis.setTimeout: serbest ad gibi
      const ad = adlar[0];
      if (K.ag_erisimi.includes(ad)) ihlaller.push(ihlalYap('ag_erisimi', n, ad));
      if (K.zamanlayici.includes(ad)) ihlaller.push(ihlalYap('zamanlayici', n, ad));
      if (K.eval.includes(ad)) ihlaller.push(ihlalYap('eval', n, ad));
      if (K.kacis.includes(ad)) ihlaller.push(ihlalYap('kacis', n, ad));
      if (K.kripto.includes(ad)) ihlaller.push(ihlalYap('kripto', n, ad));
    }
  }
  if (!prop) return;
  if (K.kacis_uye.includes(prop) || K.kacis_yukleyici.includes(prop)) ihlaller.push(ihlalYap('kacis', n, prop));
  if (UYE_ZAMANLAYICI.has(prop)) ihlaller.push(ihlalYap('zamanlayici', n, prop));
  if (K.date_uye.includes(prop)) ihlaller.push(ihlalYap('date_now', n, prop));
  if (prop === 'sendBeacon') ihlaller.push(ihlalYap('ag_erisimi', n, prop));
  if (prop === 'postMessage') ihlaller.push(ihlalYap('dom_disi', n, prop));
  if (K.look0_tanimlayici.includes(prop)) ihlaller.push(ihlalYap('look0', n, prop));
  if (['PostProcessing', 'RenderPipeline', 'EffectComposer'].includes(prop)) ihlaller.push(postIhlal(n, prop));
  const obje = zincir(n.object);
  if (tslMi(obje) && K.zamanlayici_tsl.includes(prop)) ihlaller.push(ihlalYap('zamanlayici', n, `TSL ${prop}`));
  if (tslMi(obje) && prop === 'pass') ihlaller.push(postIhlal(n, 'TSL pass'));
}

function cagriDenetle(n, serbest, ihlaller) {
  const c = n.callee;
  if (c.type === 'Identifier' && serbest(c.name)) {
    if (K.look0_tsl.includes(c.name)) ihlaller.push(ihlalYap('look0', n, c.name));
    if (K.look0_post_disi.includes(c.name)) ihlaller.push(postIhlal(n, c.name));
  }
  if (c.type === 'Identifier' && (c.name === 'setTimeout' || c.name === 'setInterval') && n.arguments[0]?.type === 'Literal') {
    ihlaller.push(ihlalYap('eval', n, 'metinli zamanlayici'));
  }
  if (c.type === 'MemberExpression') {
    const prop = !c.computed ? c.property.name : (c.property.type === 'Literal' ? String(c.property.value) : null);
    if (prop && K.kacis_yukle_metot.includes(prop) && yukleyiciNesnesiMi(c.object)) {
      ihlaller.push(ihlalYap('kacis', n, `yukleyici ${prop}(url)`));
    }
    if (prop && K.look0_tsl.includes(prop)) ihlaller.push(ihlalYap('look0', n, prop));
    if (prop === 'bloom' || prop === 'dof') {
      const obje = zincir(c.object);
      if (!obje || obje[obje.length - 1] !== 'post') ihlaller.push(postIhlal(n, `${prop} yalniz ctx.post ile`));
    }
  }
}

function tekille(ihlaller) {
  const gorulen = new Set();
  return ihlaller.filter((i) => {
    const k = `${i.kural}:${i.satir}:${i.sutun}`;
    if (gorulen.has(k)) return false;
    gorulen.add(k);
    return true;
  }).sort((a, b) => a.satir - b.satir || a.sutun - b.sutun);
}

// Kutuphane kipi (kod_runtime'in kendi dosyalari): sozlesme, boyut, import listesi ve post zinciri kurallari
// atlanir; renk/grade (look0), zaman ve ag kurallari aynen gecerlidir.
const KUTUPHANEDE_ATLANAN = new Set(['sozlesme', 'boyut', 'import_disi']);

/**
 * @param {string} kaynak modul kaynagi
 * @param {'serbest'|'set'} [mod]
 * @param {{kutuphane?: boolean}} [secenek]
 * @returns {{ok:boolean, ihlaller:{kural:string,satir:number,sutun:number,mesaj:string}[]}}
 */
export function denetle(kaynak, mod = 'serbest', { kutuphane = false } = {}) {
  let ast;
  try {
    ast = parse(kaynak, { ecmaVersion: 'latest', sourceType: 'module', locations: true });
  } catch (h) {
    const loc = h.loc ?? { line: 1, column: 0 };
    return { ok: false, ihlaller: [{ kural: 'ayristirma', satir: loc.line, sutun: loc.column + 1, mesaj: String(h.message) }] };
  }
  const ihlaller = [];
  if (Buffer.byteLength(kaynak, 'utf8') > K.modul_maks_bayt) ihlaller.push(ihlalYap('boyut', null));
  denetleAst(ast, ihlaller);
  sozlesmeDenetle(ast, mod, ihlaller);
  const suzulmus = kutuphane
    ? ihlaller.filter((i) => !i._post && !KUTUPHANEDE_ATLANAN.has(i.kural))
    : ihlaller;
  const sonuc = tekille(suzulmus).map(({ _post, ...i }) => i);
  return { ok: sonuc.length === 0, ihlaller: sonuc };
}

// argv[1] sembolik bag olabilir (FF_KOD_RUNTIME_KOK); import.meta.url gercek yoldur: iki taraf da cozulur.
function anaMi() {
  if (!process.argv[1]) return false;
  try {
    return realpathSync(fileURLToPath(import.meta.url)) === realpathSync(process.argv[1]);
  } catch {
    return false;
  }
}

if (anaMi()) {
  const i = process.argv.indexOf('--mod');
  const mod = i > 0 ? process.argv[i + 1] : 'serbest';
  if (!['serbest', 'set'].includes(mod)) {
    process.stdout.write(JSON.stringify({ ok: false, ihlaller: [{ kural: 'ayristirma', satir: 1, sutun: 1, mesaj: `gecersiz --mod: ${mod}` }] }));
    process.exit(2);
  }
  const kaynak = readFileSync(0, 'utf8');
  const sonuc = denetle(kaynak, mod);
  process.stdout.write(JSON.stringify(sonuc));
  process.exitCode = sonuc.ok ? 0 : (sonuc.ihlaller.some((x) => x.kural === 'ayristirma') ? 2 : 1);
}
