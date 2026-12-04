# Faz B: Blender paketi (alt plan)

> **For agentic workers:** Bu alt plan `docs/superpowers/plans/2026-12-04-renk-blender-karakter-goz.md` ana planının Faz B bölümüdür. Görevler sırayla, TDD ile (önce kırmızı test, sonra en küçük uygulama) yürür. Her görev kendi commit'iyle kapanır. Faz sonunda bağımsız inceleme, tek düzeltme dalgası, sonra iki depoda `--no-ff` birleştirme.

**Goal:** EL4CTEO/blender-skills deposundan seçili 8 betik (+ ortak `_bpyx.py`) sabit commit'le vendor edilir. `sinema.py blender qa|atmosfer|hava|turntable` alt komutları `blender_kopru` job.json sözleşmesiyle bu betikleri headless Blender'da çağırır. Kaynak `.blend` hiç ezilmez, LOOK=0 her işte doğrulanır. `scene_mood` renk niyeti render'a basılmaz, Faz A'nın `07_renk/grade.json` katmanına öneri olarak gider. GUI rotaları ve SPA eylemleri (onay penceresiyle) eklenir.

**Architecture:**
- Ana makine tarafı: `blender_kopru.py` yalnız argparse ve yönlendirme alır; iş mantığı yeni `_blender_paket.py` (plan, yol sınırı, job.json, çalıştırma, `@@JSON@@` ayrıştırma) ve `_blender_paket_kurallar.py` (bpy'siz saf kurallar: izinli betik/anahtar tabloları, LOOK=0 ihlal denetimi, zaman→renk öneri tablosu) modüllerinde durur.
- Blender içi: tek dağıtıcı `_blender_paket_ic.py` job.json'u okur, vendor klasörünü `sys.path`'e ekler, izin listesindeki betiğin `run(**kw)` fonksiyonunu çağırır, LOOK=0'ı doğrular, sonucu yalnız yeni yola `save_as_mainfile` ile yazar, tek satır `@@JSON@@{...}` basar. Upstream'in `-- --arg` CLI'ı ve `--save` bayrağı hiç kullanılmaz.
- Renk: `_blender_atmosfer_renk.py`, `_renk.oku` / `_renk.yaz` / `_renk.extra_dogrula` ile `scenes[<no>]` önerisini yazar (kurallar Karar 3'te).
- GUI: yeni `gui/backend/routes/blender_paket.py` (blender.py 532 satır, büyümez). SPA: yeni `components/blender-paket.tsx` ve `lib/blender-policy.ts`.

**Tech Stack:** Python 3.11+ (`vendor/videoturko/.venv/bin/python`), Blender 5.2+ headless (`--background --factory-startup --python-exit-code 1`), FastAPI + `runner.start_job` / `dry_run_store`, Next.js SPA (`codex-gui-spa`), pytest, vitest.

**Spec:** Ana plan Faz B; keşif `/private/tmp/claude-501/s/444991379489/scratchpad/sb/fazB/survey.md`; upstream klonu `.../sb/fazB/upstream` (yalnız okunur, hiçbir betiği çalıştırılmaz).

## Global Constraints
- Ana planın "Genel Kısıtlar" bölümü aynen geçerlidir (dallar `feat/faz-b-blender` iki depoda main'den, Faz A main'e alındıktan sonra; tek hat `sinema.py`; LOOK=0; GPU koşturulmaz; 8742'ye dokunulmaz; SPA'da `pnpm tsc --noEmit` ve `pnpm vitest run`; proxy kuralı + dar doğrulayıcı + `Object.hasOwn` + bilinmeyen anahtar 422; yeni dosya en çok 400 satır; `components/story.tsx` büyümez; `git add` yalnız adı verilen dosyalar; commit sonu `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`).
- Upstream betikleri vendor klasöründe **birebir** durur (byte değişikliği yok). Gerekli her davranış farkı dağıtıcıda (job.json kw ve son denetim) yapılır; `UPSTREAM.md` "yerel yama: yok" der.
- Kapsam dışı (UPSTREAM.md ve plan notu): terrain, scatter, kit_check, sim_setup; garment, groom, shapekeys, rigify_build, bind_mesh, rig_check, stress_poses; render_batch, bake_maps, export_asset, batch_process, run_in_blender, bin/, install/, tests/. Ayrıca: pilot (`oto.py`) entegrasyonu, MCP araçları, mekân düzeyinde atmosfer için GUI, Renk ekranında öneri listesinin gösterimi (Faz E adayı).

## Kararlar (denetleyen)
1. **Vendor düzeni:** `skills/sinema-studyo/vendor/blender-skills/` düz klasör: `LICENSE` (upstream MIT metni birebir), `UPSTREAM.md`, `_bpyx.py` (upstream `shared/_bpyx.py`; tüm `skills/*/scripts/_bpyx.py` kopyaları bununla aynı, cmp ile doğrulandı), `qa_check.py`, `review_shots.py`, `scene_audit.py`, `scene_mood.py`, `precipitation.py`, `surface_weather.py`, `lightning.py`, `turntable.py`. Betikler `sys.path.insert(0, dirname(__file__)); import _bpyx` yaptığı için düz klasör kod değişikliği istemez. Commit `71f20f214239fa50b39b5a5fce7bc374899c9848`. Beklenen sha256 (UPSTREAM.md'ye yazılır, test bunlarla karşılaştırır):
   - `_bpyx.py` 90f44d70198b199cd922e4e57f7e55c56a3041d3a498ef7d444b019f9795d2ff
   - `qa_check.py` 25622654b48111a350a5b5461c064a7437175e1bde9d2b3c56dcbac8bfcfe1d3
   - `review_shots.py` 3eccdd90612d776eb1e6656f7eba9d9536f9b2644012e7d20f3e260d1f2e553b
   - `scene_audit.py` a7baf10fb5a25acaf87d1024e5ec5fb89aee43b7ebff0f8598c4667cef64ae5b
   - `scene_mood.py` c82cd0a010ac657df727301a89403cc9f5c599bda84349e2e80ed3c2f6d0b134
   - `precipitation.py` 063fde91806f683b01172a1478c946a6bf8fd7b7f451f76111017766873f047b
   - `surface_weather.py` 9ab45b1e6b668d25956296595e4d617dbf553af2af1bd0523bf0cccb40baea77
   - `lightning.py` 68177d83b754e8140ea8807962c8d3c984667c32332ed6a258c15d271750854e
   - `turntable.py` a12ee7be3fcf8bd9653f285932286dfe71f6534668d9cf3a52e63234ee972483
   - `LICENSE` d81d0037e3a29a01ccfefaae420d5ba73e905cabf3995700e9075c7205c06cc5
2. **LOOK=0 zorlaması (iki katman):** (a) Ana makine: `scene_mood` kw her zaman `keep_view=True, grade=False, use_exposure=False, mood="none"`; CLI'da bunları değiştiren bayrak yoktur, `_blender_paket.plan_kur` dışarıdan gelen kw'de bu anahtarları görürse `ValueError`. (b) Dağıtıcı: her işten önce sahneyi `view_transform="Standard"`, `look="None"`, `exposure=0`, `gamma=1` yapar ve `use_compositing` değerini kaydeder; her adımdan sonra `look0_ihlalleri()` (saf fonksiyon, `_blender_paket_kurallar.py`) şunları denetler: Standard, None, exposure 0, `use_compositing` değişmemiş, adı `ENV_Grade` ile başlayan kompozitör düğümü/grubu yok. İhlal varsa kayıt yapılmaz, `{"ok": false, "error": "LOOK=0 ihlali: ..."}` ve çıkış 1.
3. **scene_mood renk niyeti nereye gider:** grade.json içinde ayrı öneri alanı **açılmaz**. Gerekçe: `_renk.dogrula` bilinmeyen üst anahtarı ve öğe anahtarını reddeder; aynı doğrulama `PUT /renk` ve SPA `validRenkGrade` içinde de var; yeni alan Faz A şemasını, rotasını ve editörünü kırar. Bunun yerine:
   - Öneri `scenes["<no>"] = {"extra": "<eq/colorbalance>"}` olarak (LUT'suz; `_renk._oge_dogrula` LUT'u isteğe bağlı tutuyor) **yalnız** şu üçü birden doğruysa yazılır: hedef bir plan ve shotlist'te sahne numarası var; grade.json yok ya da `kaynak == "otomatik"`; `scenes[<no>]` yok. grade.json yoksa `{"kaynak": "otomatik", "scenes": {...}}` ile `_renk.yaz` çağrılır (`_renk.guncelle` kullanılmaz, çünkü boş dosyada `kaynak: yonetmen` varsayıyor). `default` ve `shots` hiç değişmez.
   - Yazılsa da yazılmasa da öneri `07_renk/atmosfer_onerileri.json` yan dosyasına (`[{sahne, plan, zaman, bulut, extra, yazildi, neden}]`, plan başına son kayıt) ve komut çıktısının `renk_onerisi` alanına düşer. Yönetmen kararı (`kaynak: yonetmen`) asla ezilmez; ajan onay yazmamış olur, yalnız boş otomatik katmanı doldurur.
   - Zaman → extra tablosu `_blender_paket_kurallar.ZAMAN_RENK` içinde, deterministik, `_renk.EXTRA_SINIRLARI` içinde: golden/sunrise/sunset sıcak colorbalance + hafif doygunluk; morning/afternoon zayıf sıcak; noon öneri yok; blue_hour soğuk; night/moonless soğuk + doygunluk 0.85; `bulut >= 0.6` doygunluğu 0.92 ile sınırlar. Kesin sayılar testte `_renk.extra_dogrula`'dan geçmek zorunda.
   - `--renk-yazma` bayrağı grade.json yazımını kapatır (yan dosya yine yazılır).
4. **Yol sınırı ve çıktı:** Tüm girdi/çıktı yolları `film.resolve()` altına `Path.resolve()` + `is_relative_to` ile sınırlanır (`..`, mutlak dış yol, dışarı çıkan sembolik bağ reddedilir). Çıktı her zaman girdiden farklı yoldur (iki tarafta da assert). Çıktı varsa `--uzerine-yaz` olmadan `ValueError`; varsa önce `<ad>.bak.blend` kopyası. Varsayılan yollar:
   - qa: `03_previz/blender/qa/<ad>.qa.json` (+ `--gorsel` ile `<ad>_review_solid.png`); `.blend` kaydı yok.
   - atmosfer: `03_previz/blender/<shot>.atmosfer.blend`; `--mekan <id>` ile `01_bible/referans/mekan/<id>.atmosfer.blend`.
   - hava: girdi varsayılanı `<shot>.atmosfer.blend` varsa o, yoksa `<shot>.blend`; çıktı `03_previz/blender/<shot>.hava.blend`.
   - turntable: kart klasöründe `_blender_cikis/turntable/<ad>.turntable.blend` ve 4 PNG `on|uc_ceyrek|profil|arka` (0/45/90/180 derece; Faz C kural seti: önden, 3/4, profil, arkadan). Upstream pivotu 1..N+1 arasında doğrusal döndürdüğü için `frames=360` verilir, kare = 1 + açı.
   - job.json: `04_cekim/blender/_paket/<islem>-<ad>.job.json`.
5. **job.json sözleşmesi (sürüm 1):** `{"surum": 1, "islem": "qa|atmosfer|hava|turntable", "girdi": abs, "girdi_tur": "blend|glb", "cikti_blend": abs|null, "vendor_dir": abs, "adimlar": [{"betik": ad, "kw": {...}}], "render": null|{"motor": "workbench|eevee", "kareler": [int], "klasor": abs, "adlar": [str], "boyut": [w, h]}, "rapor": abs|null, "look0": true}`. `betik` izin listesi ve her betiğin izinli kw anahtarları `_blender_paket_kurallar.IZINLI` tablosundadır; dağıtıcı aynı tabloyu import eder (bpy'siz modül, Blender içinden de okunur). `save` ve upstream `--save` hiç geçmez.
6. **Ağırlık sınıfları:** qa, atmosfer, hava hafif: onay belirteci yok; `--sadece-plan` yazmadan plan JSON'u döner. qa `--gorsel` (Workbench) GPU kilidi alır (`is_gpu=True`), belirteç istemez. turntable render GPU işidir: `--onay` olmadan `ValueError("Agir GPU isi: onay gerekli. Tahmini sure ~N dk ...")` (cekim ile aynı metin kalıbı); GUI dry-run + `confirm_token` + RAM ön kontrolü + MLX boşaltma.
7. **Sürüm kapısı:** `durum()` çıktısına `surum_uygun` (>= 5.2) eklenir. Paket komutları uygun değilse Blender'ı çağırmadan açık hata verir: "Blender 5.2+ gerekli (bulunan X)". `--sadece-plan` sürüm kapısından muaftır.
8. **SPA yerleşimi:** plan sahnesi eylemi (`ShotSceneBuild`) Storyboard'da durduğu için QA/Atmosfer/Hava Storyboard'da, `ShotSceneBuild`'in yanında `ShotBlenderTools` olarak; turntable kadro kartında (`model3d.tsx`, `blender-ac|blender-al` yanında) `TurntableAction` olarak. Mekân atmosferi bu fazda yalnız CLI.

## Review Focus
1. Kaynak `.blend` hiçbir yolda ezilmiyor mu (çıktı != girdi, `.bak` yalnız çıktı için, upstream `--save` hiç geçmiyor)?
2. LOOK=0: scene_mood kw kilidi ve dağıtıcı son denetimi gerçekten her adımdan sonra mı, ihlalde kayıt yapılmıyor mu?
3. grade.json yazımı yalnız Karar 3 koşullarında mı; `kaynak: yonetmen` ve dolu `scenes[n]` asla değişmiyor mu?
4. Vendor bütünlüğü: sha256, yasaklı desen ve import izin listesi testleri sessiz değişikliği yakalıyor mu?
5. Proxy: yeni dört uç kural + dar doğrulayıcıdan geçiyor mu, bilinmeyen anahtar 422 ve arka uca gitmiyor mu; turntable başlatma belirteçsiz reddediliyor mu?

---

## B1: Vendor klasörü + bütünlük testleri
**Files:** `skills/sinema-studyo/vendor/blender-skills/{LICENSE,UPSTREAM.md,_bpyx.py,qa_check.py,review_shots.py,scene_audit.py,scene_mood.py,precipitation.py,surface_weather.py,lightning.py,turntable.py}`, `skills/sinema-studyo/tests/test_blender_paket_vendor.py`.
**Interfaces:** `UPSTREAM.md` içinde makine-okunur tablo: `| dosya | upstream yolu | sha256 |` + commit, tarih (2026-12-03), "yerel yama: yok", kapsam dışı listesi.
**Tests:**
- `test_vendor_dosya_kumesi_tam`: klasörde tam 11 dosya (fazlası/eksiği hata; `batch_process.py`, `run_in_blender.py` yok).
- `test_vendor_sha256_upstream_md_ile_ayni`: her `.py` ve LICENSE hash'i UPSTREAM.md tablosuyla ve Karar 1 listesiyle eşit.
- `test_license_mit_ve_telif`: "MIT License" ve "EL4CTEO" geçer.
- `test_yasakli_desen_yok`: regex taraması `subprocess|socket|urllib|requests|http\.client|eval\(|exec\(|compile\(|__import__|importlib` eşleşmez.
- `test_import_izin_listesi`: ast ile tüm import kökleri {bpy, bmesh, mathutils, bpy_extras, numpy, math, os, sys, json, argparse, random, collections, tempfile, re, _bpyx} içinde.
- `test_her_betik_ayristirilir_ve_run_var`: `ast.parse` başarılı, `_bpyx` dışında her dosyada üst düzey `def run(...)` ve `**_` var.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_blender_paket_vendor.py -q`. Kopyalama `cp` ile upstream klonundan; upstream betiği çalıştırılmaz.
**Commit:** `chore(blender): EL4CTEO/blender-skills secili betikleri vendor (71f20f2, MIT, sha256 listesi)`

## B2: Saf kurallar modülü (`_blender_paket_kurallar.py`)
**Files:** `skills/sinema-studyo/scripts/_blender_paket_kurallar.py`, `skills/sinema-studyo/tests/test_blender_paket_kurallar.py`.
**Interfaces:** `IZINLI: dict[str, frozenset[str]]` (betik → izinli kw); `KILITLI_KW = {"scene_mood": {"keep_view": True, "grade": False, "use_exposure": False, "mood": "none"}}`; `ZAMANLAR`, `HAVA_TURLERI` (rain|snow|dust|ash|embers, Türkçe eşleme yagmur|kar|toz|kul|kor), `SIDDETLER`; `ZAMAN_RENK: dict[str, str|None]`; `renk_onerisi(zaman, bulut) -> str|None`; `look0_ihlalleri(durum: dict) -> list[str]`; `kw_dogrula(betik, kw) -> dict` (yeni sözlük döner, girdi değişmez). Modül bpy import etmez.
**Tests:**
- `test_izinli_kw_upstream_run_imzasinin_alt_kumesi`: ast ile vendor `run` parametreleri okunur; her `IZINLI[b]` bunların alt kümesi, `save` hiçbirinde yok.
- `test_kw_dogrula_bilinmeyen_anahtar_reddedilir`, `test_kw_dogrula_kilitli_anahtar_reddedilir` (`grade=True` gelirse ValueError).
- `test_kilitli_kw_her_zaman_eklenir`: `kw_dogrula("scene_mood", {"time": "golden"})` sonucu kilitli dört anahtarı içerir.
- `test_look0_ihlalleri`: Standard/None/0/compositing aynı/ENV_Grade yok → `[]`; AgX, "AgX - Punchy", exposure 0.5, compositing değişmiş, `ENV_Grade_Bloom` düğümü her biri ayrı ihlal metni.
- `test_zaman_renk_extra_dogrulanir`: her dolu değer `_renk.extra_dogrula`'dan geçer; noon `None`; `bulut=0.8` doygunluğu 0.92'yi aşmaz.
**Commands:** `... -m pytest skills/sinema-studyo/tests/test_blender_paket_kurallar.py -q`
**Commit:** `feat(blender): paket kurallari (izinli betik/anahtar, LOOK=0 denetimi, zaman->renk onerisi)`

## B3: Ana makine planı, yol sınırı, job.json, çalıştırma (`_blender_paket.py`)
**Files:** `skills/sinema-studyo/scripts/_blender_paket.py`, `skills/sinema-studyo/tests/test_blender_paket_plan.py`, `skills/sinema-studyo/tests/test_blender_paket_json.py`.
**Interfaces:**
- `film_ici(film, yol) -> Path` (sınır dışında ValueError).
- `plan_kur(film, islem, **secenek) -> dict` (yazmaz; `{islem, girdi, cikti_blend, rapor, job, komut, beklenen_koleksiyonlar, tahmin_dk, renk_onerisi}`); `beklenen_koleksiyonlar` atmosfer için `[ENV_Mood, ENV_World]`, hava için `ENV_Weather`/`ENV_Storm_*`.
- `calistir_plan(plan, blender=None, calistir=None) -> dict` (job.json yazar, `.bak` alır, `calistir(cmd, job)` enjeksiyonu ya da `_ortak.sinirli_calistir`; çıktıyı ayrıştırır; rapor dosyasını yazar).
- `komut(blender, job_yol, girdi_blend|None) -> list[str]` = `[blender, --background, --factory-startup, (girdi.blend), --python-exit-code, 1, --python, _blender_paket_ic.py, --, job_yol]`; glb girdide blend argümanı yok.
- `json_ayikla(stdout, stderr) -> dict`: son `@@JSON@@` satırı; yoksa ya da `ok: false` ise stderr kuyruğuyla RuntimeError.
- `turntable_tahmin_dk(motor, kare_sayisi, boyut)`; GPU onay metni cekim kalıbıyla.
**Tests (plan):**
- `test_yol_sinirlari`: `../x.blend`, `/etc/x.blend`, film dışını gösteren sembolik bağ ValueError.
- `test_cikti_girdiden_farkli`, `test_cikti_varsa_uzerine_yaz_olmadan_hata`, `test_uzerine_yaz_bak_alir_kaynak_degismez` (kaynak sha256 önce/sonra eşit).
- `test_sadece_plan_hic_dosya_yazmaz` (tmp film ağacı anlık görüntüsü önce/sonra aynı).
- `test_job_json_semasi` (Karar 5 anahtarları, `surum == 1`, `look0 is True`, adımlarda `save` yok).
- `test_komut_bicimi` (`--background --factory-startup --python-exit-code 1` sırası, `--` sonrası yalnız job yolu).
- `test_hava_girdisi_atmosfer_varsa_onu_secer`, `test_mekan_atmosfer_yolu`.
- `test_surum_kapisi_5_1_hata_sadece_plan_muaf`.
- `test_turntable_onaysiz_tahmin_hatasi` ("onay gerekli" ve "tahmini sure ~" metni, `blender.py` `_ESTIMATE_RE` ile ayrışır).
- `test_turntable_aci_kareleri` (`kareler == [1, 46, 91, 181]`, `frames == 360`, adlar `on, uc_ceyrek, profil, arka`).
**Tests (json):** `test_son_isaret_satiri_kazanir`, `test_gurultu_satirlari_yok_sayilir`, `test_isaret_yoksa_stderr_kuyrugu`, `test_ok_false_hata_metni`, `test_bozuk_json`.
**Commands:** `... -m pytest skills/sinema-studyo/tests/test_blender_paket_plan.py skills/sinema-studyo/tests/test_blender_paket_json.py -q`
**Commit:** `feat(blender): paket plani, yol siniri, job.json sozlesmesi ve @@JSON@@ ayristirma`

## B4: Blender içi dağıtıcı (`_blender_paket_ic.py`)
**Files:** `skills/sinema-studyo/scripts/_blender_paket_ic.py`, `skills/sinema-studyo/tests/test_blender_paket_ic_statik.py`.
**Interfaces:** `main()`: job oku → `surum` denetimi → glb ise `import_scene.gltf` → LOOK=0 hazırlığı → her adım: `IZINLI` yeniden denetimi, `importlib` yok, betik `sys.path` + düz `import` ile (ad izin listesinden, yol değil) → `run(**kw)` → `look0_ihlalleri` → render (turntable: kare başına `frame_set` + `render.render(write_still=True)`, Workbench varsayılan) → `cikti_blend` varsa `save_as_mainfile(filepath=cikti, copy=True)` (girdiye eşitse hata) → rapor → `@@JSON@@`. Hata: `{"ok": false, "error": ...}`, `sys.exit(1)`.
**Tests (Blender'sız, ast):**
- `test_dagitici_upstream_save_kullanmaz` (`_bpyx.cli` ve `"save"` kw yok).
- `test_her_adimdan_sonra_look0_cagrilir` (ast: adım döngüsü gövdesinde `look0_ihlalleri` çağrısı, kayıt çağrısından önce).
- `test_betik_adi_izin_listesinden` (import edilen ad `IZINLI` dışından gelemez; `importlib`, `exec`, `eval` yok).
- `test_kayit_girdi_yoluna_yapilamaz` (ast: `cikti != girdi` denetimi `save_as_mainfile`'dan önce).
**Commands:** `... -m pytest skills/sinema-studyo/tests/test_blender_paket_ic_statik.py -q`
**Commit:** `feat(blender): Blender ici paket dagiticisi (izinli betik, LOOK=0 son denetimi, yeni yola kayit)`

## B5: Atmosfer renk önerisi (`_blender_atmosfer_renk.py`)
**Files:** `skills/sinema-studyo/scripts/_blender_atmosfer_renk.py`, `skills/sinema-studyo/tests/test_blender_atmosfer_renk.py`.
**Interfaces:** `oneri_isle(film, shot_id|None, zaman, bulut, yaz=True) -> dict` (`{extra, sahne, yazildi, neden}`); `_renk.oku`, `_renk.yaz`, `_renk.extra_dogrula` kullanır; yan dosya `_ortak.json_yaz` + `_ortak.dosya_kilidi`. Yalnız Blender işi `ok` döndükten sonra çağrılır.
**Tests:**
- `test_grade_yoksa_otomatik_kaynakla_sahne_yazilir` (`kaynak == "otomatik"`, yalnız `scenes["3"]`, `default == {}`).
- `test_kaynak_yonetmen_ise_yazilmaz` (grade.json byte-aynı; yan dosyada `yazildi: false`, `neden` "yonetmen kararı").
- `test_dolu_sahne_ezilmez`, `test_otomatik_kaynakta_bos_sahne_doldurulur_bak_alinir` (`grade.json.bak` var).
- `test_mekan_hedefi_grade_yazmaz`, `test_noon_oneri_yok`, `test_renk_yazma_bayragi`.
- `test_bozuk_grade_json_cokmez` (RenkHatasi yakalanır, `yazildi: false`, neden metni).
- `test_render_yoluna_renk_basilmaz` (job.json `scene_mood` kw'sinde `grade is False`; extra hiçbir job alanına girmez).
**Commands:** `... -m pytest skills/sinema-studyo/tests/test_blender_atmosfer_renk.py -q`
**Commit:** `feat(renk): scene_mood renk niyeti grade.json scenes'e yalniz bos otomatik katmanda oneri`

## B6: CLI alt komutları (`blender_kopru.py`)
**Files:** `skills/sinema-studyo/scripts/blender_kopru.py` (yalnız parser + yönlendirme + `durum.surum_uygun`; mantık B3'te), `skills/sinema-studyo/tests/test_blender_paket_cli.py`.
**Interfaces:**
- `blender qa <film> (--plan ID | --mekan ID | --grup G --ad ID) [--profil render|game|print] [--gorsel] [--audit] [--sadece-plan] [--json]`
- `blender atmosfer <film> (--plan ID | --mekan ID) --zaman <ZAMANLAR> [--bulut 0..1] [--gorus-m N] [--yon DERECE] [--uzerine-yaz] [--renk-yazma] [--sadece-plan] [--json]`
- `blender hava <film> --plan ID --tur yagmur|kar|toz|kul|kor [--siddet light|moderate|heavy|storm] [--islaklik 0..1] [--birikinti 0..1] [--kar-kati 0..1] [--simsek N] [--max-parcacik N (<=150000 varsayılan, üst 400000)] [--tohum N] [--kaldir] [--girdi yol] [--uzerine-yaz] [--sadece-plan] [--json]`
- `blender turntable <film> --grup karakter|nesne --ad ID [--motor workbench|eevee] [--boyut WxH] [--fon] [--onay] [--sadece-plan] [--json]`
**Tests:** `test_dort_alt_komut_argparse` (her biri `main([...])` ile `calistir` sahtesine gider), `test_gecersiz_zaman_tur_siddet_reddi`, `test_bulut_ve_islaklik_sinir_disi`, `test_max_parcacik_ust_sinir`, `test_qa_hedef_tam_bir_tane`, `test_durum_surum_uygun_alani`, `test_sinema_py_blender_yonlendirmesi` (sinema.py `blender qa --sadece-plan --json` geçerli JSON basar).
**Commands:** `... -m pytest skills/sinema-studyo/tests -q` (tüm skill testleri; mevcut `test_blender_*` kırılmamalı)
**Commit:** `feat(blender): sinema.py blender qa|atmosfer|hava|turntable alt komutlari`

## B7: Arka uç rotaları (`gui/backend/routes/blender_paket.py`)
**Files:** `gui/backend/routes/blender_paket.py`, `gui/backend/app.py` (router listesine bir satır), `gui/backend/tests/test_blender_paket_routes.py`.
**Interfaces:**
- `POST /projects/{slug}/shots/{shot_id}/blender-qa` `{profil, gorsel, dry_run}`: dry_run → `--sadece-plan` `run_capture` ile plan; değilse `runner.start_job("blender", argv, is_gpu=gorsel)`; belirteç yok.
- `POST /projects/{slug}/shots/{shot_id}/blender-atmosfer` `{zaman, bulut, gorus_m, yon, uzerine_yaz, renk_yaz, dry_run}`: dry_run plan; değilse job (`is_gpu=False`).
- `POST /projects/{slug}/shots/{shot_id}/blender-hava` `{tur, siddet, islaklik, birikinti, kar_kati, simsek, kaldir, uzerine_yaz, dry_run}`: aynı desen.
- `POST /projects/{slug}/cast/(characters|objects)/{ad}/blender-turntable` `{motor, boyut, dry_run, confirm_token}`: dry_run → plan + tahmin + `dry_run_store.issue(["blender", *argv])`; başlatma → `verify`, `check_ram_preflight`, `unload_mlx_and_wait`, `--onay`, `start_job(is_gpu=True)`, iş başlayınca `consume`.
- Pydantic modellerde `extra="forbid"`, enum ve aralık doğrulaması; `SHOT_ID_RE` ve kart adı `^[a-z0-9_]{1,40}$`; `film_arg(slug)`.
**Tests:** `test_qa_dry_run_is_baslatmaz`, `test_qa_gorsel_gpu_kilidi`, `test_atmosfer_argv` (`--zaman golden --bulut 0.3 ...`), `test_bilinmeyen_anahtar_422`, `test_gecersiz_zaman_422`, `test_plan_kimligi_gecis_400` (`..`, `/`), `test_hava_max_parcacik_siniri`, `test_turntable_dry_run_belirtec_verir`, `test_turntable_belirtecsiz_reddedilir`, `test_turntable_argv_degisirse_belirtec_gecmez`, `test_turntable_ram_on_kontrolu_ve_mlx`, `test_belirtec_yalniz_is_baslayinca_harcanir`. `runner` ve `dry_run_store` sahte; canlı film verisi yok.
**Commands:** `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests -q` (yalnız bilinen `test_onyuz_sozlesmesi` hatası kalabilir; yeni uçların SPA çağıranı B8'de eklenince o da yeni hata üretmemeli).
**Commit:** `feat(gui): blender qa, atmosfer, hava (is) ve turntable (dry-run + belirtec) rotalari`

## B8: SPA eylemleri, proxy kuralları, doğrulayıcılar
**Files (codex-gui-spa):** `components/blender-paket.tsx` (yeni), `components/storyboard.tsx` (yalnız import + `ShotSceneBuild` yanında tek eleman), `components/model3d.tsx` (yalnız import + tek eleman), `lib/blender-policy.ts` (yeni), `lib/proxy-policy.ts` (kurallar), `app/api/studio/[...path]/route.ts` (renk ile aynı desende iki satır), `test/blender-paket.test.tsx`, `test/blender-policy.test.ts`, `test/proxy-policy.test.ts` (ekleme).
**Interfaces:**
- `ShotBlenderTools({slug, shotId, demo, busy, run})`: QA / Atmosfer / Hava düğmeleri. Her biri: alan seçimi (enum select, sayı kaydırıcı; serbest metin yok) → dry_run çağrısı → `ConfirmDialog` plan satırları (girdi, çıktı .blend, beklenen koleksiyonlar, renk önerisi ve "grade.json'a yazılır / yazılmaz: neden") → Onayla ile iş. Hata pencerede kalır. Örnek filmde kapalı (`blockedBy`).
- `TurntableAction({slug, group, name, demo, busy, run})`: `useApprovedJob` ile dry-run + belirteç + ön kontrol satırları (`ShotBlenderKeyframes` deseni).
- `lib/blender-policy.ts`: `isBlenderPaketWrite(path, method)`, `blenderPaketPayloadValid(path, payload)`; uç başına anahtar kümesi `Object.hasOwn` ile, enumlar ve aralıklar arka uçla aynı; `confirm_token` yalnız turntable'da.
- `proxy-policy.ts`: POST `shots/${token}/(blender-keyframes|blender-scene|blender-qa|blender-atmosfer|blender-hava)`, POST `cast/(characters|objects)/[a-z0-9_]{1,40}/blender-turntable`.
**Tests:** `blender-policy.test.ts`: geçerli gövdeler true; bilinmeyen anahtar, `__proto__`, yanlış enum, sınır dışı sayı, turntable dışında `confirm_token` false. `proxy-policy.test.ts`: yeni yollar izinli, `cast/locations/x/blender-turntable` ve `shots/../blender-qa` reddedilir. `route-writes` / route testi: geçersiz gövde 422 ve fetch çağrılmaz. `blender-paket.test.tsx`: dry-run sonrası pencere plan satırlarını gösterir; Vazgeç işi başlatmaz; hata pencerede görünür ve pencere açık kalır; örnek filmde düğmeler kapalı; turntable onayı belirteçle start çağırır.
**Commands:** `cd codex-gui-spa && pnpm tsc --noEmit && pnpm vitest run`; ardından arka uç testleri yeniden (`test_onyuz_sozlesmesi` yeni hata vermemeli).
**Commit (SPA deposu):** `feat(blender): storyboard QA/atmosfer/hava ve kadro turntable eylemleri, proxy dogrulayicilari`

## B9: Belgeler + isteğe bağlı gerçek Blender duman testi
**Files:** `skills/sinema-studyo/SKILL.md` (alt komut satırları), `skills/sinema-studyo/references/blender-sahne.md` (yeni bölüm: paket komutları, LOOK=0 kilidi, renk önerisi kuralı, kapsam dışı liste), `skills/sinema-studyo/references/ogrenilenler.md` (ders: upstream scene_mood AgX/look/ENV_Grade yazar; her zaman keep_view + no_grade + son denetim), `docs/SEBEP-SONUC-GUNLUGU.md`, `skills/sinema-studyo/tests/test_blender_paket_gercek.py` (`@pytest.mark.blender`).
**Tests (yalnız `FF_BLENDER_TESTS=1` + Blender 5.2+; fazda koşturulmaz):** `test_gercek_qa_kup` (pass true, rapor yazıldı), `test_gercek_atmosfer_golden_look0` (çıktı .blend'de Standard/None/0, `ENV_Mood` var, kaynak sha256 aynı), `test_gercek_hava_kaldir_geri_alir`, `test_gercek_turntable_dort_png_256px` (Workbench).
**Commands:** `... -m pytest skills/sinema-studyo/tests -q` (gerçek testler atlanmış görünür); `bash scripts/skills-sync.sh` (ogrenilenler değiştiği için, CLAUDE.md §4).
**Commit:** `docs(blender): paket komutlari, LOOK=0 kilidi ve renk onerisi kurali; istege bagli gercek Blender duman testi`

## Kapanış
- Bağımsız inceleme Review Focus'un 5 maddesiyle; bulgular tek düzeltme dalgasında.
- Canlı kontrol 5182'de yalnız okuma: Storyboard'da üç düğmenin penceresi açılır, Vazgeç ile kapanır; kadro kartında turntable penceresi açılır, Vazgeç.
- Defter dosyasına kararlar 1-8 yazılır. İki depoda `feat/faz-b-blender` main'e `--no-ff`. Push yok.
