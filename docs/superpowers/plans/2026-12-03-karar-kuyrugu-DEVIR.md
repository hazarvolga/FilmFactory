# Karar kuyruğu: devir notu (03.12.2026)

**Yeni oturum için ilk cümle:** "FilmFactory-wt/karar-kuyrugu worktree'sinde docs/superpowers/plans/2026-12-03-karar-kuyrugu-DEVIR.md'yi oku; Plan A Görev 4'ten subagent-driven ile devam et."

## Nerede

- Worktree: `/Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu`, dal `claude/karar-kuyrugu-yeni-on-yuz`, taban `dd98f84`. Push yok.
- Tasarım belgesi (onaylı): `docs/superpowers/specs/2026-12-03-karar-kuyrugu-on-yuz-design.md`.
- Planlar: `docs/superpowers/plans/2026-12-03-karar-kuyrugu-a-backend.md` (7 görev), `...-b-on-yuz.md` (8 görev; Plan A Görev 6'ya bağlı).
- Prototip: `docs/superpowers/specs/2026-12-03-karar-kuyrugu-prototip/index.html`.
- Yürütme yöntemi: kullanıcı **Subagent-driven** seçti (her görev için yeni uygulayıcı ve ayrı gözden geçirici).
- Python: worktree'de venv yok, ana deponun `/Users/hazarvolgaekiz/dev/shared/FilmFactory/vendor/videoturko/.venv/bin/python` kullanılır.
- Defter (git'e girmez): `.superpowers/sdd/2026-12-03-karar-kuyrugu-a-backend/progress.md` (aşağıdaki kararların aynısı burada).

## Biten (Plan A)

| Görev | Commitler | Sonuç |
|---|---|---|
| 1 `_kuyruk.py` saf karar fonksiyonu | `4be7bb3` | inceleme temiz |
| 2 `_pilot_kayit.py` pilot.json ve olaylar | `0b3292d`, `f65ed5a`, `cd48c11` | 1 düzeltme turu, temiz |
| 3 `_pilot_uretici.py`, `kurgu_cikar --codec` | `b0979be`, `cdb2659` | 1 düzeltme turu, temiz (498 test geçti) |

## Sıradaki

**Görev 4 (`sinema.py pilot`, `pilot.py`)**: başlatıldı, limit yüzünden durduruldu, dosyaya dokunulmadı. Baştan başlatılacak (BASE `cdb2659`, güçlü model). Uygulayıcıya plan metnine ek olarak aşağıdaki R2, R6, R7, P1, P2 kararları verilmeli. Sonra Görev 5, 6, 7, ardından Plan B, en sonda tüm dalın gözden geçirilmesi.

## Kararlar (plan metnini değiştirenler)

- **R1** `_pilot_kayit.olay(kayit, ad, veri, sira, ekran=None)`; None ise ekran haritası `_adim_durumu.tanim()` `no` alanından.
- **R2** `yurut` ilk turda, hiçbir şey çalıştırmadan, H3 lisansı gerekli ve kabul edilmemişse `hata` "H3 lisansı kabul edilmedi" (spec §8.3). Çekim öncesi kontrol de kalır.
- **R3** Pilot kaydı ayrı `pilot.json`; `oto.json`a dokunulmaz (eski ön yüz kullanıyor).
- **R4** Otomatik kipte `k3`, `sor` listesinde değilse karar noktası değildir; master durağını kural 4 (`teslim` boş) tutar.
- **R5** `karar_a`, `k1`, `k2`, `k3` varsayılan ekran haritasında ekransız; `geri_sar master` teslimi siler ama `k3`ü `sor`a koymaz.
- **R6 (yapısal, Görev 4'te şart)** `_adim_durumu.birlestir` `onay_bekliyor` adımı geçilebilir saymıyor; otomatik ön-onaydan sonra pilot o adımda sonsuza dek kalır. Çözüm: `birlestir(tan, kaynaklar, gecilmis=frozenset())`, `hesapla(film, gecilmis=frozenset())`; `gecilmis` içindeki `onay_bekliyor` adım geçilebilir sayılır (durum metni değişmez). Pilot `gecmis`teki karar adımlarını geçirir. Pilotun `bitti`si: `siradaki` yok, `kaldi` yok, teslim yapıldı.
- **R7** İlerleme denetimi: `calistir` rc 0 döndü ama `siradaki` ve durumu değişmediyse `hata` "<ad>: adım üretilemedi". `oto_karar` için de aynı.
- **R8** Master önizlemesi filmin en-boyunda (`onizleme_boyutu(film)`, 21:9'da 1920x804), plandaki sabit 1920x1080 yerine (spec §8.1).
- **P1** Gerçek `hesapla` çıktısında `gecti` seçim adımı `siradaki` olmaz; `geri_sar` sonrası `sor`daki seçim adımının gerçekten durdurduğu gerçek omurga ile test edilmeli (Görev 4 ve Görev 7 adım 2).
- **P2** `siradaki None` ve omurga bitmemişse (`tanimsiz` kaldı) `yurut` bunu `bitti` ya da adlı bir `hata`ya çevirir.

## Görev 3'ün plandan ayrıldığı yerler (onaylandı)

- `karar_a` ve `k2` için kayıt yazılmaz: `onay.py` otomatik kaynağı reddediyor; otomatik kipte uyarıyla geçilir, yönetmen kipinde hata.
- `goz_denetimi`: "ok" damgası atılmaz (3 maddelik göz kapısı kuralı); engel varsa hata, yoksa uyarı.
- `k3` için CLI yok; `pilot.json` `teslim` seçimi şart.
- Keyframe ve take seçimi Studio gibi dosyaya doğrudan, kilitle yazılır.

## Ertelenen küçük bulgular (son gözden geçirme ayıklayacak)

- T1: `kip` alanı yoksa otomatik kip sessizce uygulanmaz.
- T2: `geri_sar` süzülmüş listeler girdinin iç öğelerini paylaşıyor (deepcopy); `k3` `sira`da yoksa teslim silinmez; `DURUMLAR` kullanılmıyor.
- T3: `oto_karar` kip koruması tutarsız (yalnız k2'de); `_dailies_uygula` take-log'u atomik yazmıyor; `_keyframe_uygula` aynı karede eski bayrağı bırakıyor ve shot ön eki uyuşmazlığını reddetmiyor; `teslim` kaynak yoksa nedensiz 1 dönüyor; `gpu_butcesi_dk` "dk" birimini saat okuyor; `.mov` teslimin ses ve süresi ölçülmüyor (yalnız önizleme ölçülür, bilinçli).

## Dokunulmayanlar

`main`, canlı 8742, `npm run build`, gerçek `Filmler/`, push. `.claude/launch.json`daki `prototip` girdisi ana depoda commit dışı.
