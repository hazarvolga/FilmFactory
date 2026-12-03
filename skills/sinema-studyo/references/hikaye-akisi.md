# Hikâye hattı (anlatım → sinopsis → senaryo → bağlantılar)

Bu hat, yönetmenin fikrinden sonra oluşan her metnin filmin diğer unsurlarına (karakter, mekân, saat, nesne, plan,
müzik ve ses) **kimlikle bağlı** kalmasını sağlar. Hem GUI hem ajanlar (Claude, Codex, Antigravity, OpenCode)
yalnız `sinema.py hikaye` üzerinden yazar; kurallar kodda durur, arayüze bağlı değildir.

## Dosyalar (film klasöründe)
| Dosya | İçerik |
|---|---|
| `00_brief/anlatim.md` | Yönetmenin kendi metni (cümle, paragraf, sinopsis ya da senaryo). Kaynak halka. |
| `02_senaryo/sinopsis.md` | Anlatımdan yerel modelle yazılan taslak (150-300 kelime); düzenlenir, onaylanır. |
| `02_senaryo/senaryo.json` | `sahneler[]` (kimlik, başlık, slugline, mekan, saat, karakterler, nesneler, olay, replik, ses{ortam,muzik,efekt}, sure_sn, planlar[], detay) ve `yeni_oneriler[]`. |
| `02_senaryo/hikaye.json` | Halka durumları: `durum` (yok, taslak, onayli, bayat), üst halkanın özeti, model, onay notu. |
| `06_ses/ses_taslagi.json`, `cue_taslagi.json` | Senaryo notlarından ses planı ve müzik cue taslağı. Mevcut `cue_sheet.json`'a dokunmaz. |

## Komutlar
```
hikaye.py anlatim <film> --metin "..." | --dosya f      anlatımı kaydet (.bak yedeği)
hikaye.py sinopsis <film> [--yeniden]                   taslak yaz (yerel model; model kapaliysa dosyaya dokunulmaz)
hikaye.py kaydet <film> sinopsis --dosya f              elle düzenleneni taslak olarak kaydet
hikaye.py onayla <film> sinopsis --not "..."            yönetmen onayı (not zorunlu)
hikaye.py sahneler <film> [--yeniden]                   onaylı sinopsisten sahne listesi
hikaye.py senaryo <film> [--sahne N --not "..."]        sahne ayrıntısı (kayıtlı kimliklerle sınırlı)
hikaye.py kaydet <film> senaryo --dosya f.json          düzenlenen sahneleri kaydet
hikaye.py onayla <film> senaryo --not "..."             senaryo onayı (tüm sahneler ayrıntılı olmalı)
hikaye.py baglanti <film> --json                        kuralla denetim
hikaye.py ice-aktar <film> [--yaz] [--yeniden]          mevcut plan + pik satırlarından sahne kur
hikaye.py plan-taslagi <film> [--yaz]                   plansız sahneler için plan iskeleti
hikaye.py ses-taslagi <film> [--yaz] [--cue-olarak-uygula]
hikaye.py durum <film> --json
```

## Kurallar
1. **Onay yönetmenindir, akışı kilitlemez.** Hikaye onayı sert kapı değildir; ekrandan verilen onayda not isteğe bağlıdır, komut satırındaki `onayla` `--not` ister. Ajan "onaylı" ya da kendi notunu uydurmaz. `--yaz` ile plan ve ses
   taslağı yalnız onaylı senaryodan yazılır; önizleme (kuru çalıştırma) her zaman serbest.
   *İstisna:* Yalnızca kullanıcının başlattığı `sinema.py oto` pilotu `hikaye onayla ... --kaynak otomatik` ile otomatik
   ön-onay yazabilir (`hikaye.json → onay.kaynak: "otomatik"`; eski kayıtlar `"yonetmen"` okunur, yönetmen sonradan kendi
   notuyla üzerine yazabilir). Ajan tek başına yine onay uyduramaz.
2. **Bayatlık:** anlatım değişirse sinopsis, sinopsis değişirse senaryo `bayat` olur. Bayat halka onaylanamaz; yeniden
   yazılır ya da gözden geçirilip kaydedilir. Var olan metin yalnız `--yeniden` ile ezilir (eskisi `.bak`).
3. **Kimlikle sınırlı üretim:** model sahnenin mekan, saat, karakter ve nesne alanlarını yalnız `continuity.json`
   kimliklerinden seçer (JSON şemasında sabit liste). Kayıtta olmayan bir yer, kişi ya da nesne `yeni_oneriler`e yazılır.
   İki ayrı gemi (örn. AMAT ve düşman kalyonu) iki ayrı nesne kaydıdır.
4. **`baglanti` denetimi** (modelsiz): senaryoda geçip kayıtta olmayan öğe, hiçbir sahnede kullanılmayan kayıt, sahneye
   bağlı olmayan plan, planı olmayan sahne, ses notu eksik sahne.
5. **Küçük model uyarısı:** `niyet_modeli` küçükse (varsayılan Gemma 4B) uzun hikâyede ayrı varlıkları karıştırabilir;
   bu yüzden onay ve `baglanti` vardır. Daha büyük model `ayar modeller --sec metin=<id>` ile seçilir.
6. **Eski filmler** (zincir hiç kullanılmadıysa) bozulmaz; `durum` yalnız `hikaye.json`/`senaryo.json` varsa zinciri izler ve
   atlanırsa **uyarır, engellemez**.

## Referans masası (görsel süreklilik) ile ilişkisi
Sahnenin kimlikleri `gorsel` komutlarının referanslarıdır: `gorsel karakter|mekan|nesne|isik` önizleme adayları üretir
(sabit negatif liste ve guidance ile), `gorsel kare-al` onaylı storyboard karesini aday yapar, `gorsel foto-ekle` gerçek
yer fotoğrafı ekler (`gorsel revize --foto` fotoğrafın şeklini referans alır), `gorsel onayla` referansı kilitler,
`gorsel nesne-plan` nesnenin hangi planlarda göründüğünü yazar. Filme özel "hiç görünmemesi gerekenler" listesi
`continuity.json` içinde `kacinilacaklar` (Türkçe) ve `kacinilacaklar_en` (modelin gördüğü) alanlarındadır.

## Uzun metraj: sekans paketi, uzak süreklilik, tamamlanma

Sekanslar yeni bir veri değildir: senaryo sahnelerinin `perde` alanından türer (Studio Sekanslar sekmesiyle aynı
gruplama). Kimlik kalıcıdır: `IIA` perdesi `SEQ-IIA`, perdesiz sahneler `SEQ-PERDESIZ`.

```bash
python3 $S/sinema.py hikaye sekanslar $F            # sekans listesi
python3 $S/sinema.py hikaye shard $F SEQ-IIA --json # tek sekansın bağlam paketi
python3 $S/sinema.py hikaye durumlar $F             # uzak süreklilik çelişkileri
python3 $S/sinema.py hikaye tamam $F                # film tamamlanma denetimi
```

- **Shard:** sekansın sahneleri ve planları, yalnız geçen `continuity.json` kimlikleri, o sahnelerde geçerli
  kalıcı durumlar ve önceki sekansın son sahnesi/planı. Uzun filmde ajan tüm senaryo yerine bunu okur
  (MCP `hikaye_sekans_paketi`).
- **Kalıcı durumlar:** `continuity.json` içinde `durumlar` listesi:
  `{"id": "D1", "kimlik": "characters.C1", "alan": "yara", "durum": "sol kaşta kesik", "bas": 3, "bit": null}`.
  Aynı kimlik ve aynı alanda geçerlilik aralıkları çakışan iki durum çelişkidir. Durumları yönetmen yazar; denetim
  yalnız okur.
- **Tamamlanma:** her sahnenin seçili take'i, kurguda tekrar eden plan, zaman çizelgesi boşluğu ve toplam süre
  (brief hedefinin %10'u içinde). Kurgu kapısında "Film Tamamlanma Denetimi" maddesi olarak uyarı verir.
