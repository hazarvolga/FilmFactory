# Onay Kademeleri (sert durak / uyarı / serbest) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Yönetmen onayları iş akışını kilitlemesin: yalnız güvenlik, yasal ve teslim kapıları durdursun, geri kalan her eksik ya da bayat onay uyarı olarak görünsün, yönetmen kararını sonucu görerek ekrandan tek tıkla verebilsin.

**Architecture:** Tek bir kademe tablosu (`_kapi_kademe.py`) her kapının "sert" mi "uyarı" mı olduğunu söyler. `_kapi.uygula` bu tabloya bakar: sert kapı bugünkü gibi çıkış 3 ile durdurur, uyarı kapısı yazıp geçer. Aynı tablo `onay liste --json`, arka uç `closed_gates` ve dört kapı raporunda da kullanılır; böylece komut satırı, arayüz ve rapor aynı şeyi söyler. Pilotun ne zaman beklediği (karar kipi) değişmez.

**Tech Stack:** Python 3 (skill betikleri, pytest), FastAPI (gui/backend, pytest), React + TypeScript (Karar Odası, Vitest).

**Spec:** Bu belgenin "Tasarım" bölümü (ayrı spec yok; Hazar'ın 2026-12-03 isteği: "kararı yine yönetmen verecek ama bunu görerek de verebilir; iş akışını katı kurallara bağlamamalıyız").

## Tasarım

### Üç kademe

| Kademe | Davranış | Kapılar |
|---|---|---|
| **Sert durak** | Komut çıkış 3 ile durur. `--kapi-atla "<gerekçe>"` ile yönetmen geçebilir ve kayda yazılır (BELLEK hariç, o hiç atlanamaz). Arayüz 403 döner. | `BELLEK` (bellek taşması güvenliği), `BOLGE` (H3 bölge ve lisans, yasal), `KEYFRAME KONTROL` (otomatik gerçekçilik denetimi "kontrol gerekli" dediği kare), `KILIT KEYFRAME` (kilit katmanına keyframe'siz çekim; `--zorla` aynen kalır), `TESLIM` (arşiv/teslim paketi: lisans, AI beyanı, master) |
| **Uyarı** | Komut sorunu yazar ve devam eder. Arayüzde sarı rozet, raporda "uyarı". Yönetmen isterse sonra onaylar. **Bayat onay da burada:** üst halka değişti diye iş durmaz, rozet görünür. | `BRIEF`, `STORYBOARD`, `NIYET`, `BITIS KARESI`, `KEYFRAME` (göz denetimi kaydı eksik/bayat), `RED TAKE`, `KESILEMEZ AN`, `TEMA` |
| **Serbest** | Hiç denetim yok, bugünkü gibi. | Resim kilidi (zaten danışma), take/keyframe/cue seçimleri, oy |

Kural: tabloda olmayan kapı adı **uyarı** sayılır (yeni kapı eklenince akış kendiliğinden kilitlenmez; sert yapmak bilinçli karardır).

### "Seçim onaydır" ve not

- Ekrandan (GUI) verilen onaylarda not **isteğe bağlıdır**. Not boşsa arka uç kayda `Ekrandan onaylandı` yazar. Tıklayan yönetmendir; kaynak `yonetmen` kalır.
- Komut satırındaki `onay ver` ve MCP'nin `oto_adim` yolu **değişmez**: not orada zorunlu kalır. Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez.

### Değişmeyenler

- Karar kipi (`otomatik` / `yonetmen`): pilotun hangi adımda bekleyeceğini yönetir, aynen kalır. Kademe "komut ne zaman reddeder"i, kip "pilot ne zaman bekler"i söyler.
- `hat_surumu` 2.4 öncesi filmler: bugünkü gibi her kapı yalnız uyarır.
- GPU yoğun işler için arayüzdeki onay ve süre tahmini aynen kalır.

## Global Constraints

- Kademe tablosu tek yerde: `skills/sinema-studyo/scripts/_kapi_kademe.py`. Başka dosya kapı adını sert/uyarı diye sabit yazmaz, bu modülü çağırır.
- Sert küme tam olarak: `{"BELLEK", "BOLGE", "KEYFRAME KONTROL", "KILIT KEYFRAME", "TESLIM"}`. Karşılaştırma büyük harfe çevrilmiş adla yapılır.
- Ekran onayı varsayılan notu tam olarak: `Ekrandan onaylandı`.
- `onay.py ver` komut satırında `--not` zorunluluğu kalır; MCP `oto_adim` davranışı değişmez (`mcp/tests` yeşil kalır).
- `ATLANAMAZ_KAPILAR = {"BELLEK"}` aynen kalır.
- Arayüz metinleri Türkçe, uzun tire yok; yeni renk yok; yeni CSS yalnız `hub.css`, `hub-` önekli.
- Eski arayüz bileşenlerinin davranışı yalnız "not boşken düğme kapalı" koşulu kaldırılarak değişir; başka değişiklik yok.
- Komutlar: Python `/Users/hazarvolgaekiz/dev/shared/FilmFactory/vendor/videoturko/.venv/bin/python -m pytest`, ön yüz `npx vitest run --config vite.karar.config.ts` ve `npx tsc -b --noEmit` (`gui/frontend` içinden). `git add` yalnız adı verilen dosyalarla.

## Review Focus

1. Eski film (hat_surumu yok): sert kapı da yalnız uyarır, çıkış 3 yok (bugünkü davranış korunur). Görev 1'de test.
2. Bayat storyboard onayıyla `cekim`: uyarı yazılır, çekim kuyruğu durmaz; arayüz 403 dönmez. Görev 2 ve 3'te test.
3. "Kontrol gerekli" keyframe ile otomatik kipte `cekim`: yine durur (KEYFRAME KONTROL sert). Görev 2'de test.
4. MCP `oto_adim(onayla=True)` notsuz çağrılırsa hâlâ reddedilir; ekran varsayılan notu MCP yoluna sızmaz. Görev 4'te test.
5. Dört kapı raporunda yalnız uyarı kalan bir bölüm "Engel" göstermez (Teslim ekranındaki rozet doğru renk). Görev 3'te test.

---

### Task 1: Kademe tablosu ve `uygula` davranışı

**Files:**
- Create: `skills/sinema-studyo/scripts/_kapi_kademe.py`
- Modify: `skills/sinema-studyo/scripts/_kapi.py:468-488` (`uygula`)
- Test: `skills/sinema-studyo/tests/test_kapi_kademe.py` (yeni), `skills/sinema-studyo/tests/test_kapilar.py:292-317` (mevcut 5 test)

**Interfaces:**
- Produces: `SERT_KAPILAR: frozenset[str]`; `kademe(kapi: str) -> Literal["sert", "uyari"]` (ad `strip().upper()` ile karşılaştırılır; "tema A" gibi ekli adlar ilk kelimeye göre değil tam ada göre bakılır, sert kümede olmadığı için uyarıdır).
- Produces: `_kapi.uygula(...)` imzası aynı; dönüş `None`. Uyarı kademesinde stderr'e `"{kapi} KAPISI: {sorun}."` ve ardından `"(uyari: engel degil; yonetmen isterse sonra onaylar)"` yazar.

- [ ] **Step 1: Write the failing tests** (`test_kapi_kademe.py`)

```python
def test_sert_kume_tam():
    assert _kapi_kademe.SERT_KAPILAR == {"BELLEK", "BOLGE", "KEYFRAME KONTROL", "KILIT KEYFRAME", "TESLIM"}

@pytest.mark.parametrize("ad", ["BELLEK", "bolge", " Teslim ", "keyframe kontrol", "KILIT KEYFRAME"])
def test_sert_kapilar(ad):
    assert _kapi_kademe.kademe(ad) == "sert"

@pytest.mark.parametrize("ad", ["STORYBOARD", "NIYET", "BITIS KARESI", "KEYFRAME", "RED TAKE",
                                "KESILEMEZ AN", "TEMA", "tema A", "BRIEF", "YENI BILINMEYEN"])
def test_uyari_kapilari(ad):
    assert _kapi_kademe.kademe(ad) == "uyari"

def test_yeni_hatta_uyari_kapisi_durdurmaz(tmp_path, capsys):
    _kapi.uygula(_film(tmp_path), "STORYBOARD", "onay yok")   # SystemExit yok
    err = capsys.readouterr().err
    assert "STORYBOARD KAPISI: onay yok." in err and "engel degil" in err
```

`test_kapilar.py` içinde: `test_yeni_hatta_sorun_cikis_3_ile_durdurur`, `test_dry_run_engellemez`, `test_gerekceli_atlama_gecer_ve_kayda_yazilir` kapı adı olarak `"TESLIM"` kullanır (sert kapı davranışı sabitlenir); `test_eski_hat_filminde_sorun_yalniz_uyarir` `"TESLIM"` ile eski filmde "engellenmedi" bekler (Review Focus 1).

- [ ] **Step 2: Run** `... -m pytest skills/sinema-studyo/tests/test_kapi_kademe.py skills/sinema-studyo/tests/test_kapilar.py -q`. Expected: FAIL (`_kapi_kademe` yok; STORYBOARD hâlâ çıkış 3).
- [ ] **Step 3: Implement** `_kapi_kademe.py` ve `uygula` sırası: sorun yoksa dön → yaz → dry_run → eski film → `atla` verildiyse (BELLEK hariç) kaydet ve dön → `kademe(kapi) == "uyari"` ise uyarı satırını yaz ve dön → `sys.exit(3)`.
- [ ] **Step 4: Run** aynı komut. Expected: PASS. Ardından tüm skill takımı: `... -m pytest skills/sinema-studyo/tests -q`. Bu adımda STORYBOARD/NIYET/BITIS/TEMA/RED TAKE/KESILEMEZ için çıkış 3 bekleyen testler kırılır: her birini "uyarı yazıldı, devam etti" beklentisine çevir (aynı dosyada, aynı test adıyla; ad "durdurur" diyorsa "uyarir" yap). Yalnız `node_modules/three` eksikliğinden gelen 3 hata (`test_glb_kamera`, `test_kod_asset_sunucu`, `test_kod_sahne3d`) kalabilir.
- [ ] **Step 5: Commit** `feat(sinema-studyo): kapi kademeleri; yalniz sert kapilar durdurur, digerleri uyarir`

### Task 2: Kapı çağrı yerleri (BRIEF, KEYFRAME ayrımı)

**Files:**
- Modify: `skills/sinema-studyo/scripts/_kapi.py:143-150` (yeni yardımcı), `skills/sinema-studyo/scripts/motor.py:143-148`, `skills/sinema-studyo/scripts/cekim_kuyrugu.py:714-718` ve `:730-733`
- Test: `skills/sinema-studyo/tests/test_kapi_kademe.py`, `skills/sinema-studyo/tests/test_otomatik_kip.py`

**Interfaces:**
- Consumes: Task 1 `_kapi.uygula`, `kademe`.
- Produces: `_kapi.keyframe_sorunu_kademeli(film) -> tuple[str, str]`: `(kontrol, kayit)`; `kontrol` = otomatik denetimin "kontrol gerekli" dediği kareler (her kipte), `kayit` = göz denetimi kaydı eksik/bayat kareler. Mevcut `keyframe_sorunu_kipe_gore` aynı parçalardan bunu döndürecek biçimde yeniden yazılır ya da yanında kalır; `onay.py` Task 3'te yenisini kullanır.

- [ ] **Step 1: Write the failing tests**
  - `test_cekim_bayat_storyboard_ile_durmaz`: yeni hat filmi, storyboard onayı bayat, `cekim_kuyrugu` `main(["...film", "--dry-run"])` değil gerçek kip; GPU'ya gitmemek için kuyruğa yazma noktasını `monkeypatch` ile durdur (mevcut `test_otomatik_kip.py` kalıbı). Beklenen: `SystemExit` yok, stderr'de `STORYBOARD KAPISI` ve `engel degil`.
  - `test_kontrol_gerekli_keyframe_otomatik_kipte_de_durdurur`: shotlist'te bir planın `keyframe_kontrol == "gerekli"`, `kip: otomatik`. Beklenen: `SystemExit` kodu 3, stderr'de `KEYFRAME KONTROL KAPISI` (Review Focus 3).
  - `test_brief_eksikken_motor_uyarir_ve_devam_eder`: brief'te zorunlu alan boş; `motor.py` `--dry-run` olmadan çalışır (motor çağrısı `monkeypatch` ile sahte). Beklenen: çıkış 3 yok, stderr'de `BRIEF KAPISI`.
- [ ] **Step 2: Run** `... -m pytest skills/sinema-studyo/tests/test_kapi_kademe.py skills/sinema-studyo/tests/test_otomatik_kip.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** `motor.py` ve `cekim_kuyrugu.py`'deki kendi `sys.exit(3)` BRIEF blokları `_kapi.uygula(film, "BRIEF", brief, a.dry_run, a.kapi_atla, "<komut>")` olur. `cekim_kuyrugu.py:730-733`: `kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)`; `uygula(..., "KEYFRAME KONTROL", kontrol, ...)` sonra `uygula(..., "KEYFRAME", kayit, ...)`; ayrı "KEYFRAME UYARISI (otomatik kip...)" satırı kalkar. BOLGE bloğu (`cekim_kuyrugu.py:707-712`) ve `bulut_motor.py:380` dokunulmaz (sert).
- [ ] **Step 4: Run** aynı komut + tüm skill takımı. Expected: PASS (bilinen 3 three.js hatası hariç).
- [ ] **Step 5: Commit** `feat(sinema-studyo): brief ve goz denetimi uyari kademesinde; kontrol gerekli keyframe sert`

### Task 3: Liste, arka uç kapıları ve dört kapı raporu aynı kademeyi söyler

**Files:**
- Modify: `skills/sinema-studyo/scripts/onay.py:175-202` (`kapi_uyarilari`, `kapi_satirlari`, `durum_ozeti`, `k_liste` metni), `skills/sinema-studyo/scripts/_uretim_kapilari.py:37-58` (`_madde`/`_kapi_ozetle`), `gui/backend/approvals.py:20,64-81`, `gui/backend/routes/shoot.py:281-295`
- Test: `skills/sinema-studyo/tests/test_kapi_kademe.py`, `skills/sinema-studyo/tests/test_uretim_kapilari.py`, `gui/backend/tests/test_api.py`, `gui/backend/tests/test_denetim_kapanis.py`

**Interfaces:**
- Consumes: Task 1 `kademe`, Task 2 `keyframe_sorunu_kademeli`.
- Produces: `onay liste --json` → `kapilar: [{"ad": str, "sorun": str, "kademe": "sert"|"uyari"}]`; adlar: `niyet`, `keyframe kontrol`, `keyframe`, `storyboard`, `tema <ad>`. `uyarilar` alanı geriye uyum için kalır: sorunu olan uyarı kademeli kapılar. `brief` alanı aynen kalır.
- Produces: arka uç `read_approvals` → `closed_gates` = sorunu olan **ve** `kademe == "sert"` kapılar (yalnız `zorunlu` filmde); `warnings` = sorunu olan diğer tüm kapılar (brief dahil). `SHOOT_GATES = ("keyframe kontrol",)`.
- Produces: dört kapı raporunda `durum == "blok"` yalnız şu madde kimliklerinde kalır: `h3_lisans`, `lisans`, `teslim_master`, ve kontrol gerekli kare varsa `keyframe_goz`. Diğer bloklar `"uyari"` olur; bölüm durumu ve sayaçlar düzeltilmiş maddelerden hesaplanır.

- [ ] **Step 1: Write the failing tests**
  - skill: `test_liste_json_kademe_alanini_verir`: storyboard onayı eksik + score_plan'da tema A onaysız → `kapilar` içinde `{"ad": "storyboard", "kademe": "uyari"}` ve `{"ad": "tema A", "kademe": "uyari"}`.
  - skill: `test_rapor_yalniz_uyari_varken_bolum_engel_demez`: brief eksik, senaryo onaysız film → `dort_kapi_raporu(film)["script_gate"]["durum"] != "blok"` ve `blok_sayisi == 0` (Review Focus 5).
  - backend (`test_api.py`): `test_yeni_filmde_uyari_kapilari_closed_gates_e_girmez`: storyboard onaysız yeni film → `GET /approvals` `closed_gates == []`, `warnings` içinde `storyboard`.
  - backend (`test_denetim_kapanis.py`): mevcut `test_cekim_kapisi_kapaliyken_403_doner…` "kontrol gerekli keyframe" durumuna çevrilir (403 kalır); yeni `test_bayat_storyboard_ve_eksik_brief_cekimi_403_ile_durdurmaz` (Review Focus 2). `h3_gate_error` hâlâ 403.
- [ ] **Step 2: Run** `... -m pytest skills/sinema-studyo/tests/test_kapi_kademe.py skills/sinema-studyo/tests/test_uretim_kapilari.py gui/backend/tests/test_api.py gui/backend/tests/test_denetim_kapanis.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** `shoot.py`: 403 yalnız `state["h3_gate_error"]` için; `brief_gate_error` artık engel değil. `k_liste` düz metninde "UYARI (otomatik kip, engel degil)" yerine "UYARI (engel degil)". `music.py:_theme_gate_error` kodu aynen kalır (tema uyarı olduğu için boş döner).
- [ ] **Step 4: Run** aynı komut + tam backend takımı `... -m pytest gui/backend/tests -q` (kırılan eski beklentiler aynı adla uyarlanır; `test_legacy_film_reports_gates_as_warnings_only` değişmeden geçer). Expected: PASS.
- [ ] **Step 5: Commit** `feat(gui): onay listesi, cekim on denetimi ve dort kapi raporu ayni kademeyi soyler`

### Task 4: Ekrandan onayda not isteğe bağlı

**Files:**
- Modify: `gui/backend/approvals.py:133-145` (`approve`), `gui/backend/routes/approvals.py:105` (picture-lock), `gui/backend/routes/intent.py:197`, `gui/backend/routes/adimlar.py:50`, `gui/backend/routes/story.py:198,303`, `gui/backend/routes/pilot.py:85-100`
- Test: `gui/backend/tests/test_ekran_onayi_notu.py` (yeni), `gui/backend/tests/test_adimlar_route.py:58`, `mcp/tests/test_filmfactory_mcp.py`

**Interfaces:**
- Produces: `gui/backend/approvals.py` içinde `EKRAN_ONAY_NOTU = "Ekrandan onaylandı"` ve `ekran_notu(note: str | None) -> str` (boş/None → `EKRAN_ONAY_NOTU`, dolu → `strip()` edilmiş hâli). Yukarıdaki rotaların hepsi notu bu fonksiyondan geçirir; boş not artık 422 değildir.
- Produces: `POST /pilot/olay` `ad == "karar_ver"` iken `veri.not` boşsa ve karar `{"karar_a","k1","k2","niyet","k3","sinopsis","look_oneri"}` içindeyse `veri` kopyasına `not = EKRAN_ONAY_NOTU` konur (girdi sözlüğü değiştirilmez). `_pilot_uretici._not_zorunlu` **değişmez** (MCP ve komut satırı yolu korunur).

- [ ] **Step 1: Write the failing tests** (`test_ekran_onayi_notu.py`)
  - `test_storyboard_notsuz_onaylanir_ve_kayda_varsayilan_not_yazilir`: `POST approvals/storyboard {"note": ""}` → 200; `onaylar.json` `onaylar.storyboard.not == "Ekrandan onaylandı"`, `kaynak == "yonetmen"`.
  - `test_resim_kilidi_notsuz_onaylanir`, `test_tema_notsuz_onaylanir`, `test_niyet_notsuz_onaylanir` (aynı kalıp).
  - `test_pilot_karar_ver_notsuz_k1_ekran_notuyla_gecer`: sahte runner ile `pilot olay ... karar_ver --veri` argümanında `"not": "Ekrandan onaylandı"` görülür.
  - `test_adimlar_route.py`: `test_karar_a_sozsuz_422` → `test_karar_a_sozsuz_ekran_notuyla_kaydedilir` (200).
  - `mcp/tests`: `test_oto_adim_onayla_notsuz_reddedilir` (yoksa ekle; varsa değişmeden geçmeli) (Review Focus 4).
- [ ] **Step 2: Run** `... -m pytest gui/backend/tests/test_ekran_onayi_notu.py gui/backend/tests/test_adimlar_route.py mcp/tests -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `ekran_notu` ve rotalarda kullanımı.
- [ ] **Step 4: Run** aynı komut + tam backend takımı + `skills/sinema-studyo/tests/test_pilot_uretici.py` (değişmeden geçmeli). Expected: PASS.
- [ ] **Step 5: Commit** `feat(gui): ekrandan verilen onayda not istege bagli (varsayilan: Ekrandan onaylandi)`

### Task 5: Arayüzde not alanı isteğe bağlı, bayat rozet dili

**Files:**
- Modify (yalnız "not boşken düğme kapalı / erken dönüş" koşulu kalkar, alan etiketi "Notunuz (isteğe bağlı)" olur): `src/karar/ekranlar/KurguHub.tsx:215`, `KurguEkrani.tsx:231,589`, `StoryboardEkrani.tsx:174`, `SkorSesEkrani.tsx:146,479`, `LookEkrani.tsx:621`, `SenaryoPaneli.tsx:171`, `HikayeEkrani.tsx:596`, `SahneKarti.tsx:169`, `src/karar/kararlar/OnayKarari.tsx`, `SinopsisKarari.tsx`, `SecimKarari.tsx`, `MasterKarari.tsx` (her birinde `trim()` ile düğmeyi kapatan koşul)
- Test: ilgili `*.test.tsx` dosyaları (her dosyada bir test)

**Interfaces:**
- Consumes: Task 4 (arka uç boş notu kabul eder).
- Produces: davranış: not boşken onay düğmesi etkindir; tıklanınca istek gövdesinde not boş dize olarak gider (arka uç varsayılanı yazar). `HikayeEkrani.tsx:596`'daki `kirli` koşulu kalır (kaydedilmemiş metin onaylanmaz). `HikayeEkrani.tsx:499` (`anlatim` boşken içe aktarma) bir onay değildir, dokunulmaz.

- [ ] **Step 1: Write the failing tests**: her bileşen için `"<onay düğmesi> not boşken etkindir ve tıklanınca boş notla istek gönderir"`; örnek `KurguHub.test.tsx`: `expect(screen.getByRole('button', { name: 'Resim kilidini onayla' })).toBeEnabled()` ve `JSON.parse(body)` `{ note: '' }`. `KurguHub.test.tsx` içindeki "not yokken düğme kapalı" beklentisi bu yeni beklentiyle değiştirilir.
- [ ] **Step 2: Run** `npx vitest run --config vite.karar.config.ts src/karar/ekranlar src/karar/kararlar`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** tam `npx vitest run --config vite.karar.config.ts` + `npx tsc -b --noEmit`. Expected: PASS. Canlı: 5178 + 8747 deneme filminde Kurgu "Resim kilidini onayla" notsuz → rozet "Onaylı", `onaylar.json` notu `Ekrandan onaylandı`.
- [ ] **Step 5: Commit** `feat(karar): onay notu ekranda istege bagli`

### Task 6: Kural metinleri ve stüdyo hafızası

**Files:**
- Modify: `CLAUDE.md:36` (repo kökü, worktree içindeki), `AGENTS.md:36`, `skills/sinema-studyo/SKILL.md:39-43` (kural 8) ve `:105-121` (kapı tablosu: "Kademe" sütunu eklenir; keyframe satırı `cekim`'i de durdurduğunu doğru yazar), `skills/sinema-studyo/references/hikaye-akisi.md:34-36`, `skills/sinema-studyo/references/ogrenilenler.md` (yeni ders), `mcp/filmfactory_mcp.py:30` (sunucu talimatı), `skills/sinema-studyo/scripts/_kapi.py:2-9`, `onay.py:12-15`, `gui/backend/approvals.py:1-6` (modül açıklamaları)
- Test: `mcp/tests/test_filmfactory_mcp.py` (talimat metni testi varsa güncellenir)

**Interfaces:**
- Consumes: Task 1-5 davranışı.
- Produces: kural metni (CLAUDE.md, AGENTS.md ve SKILL.md kural 8'de aynı öz):
  > **Onay yönetmenindir, akışı kilitlemez.** Yalnız sert kapılar (bellek, H3 bölge ve lisans, kontrol gerekli keyframe, kilit keyframe, teslim) işi durdurur. Diğer eksik ya da bayat onaylar uyarıdır; yönetmen kararını sonucu görerek sonra verebilir. Ekrandan verilen onayda not isteğe bağlıdır. Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez.
- `ogrenilenler.md` dersi: "2026-12-03: Her onayı engel yapmak iş akışını dağıttı. Kademe: sert yalnız güvenlik/yasal/teslim; gerisi uyarı. Kademe tablosu `_kapi_kademe.py`." Ardından `bash scripts/skills-sync.sh` (repo kökü talimatı).

- [ ] **Step 1:** Metinleri güncelle; `grep -rn "Onay yonetmenindir\|onay yonetmenindir" CLAUDE.md AGENTS.md skills/sinema-studyo mcp` ile eski cümle kalmadığını doğrula (beklenen: yalnız yeni metin).
- [ ] **Step 2: Run** `... -m pytest mcp/tests -q` ve tam skill + backend takımları. Expected: PASS.
- [ ] **Step 3:** `bash scripts/skills-sync.sh` (yalnız bu worktree'nin skill klasöründen senkron yaptığını önce betiği okuyarak doğrula; ana repo dışında yere yazıyorsa çalıştırmadan Hazar'a sor).
- [ ] **Step 4: Commit** `docs(sinema-studyo): onay kurali kademeli; ajan sinirlari aynen`

## Self-review

- Kapsam: sert/uyarı/serbest (Görev 1-3), bayat = rozet (Görev 1'deki uyarı yolu + Görev 3 raporu), seçim/ekran onayı (Görev 4-5), ajan sınırları ve kural metni (Görev 4 MCP testi, Görev 6). Pilot kipi bilinçli olarak dışarıda.
- Ad tutarlılığı: `kademe`, `SERT_KAPILAR`, `keyframe_sorunu_kademeli`, `EKRAN_ONAY_NOTU`, `ekran_notu`, `"keyframe kontrol"` tüm görevlerde aynı.
- Risk: Görev 1 Step 4'te çok sayıda eski test beklentisi değişir; her biri "durdurur"dan "uyarır"a çevrilirken test silinmez.
