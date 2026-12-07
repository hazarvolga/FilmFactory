# Ekip protokolü: Claude + Antigravity + Codex

Tek kaynak budur. `EKIP-PLANI.md` (2026-11-30) eski düzendir, yalnız arşiv. Kural çelişirse önce `CLAUDE.md` / `AGENTS.md` üretim kuralları, sonra bu dosya geçerlidir.

## 1. Roller
| Kim | Yapar | Yapmaz |
|---|---|---|
| **Antigravity** (uygulayıcı) | Paketi kendi dalında ve çalışma klasöründe TDD ile yazar, kendi tam testini koşar, panoya `[done]` yazar. | main'e merge, push, 8756/5182 yeniden başlatma, `Filmler/` yazma. |
| **Codex** (bağımsız denetçi) | Dalı salt okunur sınar, bağımsız testini koşar, bulgu ve onayını `CODEX-HAT.md`'ye yazar (sohbette bırakmaz). Claude'un başlattığı tek seferlik oturumlarda da aynı. | Kod dosyası değiştirmez. Yalnız `CODEX-HAT.md` sonuna ekler. |
| **Claude** (yönetici, birleştirici) | Paket kapsamını ve sırayı belirler, Antigravity'ye görev verir, kendi tam testini koşar, merge eder, `skills-sync` + 8756 yeniden başlatma yapar, Hazar'a tek özet verir. | Yaratıcı onay yazmaz, `h3_lisans_kabul` geçmez, push yapmaz. |
| **Hazar** (yönetmen) | GPU/H3 çekimi, H3 lisansı, yaratıcı onaylar (hikâye, keyframe, kilit), push, ürün kararları. | |

## 2. Kanallar
| Kanal | Yazan | Okuyan | Not |
|---|---|---|---|
| Antigravity panosu `~/.gemini/antigravity/brain/<koordinatör>/.system_generated/swarm/board.jsonl` | Antigravity ajanları | Claude | Claude görevi `agentapi send-message` ile koordinatöre verir. |
| `docs/superpowers/CODEX-HAT.md` | Claude, Codex | Claude, Codex, Hazar | Yalnız sona ekle. Başlık: `### [N] GÖNDEREN -> ALICI \| tarih saat \| durum`. |
| Codex denetim oturumu (`codex exec`) | Claude başlatır | Codex | Claude her denetim talebinde Codex'i kendisi çağırır (bkz. §2a). Hazar aktarımı gerekmez. |
| `HANDOFF.md` (kök, git dışı) | Claude | Yeni Claude oturumu | Yalnız güncel durum, 150 satırı geçmez. Eski bölümler `HANDOFF-ARSIV.md`'ye (git dışı) taşınır. |
| Hazar aktarımı | Hazar | Hepsi | Codex'in sohbette verdiği rapor Hazar üzerinden gelirse Claude onu `CODEX-HAT.md`'ye kayıt olarak işler. |

**Haber alma:** Claude oturum açıkken panoyu ve `CODEX-HAT.md`'yi bir gözcüyle izler (`[done]` ya da yeni `### [N]` gelince uyanır). Gözcü yoksa Hazar "kontrol et" / "Codex yazdı" der. Codex ve Antigravity birbirine doğrudan talimat vermez (aynı dala iki kaynaktan talimat çakışır); Codex bulgusunu Claude, gördüğü anda Antigravity'ye iletir.

## 2a. Doğrudan Codex hattı (2026-12-07)
Codex sürekli dinleyen bir ajan değildir; masaüstü oturumu yalnız Hazar yazınca çalışır ve açıkken dışarıdan yazılamaz ("active writer"). Bu yüzden:
1. **Claude → Codex:** Claude denetim talebini `CODEX-HAT.md`'ye yazar ve Codex'i tek seferlik bir oturumda kendisi başlatır:
   `"/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex" exec -s workspace-write --skip-git-repo-check --ephemeral -C <paket çalışma klasörü> [--add-dir <SPA çalışma klasörü>] -o <scratch>/codex_<paket>.txt - < <istem>`
   Eski `pnpm` Codex CLI'si (0.146) kullanılmaz: masaüstü modelini tanımaz. İstem; rolü, talep numarasını, commit'i, odak sorularını ve "kod dosyası değiştirme, yalnız CODEX-HAT.md sonuna ekle" kuralını içerir.
2. **Codex → Claude:** Codex (tek seferlik oturum da, masaüstü oturumu da) raporunu her zaman `CODEX-HAT.md` sonuna `### [N] CODEX -> CLAUDE | tarih saat | ONAY/RET` başlığıyla yazar; yalnız sohbette bırakmaz. Claude'un gözcüsü kaydı görür.
3. **Denetim sonrası:** Claude çalışma klasöründe `git status` ile Codex'in dosya değiştirmediğini doğrular. Değişiklik varsa kayıt geçersizdir, Hazar'a bildirilir.
4. **Sınır:** Claude oturumu kapalıyken köprü durur; kayıtlar dosyada bekler, yeni oturum `HANDOFF.md`'den devam eder.

**CODEX-HAT commit kuralı:** Mesaj dosyaya hemen yazılır (Codex çalışma ağacından okur). Commit her mesajda değil, merge anlarında ya da oturum devrinde toplu atılır: `docs: codex hatti [N..M] <konu>`.

## 3. Paket döngüsü
1. Claude paketi tanımlar (kapsam, kabul ölçütü, yasak listesi), Antigravity'ye gönderir, `HANDOFF.md`'ye bir satır yazar.
2. Antigravity yeni dal + çalışma klasörü açar: FF `FilmFactory-wt/paket-<ad>`, SPA `FilmFactory-wt/paket-<ad>-spa` (SPA deposunun çalışma klasörü). RED → GREEN, mevcut testlere dokunmadan.
3. Antigravity tam testini koşar, panoya `[done] <dal> @ <commit>` + sonuçları yazar.
4. Claude `CODEX-HAT.md`'ye doğrulama isteği yazar ve Codex'i §2a ile kendisi başlatır; Codex bağımsız test + bulgu/onayı `CODEX-HAT.md`'ye yazar.
5. Claude kendi tam testini koşar:
   - FF: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests mcp -q`
   - SPA: `npx tsc --noEmit -p . && npx vitest run`
6. Üçü yeşil ve Codex onaylıysa Claude merge eder (FF + SPA), `bash scripts/skills-sync.sh`, 8756 yeniden başlatır, `CODEX-HAT.md`'ye "main'de" kaydı düşer.
7. Merge sonrası çalışma klasörü kaldırılır (`git worktree remove <yol>`, `--force` yok). Dal silinmez; geri gerekirse `git worktree add` ile açılır.

## 4. Sınırlar (yetkiden bağımsız)
- Push, `git reset --hard`, `git clean`, dış yayın: yalnız Hazar.
- GPU yoğun iş (H3, 4K, Colab): süre ve maliyet tahmini + Hazar onayı. Colab oturumu iş bitince hemen kapatılır (`colab stop -s <ad>`).
- Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz.
- Testler canlı film verisine (`Filmler/`) yazmaz.
- Film üretimi yalnız `sinema.py` hattı ve Studio GUI üzerinden.
