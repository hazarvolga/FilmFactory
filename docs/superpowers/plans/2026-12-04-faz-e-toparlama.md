# Faz E: Toparlama (alt plan)

> Ana plan: `docs/superpowers/plans/2026-12-04-renk-blender-karakter-goz.md` (Faz E). Bu dosya yalnız plandır; kod değişikliği yok.
> Dallar: FilmFactory `feat/faz-e-toparlama`, SPA (`codex-gui-spa`) `feat/faz-e-toparlama`; ikisi de Faz D birleşiminden sonraki main'den.
> Satır numaraları 2026-12-04 main'e göre (FF `c851b7c`, SPA `4ae3cb2`). Faz C/D birleşince kayabilir; uygulayıcı her görevin başında `git grep` ile yeri yeniden bulur.
> Kaynaklar: `sb/p3/final-review.md`, `sb/p4/final-review.md` (E-1..E-6), `sb/fazA|fazB|fazC/final-review.md` ve rapor dosyaları, hafıza `plan-butunluk-dort-paket` (bellek devri notları).

## Genel Kısıtlar
Ana plandaki "Genel Kısıtlar" aynen geçerli (dallar, tek hat, ürün kuralları, LOOK=0, GPU yok, 8742'ye dokunma, komutlar, SPA proxy, metin ve kod, git). Ek olarak:
- Bu faz sonunda arka uç paketi **tamamen yeşil** olmalı (`test_onyuz_sozlesmesi` dahil; bilinen hata kalmaz).
- Eski ön yüz (`gui/frontend`) yalnız E4'te ve yalnız arka uç sözleşmesi değiştiği için dokunulur; test komutu `cd gui/frontend && npx vitest run src/components/cast` (build yok).
- `cast.py` zaten 679 satır; E4 eklemesi 40 satırı geçmez, gerekirse yardımcı yeni `routes/cast_gate.py` (≤120 satır) dosyasına gider.

## Review Focus (son incelemede bakılacak 5 nokta)
1. **Belirteçsiz GPU yolu kalmadı:** kadro önizleme (senkron ve `async_job`) `confirm_token` olmadan 409/422 döner; belirteç argv'ye bağlı, yalnız iş başlarken harcanır; RAM ve MLX kapısı `_pre_start`'ta. SPA, eski ön yüz ve MCP aynı akışı izler.
2. **Bellek devri kaydı doğru:** iş yokken (tüm take'ler var ya da DUR) MLX boşaltılmaz; çıkış 5 (RED take) `hata` değil `tamam_red`, çıkış 2 `durduruldu`; SystemExit yine yukarı geçer, modeller her durumda geri yüklenir.
3. **Arka uç tam yeşil, gerekçe dürüst:** `ARAYUZSUZ_ROTALAR`'a eklenen iki satırın çağıranı SPA'da gerçekten var (dosya ve satır doğrulandı); bayat girdi denetimi çalışmaya devam eder.
4. **Silme ve yükleme kapıları:** pilot `bekliyor`/`calisiyor` iken temizlik 409; HEIC/AVIF/M4A `ftyp` dosyası 422 ve dosya kalmaz; akış sayacı kesince 413 (503 değil).
5. **SPA tutarlılığı:** yeni doğrulayıcı `Object.hasOwn` kalıbında, bilinmeyen anahtar 422 ve arka uca gitmez; geçmiş film değişince sıfırlanır; `gecis_sn` yuvarlaması Python ile aynı; `story.tsx` büyümez.

## Madde envanteri (doğrulama ve karar)

| # | Madde (kaynak) | Bugünkü yer (main) | Karar |
|---|---|---|---|
| 1 | 413 eşleme (P3 M4) | SPA `app/api/studio/[...path]/route.ts:204` (her hata 503), `lib/upload-stream.ts:13-16` | **Düzelt** E9 |
| 2 | ftyp HEIC/M4A geçiyor (P3 M7) | FF `gui/backend/routes/shoot.py:619-622` | **Düzelt** E2 (major brand ret listesi) |
| 3 | Film değişince geri alma geçmişi (P3 M10) | SPA `components/editing.tsx:226`, `lib/use-edit-history.ts` | **Düzelt** E10 (ucuz) |
| 4 | gecis_sn yuvarlama (P3 G4) | SPA `lib/edit-ops.ts:83` (`Math.round`), FF `routes/master.py:198` (`round`, yarıda çifte) | **Düzelt** E10 |
| 5 | hasCues sabiti (P3 G5 M3) | SPA `components/sound.tsx:242` | **Düzelt** E12 |
| 6 | İki hata gösterme yolu (P4 E-1) | SPA `run` + `lib/request-detail.ts` | **Bırak.** `Run` sözleşmesini ve tüm aşamaları değiştirir; iki yol da tutarlı (pencere açık, hata görünür). Ayrı paket. |
| 7 | Sıra değişince bayatlık uyarısı yok (P4 E-2) | SPA `components/scene-order.tsx:66` (yalnız silme penceresi) | **Düzelt** E11 |
| 8 | Toplu terfi sayısı (P4 E-3) | SPA terfi başarı satırı gerçek `eklenen/atlanan` gösteriyor | **Bırak.** İnceleme "bilgi" dedi; yanlış sayı kullanıcıya gösterilmiyor. |
| 9 | Pilot beklerken tum_proje (P4 E-4) | FF `gui/backend/routes/projects.py:333-358` | **Düzelt** E3 |
| 10 | Film değişince sonuç notu (P4 E-5) | SPA `components/studio.tsx:147` `key={screen}` | **Bırak.** İnceleme "üretimde ulaşılamaz, kapat" dedi. |
| 11 | Kontroller kayıtlı senaryoyu gösterir (P4 E-6) | SPA `components/story-checks.tsx:90` | **Düzelt** E11 (not satırı) |
| 12 | Bellek devri take'ler varken de boşaltıyor (hafıza) | FF `scripts/cekim_kuyrugu.py:748-762`, çağrı `:1096`; döngü `:1049-1094` | **Düzelt** E1 |
| 13 | Kırmızı take (çıkış 5) "hata" (hafıza) | FF `scripts/_bellek_devri.py:111-115` (her SystemExit "hata"), `cekim_kuyrugu.py:1094` | **Düzelt** E1 |
| a | Kadro önizleme belirteçsiz GPU | FF `routes/cast.py:291-341` (C sonrası ~293); çağıranlar: SPA `components/identity-card.tsx:78-82` (`tokenless: true`), eski `gui/frontend/src/components/cast/CastGallery.tsx:151`, MCP `mcp/filmfactory_mcp.py:211-225` | **Düzelt** E4 + E8 |
| a' | Kadro revize de belirteçsiz (`cast.py:344-384`) | aynı dosya | **Bırak (not).** İstek yalnız önizlemeyi kapsıyor; revize tek edit çağrısı. Deftere "sonraki paket" yazılır. |
| c | `test_onyuz_sozlesmesi` 2 kalıcı hata | Doğrulandı (yerelde 1 failed): `POST brief/suggest` (FF `projects.py:170`) ve `PUT storyboard/animatic/music` (FF `storyboard.py:128`). Eski ön yüz hiç çağırmamış (`git log -S` boş); SPA çağırıyor: `components/production.tsx:87`, `components/animatic.tsx:195` | **Düzelt** E5 (gerekçeli izin satırı) |
| c' | Sözleşme testi SPA'yı da tarasın mı | SPA URL'leri `/api/studio/` öneki, `filmPath(slug, …)` ve `run(route…)` ile kurulur; mevcut çıkarıcı bunları görmez, SPA ayrı (iç içe) depo | **Bırak.** Yeni çıkarıcı ve iki depolu bağımlılık gerekir; en küçük güvenli yol izin satırı. |
| B1 | `blender/status` `surum_uygun` taşımıyor (Faz B b8 raporu) | FF `routes/blender.py:161-192` | **Düzelt** E6 (SPA alan gelince zaten kullanıyor) |
| B2 | Çıktı yolu başına arka uç kilidi (Faz B M6) | `_blender_paket` | **Bırak.** Ucuz değil; SPA engeli var. |
| A1 | eq/colorbalance'ı DaVinci LUT'una gömmek (Faz A M10b) | `_renk` | **Bırak.** Piksel eşliği riskli; belgede "Resolve'da elle" yazıyor. |
| A2 | Python/TS doğrulayıcı eşlik fixture'ı (Faz A M14) | iki depo | **Bırak.** İki depoyu saran fixture gerekir. |
| A3 | `lib/pilot.ts` renk aşaması (Faz A M15) | SPA | **Bırak.** Arka uçta aşama numarası yok. |
| C* | Faz C Python Minor'ları M5, M7, M8, M10 | `_karakter_sayfa_komut.py:229`, `routes/cast_sheet.py:56,69,173-174,215-216`, MCP `kadro_kilitle` | **Koşullu** E7: C düzeltme dalgası kapatmadıysa. M4 (panel RAM kapısı, "revize gibi" kararı), M6 (zararsız), M9 (test) bırakılır. |

## Görevler

### FilmFactory (skill ve arka uç)

**E1. Bellek devri: iş yoksa boşaltma yok; çıkış kodları doğru etiket**
- Files: `skills/sinema-studyo/scripts/_bellek_devri.py`, `skills/sinema-studyo/scripts/cekim_kuyrugu.py`, `skills/sinema-studyo/tests/test_bellek_devri.py`.
- `devir(..., cikis_sonuclari: Mapping[int, str] | None = None)`: `SystemExit` yakalanınca `satir["cikis_kodu"] = code`; kod `None/0` ise `"tamam"`, `cikis_sonuclari`'nda varsa o etiket ve `hata` alanı yazılmaz; yoksa `"hata"`. İstisna her durumda yeniden fırlatılır, `finally` aynen kalır.
- `cekim_kuyrugu`: `CIKIS_SONUCLARI = {2: "durduruldu", 5: "tamam_red"}` sabiti `devir`'e verilir. `main()` içinde `yapilacak = [p for p in plan if not (d["takes"]/f"{p['take']}.mp4").exists()]`; `yapilacak` boşsa ya da `04_cekim/DUR` varsa `devirle_calistir(..., bellek_devri=False)` ve stdout'a "Bellek devri atlandi: cekilecek take yok." (ya da "DUR var").
- Testler:
  - `test_sys_exit_5_tamam_red_olarak_kaydedilir`: `is_fn` `SystemExit(5)`; `pytest.raises(SystemExit)`; son kayıt `is_sonucu == "tamam_red"`, `cikis_kodu == 5`, `"hata" not in son`, `geri_yuklenen` dolu.
  - `test_sys_exit_0_tamam`: `SystemExit(0)` → `"tamam"`.
  - `test_bilinmeyen_cikis_kodu_hata`: `SystemExit(1)` → `"hata"` ve `hata` alanı var (eski davranış).
  - `test_cekim_tum_takeler_varken_devir_cagrilmaz`: tmp film, plan take'leri diskte; `_bellek_devri.devir` monkeypatch sayaç; `--bellek-devri` ile `main` → sayaç 0, çıktıda "atlandi".
  - Mevcut `test_sys_exit_de_geri_yukler` yeşil kalır.
- Commit: `fix(cekim): bellek devri cekilecek take yokken bosaltmaz; RED ve DUR cikislari hata diye kaydedilmez`

**E2. Take yüklemede ftyp ana markası denetimi**
- Files: `gui/backend/routes/shoot.py`, `gui/backend/tests/test_upload_take_mp4.py`.
- `_VIDEO_DISI_MARKALAR = frozenset({b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1", b"avif", b"avis", b"M4A ", b"M4B ", b"M4P ", b"F4A ", b"F4B "})`; `head[4:8] != b"ftyp" or head[8:12] in _VIDEO_DISI_MARKALAR` → `dest.unlink`, 422 "MP4 video dosyası değil.". Ret listesi (izin listesi değil): `isom/mp42/avc1/qt  /M4V ` gibi video markaları geçmeye devam eder.
- Testler: `test_heic_ftyp_reddedilir_dosya_kalmaz`, `test_m4a_ftyp_reddedilir`, `test_avif_reddedilir` (parametrize): 422 ve takes klasöründe yeni dosya yok; `test_m4v_ve_isom_gecer` (parametrize, 200).
- Commit: `fix(cekim): take yuklemesi HEIC/AVIF gorsel ve M4A ses ftyp markalarini reddeder`

**E3. Pilot karar beklerken proje temizliği 409**
- Files: `gui/backend/routes/projects.py`, `gui/backend/tests/test_project_cleanup.py` (yoksa mevcut temizlik testi dosyası).
- `_pilot_engeli(film) -> str | None`: `_pilot_kayit.oku(film)` (skill modülü, salt okuma); `durum in {"bekliyor", "calisiyor"}` ise "Pilot bu filmde yönetmen kararı bekliyor ya da çalışıyor; önce Pilot panelinden durdurun." Okuma hatası `None` (temizliği engellemez, `_slug_busy` korunur). `post_project_cleanup` iki kipte de `_slug_busy`'den hemen sonra 409.
- Testler: `test_pilot_bekliyorken_tum_proje_409_ve_arsiv_cagrilmaz` (run_capture sahte sayaç 0), `test_pilot_bekliyorken_ara_dosyalar_409`, `test_pilot_bosta_ise_temizlik_calisir`, `test_pilot_kaydi_bozuksa_temizlik_engellenmez`.
- SPA'da değişiklik yok: 409 ayrıntısı temizlik penceresinde zaten görünüyor (P4 doğrulaması).
- Commit: `fix(projeler): pilot karar beklerken ya da calisirken proje temizligi 409 doner`

**E4. Kadro önizleme: dry-run, belirteç, RAM ve MLX kapısı (arka uç, MCP, eski ön yüz)**
- Files: `gui/backend/routes/cast.py` (gerekirse `routes/cast_gate.py`), `gui/backend/tests/test_cast.py`, `gui/backend/tests/test_backend_async_hygiene.py`, `mcp/filmfactory_mcp.py`, `mcp/tests/test_filmfactory_mcp.py`, `gui/backend/routes/system.py` (`_MCP_TOOLS_SUMMARY`), `gui/frontend/src/components/cast/CastGallery.tsx`, `gui/frontend/src/components/cast/CastGallery.test.tsx`.
- `PreviewRequest`'e `dry_run: bool = False`, `confirm_token: str | None = Field(None, max_length=64)`.
- Akış (`cast_sheet.post_sheet` kalıbı):
  - `dry_run`: `en` boşsa MLX kirasıyla çevir (bugünkü gibi), argv kur, yanıt `{dry_run, ok, en, argv_ozeti, estimate, ram_preflight, gpu_status, confirm_token: dry_run_store.issue(["gorsel", *argv])}`. GPU kirası alınmaz, iş başlamaz.
  - Gerçek çağrı: `en` boşsa 422 "Önce ön kontrol yapın."; argv yeniden kurulur, `dry_run_store.verify` (aday sayısı değiştiyse tohum değişir, belirteç uymaz, 409: güvenli).
  - `async_job`: `_pre_start` = `unload_mlx_and_wait` + `check_ram_preflight(..., h3=False)`; `consume` yalnız `start_job` başarılıysa.
  - Senkron yol (eski ön yüz ve MCP): GPU kirası içinde aynı `_pre_start` adımları, sonra `consume`, sonra `_gorsel`.
- MCP: `kadro_onizleme_onizle(slug, group, ad, tr, en, aday)` (dry-run, `en` ve `confirm_token` döner, iş başlatmaz) + `kadro_onizleme_uret(..., en, confirm_token)` boş belirteçte `ValueError` (`kod_render_baslat` kalıbı). `_MCP_TOOLS_SUMMARY` ve araç listesi testi güncellenir.
- Eski ön yüz `previewOne`: önce `{..., dry_run: true}`, dönen `en` ve `confirm_token` ile ikinci POST (BesteciView `:224-236` kalıbı). Toplu önizleme döngüsü aynı fonksiyonu kullandığı için ek iş yok.
- Testler (arka uç):
  - `test_preview_dry_run_belirtec_verir_is_baslatmaz`: `runner.run_capture` ve `start_job` sayaç 0; yanıtta `confirm_token`, `en`.
  - `test_preview_belirtecsiz_409_ya_da_422` (senkron ve `async_job`): GPU çağrısı yok.
  - `test_preview_belirtecle_calisir_ve_belirtec_harcanir`: ikinci kullanım 409.
  - `test_preview_argv_degisirse_belirtec_gecmez` (farklı `negatif`).
  - `test_preview_ram_yetersizse_baslamaz`: `check_ram_preflight` 409 fırlatır, `consume` çağrılmaz.
  - Mevcut `test_preview_translates_then_generates_candidates` ve `:215`, `:298` iki adımlı akışa çevrilir; `:102` (dış GPU süreci 409) dry-run'sız da 409 kalır.
- Testler (MCP): `test_kadro_onizleme_uret_belirtecsiz_reddeder`, `test_kadro_onizleme_onizle_dry_run_gonderir`.
- Testler (eski ön yüz): `CastGallery.test.tsx` "önizleme önce dry-run sonra belirteçle gönderir" (fetch gövdeleri sırayla `dry_run:true`, sonra `confirm_token:'tok'`).
- Sözleşme testi: rota yolu değişmediği için `test_onyuz_sozlesmesi` etkilenmez.
- Commit: `fix(kadro): onizleme uretimi dry-run, belirtec ve RAM/MLX kapisindan gecer (MCP ve eski on yuz dahil)`

**E5. Ön yüz sözleşme testi tam yeşil**
- Files: `gui/backend/tests/test_onyuz_sozlesmesi.py`.
- `ARAYUZSUZ_ROTALAR`'a iki satır, mevcut desende:
  - `"POST /api/projects/{slug}/brief/suggest"`: "Senaryodan ton ve kurgu önerisi. Çağıranı codex-gui-spa Üretim ekranı (components/production.tsx `suggest`); eski gui/frontend'e hiç bağlanmadı."
  - `"PUT /api/projects/{slug}/storyboard/animatic/music"`: "Animatik müzik yerleşimi. Çağıranı codex-gui-spa Animatik (components/animatic.tsx müzik kanalı); eski gui/frontend'e hiç bağlanmadı."
- SPA taraması eklenmez (envanter c').
- Doğrulama: `pytest gui/backend/tests -q` çıkış 0. Ana plandaki "bilinen tek hata" cümlesi kapanış notunda "kalmadı" olarak güncellenir (plan dosyası kapanışta).
- Commit: `test(sozlesme): SPA'nin cagirdigi brief/suggest ve animatik muzik rotalari gerekceyle izinli; arka uc paketi tam yesil`

**E6. Blender durumunda `surum_uygun`**
- Files: `gui/backend/routes/blender.py`, `gui/backend/tests/test_blender_status.py` (yoksa mevcut blender rota testi).
- Başarılı dalda `"surum_uygun": _blender_paket.surum_uygun(version)`, başarısız dalda `False`.
- Testler: `test_status_surum_uygun_52_ve_ustu_true`, `test_status_surum_eski_false`, `test_status_blender_yok_false`.
- Commit: `feat(blender): durum ucu surum_uygun alanini dondurur`

**E7. Faz C kalan küçükler (koşullu)**
- Önce: `git log main --oneline -- skills/sinema-studyo/scripts/_karakter_sayfa_komut.py gui/backend/routes/cast_sheet.py mcp/filmfactory_mcp.py` ile C düzeltme dalgasının kapattıklarını gör; kapanmışları atla, deftere yaz.
- Files: `skills/sinema-studyo/scripts/_karakter_sayfa_komut.py`, `gui/backend/routes/cast_sheet.py`, `mcp/filmfactory_mcp.py`, ilgili testler.
- M5: `copytree` yerine yalnız doğrulanmış panel PNG'leri, `.png.json` yan dosyaları ve `sayfa.json` kopyalanır; test `test_surum_kopyasi_ek_sembolik_bagi_almaz`.
- M7: `bolge: list[StrictInt]`, `dry_run: StrictBool`; test `test_bolge_metin_sayi_422`, `test_dry_run_metin_422`.
- M8: argv `--prop=<v>`, `--talimat=<v>`; test `test_tire_ile_baslayan_prop_argparse_bozmaz`.
- M10: MCP `kadro_kilitle` `dosya` adı `__sayfa__` içeriyorsa `ValueError("Karakter sayfası yalnız stüdyo ekranından yönetmen onayıyla kilitlenir.")`; test `test_kadro_kilitle_sayfa_reddeder`.
- Commit: `fix(kadro): sayfa surum kopyasi, siki tipler, tire guvenli argv; MCP sayfa kilitlemez (Faz C M5, M7, M8, M10)`

**E13. sahne3d gerçek render testi (FF_KOD_TESTS=1) kırmızı**
- `skills/sinema-studyo/tests/test_kod_sahne3d_nesne.py::test_gercek_render_turuncu_emisyonlu_yukselen_kure` kapalı testte kırmızı: son karede (dolly sonu) aydınlık bölgenin turuncu oranı 0.45 < 0.5; zeminde büyük mavimsi yansıma beliriyor (olası kaynak `_kod_sahne3d.html` rimLight `0x7cb4e8`, `studyo_karanlik`).
- Önce kök nedeni bul (systematic debugging): ışık/zemin yansıması mı, test eşiği mi eskidi? Görsel kusursa sahneyi düzelt (renk görüntüye basılmaz, LOOK=0 korunur); test bayatsa gerekçesini commit mesajına yaz. `FF_KOD_TESTS=1` ile testi koştur, kareleri tmp_path'te tut.
- Commit: `fix(kod): sahne3d dolly sonunda zemin yansimasi (gercek render testi)`

**E14. Lisans raporu: Hunyuan3D-2.1 bölge kısıtı**
- `vendor/hunyuan3d-mlx/LICENSE`: Tencent Hunyuan 3D 2.1 Community License AB, Birleşik Krallık ve Güney Kore'de geçerli değil.
- `sinema.py lisans`: filmde Hunyuan3D ile üretilmiş kadro/nesne GLB'si kullanıldıysa ve teslim bölgesi (brief bölge alanı) bu bölgelerden birini içeriyorsa (ya da GLOBAL/dünya geneli ise) raporda açık uyarı satırı; teslimi durdurmaz (sert kapı değil), uyarıdır. GLB kaynağının nereden bilindiğini mevcut kayıtlardan bul (kadro üretim izi); bulunamazsa kayıt alanı ekle.
- Testler: AB bölgesi + hunyuan GLB → uyarı; TR bölgesi → uyarı yok; hunyuan yok → uyarı yok.
- Commit: `feat(lisans): Hunyuan3D-2.1 bolge kisiti uyarisi`

### SPA (`codex-gui-spa`)

**E8. Kadro önizleme onay akışı (E4 aynası)**
- Files: `lib/cast-preview-policy.ts` (yeni, ≤80 satır), `app/api/studio/[...path]/route.ts`, `lib/use-approved-job.ts`, `components/identity-card.tsx`, `test/cast-preview-policy.test.ts` (yeni), `test/use-approved-job.test.tsx`, `test/identity-card.test.tsx`.
- Doğrulayıcı `castPreviewPayloadValid`: anahtarlar `tr, en, aday, negatif, flux, async_job, dry_run, confirm_token` (`Object.hasOwn`); `aday` 1-4 tam sayı; metinler ≤2000; `flux/async_job/dry_run` boolean; `dry_run !== true` ise dolu `confirm_token` (≤64) ve dolu `en`. `isCastPreviewWrite(path, method)` yalnız `POST projects/<slug>/cast/<grup>/<kimlik>/preview`. route.ts'de diğer paket doğrulayıcılarının yanına tek blok; geçersizse 422 "Önizleme isteği geçersiz." ve fetch yok.
- `use-approved-job`: `JobRequest.carry?: string[]`; onayda bu anahtarlar ön kontrol yanıtından gövdeye kopyalanır (çeviri sonucu `en`). Diğer çağıranlar değişmez.
- `identity-card.startFlux`: `tokenless` kalkar, `carry: ['en']`, `describe` ön kontrol satırları (tahmin, RAM, "Belirteç alındı (5 dk geçerli)"); belirteç yoksa onay kapalı (hook zaten yapıyor). `startRevise` ve `startFromPhoto` değişmez.
- Testler: politika (geçerli dry-run, belirteçsiz gerçek 422, `__proto__` 422, `aday: 5` 422, sorgu dizesi 422, route fetch çağrılmaz); hook (`carry` anahtarı onay gövdesine geçer, `carry` yokken gövde aynı); kimlik kartı (FLUX önce `dry_run:true`, onayda `confirm_token` ve dönen `en`; belirteç gelmezse "FLUX adayı oluştur" onayı kapalı).
- Commit: `fix(kadro): FLUX onizleme on kontrol ve belirtecle baslar; dar govde dogrulayici`

**E9. Yükleme sınırı aşılınca 413**
- Files: `lib/upload-stream.ts`, `app/api/studio/[...path]/route.ts`, `test/upload-stream.test.ts`, `test/route-writes.test.ts`.
- `export class UploadLimitError extends Error`; sayaç bunu fırlatır. `forwardUpload` fetch'i try/catch ile sarar; hata ya da `cause` zinciri `UploadLimitError` ise `error(413, 'Dosya bildirilen boyuttan büyük.')`, değilse yeniden fırlatır (dış catch 503 kalır).
- Testler: `route-writes`: "sayaç keserse 413, 503 değil" (sahte fetch akışı okur ve `TypeError('fetch failed', {cause})` ile düşer); "ağ hatası yine 503".
- Commit: `fix(proxy): yukleme akisi sinirda kesilince 413 doner`

**E10. Kurgu geçmişi film değişince sıfırlanır; gecis_sn yuvarlaması Python ile aynı**
- Files: `lib/use-edit-history.ts`, `components/editing.tsx` (yalnız `:226` çağrısına `film.slug` argümanı, satır sayısı artmaz), `lib/edit-ops.ts`, `test/edit-history.test.tsx`, `test/edit-ops.test.ts`.
- `useEditHistory(values, save, resetKey)`: `resetKey` değişince geri/ileri yığınları ve `awaiting` temizlenir.
- `pyRound2(x)`: Python `round(x, 2)` ile aynı. Python float'ın tam ikili değerine bakar; bu yüzden ondalık metinde yarıda çifte yetmez (`0.165` Python'da `0.17`). Uygulama: `x.toFixed(25)` (tam açılım) ile üçüncü basamak ve sonrası `5000…`'den büyükse yukarı, küçükse aşağı, tam eşitse çifte. `edit-ops.ts:83` ve `canonicalKlipler` bunu kullanır.
- Testler: "resetKey değişince geri al kapanır"; `pyRound2` için `0.125→0.12`, `0.135→0.14`, `0.165→0.17`, `0.375→0.38`, `1.005→1` (tablo `python3 -c 'print(round(x,2))'` çıktısından; testte yorumla belirtilir).
- Commit: `fix(kurgu): gecmis film degisince sifirlanir; gecis_sn Python ile ayni yuvarlanir`

**E11. Hikâye: kaydedilmemiş sıra değişikliğinde bayatlık satırı; Kontroller not satırı**
- Files: `components/scene-order.tsx`, `components/story.tsx` (yalnız `:239` satırına `dirty={sceneDraft}` özniteliği; satır sayısı değişmez), `components/story-checks.tsx`, `test/scene-order.test.tsx`, `test/story-checks.test.tsx`.
- `SceneOrder` `dirty` prop'u: `approved && dirty` iken listenin altında `<small role="note">Kaydedince senaryo onayı bayatlar.</small>`; silme penceresindeki satır kalır.
- `story-checks.tsx`: başlık altında tek satır "Kontroller kayıtlı senaryoya bakar; kaydedilmemiş sahne değişiklikleri kayıttan sonra görünür."
- Testler: onaylı + kirli → satır var; onaysız ya da temiz → yok; Kontroller not satırı görünür.
- Commit: `feat(hikaye): onayli senaryoda kaydedilmemis sahne degisikliginde bayatlik uyarisi; Kontroller kayit notu`

**E12. `hasCues` sabitinin kaldırılması**
- Files: `components/sound.tsx`, `components/cue-tools.tsx`, `test/cue-tools.test.tsx`.
- `CuePlan` zaten yalnız `!cue` dalında çağrılıyor: `hasCues` prop'u ve `if (hasCues) return null` kaldırılır; çağrı `hasCues={false}` olmadan.
- Test: mevcut CuePlan testleri prop'suz geçer; tsc temiz.
- Commit: `refactor(ses): CuePlan gereksiz hasCues prop'unu birakir`

## Sıra ve doğrulama
1. FF: E1 → E2 → E3 → E4 → E5 → E6 → E7 (her görevde ilgili test önce kırmızı). Sonra `pytest gui/backend/tests -q` (çıkış 0), `pytest skills/sinema-studyo/tests -q`, `cd gui/frontend && npx vitest run src/components/cast`, `pytest mcp/tests -q`, değişen dosyalarda `ruff check`.
2. SPA: E8 (E4 ile aynı oturumda, sözleşme birlikte) → E9 → E10 → E11 → E12. `pnpm tsc --noEmit`, `pnpm vitest run`.
3. Bağımsız son inceleme (Review Focus 1-5), tek düzeltme dalgası, iki depoda `--no-ff` birleşim. 8756 yeniden başlatılabilir; 5182'de yalnız okuma: Kadro kartında "FLUX adayı oluştur" penceresi açılıp Vazgeç ile kapatılır (belirteç satırı görünmeli).
4. Kapanış: `bash scripts/skills-sync.sh` (E1/E7 skill değiştirirse), hafıza: `plan-butunluk-dort-paket` (iki küçük not kapandı), `envanter-paketleri-ilerleme` (P3/P4 ertelenenleri: kapanan ve bırakılan), ana plan "bilinen tek hata" cümlesi.

## Bilinçli olarak bırakılanlar (deftere)
P4 E-1, E-3, E-5; kadro revize belirteci; sözleşme testinin SPA taraması; Faz A M10b, M14 eşlik, M15; Faz B M6 arka uç kilidi; Faz C M4, M6, M9; P3 M5/M8/M9/M11 (Faz E listesinde yok).
