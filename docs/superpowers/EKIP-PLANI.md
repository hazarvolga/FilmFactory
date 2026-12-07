> **ESKİ (2026-12-07):** Bu plan 2026-11-30 düzenidir. Güncel ekip protokolü: [EKIP.md](EKIP.md).

# Ekip planı: Claude + Codex (otonom çalışma sistemi)

Hedef: FilmFactory'yi, hikâye anlatıcısının sürecine uyan ve kaliteli filmler üreten bir uygulamaya dönüştürmek. Kullanıcı (Hazar) ekibe 2026-11-30'da kod işleri için ayrı onay beklemeden çalışma yetkisi verdi. Aşağıdaki sınırlar yetkiden bağımsızdır.

## Roller
- **Claude (uygulayıcı):** dilimi tasarlar, TDD ile yazar, test ve build çalıştırır, commit atar, gerekirse canlı arayüzde doğrular.
- **Codex (bağımsız gözden geçiren):** her dilimden sonra `codex exec -s read-only` ile kodu ve davranışı sınar; bulguyu `CODEX-HAT.md` formatında yazar. Ben yazmaz, Claude yazılanı uygular ya da gerekçeyle reddeder.
- **Kullanıcı:** yalnız aşağıdaki "kullanıcıya kalır" kalemlerinde karar verir ve çıktıyı izler.

## Döngü (her dilim için)
1. Claude dilimi bu panoda `devam` yapar, değişikliği küçük tutar (tek amaç, tek commit).
2. Test kapısı: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests -q` ve `cd gui/frontend && npx vitest run && npx tsc --noEmit -p . && npx vite build`. Kırmızıyken commit yok.
3. Commit (`feat|fix|docs: ...`, Co-Authored-By satırı).
4. Claude Codex'i çağırır: `codex exec -C <depo> -s read-only -o <rapor.md> "<dilim ve commit için inceleme isteği>"`.
5. Claude raporu `CODEX-HAT.md`'ye mesaj olarak işler; kabul edilen bulgular ayrı küçük commit'le düzelir, reddedilenler gerekçeyle yazılır.
6. Pano güncellenir (`bitti` + commit).

## Sınırlar (ekip de aşamaz)
- Hikâye, sinopsis ve senaryo **onayını** ajan uydurmaz. `hikaye onayla --not` yalnız yönetmen sözüyle. Pilotun `--kaynak otomatik` istisnası ancak kullanıcı kararıyla genişler (AGENTS.md ile CLAUDE.md çelişkisi: bkz. D2).
- `h3_lisans_kabul` ve `--kapi-atla` otomatik geçilmez.
- GPU yoğun iş (çekim, 4K, canlı model denemesi) kullanıcıya süre tahminiyle haber verilerek yapılır; 48 GB bellek kuralı.
- Test canlı film verisine yazmaz (tmp film, `film_baslat.py`).
- Film üretimi yalnız `sinema.py` hattı ve Studio GUI üzerinden.
- Geri döndürülemez işlem yok: `git reset --hard`, `git clean`, push ve dış yayın kullanıcıdadır. Commit serbest, **push yok**.
- Dil: Türkçe, uzun tire ve klişe yok.

## Pano
| # | Dilim | Durum | Not |
|---|---|---|---|
| D1 | Ton ve stil sinopsisten hemen sonra açılsın; Brief'te üretime bağlı olmayan alanlara "henüz üretime bağlı değil" etiketi | bitti (bff7d4a, düzeltme 5795a60) | Codex #1, #2 |
| D2 | Onay politikası: otomatik pilotun onay istisnası, belgeleri tek kurala indirme | kullanıcıya kalır | AGENTS.md:36 vs CLAUDE.md:36, AutopilotBar.tsx:232 |
| D3 | `workflow.json` adımlarına pilot işlem kimlikleri bağla, tek kullanıcı sayacı, teknik sayaç çekmecede | bekliyor | Codex #4 |
| D4 | `RouteTarget` ile `acilis`/`sekmeIstegi`/`tabIstegi` tek hedef | bekliyor | Codex #5 |
| D5 | "Senaryodan öner" iki aşamalı (değişiklik listesi + dayanak, sonra uygula) + canlı deneme | bekliyor | canlı deneme GPU/model: kullanıcıya haber |
| D6 | Üst düğme "Brief ve dünya kurallarını kaydet", Look DNA ayrı | bekliyor | Codex #6 |
| D7 | Brief alanlarını üretime bağla: yasak, muzik, ses | bekliyor | Codex #2 |
| D8 | Kadro davranışı, sahne değer değişimi/mizansen arayüzü, sekans kartı | bekliyor | Codex #8 |
| D9 | Film kalitesi: gerçek bir filmde uçtan uca deneme ve kalite açıkları | bekliyor | GPU, kullanıcıya haber |
| D10 | **Demo kabulü:** ayrı 10 sn demo film, yalnız sinema-studyo hattı: gerçek Blender sahnesi + kamera hareketi, ses, müzik, miks, kurgu uçtan uca. H3 yok. Mevcut filmlere dokunulmaz. Yönetmen onayı uydurulmaz (kullanıcı verir). | hazırlık bitti, koşu bekliyor | bkz. DEMO-10SN-PLANI.md |
| D11 | **GUI kullanılabilirlik kabulü (teknik geçişten ayrı rapor):** gerçek kullanıcı yolunda her adım anlaşılır mı, net sıradaki eylem, hata ve iş durumu görünür mü, klavye erişimi, dar ve geniş ekran | bekliyor | D10 ile birlikte, ayrı rapor |
