# Paket 1: Güvenlik Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Adımlar `- [ ]` ile izlenir.

**Hedef:** GPU, bellek ve ücretli işler yalnız yönetmenin açık onayıyla ve güvenli bellekle başlasın; onay kayıtlarına yönetmenin yazmadığı metin düşmesin.

**Mimari:** Var olan `dry_run_store` (`gui/backend/guards.py:304-325`: `issue`, `verify`, `consume`) deseni onaysız üç uca taşınır. H3 bellek kapısı (`cekim_kuyrugu.py:837-841`) boş RAM eşiğiyle tamamlanır, pilot çekime geçmeden aynı denetimi yapar. SPA çağıranları iki adımlı akışa geçer.

**Teknoloji:** Python (FastAPI, pytest), Next 16 SPA (vitest), eski Vite GUI (vitest).

**Kaynak:** `docs/superpowers/eski-gui-spa-envanter.md` §20.5 ve §22; 2026-12-04 son inceleme raporu (Minor 5 notu); 2026-12-04 canlı olay: pilot, MLX-Serve 11.7 GB ve boş RAM 15.2 GB iken H3'ü başlattı, `sd-cli` `kIOGPUCommandBufferCallbackErrorOutOfMemory` ile düştü.

## Genel Kısıtlar
- GPU/ücretli iş yalnız: dry-run → `confirm_token` → ikinci istek (token ile). Token yalnız iş başlayınca harcanır (`music.py:175` deseni).
- "Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez."
- `BELLEK` kapısı atlanamaz kalır (`_kapi.ATLANAMAZ_KAPILAR`).
- Eski GUI (`gui/frontend`) çağıranları da yeni akışa uyar; 8742 derlenmez, yeniden başlatılmaz.
- Gerçek GPU/bulut işi, sunucu yeniden başlatma, push yok. Testlerde `runner.start_job` sahtelenir ve sahte çağrılırsa test düşer.
- Yeni dal: `feat/paket1-guvenlik` (iki depoda, main'den).

## İnceleme Odağı
1. Token bir uç için alınıp başka bir gövdeyle kullanılmaya çalışılır → 4xx, iş başlamaz.
2. Aynı token iki kez gönderilir → ikinci istek 4xx.
3. `kod/render` CPU şablonu (GPU kullanmayan pafta) → yine token ister mi? Karar: evet, tüm render işleri tek kural.
4. `--bellek-devri` açıkken MLX boşaltıldıktan sonra boş RAM hâlâ eşik altında → çekim başlamaz, açık Türkçe neden.
5. Pilot "otomatik" kipte bellek yetmezken → hata değil, "bekle" durumu ve kullanıcıya RAM boşaltma önerisi; döngüye girmez.

---

### Görev 1: `kod/render` onay belirteci
**Dosyalar:** `gui/backend/routes/shoot.py:714-770`, test `gui/backend/tests/test_kod_render_token.py`; SPA `kod/render` çağıranı varsa (`grep -rn "kod/render" codex-gui-spa gui/frontend/src`).
- [ ] Kırmızı testler: `dry_run:false` ve token yok → 428, `start_job` çağrılmaz; dry-run yanıtında `confirm_token` var; doğru token ile iş başlar ve token harcanır; başka `plan` ile aynı token → 409.
- [ ] Uygula: dry-run dalında `dry_run_store.issue(["kod", *argv])`; gerçek dalda `verify(token, ["kod", *argv])`, iş başlayınca `consume`. `KodRenderRequest`'e `confirm_token: str | None`.
- [ ] Çağıranları güncelle (eski GUI ve varsa SPA): denetle → "Render'ı başlat" ikinci tıklama.
- [ ] Testler yeşil, commit.

### Görev 2: `music/cues/{id}/repaint` onay belirteci
**Dosyalar:** `gui/backend/routes/music.py:179-207`, `MusicRepaintRequest`; test `test_music_repaint_token.py`; eski GUI çağıranı.
- [ ] Kırmızı: token yok → 428 ve iş yok; dry-run `{confirm_token, tahmin}`; token ile iş; farklı `bas/son` ile aynı token → 409.
- [ ] Uygula: `music/.../generate` ucundaki (aynı dosya, ~150-176) akışın aynısı.
- [ ] Çağıran güncellenir; commit.

### Görev 3: `shoot/cloud` onay belirteci ve maliyet uyarısı
**Dosyalar:** `gui/backend/routes/shoot.py:777-820`; test `test_shoot_cloud_token.py`; eski GUI çağıranı.
- [ ] Kırmızı: token yok → 428; dry-run yanıtı `{confirm_token, provider, shot_id, plan_sayisi, ucretli: true, uyari}`; token ile iş; farklı `provider` ile aynı token → 409.
- [ ] Uygula: dry-run'da `sinema.py cekim --motor <p> --dry-run --json` çalıştırılabiliyorsa plan sayısını oradan al, yoksa yalnız uyarı metni: "Bu iş bulut sağlayıcısında ücretlendirilir."
- [ ] Çağıran güncellenir (uyarı metni ikinci düğmenin yanında); commit.

### Görev 4: H3 bellek kapısına boş RAM eşiği
**Dosyalar:** `skills/sinema-studyo/scripts/_kapi.py` (~400-440, `mlx_bellek_sorunu`), `_ortak.py:50` ayarlar, `cekim_kuyrugu.py:837-841`; test `skills/sinema-studyo/tests/test_bellek_kapisi.py`.
- [ ] Önce neden incelemesi: 2026-12-04 olayında `BELLEK` kapısı neden durdurmadı (pilot `--bellek-devri` mi geçti, yoksa yalnız MLX RSS mi ölçülüyor). Bulguyu teste çevir.
- [ ] Kırmızı: boş RAM < `h3_bos_ram_gb_min` (yeni ayar, varsayılan 24; GUI telemetrinin kullandığı değerle aynı, kaynağı doğrula) → `BELLEK` sorunu döner; `--bellek-devri` açıkken boşaltmadan SONRA yeniden ölçülür, hâlâ düşükse çıkış 3.
- [ ] Uygula: `bos_ram_gb()` ölçümü (`vm_stat`, mevcut telemetri yardımcısı varsa onu kullan) ve `mlx_bellek_sorunu` yanına `bos_ram_sorunu`; ikisi birleşik `BELLEK` kapısı.
- [ ] Commit.

### Görev 5: Pilot çekime geçmeden bellek denetimi
**Dosyalar:** `skills/sinema-studyo/scripts/pilot.py:70-82` (`_cekim_engeli`), test `tests/test_pilot.py`.
- [ ] Kırmızı: bellek yetersiz → `_cekim_engeli` `"Bellek yetmiyor: boş X GB (en az 24 GB); MLX-Serve Y GB. RAM / Modelleri Boşalt ile boşaltıp yeniden deneyin."` döner, pilot `bekle` durumuna geçer (hata değil), `sinema.py cekim` çağrılmaz.
- [ ] Uygula: Görev 4'teki ölçüm yardımcılarını kullan; `--bellek-devri` kullanılıyorsa boşaltılabilir MLX belleğini hesaba kat.
- [ ] SPA pilot panelinde bu neden `Notice` olarak görünür (mevcut `bekle` gösterimi yeterliyse kod gerekmez; testle doğrula). Commit.

### Görev 6: `look-dna/suggest` MLX kilidi
**Dosyalar:** `gui/backend/routes/look_dna.py:83-90`; MLX lease alan bir uç örneği (`grep -rn "lease\|mlx_kilit" gui/backend/routes | head`); test.
- [ ] Kırmızı: GPU işi (H3) çalışırken `suggest` → 409 "GPU/MLX meşgul"; boştayken lease alınır ve bırakılır (hata durumunda da).
- [ ] Uygula: diğer senkron MLX uçlarındaki lease deseninin aynısı. Commit.

### Görev 7: Göz denetimi onayında uydurma not yok
**Dosyalar:** `gui/backend/approvals.py:115-130`; `onay ver` CLI'de `--not` isteğe bağlı mı kontrol et; test `test_approvals_gate_note.py`.
- [ ] Kırmızı: üç işaret tamamlanınca `onay ver` argv'sinde sabit `"GUI goz denetimi"` yok; kayıt `kaynak: yonetmen` taşır (sinopsis ekran onayının yazdığı biçimle aynı alan adları; `onaylar.json`'daki mevcut örneğe bak).
- [ ] Uygula: notu kaldır ya da yönetmenin girdiği isteğe bağlı notu ilet (gövdeye `not` alanı; boşsa gönderme). Commit.

### Kapanış
- [ ] Tüm testler: skill, arka uç, SPA vitest + `pnpm tsc --noEmit`, eski GUI vitest, ruff. Bilinen düşen yalnız `test_onyuz_sozlesmesi`.
- [ ] Bağımsız son inceleme (en güçlü model), bulguların düzeltilmesi.
- [ ] 8756 yeniden başlatma için yönetmene sor; 5182'de yalnız dry-run uçlarıyla canlı doğrulama (iş başlatmadan).
- [ ] main'e birleştirme için yönetmene sor.
