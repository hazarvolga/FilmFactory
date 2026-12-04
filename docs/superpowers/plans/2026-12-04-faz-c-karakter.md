# Faz C: Karakter sayfası (alt plan)

> **For agentic workers:** Bu alt plan `docs/superpowers/plans/2026-12-04-renk-blender-karakter-goz.md` ana planının Faz C bölümüdür. Görevler sırayla, TDD ile (önce kırmızı test, sonra en küçük uygulama) yürür. Her görev kendi commit'iyle kapanır. Faz sonunda bağımsız inceleme, tek düzeltme dalgası, sonra iki depoda `--no-ff` birleştirme. Faz B (`feat/faz-b-blender`) main'e alınmadan Faz C dalı açılmaz.

**Goal:** Karakter için kural setine uyan bir "karakter sayfası" üretilir: üst sırada 4 tam boy görünüm (önden, 3/4, profil, arkadan), alt sırada 6 detay paneli (yüz yakın, göz makro, yüz profil, eller iki taraf, taşınan prop, ayakkabı). Fon düz gri, ışık aynı, kostüm birebir aynı. Paneller ayrı dosyalar olarak saklanır ve sabit yerleşimle tek bir `sayfa.png` olarak birleştirilir. Sayfa, mevcut aday/kilit akışıyla kimliğin `ref`'i olabilir. Kilitlenince keyframe yolu tüm sayfayı değil, önden paneli (yakın planda yüz panelini) alır. Mevcut tek kare ve 3 görünümlü kart (`__kart__`) aynen çalışmaya devam eder. Kadro kartında (SPA) 4+6 sayfa görünümü, dry-run + belirteçle sayfa üretimi ve tek panel düzeltmesi olur.

**Architecture:**
- Skill:
  - Saf kurallar yeni `_karakter_sayfa.py` modülünde durur: panel tablosu, türe göre panel istemleri, prop seçimi, yerleşim, ad kuralları, `sayfa.json` kurma ve doğrulama, 3B yol seçimi.
  - Komutlar yeni `_karakter_sayfa_komut.py` modülünde durur: `k_sayfa`, `k_sayfa_panel`, `birlestir`. `gorsel.py` (2037 satır) yalnız ayrıştırıcı satırlarını ve dağıtım girdisini alır (`_kaynak_komut` deseni).
- Aşağı akış: `_referans.tek_gorunum` / `yuz_kirp`, `__sayfa__` adlı referansta kırpma yapmaz; sayfa klasöründeki `on.png` / `yuz_on.png` kopyasını döner. `gorsel kare`, `gorsel glb` ve `blender_kopru` bu tek kancadan geçer.
- GUI:
  - Yeni `gui/backend/routes/cast_sheet.py` (cast.py 679 satır, büyümez; yalnız `_kind` bir satır alır).
  - SPA'da yeni `components/character-sheet.tsx` ve `lib/sheet-policy.ts`. `IdentityCard` karakter grubunda bileşeni kendi içinde bağlar. Veri bileşenin kendi GET'iyle gelir, bu yüzden `story.tsx` büyümez.

**Tech Stack:** Python 3.11 (`vendor/videoturko/.venv/bin/python`; numpy 2.5 + ffmpeg ile görüntü G/Ç, Pillow yok, cv2 5.1 var ama kullanılmaz), MLX-Serve FLUX.2 klein (`/v1/images/generations` + `/v1/images/edits`), FastAPI + `runner.start_job` / `dry_run_store` / `check_ram_preflight` / `unload_mlx_and_wait`, Next.js SPA (`codex-gui-spa`), pytest, vitest.

**Spec:**
- Ana plan Faz C.
- Kural seti `docs/superpowers/referans/karakter-sayfasi-ornek.webp` (git dışı). Görselde 1600x1600 kare, üst 4 tam boy, alt 6 dikey detay, düz gri fon ve yazı yok.
- Faz B Karar 4 ve 6: turntable 4 PNG (`on|uc_ceyrek|profil|arka`, 0/45/90/180 derece), GPU işi, `--onay`.
- Hafıza `karakter-sayfasi-kural-seti`.

## Global Constraints
- Ana planın "Genel Kısıtlar" bölümü aynen geçerlidir:
  - Dallar `feat/faz-c-karakter` iki depoda main'den açılır.
  - Tek hat `sinema.py gorsel ...`; Python ortamı venv.
  - GPU koşturulmaz. FLUX testte sahtedir. Canlı film verisine dokunulmaz.
  - 8742'ye dokunulmaz.
  - SPA'da `pnpm tsc --noEmit` ve `pnpm vitest run`.
  - Proxy kuralı: dar doğrulayıcı, `Object.hasOwn`, bilinmeyen anahtar 422.
  - Yeni dosya en çok 400 satır. `components/story.tsx` büyümez.
  - `git add` yalnız adı verilen dosyalarla. Commit sonu `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Ajan sayfayı kilitlemez, `onayla` çağırmaz, `--kaynak otomatik` ile sayfa kaydı yazmaz. Kilit yalnız yönetmenin mevcut "Kilitle" düğmesiyle olur.
- Fotokopi yasağı: tek panel düzeltmesi hiçbir zaman metinden sıfır üretim (t2i) değildir. Mevcut panel ya da önden panel temel alınarak düzenleme (`edit`) veya bölgesel düzeltme (`duzelt --bolge`) yapılır. Kaynak sayfa değişmez; düzeltme yeni sayfa sürümüdür (`..._r<n>`).
- Kapsam dışı (deftere yazılır):
  - Pilot (`oto.py`) sayfa üretimi.
  - MCP aracı.
  - Mekân ve nesne sayfası.
  - Fotoğraftan sayfa (`--kaynak`).
  - H3'e çoklu panel referansı (`ref_image`).
  - Panelleri göz modeliyle otomatik denetleme. Faz D'nin göz kartı konusuna yakın; aday.

## Kararlar (denetleyen)
1. **Üretim yolu: ayrı paneller + sabit yerleşim, tek atış sayfa yok.**
   - Gerekçe: 2026-11-26 ölçümünde 4. "yakın plan" panosu bölme çizgisi ve tutarsız yüz verdi; profil görünümü 3/4 ile aynı çıktı (`gorsel.py` k_karakter yorumu). Tek istemde 10 panel daha kötü olur.
   - Tutarlılığı tohum değil zincir sağlar:
     - `on` (önden tam boy) t2i ile, tohum S ve sabit negatif listeyle üretilir.
     - Kalan 9 panel `on`'dan `edit` ile üretilir. Görüntü 1 = `on.png`; istem "same person, same face, hair, clothing" kilidi + panel eki.
     - Tohumlar: panel i için S+i. Hepsi `sayfa.json`'a yazılır.
   - İstemler pozitif fiziksel kamera dili kullanır (ogrenilenler 2):
     - profil: `exact side profile, body and face turned 90 degrees to the left, nose pointing at the left frame edge, only one eye visible`
     - arka: `seen from behind, back turned to the camera, face not visible`
   - Fon `neutral mid-grey seamless studio background`, ışık `even soft studio light`. Hepsi `_karakter_sayfa.ORTAK` sabitinde durur.
2. **3B yolu: turntable kareleri yalnız yapı referansıdır, sayfaya ham konmaz.**
   - Faz B Workbench/Eevee kareleri çıplak, düz gri gövde verir. Üst sıraya ham konursa fotogerçekçi detay panelleriyle stil kopar.
   - `--yol 3b` iken üst sıranın her paneli `edit` ile üretilir: görüntü 1 = turntable açısı (poz, siluet, oran, kamera açısı kilidi). `on` dışındaki panellerde görüntü 2 = `on.png` (yüz ve kostüm kilidi). Detaylar flux yolundaki gibi `on`'dan üretilir.
   - `--yol otomatik`: 4 turntable PNG diskte varsa ve GLB/blend'den yeniyse 3b, yoksa flux. Seçim ve neden dry-run çıktısında ve `sayfa.json`'da (`yol`, `yol_neden`) durur.
   - Turntable yolları elle yazılmaz. `_blender_paket.plan_kur(film, "turntable", grup="karakter", ad=ad, sadece_plan=True)` çağrısının `job.render.klasor` + `adlar` alanlarından okunur. İçe aktarma ya da plan hatası flux'a düşer, neden yazılır. Turntable dosyalarının sha256'sı `girdiler`'e yazılır.
3. **Depolama: mevcut referans klasörü, sürümlü sayfa klasörü, yeni continuity alanı yok.**
   - `01_bible/referans/karakter/<ad>__sayfa__s<S>/` klasöründe şunlar durur:
     - 10 panel dosyası: `on, uc_ceyrek, profil, arka, yuz_on, goz, yuz_profil, eller, prop, ayakkabi` (`.png`).
     - Her panelin `calistir_motor` yan dosyası (`.png.json`).
     - `sayfa.json`.
   - Birleşik sayfa klasörün yanında durur: `<ad>__sayfa__s<S>.png`, yan dosyası `{"sayfa": "<klasör rel>"}`. Bu PNG mevcut `_candidates` taramasına aday olarak düşer (glob alt klasöre inmez). Mevcut kilit, taslak seçim ve "Referans olarak seç" akışı aynen çalışır.
   - Panel düzeltmesi klasörü `<ad>__sayfa__s<S>_r<n>/` olarak kopyalar ve yalnız o paneli değiştirip yeniden birleştirir. Kilitli sayfa baytı hiç değişmez.
   - `sayfa.json` (surum 1) alanları:
     - `kimlik`, `tur`, `seed`, `yol`, `yol_neden`
     - `tarif_sha`: continuity tarifinin sha256'sı; değişince GET `bayat: true` döner, yalnız uyarı.
     - `kaynak_sayfa`: düzeltmede üst sürüm.
     - `paneller: {ad: {dosya, kaynak: t2i|edit|3b+edit|revize|bolge, seed, girdiler}}`
     - `birincil: ["on", "uc_ceyrek", "yuz_on"]`
     - `yerlesim: {surum: 1, w, h}`
   - continuity bağı `ref → <ad>__sayfa__s<S>.png → klasör/sayfa.json (kimlik == ad)` zinciridir. Yeni sunucu alanı açılmaz. Gerekçe: `KARAKTER_SUNUCU_ALANLARI`, `preserve_refs` düşürme listesi ve unlock rotası değişmeden kalır, tek doğruluk kaynağı ad olur. `onayla` ve editörün `_apply_reference_updates` adımı `__sayfa__` referansında `sayfa_dogrula` çağırır: kimlik eşleşmeli, 10 panel klasör içinde olmalı.
4. **Yerleşim (saf fonksiyon, yazısız):**
   - Tuval 2048x1488, kenar 32, ara 16, fon (128, 128, 128).
   - Üst sıra: 4 hücre, 484x968.
   - Alt sıra: 6 hücre, 317/318x440. Kalan pikseller soldan dağıtılır.
   - Üretim boyutları: tam boy 704x1408 (1:2), detay 832x1152.
   - Hücreye oran korunarak sığdırılır, kenar boşluğu gri kalır, kırpma yok.
   - Etiket sayfaya basılmaz: `drawtext` yok, ayrıca metin modeli bozuyor. Etiketler yalnız SPA'dadır.
   - G/Ç `gorsel.oku/boyutla/yaz` (ffmpeg + numpy) ile yapılır.
5. **Tür ve prop:**
   - `hayvan` ve `yaratik` türlerinde panel ekleri değişir:
     - eller → `front paws / hands exactly as described`
     - ayakkabi → `feet or paws`
   - Yaratık uzuv kilidi `_karakter.YARATIK_UZUV` eklenir.
   - Prop sırası:
     1. `--prop "<English>"`
     2. Tarifteki `holding|carrying ...` yan cümlesi (`_karakter._GIYSI_KES` ile bölünür)
     3. Bulunamazsa `belt, buckle and costume texture detail` (`sayfa.json` `prop_kaynak: "kostum"`).
6. **Aşağı akış (en küçük bağ):**
   - Keyframe karakter başına tek görüntü almaya devam eder. Edit en çok 4 görüntü alır. Pano verildiğinde aynı kişi 8/8 karede ikilenmişti (ogrenilenler 20).
   - Sayfa kilitliyse:
     - normal plan → `on.png`'nin kopyası `klasör/<sayfa>__tek.png`
     - insan CU/ECU/MCU → `yuz_on.png`'nin kopyası `klasör/<sayfa>__yuz.png`
     - Kopyalar kaynaktan eskiyse yenilenir (mevcut önbellek kuralı). Adların `__tek` / `__yuz` sonekiyle bitmesi `k_kare`'deki rol ve `coklu_pano` mantığını değiştirmeden çalıştırır.
   - `PANO_ISARETLERI`'ne `__sayfa__` eklenir.
   - `k_glb` içindeki `"__kart__" in name` denetimi `_referans.pano_mi(name)` olur.
   - `blender_kopru._sureklilik_refleri` yalnız `__sayfa__` referansında `tek_gorunum` uygular; `__kart__` davranışı birebir aynı kalır.
   - `uc_ceyrek` bu fazda hiçbir yere beslenmez, `birincil` listesinde ileriki tüketiciler (H3 `ref_image`, Faz D) için durur.
7. **Kapılar:**
   - Tam sayfa 10 FLUX çağrısıdır (~5-10 dk). GUI'de dry-run + `confirm_token` (argv'ye bağlı) + `pre_start` içinde `unload_mlx_and_wait` ve `check_ram_preflight(h3=False)` uygulanır. `start_job(is_gpu=True)` çalışır, `on_finish` görsel modeli boşaltır. Belirteç yalnız iş başlayınca harcanır.
   - Tohum sunucuda hesaplanır: `42 + 10 * mevcut_sayfa_sayısı`. Arada yeni sayfa oluşursa argv değişir ve belirteç geçmez (güvenli taraf).
   - Tek panel düzeltmesi tek FLUX çağrısıdır. Mevcut `revise` gibi istemci onaylıdır: `tokenless` `ConfirmDialog` + `async_job`. Gerekçe: Türkçe not sunucuda çevrilir, çeviri belirlenimsiz olduğu için argv belirteci kararlı tutulamaz.
   - CLI'da `--dry-run` hiçbir dosya yazmaz.
   - `main()` içindeki `--flux` tohum bloğu yalnız `karakter|mekan|nesne|isik` komutlarına uygulanır. Bu yapılmazsa `sayfa` için `referans/sayfa` klasörünü tarar, bu bir hata olur.
8. **Mevcut yollar korunur:** `gorsel karakter` (3 görünümlü kart), "FLUX adayı oluştur" ve pilot aynen kalır. Sayfa ayrı ve daha pahalı bir eylemdir; hızlı keşif kartın işidir.

## Review Focus
1. Fotokopi: panel düzeltmesinde t2i çağrısı hiç yapılmıyor mu? Kaynak sayfa klasörü ve PNG'nin sha256'sı düzeltmeden sonra aynı mı?
2. Aşağı akış: birleşik sayfa hiçbir yolda (kare, glb, blender_kopru) bütün halde edit'e gidiyor mu? `__kart__` ve tek kare referanslarda çıktı birebir aynı mı?
3. GPU kapısı: belirteçsiz başlatma reddediliyor mu? argv değişince belirteç geçmiyor mu? Boşaltma ve RAM ön kontrolü kilit içinde mi? Belirteç yalnız iş başlayınca mı harcanıyor?
4. Yol güvenliği: sayfa adı deseni, panel enum'u ve `sayfa.json` dosya girdileri klasöre sınırlı mı (`..`, mutlak yol, dışa sembolik bağ)? Kilit ve taslak seçim sayfa doğrulamasından geçiyor mu?
5. Ajan kilitlemiyor mu (yeni kodda `ref` yazan tek yol `onayla`/editör mü)? Proxy yeni üç uçta dar doğrulayıcı uyguluyor mu, bilinmeyen anahtar 422 dönüp arka uca gitmiyor mu?

---

## C1: Saf kurallar (`_karakter_sayfa.py`)
**Files:** `skills/sinema-studyo/scripts/_karakter_sayfa.py`, `skills/sinema-studyo/tests/test_karakter_sayfa.py`.
**Interfaces:**
- Sabitler:
  - `PANELLER = ("on", "uc_ceyrek", "profil", "arka", "yuz_on", "goz", "yuz_profil", "eller", "prop", "ayakkabi")`
  - `UST = PANELLER[:4]`, `BIRINCIL = ("on", "uc_ceyrek", "yuz_on")`
  - `BOYUT = {"tam": (704, 1408), "detay": (832, 1152)}`, `FON = (128, 128, 128)`
  - `SAYFA_RE = r"^[a-z0-9_]{1,40}__sayfa__s\d{1,6}(_r\d{1,3})?$"`
- `panel_istemi(panel, tarif, tur, donem="", prop="") -> str`: `on` için t2i istemi; diğerleri edit istemi ("image 1" kilidi). Türe göre ek, yaratıkta uzuv kilidi.
- `prop_sec(tarif, prop="") -> tuple[str, str]`: (metin, kaynak: `arg|tarif|kostum`).
- `yerlesim(surum=1) -> dict`: `{w, h, hucreler: {panel: (x, y, w, h)}}`.
- `sayfa_adi(ad, seed, rev=0)`, `sonraki_rev(klasor_koku, taban) -> int`.
- `sayfa_json_kur(...) -> dict` (yeni sözlük); `tarif_sha(tarif)`.
- `sayfa_dogrula(film, yol, ad) -> dict`: klasör `01_bible/referans/karakter` içinde ve deseni tutuyor; `kimlik == ad`; 10 panel var; her `dosya` klasör içinde (`resolve` + `is_relative_to`). Aksi halde ValueError.
- `turntable_kareleri(film, ad, planla=None) -> dict | None`: `planla` testte enjekte edilir.
- `yol_sec(film, ad, tercih, planla=None) -> {yol, neden, kareler}`.
**Tests:**
- `test_panel_kumesi_ve_sira`: 10 panel, ilk dördü üst sıra.
- `test_istemler_pozitif_kamera_dili`: profil istemi `exact side profile` ve `only one eye`, arka istemi `seen from behind` içerir. `on` dışındaki her istem `image 1` ve `same face` içerir.
- `test_hayvan_yaratik_ekleri`: hayvanda `clothing` yok, eller ve ayakkabı paneli `paws`; yaratıkta `exactly two arms` var.
- `test_prop_sec_sirasi`: arg > tarifteki `carrying a leather satchel` > `kostum`.
- `test_yerlesim_sinirlar_ve_cakisma`: hücreler tuvalin içinde, kesişmiyor; üst 4 hücre eşit; ara 16, kenar 32.
- `test_sayfa_adi_deseni`: `ayse__sayfa__s42`, `_r2` geçer; `../x`, `Ayse`, 41 karakter reddedilir.
- `test_sayfa_dogrula_klasor_disi_reddedilir`: `dosya: "../on.png"`, mutlak yol, dışa sembolik bağ, eksik panel ve yanlış kimlik ValueError verir.
- `test_yol_sec_otomatik`: 4 kare varsa 3b; 3 kare varsa flux + neden; `planla` istisna atarsa flux + neden.
- `test_sayfa_json_girdiyi_degistirmez`.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_karakter_sayfa.py -q`
**Commit:** `feat(gorsel): karakter sayfasi saf kurallari (panel istemleri, yerlesim, sayfa.json dogrulama)`

## C2: Komutlar (`gorsel sayfa`, `gorsel sayfa-panel`) ve birleştirme
**Files:** `skills/sinema-studyo/scripts/_karakter_sayfa_komut.py`, `skills/sinema-studyo/scripts/gorsel.py` (yalnız ayrıştırıcı, dağıtım ve `--flux` tohum koruması), `skills/sinema-studyo/tests/test_karakter_sayfa_komut.py`.
**Interfaces:**
- `gorsel sayfa <film> --ad ID [--yol otomatik|flux|3b] [--seed N] [--prop "..."] [--negatif "..."] [--flux] [--dry-run] [--json]`:
  - Tarif continuity'den okunur, yoksa hata.
  - Sıra: `on` (t2i ya da 3b edit) → 9 panel edit (`calistir_motor` modül üzerinden, `import gorsel` geç yapılır) → `birlestir` → `sayfa.json`.
  - Bir panel hata verirse klasör `.yarim` olarak kalır, birleşik PNG yazılmaz, hata kodu döner. Yarım sayfa aday olmaz.
  - `--json` çıktısı: `{sayfa, png, yol, yol_neden, paneller, tahmin_dk}`.
  - Dry-run hiç dosya yazmaz; plan + tahmin (`10 x 30-60 sn`) verir.
- `gorsel sayfa-panel <film> --ad ID --sayfa AD --panel P --talimat "<English>" [--bolge x,y,w,h] [--temel panel|on] [--dry-run] [--json]`:
  - Kaynak doğrulanır, `_r<n>` klasörü kopyalanır.
  - `--bolge` varsa `k_duzelt` mantığı o panelde çalışır (bölge dışı piksel aynı kalır).
  - Bölge yoksa `cerrahi_zarf_istem` ile edit yapılır: temel varsayılan olarak panelin kendisidir, `--temel on` ile önden panel olur.
  - Ardından yeniden birleştirilir. `kaynak_sayfa` yazılır.
- `birlestir(klasor, cikti, oku=None, yaz=None, boyutla=None)`: G/Ç enjekte edilebilir.
**Tests (calistir_motor, oku, yaz, boyutla sahte; ffmpeg yok):**
- `test_sayfa_on_t2i_digerleri_on_dan_edit`: çağrı listesi 1 t2i + 9 edit; her edit'in `gorseller[0]` değeri `on.png`; tohumlar S..S+9.
- `test_sayfa_3b_yolu_turntable_girdisi`: üst dört edit'te görüntü 1 turntable açısıdır, `uc_ceyrek/profil/arka`'da görüntü 2 `on.png`'dir; `sayfa.json` `yol == "3b"`.
- `test_dry_run_dosya_yazmaz`: tmp ağacı önce ve sonra aynı; çıktıda `tahmin_dk`.
- `test_panel_hatasi_yarim_kalir_png_yok`.
- `test_birlestir_hucre_piksel_yerlesimi`: düz renkli sahte paneller doğru hücrelere düşer, kenarlar FON rengindedir, tuval 2048x1488 olur.
- `test_sayfa_panel_yeni_surum_kaynak_degismez`: kaynak klasör ve PNG sha256 önce ve sonra aynı; `_r1` yalnız hedef panelde farklı; t2i hiç çağrılmıyor.
- `test_sayfa_panel_bolge_disi_birebir`: bölgeli düzeltmede bölge dışı pikseller aynı kalır.
- `test_sayfa_panel_gecersiz_panel_ve_sayfa_adi`: `../x` ve bilinmeyen panel hata verir.
- `test_flux_tohum_blogu_sayfaya_uygulanmaz`: `--flux` ile `sayfa` komutu `referans/sayfa` klasörünü taramaz.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_karakter_sayfa_komut.py skills/sinema-studyo/tests/test_gorsel_revize.py skills/sinema-studyo/tests/test_karakter.py -q`
**Commit:** `feat(gorsel): gorsel sayfa ve sayfa-panel (on'dan edit zinciri, 3B turntable yolu, surumlu panel duzeltmesi)`

## C3: Aşağı akış ve kilit doğrulaması
**Files:** `skills/sinema-studyo/scripts/_referans.py`, `skills/sinema-studyo/scripts/gorsel.py` (k_onayla, k_glb pano denetimi), `skills/sinema-studyo/scripts/blender_kopru.py` (`_ekle`), `skills/sinema-studyo/tests/test_referans_sayfa.py`.
**Interfaces:**
- `_referans.pano_mi(ad) -> bool`.
- `tek_gorunum` / `yuz_kirp`: `__sayfa__` girdide klasördeki `on.png` / `yuz_on.png`'yi `klasör/<sayfa>__tek.png` / `__yuz.png` olarak kopyalar. Önbellek mtime kuralı geçerlidir. Klasör bozuksa yerleşimdeki `on` hücresi kırpılır ve uyarı basılır.
- `k_onayla`: `__sayfa__` dosyasında önce `sayfa_dogrula` çalışır. Kayıt yine yalnız `ref` + `kaynak` olur.
**Tests:**
- `test_tek_gorunum_sayfada_on_paneli`: dönen yol `__tek` ile biter, içeriği `on.png` ile aynıdır.
- `test_yuz_kirp_sayfada_yuz_paneli`: dönen yol `__yuz` ile biter.
- `test_k_kare_sayfa_referansi_tek_goruntu`: sahte motor çağrısında karakter başına tek görüntü gider ve bu birleşik sayfa değildir; `coklu_pano` yanlıştır; yakın planda rol `close-up face identity reference` olur.
- `test_kart_davranisi_degismedi`: `__kart__` ve tek fotoğraf referansında çıktı yolları önceki kodla aynıdır (mevcut `test_referans_kapi.py` ve `test_referans_yolu.py` de yeşil kalır).
- `test_blender_kopru_sayfa_kirpilir_kart_aynen`.
- `test_onayla_bozuk_sayfa_reddedilir`: eksik panel ya da yanlış kimlik continuity'yi değiştirmez.
- `test_onayla_sayfa_ref_yazar_yeni_alan_yok`: kayıtta `sayfa` anahtarı yoktur.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests -q`
**Commit:** `feat(gorsel): kilitli karakter sayfasi kareye on ve yuz paneliyle gider; onayla sayfayi dogrular`

## C4: Arka uç rotaları (`routes/cast_sheet.py`)
**Files:** `gui/backend/routes/cast_sheet.py`, `gui/backend/app.py` (router kaydı), `gui/backend/routes/cast.py` (`_kind` içinde `__sayfa__` → `"sayfa"`), `gui/backend/editors/brief.py` (`_apply_reference_updates` içinde sayfa doğrulaması), `gui/backend/tests/test_cast_sheet.py`.
**Interfaces:**
- `GET /projects/{slug}/cast/characters/{ad}/sheets`: `{sheets: [{name, png, yol, seed, bayat, kilitli, eksik, panels: [{id, rel, kaynak}]}]}`. Yalnız `sayfa_dogrula`'dan geçen sayfalar listelenir; `.yarim` sayfalar `eksik: true` ile döner ve kilitlenemez.
- `POST /projects/{slug}/cast/characters/{ad}/sheet` `{yol: otomatik|flux|3b, prop?: str<=160, dry_run: bool, confirm_token?: str}`:
  - Tarif yoksa 422.
  - Dry-run: `run_capture("gorsel", [..., "--dry-run", "--json"])` → `{dry_run, plan, estimate, confirm_token: dry_run_store.issue(["gorsel", *argv])}`.
  - Başlatma: `verify` → `start_job(is_gpu=True, pre_start=unload+telemetry+check_ram_preflight(h3=False), on_finish=_unload_image_model(flux=True))` → `consume`.
- `POST /projects/{slug}/cast/characters/{ad}/sheet/panel` `{sayfa, panel, not_tr<=600, bolge?: [x,y,w,h], temel?: panel|on}`:
  - Sayfa adı deseni ve sayfanın bu kimliğe ait olduğu denetlenir.
  - Not `translate(..., "note2en")` ile çevrilir, MLX kilidi altında, sonra boşaltılır.
  - `start_job(is_gpu=True)`; yanıt `{job_id, stream_url, talimat}`.
- Pydantic modelleri `extra="forbid"`.
**Tests (runner, dry_run_store, translate ve telemetri sahte; tmp film):**
- `test_sheets_listeler_bayat_ve_eksik`
- `test_sheet_tarifsiz_422`
- `test_sheet_dry_run_belirtec_verir_is_baslatmaz`
- `test_sheet_belirtecsiz_reddedilir`
- `test_sheet_argv_degisirse_belirtec_gecmez`: arada yeni sayfa oluşunca tohum değişir.
- `test_sheet_pre_start_bosaltir_ve_ram_denetler`
- `test_belirtec_yalniz_is_baslayinca_harcanir`
- `test_bilinmeyen_anahtar_422`
- `test_panel_gecersiz_sayfa_adi_ve_baska_kimlik_422`: `../x`, `bob__sayfa__s42` (ad=ayse).
- `test_panel_bolge_argv`
- `test_kind_sayfa`
- `test_taslak_secim_bozuk_sayfa_422`
- Ayrıca `test_cast.py` ve `test_onyuz_sozlesmesi` değişmeden geçer. Bilinen tek hata dışında yeni hata çıkmaz; SPA çağıranı C5'te gelir. Bu yüzden C4 ve C5 aynı faz içinde arka arkaya kapanır ve sözleşme testi C5 sonunda yeşil doğrulanır.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests -q`
**Commit:** `feat(gui): karakter sayfasi rotalari (liste, dry-run + belirtecli uretim, panel duzeltme)`

## C5: SPA: sayfa görünümü, eylemler, proxy
**Files (SPA deposu):** `components/character-sheet.tsx`, `components/identity-card.tsx` (karakter grubunda `<CharacterSheet/>` + kilit penceresinde sayfa satırı), `lib/sheet-policy.ts`, `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`, `test/character-sheet.test.tsx`, `test/sheet-policy.test.ts`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`, `test/identity-card.test.tsx`.
**Interfaces:**
- `CharacterSheet({slug, id, demo, busy, canEdit, run, stream, onJob})`:
  - Kendi GET'ini atar ve `stream.jobResult` değişince yeniden okur.
  - Sayfa seçici bulunur. 4+6 ızgara gösterilir. Etiketler: Önden, 3/4, Profil, Arkadan, Yüz, Göz, Yüz profil, Eller, Prop, Ayakkabı.
  - Rozetler: kaynak (FLUX / 3B / Düzeltme), `bayat` ("Tarif değişti"), `kilitli`.
  - "Karakter sayfası üret": `useApprovedJob`, token akışlı. Satırlar yol + neden, 10 panel, tahmini süre, "MLX boşaltılır, RAM denetlenir" ve göz denetimi hatırlatmasından oluşur ("bakış yönü, anatomi, prop tutarlılığı gözle denetlenir").
  - "Paneli düzelt": `ConfirmDialog` içinde not alanı, isteğe bağlı bölge (`lib/region-box.ts`: `toImagePoint`, `boxBetween`, `validBox`) ve temel seçimi (panel/önden) bulunur; `tokenless`.
  - Kilitleme burada yoktur. Birleşik sayfa `IdentityCard` adaylarında görünür, kilit oradaki pencereden yapılır.
- `lib/sheet-policy.ts`:
  - `isSheetWrite(path, method)`.
  - `sheetPayloadValid(path, payload)`: anahtar kümeleri `Object.hasOwn` ile denetlenir; enum ve uzunluklar arka uçla aynıdır; `confirm_token` yalnız `sheet`'te geçer; `bolge` 4 negatif olmayan tam sayıdan oluşur.
- `proxy-policy.ts`:
  - GET `cast/characters/[a-z0-9_]{1,40}/sheets`
  - POST `cast/characters/[a-z0-9_]{1,40}/(sheet|sheet/panel)`
**Tests:**
- `sheet-policy.test.ts`: geçerli gövdeler true döner. Şunlar false döner: bilinmeyen anahtar, `__proto__`, yanlış `yol` ya da `panel` enum'u, 601 karakterlik not, panel ucunda `confirm_token`, negatif ya da 5 elemanlı bölge.
- `proxy-policy.test.ts`: yeni yollar izinlidir; `cast/locations/x/sheet`, `cast/characters/../sheet` ve `cast/characters/x/sheets` POST reddedilir.
- `route-writes.test.ts`: geçersiz gövde 422 döner ve fetch çağrılmaz.
- `character-sheet.test.tsx`:
  - 10 hücre doğru etiketlerle çizilir.
  - Dry-run sonrası pencere plan satırlarını gösterir.
  - Vazgeç işi başlatmaz.
  - Onay, start'ı belirteçle çağırır.
  - Hata pencerede görünür ve pencere açık kalır.
  - Örnek filmde düğmeler kapalıdır.
  - Panel düzeltmede not boşken düğme kapalıdır.
- `identity-card.test.tsx`: karakter dışı grupta sayfa bölümü yoktur; sayfa adayı seçilince kilit penceresi "kare üretimi önden ve yüz panelini kullanır" satırını gösterir.
**Commands:** `cd codex-gui-spa && pnpm tsc --noEmit && pnpm vitest run`; ardından arka uç sözleşme testi: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests/test_onyuz_sozlesmesi.py -q`.
**Commit (SPA deposu):** `feat(kadro): karakter sayfasi gorunumu (4+6), dry-run onayli uretim, panel duzeltme, proxy dogrulayicilari`

## C6: Belgeler, senkron, canlı okuma kontrolü
**Files:**
- `skills/sinema-studyo/SKILL.md`: gorsel komut tablosuna `sayfa` ve `sayfa-panel` eklenir.
- `skills/sinema-studyo/references/ogrenilenler.md`: yeni madde. Sorun: tek atış pano ve tutarsız yüz. Çözüm: ayrı paneller + `on`'dan edit zinciri, keyframe'e tek panel. "[denenmedi: gerçek FLUX]" notu düşülür.
- `gorsel.py` doküman başlığına iki komut satırı eklenir.
- Deftere kapsam dışı listesi yazılır.

**Tests (yalnız `FF_GPU_TESTS=1` + MLX-Serve açıkken; fazda koşturulmaz):**
- `test_gercek_sayfa_10_panel_birlesik_png`
- `test_gercek_panel_duzeltme_yeni_surum`

**Commands:**
- `bash scripts/skills-sync.sh`.
- Canlı kontrol 5182'de yalnız okuma ile yapılır: kadro kartında sayfa bölümü görünür; "Karakter sayfası üret" penceresi açılır ve Vazgeç ile kapanır; "Paneli düzelt" penceresi açılır ve Vazgeç ile kapanır. 8756 faz sonunda yeniden başlatılabilir, preview sekmesi kapatılır.

**Commit:** `docs(gorsel): karakter sayfasi komutlari ve ogrenilenler maddesi`

## Faz sonu
- Bağımsız inceleme Review Focus 1-5 üzerinden yapılır. Bulgular tek düzeltme dalgasında kapanır.
- Faz iki depoda main'e `--no-ff` ile birleştirilir.
- Hafıza güncellenir: `karakter-sayfasi-kural-seti` (yapıldı, nasıl denenir), `envanter-paketleri-ilerleme`.
- Hazar için deneme notu: kadro → karakter → "Karakter sayfası üret" (~5-10 dk GPU) → sayfa adayını incele → Kilitle → bir plan için keyframe üret. Denenmeyenler: gerçek FLUX tutarlılığı, 3B yolunun gerçek turntable ile çıktısı.
