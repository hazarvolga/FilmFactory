// `node --test skills/sinema-studyo/kod_runtime/test/` girisi: Node klasoru index.js olarak calistirir.
// Klasordeki tum *.test.mjs dosyalarini sirayla yukler; her dosya kendi testlerini node:test ile kaydeder.
// Tek tek calistirmak icin: node --test skills/sinema-studyo/kod_runtime/test/*.test.mjs
'use strict';
const { readdirSync } = require('node:fs');
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');

const dosyalar = readdirSync(__dirname).filter((ad) => ad.endsWith('.test.mjs')).sort();

(async () => {
  for (const ad of dosyalar) {
    await import(pathToFileURL(join(__dirname, ad)).href);
  }
})().catch((hata) => {
  process.exitCode = 1;
  throw hata;
});
