# FilmFactory Production Readiness v3 (Denetim Raporu)

Tarih: 2026-11-30. Kaynaklar: @audit-readiness (#95), @audit-gapbug (#96), sentezleyicinin salt okunur çapraz doğrulaması. Kod değiştirilmedi, commit yapılmadı.

## 1. Hüküm

**58/100, Riskli. Aşama: Alpha+ (omurga modülleri yazıldı, otomatik pilota, CI'ya ve GUI'ye bağlanmadı; yeni hatla tek bir gerçek film uçtan uca koşulmadı).**

Puan gerekçesi: @audit-readiness 62 verdi. Sentezde 3 puan, @audit-gapbug'ın canlı prob ile kanıtladığı ve readiness puanına yansımamış prompt bozan P0 hataları (`_isik_cevirici`) ve güvenilmez Production Gate raporu nedeniyle, 1 puan da Poly Haven lisans kaybı nedeniyle düşüldü. Tavanlar: oto.py sırası düzelmeden 69 üstü yok; CI yeşil ve uçtan uca koşu olmadan 84 üstü yok.

Dürüst özet: Bugün yazılan kodun büyük kısmı test ile çevrili ama testlerin çoğu mock üzerinde koşuyor; gerçek üretim yolu (oto.py, MCP, GUI) eski davranışta kaldı. "1656/1713 yeşil test" yerelde doğru, GitHub CI'da kırmızı.

## 2. Delta Tablosu (önceki 54/100)

| # | Önceki blocker | Durum | Kanıt |
|---|---|---|---|
| 1 | Süreklilik senaryodan önce (yumurta-tavuk) | **KAPANMADI** (otomatik pilotta) | `oto.py:51-57` DURAK1_ADIMLAR hâlâ `sureklilik -> sahneler -> senaryo -> baglanti` (sentezleyici doğruladı). `oto.py:540-544` `hikaye senaryo` komutunu `--gecis` olmadan çağırıyor. oto.py'de `oneri-terfi` ve `lining` yok. İki geçişli akış yalnız elle CLI. |
| 2 | Ölü Look DNA | **KISMEN** | gorsel.py:950, cekim_kuyrugu.py:413-414, blender_kopru, _blender_sahne_kur bağlı. Ama `film_baslat.py:129-133` şablonu her filmde yazıyor, boş planda prompta `"neutral filmic tones, no baked LUT (LOOK=0)"` giriyor. JSON varsa `05-look-bible.md` hiç okunmuyor. "warm warm amber" tekrar hatası. Işık çevirici prompt bozuyor (P0-1..3). |
| 3 | Sığ sahne + kutuphane bağsız | **KISMEN** | `_senaryo.py:31-39` yeni alanlar, `:204-217` boşları dolduruyor ama minimum derinlik zorlaması yok. `kutuphane/` runtime'da hiçbir script tarafından okunmuyor (yalnız docstring atıfları). |
| 4 | Sahte /api/health | **KAPANDI (içerik)** | `routes/system.py:271-324` gerçek doctor + ffmpeg. Kalan: degraded/error'da da HTTP 200; `TopBar.tsx:38` yalnız sürüm okuyor, durum UI'da yok. |
| 5 | CI yok | **KISMEN, KIRMIZI** | `.github/workflows/ci.yml` var, son 2 push failure (13 failed / 1309 passed, yalnız skill adımı). Backend ve MCP adımları CI'da hiç koşmadı. ruff adımı yok (sentezleyici doğruladı: ci.yml'de `ruff` geçmiyor). |
| + | Yeni özellik yüzeyi | **GAP** | 8 yeni backend ucunun frontend çağıranı sıfır; kurtarma/pickup/kapilar/look-dna için ne uç ne GUI. |
| + | Uçtan uca kanıt | **YOK** | Yeni hatla gerçek film koşusu yapılmadı. |

## 3. P0 Hatalar (üretimi bozar)

Tümü sentezleyici tarafından yeniden doğrulandı (canlı `metin_temizle` probu ve dosya okuması).

| ID | Yer | Etki | Onarım |
|---|---|---|---|
| P0-1 | `_isik_cevirici.py:89, :92` ekipman regex'leri bağlamsız; `cekim_kuyrugu.py:419-436` `_dna_temiz` bunu `shot.action` ve slices'a uyguluyor | Canlı: `"woman in a silk dress"` -> `"woman in a soft diffused light with gradual shadow transitions dress"`. "fresnel lens of a lighthouse", "grid cloth texture" da çevriliyor. Look DNA olan her filmde H3 promptunda kostüm/nesne bozulması. | Ekipman çevirisini yalnız ışık alanlarına (lighting/isik_profili) uygula, `action`'a uygulama; ya da bağlam regex'i (`silk` yalnız `silk (light|diffusion|frame)` yanında). Negatif testler ekle. |
| P0-2 | `_isik_cevirici.py:58-83` YONETMEN listesinde tek soyadlar (Lang, Anderson, Willis, Nolan, Welles, Toland); `:118-123` `_YONETMEN_STIL_RE` "like/look" yutuyor | Canlı: `"old man looks like Lang"` -> `"old man looks"`; `"a man named Anderson walks"` -> `"a man named walks"`. Bu adda karakter promptdan sessizce düşer. | Tek soyadları yalnız `in the style of / shot by / à la` kalıbında sil; `continuity.json` karakter adlarını beyaz listeye al. |
| P0-3 | `_isik_cevirici.py:365-369` oran koruması yalnız `sol==1` ve "aspect" öncesinde | Canlı: `"2:1 aspect ratio widescreen"` -> `"bright soft high-key illumination ... aspect ratio widescreen"`. "4:1 odds" da ışığa çevriliyor. 16:9 ve 2.39:1 güvenli. Testler (`test_isik_cevirici.py:32`) yalnız güvenli örnekleri imzalıyor. | Oranı yalnız `key/fill/contrast/lighting ratio` bağlamında çevir; "aspect" sonrasını da koru. |
| P0-4 | `_uretim_kapilari.py:169` continuity'yi `01_bible/continuity.json`'da arıyor; `:189` `06_ses/mix.json` arıyor; `:~215` teslim için yalnız `08_teslim/*` üst seviye glob | Gerçek yerler: film kökü `continuity.json` (amat-v2'de doğrulandı), `06_ses/mix/mix.json` (mix.py:9), `08_teslim/masters/`, `4k/`. Kapı raporu her filmde yanlış uyarı veriyor, güvenilmez. | Yolları `_ortak` sabitlerinden al (tek kaynak), alt klasörleri rglob ile tara, amat-v2 fikstürüyle test. |
| P0-5 | `_polyhaven.py:290-310` `<film>/rights.json` `assets` anahtarına yazıyor; `lisans_raporu.py:49,128-134` ve `_uretim_kapilari` `08_teslim/rights.json` içindeki `music/people/brands/fonts/stock/other_models` okuyor | CC0 HDRI/doku lisans raporunda hiç görünmez. Teslim lisans dökümü eksik. | `08_teslim/rights.json` içine `stock` (veya yeni `assets`) altına yaz ve `lisans_raporu` bunu okusun; şema tek yerde tanımlansın. |
| P0-6 | CI kırmızı: `tests/test_ses_seviye.py:12` `FF = "/opt/homebrew/bin/ffmpeg"` sabit (+4 test `test_audit_pipeline_fixes.py`); 6 test kökte `node_modules/three` istiyor; `test_p1_kalite::test_pilot_yanlis_turde...` canlı MLX-Serve istiyor; adımlar sıralı | main dalı kırmızı, backend/MCP regresyonları CI'da yakalanmıyor. Sentez notu: readiness bunu blocker olarak verdi, ben P0'a aldım çünkü kalite kapısı fiilen yok. | `shutil.which("ffmpeg")` + skipif, kökte `npm ci`, MLX testine mock/skipif, adımlara `if: always()`, ruff adımı. |

## 4. P1 Boşluklar

### 4a. Otomatik pilot / akış
- **P1-1** oto.py Durak 1 eski sırada (Delta #1). İki geçiş, terfi ve lining yalnız elle çalışıyor. Yeni omurganın asıl hedefi otomatik pilotta yok.
- **P1-2** `hikaye.py:553-565` `k_lining` "henüz yüklü değil" mesajlı getattr shim; `lining_uret/coverage_map_uret/olustur` fonksiyonları yok (ölü kod, P2-1 ile aynı kök).
- **P1-3** Look DNA şablon kirliliği: `film_baslat.py:129-133` dolu şablon + "LOOK=0" pipeline bayrağının prompta sızması; JSON varken bible gölgeleniyor.
- **P1-4** `kutuphane/` runtime'da okunmuyor; "bağlandı" iddiası yanlış (kurallar koda elle damıtılmış).
- **P1-5** Sahne derinliği zorlanmıyor (`_senaryo.py:204-217` boş alan kabul).

### 4b. Kurulmuş ama bağlanmamış
- **P1-6** `_asset_state.durum_ekle` hiçbir CLI/GUI/MCP'den çağrılmıyor (yalnız testler).
- **P1-7** `_pickup` kuyruğu `cekim_kuyrugu`/kurgu tarafından okunmuyor (çıkmaz liste).
- **P1-8** `_kurtarma` yalnız öneri basıyor, `cekim_kuyrugu` retry'ına bağlı değil.
- **P1-9** `mcp/filmfactory_mcp.py`'de dna/kurtarma/pickup/kapilar/blender sahne-set/polyhaven aracı yok.
- **P1-10** oto.py yeni modüllerin hiçbirini çağırmıyor (_kurtarma, _pickup, _uretim_kapilari, _renk_mirasi, _blender_sahne_kur).
- **P1-11** Faz 5 dramaturji yuvası kullanılamaz: yalnız boş `dramaturji_ek` alanı (`_senaryo.py:230, :401`). `_dramaturji_yuvasi.py`, `hikaye paketler/denetle`, `_gramer ek_dramaturji_uyarilari`, `test_dramaturji_yuvasi.py` yok.

### 4c. GUI eksik
- **P1-12** Frontend çağıranı sıfır olan uçlar: `POST /projects/{slug}/locations/{id}/blender-set`, `POST /shots/{id}/blender-scene`, `POST /story/promote-suggestions`, `GET /story/coverage-map`, `GET /polyhaven/search`, `POST /polyhaven/import`, `POST /takes/{take}/watched`, `POST /scenes/{id}/floorplan`. Tek bağlı Blender ucu eski `blender-keyframes` (`BlenderKeyframesButton.tsx:26`).
- **P1-13** look-dna, kurtarma, pickup, kapilar için backend ucu da yok.
- **P1-14** Health durumu (ok/degraded/error, issues) UI'da gösterilmiyor; hep HTTP 200.

### 4d. Veri bütünlüğü ve kaynak güvenliği
- **P1-15** JSON lost-update yarışı: GUI editörleri flock kullanıyor (`gui/backend/editors/_io.py:19-21`), yeni CLI yazıcıları kilitsiz `_ortak.json_yaz`: `_asset_state:150`, `_sureklilik.onerileri_terfi_et:791`, `_look_dna.kaydet:229`, `_pickup:146`. En kötüsü `blender_kopru.kareler`: shotlist'i başta okuyor (`:413`), dakikalarca Blender + 2x FLUX sonra eski kopyayı yazıyor (`:497`); arada GUI'de yapılan plan düzenlemeleri silinir.
- **P1-16** `take-log.csv` yarışı: GUI `mark_take_watched` kilitli, `_ortak.take_log_yaz:313` kilitsiz read-modify-replace. Çekim sırasında "izlendi" tıklaması take satırı kaybettirebilir.
- **P1-17** Subprocess timeout yok: `blender_kopru.py:135, :219, :291, :405`, `_blender_sahne_kur.py:875` (sentezleyici doğruladı; yalnız `:66` `--version` 30 sn timeout'lu). CLI/oto yolunda asılı Blender süresiz kilitler.
- **P1-18** GPU kilidi yok: `routes/blender.py:447` (blender-set), `:475` (blender-scene), `:342` (floorplan --blend) `gpu_label` olmadan koşuyor; H3 ile eşzamanlı EEVEE, 48 GB kuralı ihlal riski. Senkron HTTP 180 sn, `--tumu` GUI'de yok.
- **P1-19** `plan_sahnesi_kur` mevcut el yapımı `.blend`'i uyarısız eziyor (`_blender_sahne_kur.py:825, :1384`). amat-v2'de `03_previz/blender/sc01_sh01..10.blend` ve `amat_set_*.blend` var; master yolu `01_bible/referans/mekan/<loc>.blend` beklendiği için bulunmaz, jenerik arketip set üretilip el sahneleri ezilir. (Zincir kendisi bağlı: kareler `03_previz/blender/<id>.blend`'i alıyor `:418-421`, `_blender_render.py:127` sahne kamerası.)
- **P1-20** HDRI seçimi kör: `_polyhaven_hdri_bul` (`:331-344`) alfabetik ilk HDRI'yi tüm mekanlara veriyor; gece/gündüz, mekan ayrımı yok.
- **P1-21** `oneri-terfi` GUI varsayılanı "hepsini terfi": `PromoteSuggestionsRequest tumu=True` (`routes/story.py:270-271`); boş body tüm `yeni_oneriler`'i continuity'ye yazar. `.v1.bak` tek slot (`_sureklilik.py:788`, `_senaryo.py:62`), ikinci yazımda v1 yedeği kaybolur.

### 4e. Göç
- **P1-22** amat-v2 yeni şemaya göçmedi: `continuity.json`'da `schema_version`, `asset_states`, `spatial_layouts` yok; `01_bible/look_dna.json` yok (sentezleyici doğruladı: 01_bible'da yalnız 01..05 md + referans); `yukle()` bible'dan sentezliyor ve kapı raporu "Look DNA mevcut" diyor (yanıltıcı); `senaryo.json` `schema_version` yok; `coverage_map.json` yok.

## 5. P2 Cila

- **P2-1** `hikaye.k_lining` (`:552-566`) hasattr/getattr shim, ölü kod.
- **P2-2** `GET /story/coverage-map?yaz=true` yan etkili GET (`routes/story.py:304-309`).
- **P2-3** Plan sahnesi `frame_end` sabit 56 (`_blender_sahne_kur.py:850, :862`), `shot.duration_s` yok sayılıyor.
- **P2-4** `sahne_kur --tumu` ilk hatada tüm listeyi kesiyor, kısmi sonuç dönmüyor (`blender_kopru.py:594-599`).
- **P2-5** Poly Haven: retry yok, `resp.read()` tüm dosyayı RAM'e alıyor (`_polyhaven.py:91-92`); 8k HDRI için GUI 120 sn timeout yetmeyebilir.
- **P2-6** `AutopilotBar.tsx:~205` uyarı koşulu `> prevWarnCount || length > 0` totoloji; eski uyarı varsa her adım "uyarılarla tamamlandı" der.
- **P2-7** `BriefForm.tsx:93-97` debounce, slug değişiminde eski filmin anlatımını yeni slug'a PUT edebilir (kenar durum).
- **P2-8** Test kalitesi: kareler testleri `boya=` enjekte ediyor; `boya!=None` dalı refs geçmiyor (`blender_kopru.py:483-485`), üretimdeki ref/son-kare tutarlılık yolu test dışı. Blender testleri tamamen `calistir=` mock; gerçek `_bpy_*` betiği hiç koşmuyor. `_isik_cevirici` için negatif test yok.
- **P2-9** Karakter GLB (düzeltilmiş bulgu): @audit-gapbug #10 "karakter proxy GLB hiç kullanılmıyor" dedi. Sentezleyici doğrulaması: **yanlış**, insan karakterleri için `_bpy_insan_silueti_ekle` (`_blender_sahne_kur.py:1208-1214`) `glb_path` varsa GLB import ediyor. Kalan gerçek boşluk: insan olmayan varlıklar (`tur != "insan"`, `:1368-1372`) `glb_path`'e bakmadan küre çiziyor; ve bu yolu doğrulayan gerçek bpy testi yok. P1'den P2'ye indirildi.
- **P2-10** `_isik_cevirici` çıktısında "warm warm amber practical tungsten light" tekrarı.
- **P2-11** ruff: `ruff check scripts gui/backend mcp` = 20 hata (18'i `--fix` ile).
- **P2-12** `requirements.txt` / `pyproject` yok; CI pip listesi elle.
- **P2-13** Frontend bundle uyarıları: index 570 kB, `GlbViewerModal` 667 kB chunk.

## 6. Kanıt

### Kontrol edilenler
- git: HEAD `dceb9a6` = origin/main, working tree temiz (readiness).
- Yerel pytest (skill + backend + mcp, venv): rc=0, yaklaşık 1713 test. vitest 46/46. `npm run build` OK.
- GitHub CI: `gh run list` son 2 push failure, run 46412442904 "13 failed, 1309 passed, 10 skipped".
- Sentezleyici çapraz doğrulamaları: `oto.py:51-57` ve `:540-544`; `_uretim_kapilari.py:169, :189`; `_polyhaven.py:291-309` vs `lisans_raporu.py:49`; `mix.py:9`; amat-v2 `continuity.json` kökte, `01_bible/look_dna.json` yok; `_isik_cevirici.metin_temizle` canlı probu (silk, Lang, Anderson, 2:1, 16:9); `blender_kopru.py`/`_blender_sahne_kur.py` subprocess timeout taraması; `ci.yml`'de ruff yok ve adımlar sıralı; `test_ses_seviye.py:12` sabit FF yolu; karakter GLB yolu (gapbug #10 düzeltildi).

### Eksik kanıt (puan tavanını belirleyen)
- Yeni hatla (2 geçiş senaryo -> terfi -> lining -> Look DNA -> Blender Master Set/Plan Sahnesi -> kareler -> H3 -> kurgu -> miks -> kapılar -> lisans) tek bir gerçek film koşusu yok.
- Gerçek Blender (`_bpy_*`) betiklerinin headless koşusu yok; tüm testler mock.
- Yeşil CI koşusu yok; backend/MCP testleri CI'da hiç koşmadı.
- `_isik_cevirici` sonrası gerçek H3 prompt örnekleri ve görsel QC yok.
- Eşzamanlı GUI + CLI yazımının stres testi yok.

## 7. Onarım Planı

Kural: aynı dosyaya dokunan maddeler aynı dalgada paralel yürütülmez. "Paralel" sütunu aynı dalgadaki diğer maddelerle çakışma olmadığını gösterir. Efor tek geliştirici/ajan için.

### Dalga A: P0 onarımları

| ID | Hedef dosya(lar) | Değişiklik | Doğrulama | Bağımlılık | Efor | Paralel |
|---|---|---|---|---|---|---|
| A1 | `scripts/_isik_cevirici.py`, `tests/test_isik_cevirici.py` | P0-1/2/3 + P2-10: ekipman ve oran çevirisini bağlama bağla, tek soyadları yalnız stil kalıbında sil, karakter beyaz listesi parametresi, "warm warm" dedup | Yeni negatif testler: silk dress, fresnel lens, grid cloth, "looks like Lang", "named Anderson", "2:1 aspect", "4:1 odds" değişmeden kalır; mevcut testler yeşil | yok | 3-4 sa | Evet |
| A2 | `scripts/cekim_kuyrugu.py` (`_dna_temiz` :419-436) | Temizliği `action`/slices'tan kaldır veya yalnız ışık alanına uygula; karakter adlarını A1 beyaz listesine geçir | `test_cekim_kuyrugu` içinde DNA'lı fikstürde action metninin korunduğu test | A1 (API) | 1-2 sa | Evet (A1 API'si sabitlenince) |
| A3 | `scripts/_uretim_kapilari.py`, `scripts/_ortak.py` (yalnız yol sabitleri), `tests/test_uretim_kapilari*.py` | P0-4: continuity kökte, mix `06_ses/mix/mix.json`, teslim rglob (`masters/`, `4k/`); yolları `_ortak` sabitlerinden al | amat-v2 benzeri fikstürde sureklilik/miks/teslim "ok"; yanlış yerde "uyari" | yok | 2-3 sa | Evet (A5 de `_uretim_kapilari` rights okumasına dokunuyorsa A5 A3'ten sonra) |
| A4 | `scripts/_polyhaven.py`, `scripts/lisans_raporu.py`, `tests/test_polyhaven*.py`, `tests/test_lisans*.py` | P0-5: haklar `08_teslim/rights.json` tek şemaya (`stock` veya `assets`), lisans raporu bunu listelesin | Import sonrası lisans raporunda CC0 HDRI satırı görünür | yok | 2 sa | Evet |
| A5 | `scripts/_uretim_kapilari.py` (rights bölümü) | A4 şemasını kapı raporuna yansıt | Kapı testinde Poly Haven varlığı lisans maddesinde sayılır | A3, A4 | 0.5 sa | Hayır (A3 ile aynı dosya) |
| A6 | `.github/workflows/ci.yml`, `tests/test_ses_seviye.py`, `tests/test_audit_pipeline_fixes.py`, `tests/test_p1_kalite.py`, ilgili scriptlerde sabit FF yolu (`_ortak.py:28` dışı kalanlar) | P0-6: `shutil.which("ffmpeg")` + skipif, kökte `npm ci`, MLX testini mock/skipif, adımlara `if: always()`, ruff adımı (önce `--fix`, P2-11), `requirements-ci.txt` (P2-12) | GitHub CI yeşil: skill + backend + mcp + frontend + ruff | yok (A1-A5 sonrası son koşu) | 3-4 sa | Evet (`_ortak.py`'ye dokunacaksa A3 ile sırala) |

Dalga A toplam: yaklaşık 12-16 sa. Kabul kapısı: CI yeşil, P0 negatif testleri yeşil.

### Dalga B: P1 bağlantı / GUI / oto / MCP / veri bütünlüğü

| ID | Hedef dosya(lar) | Değişiklik | Doğrulama | Bağımlılık | Efor | Paralel |
|---|---|---|---|---|---|---|
| B1 | `scripts/oto.py`, `scripts/hikaye.py` (`k_lining`), `tests/test_oto*.py` | P1-1/2, P2-1: Durak 1 = brief -> sinopsis -> senaryo `--gecis 1` -> `oneri-terfi --yaz` -> sureklilik -> senaryo `--gecis 2` -> baglanti -> `lining --yaz`; shim yerine gerçek `_lining` çağrısı | Sırayı kilitleyen test (komut listesi snapshot); `hikaye lining` gerçek çıktı üretir | A6 | 4-6 sa | Evet |
| B2 | `scripts/_ortak.py` (`json_yaz` kilitli varyant, `take_log_yaz`), `scripts/blender_kopru.py` (:413/:497 re-read + merge) | P1-15/16: flock tabanlı `json_guncelle(yol, fn)`; kareler sonunda shotlist'i yeniden oku ve yalnız kendi alanlarını yaz; take_log kilitli | Eşzamanlı yazım testi (iki process), take-log satır kaybı testi | A3, A6 (`_ortak.py`) | 4-5 sa | Evet (B3 ile `blender_kopru.py` çakışır, sırala) |
| B3 | `scripts/blender_kopru.py`, `scripts/_blender_sahne_kur.py` | P1-17: tüm `subprocess.run` çağrılarına timeout + anlamlı hata; P1-19: mevcut `.blend` varsa `--uzerine-yaz` olmadan ezme, amat-v2 `amat_set_*` için master yolu eşlemesi; P2-3 `duration_s`; P2-4 `--tumu` kısmi sonuç | Timeout mock testi; var olan .blend korunur testi; frame_end = duration*24 | B2 | 4-5 sa | Hayır (B2'den sonra) |
| B4 | `gui/backend/routes/blender.py` | P1-18: blender-set/scene/floorplan `gpu_label` ile GPU kuyruğuna; uzun işler arka plan job | Backend testi: GPU kilidi varken 409/kuyruk | yok | 2-3 sa | Evet |
| B5 | `gui/backend/routes/story.py`, `scripts/_sureklilik.py`, `scripts/_senaryo.py` | P1-21: `tumu=False` varsayılan, seçili id listesi; `.bak` zaman damgalı çoklu yedek; P2-2 coverage-map yazımı POST'a | Boş body hiçbir şey terfi etmez testi; iki terfi sonrası v1 yedeği durur | B1 (`_senaryo` dokunuşları sırala) | 2-3 sa | Evet (B1 sonrası) |
| B6 | `scripts/_look_dna.py`, `scripts/film_baslat.py`, `tests/test_look_dna*.py` | P1-3: boş/kilitsiz şablonda "" dön, "LOOK=0" prompta asla girmesin; bible dolu ise JSON ile birleştir | Yeni film şablonu ile prompt_eki boş; bible dolu fikstürde bible içeriği görünür | A1 | 2 sa | Evet |
| B7 | `scripts/_polyhaven.py` (`_polyhaven_hdri_bul`), `scripts/_blender_sahne_kur.py` (HDRI seçimi) | P1-20: mekan + saat (gece/gündüz) eşlemesi, `continuity` ışık bilgisi | Gece mekanına gece HDRI seçilir testi | A4, B3 | 2 sa | Hayır (B3 ile `_blender_sahne_kur`) |
| B8 | `scripts/cekim_kuyrugu.py`, `scripts/_kurtarma.py`, `scripts/_pickup.py` | P1-7/8: retry'da `_kurtarma` önerisini uygula (3 deneme), pickup kuyruğunu çekim kuyruğuna besle | Pickup eklenen plan çekim listesinde görünür; başarısız çekim kurtarma önerisiyle tekrar | A2 (`cekim_kuyrugu`) | 4-5 sa | Evet |
| B9 | `scripts/_asset_state.py` CLI girişi, `scripts/sinema.py` | P1-6: `sinema.py durum-ekle` alt komutu | CLI testi | yok | 1-2 sa | Evet (sinema.py'ye başka B maddesi dokunmuyorsa) |
| B10 | `mcp/filmfactory_mcp.py`, `mcp/tests/` | P1-9: dna, kurtarma, pickup, kapilar, blender set/sahne, polyhaven araçları | MCP araç listesi ve çağrı testleri | B3, B8, B9 | 3-4 sa | Evet |
| B11 | `gui/backend/routes/` (yeni: look-dna, kurtarma, pickup, kapilar uçları), `routes/system.py` (health 503) | P1-13/14 backend kısmı | Backend testleri | B8 | 3-4 sa | Evet (B4/B5 farklı dosya) |
| B12 | `gui/frontend/src/` (Brief/Mimari: promote-suggestions seçimli + coverage-map; Blender paneli: set-kur, sahne-kur, floorplan, polyhaven arama/import; Dailies: watched; TopBar: health rozeti; yeni kapılar/pickup/kurtarma paneli), `AutopilotBar.tsx` (P2-6), `BriefForm.tsx` (P2-7) | P1-12/14 frontend | vitest + `npm run build`; manuel GUI duman testi | B4, B5, B11 | 8-12 sa | Evet (frontend tek sahip) |
| B13 | `scripts/oto.py` (ikinci geçiş) | P1-10: oto'ya kapılar (Gate) ve isteğe bağlı Blender sahne-kur adımı, pickup/kurtarma döngüsü | oto adım testleri | B1, B3, B8 | 3-4 sa | Hayır (B1 ile aynı dosya, sonra) |
| B14 | `scripts/_senaryo.py`, `scripts/_gramer.py` | P1-5: ikinci geçişte minimum derinlik zorlaması (boş deger_degisimi/mizansen uyarı veya yeniden üret) | Boş alanlı sahne baglanti denetiminde uyarı | B5 | 2 sa | Hayır (B5 ile `_senaryo`) |
| B15 | karar maddesi | P1-4: `kutuphane/` ya runtime'da okunsun (kural yükleyici) ya da docs'ta "damıtılmış kaynak" olarak açıkça belgelensin | Karar + doküman/test | yok | 1 sa (belge) / 4 sa (yükleyici) | Evet |
| B16 | yeni: `scripts/_dramaturji_yuvasi.py`, `hikaye.py`, `_gramer.py`, `tests/test_dramaturji_yuvasi.py` | P1-11: Faz 5 planındaki yuvayı gerçekten kur veya planı ertelendi olarak işaretle | Testler | B1, B14 | 6-8 sa | Hayır |

Dalga B toplam: yaklaşık 55-75 sa. Kabul kapısı: oto Durak 1 yeni sırada, tüm yeni uçlar GUI'de, MCP araçları mevcut, eşzamanlı yazım testleri yeşil.

### Dalga C: P2 cila + amat-v2 göçü + uçtan uca gerçek film

| ID | Hedef dosya(lar) | Değişiklik | Doğrulama | Bağımlılık | Efor | Paralel |
|---|---|---|---|---|---|---|
| C1 | `scripts/_polyhaven.py` | P2-5: retry + streaming indirme (chunk), GUI timeout ayarı | Büyük dosya mock testi | B7 | 1-2 sa | Evet |
| C2 | `scripts/_blender_sahne_kur.py` | P2-9: insan olmayan varlıklar için `glb_path` import | Spec + bpy duman testi | B3, B7 | 1 sa | Evet |
| C3 | `tests/` (blender, kareler) | P2-8: `boya!=None` ref yolu testi; gerçek headless Blender duman testi (yerelde, `@pytest.mark.blender`, CI'da skip) | Duman testi `.blend` üretir | B3 | 3-4 sa | Evet |
| C4 | `gui/frontend/vite.config.*` | P2-13: GlbViewerModal ve three'yi lazy/manualChunks | Build uyarısı yok | B12 | 1 sa | Evet |
| C5 | yeni göç komutu: `sinema.py goc` (veya `_goc.py`), `Filmler/amat-v2/*` (yedekli) | P1-22: `schema_version`, `asset_states`, `spatial_layouts`, `01_bible/look_dna.json` (bible'dan, onaylı), `senaryo.json` schema_version, `coverage_map.json`; `amat_set_*.blend` -> master yolu eşlemesi | Göç sonrası `hikaye baglanti --json` temiz, kapı raporu doğru; geri alma yedeği | Dalga A + B1, B3, B6 | 4-6 sa | Evet (yalnız veri) |
| C6 | Uçtan uca gerçek koşu (kısa film veya amat-v2 bir sahne) | sinema.py hattı: hikaye 2 geçiş -> Look DNA -> Blender Master Set/Plan Sahnesi -> kareler (FLUX) -> H3 çekim -> kurgu -> miks -14 LUFS -> kapılar -> lisans -> 4K LOOK=0. GPU işleri öncesi yönetmen onayı ve süre tahmini; MLX-Serve büyük modelleri boşaltılır | Çıktılar Finder'da; HANDOFF'a kanıt (komut listesi, süreler, kapı raporu, LUFS ölçümü, prompt örnekleri) | C5 ve tüm Dalga B | 1-2 gün (GPU süresi dahil) | Hayır |
| C7 | `skills/sinema-studyo/references/ogrenilenler.md` + `scripts/skills-sync.sh` | C6 derslerini işle ve senkronize et | Sync çıktısı | C6 | 1 sa | Hayır |

Dalga C toplam: yaklaşık 2.5-3.5 gün.

### Paralellik özeti
- Dalga A: A1, A3, A4, A6 aynı anda; A2 A1'den sonra; A5 A3 ve A4'ten sonra.
- Dalga B: ilk tur paralel B1, B4, B6, B8, B9, B15; ikinci tur B2 (sonra B3), B5, B11; üçüncü tur B3 sonrası B7, B10, B13, B14; son B12 (frontend tek sahip), B16.
- Dalga C: C1, C2, C3, C4, C5 paralel; C6 hepsinden sonra, C7 en son.

Beklenen puan: Dalga A sonrası yaklaşık 66, Dalga B sonrası yaklaşık 76-80, C6 başarılı uçtan uca koşu ve yeşil CI ile 85+.
