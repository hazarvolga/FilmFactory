# Film Müziği: Besteci Departmanı (yalnız ACE-Step)

Müzik izleyiciye ne hissedeceğini söyler ve kurguyu birbirine bağlar. Bu departmanın tek kuralı:
**notaları ve zamanlamayı ajan yazar, sesi ACE-Step giydirir.** "dark cinematic score" gibi tek bir
prompttan film müziği çıkmaz; modelin ortalama sinematik sesine düşer, tema tutmaz, doruk yanlış kareye gelir.

Zanaat bilgisi (motif, armoni, orkestrasyon, prompt sözlüğü, tür reçeteleri): `besteci-zanaati.md`.

---

## 1. İki akış

| Akış | Ne zaman | Saat ustası |
|---|---|---|
| **Picture-First** | Diyaloglu kısa film, uzun metraj, belgesel | Kurgu. Müzik kilitli resme yazılır |
| **Music-First** | Müzik klibi, fragman, montaj reklamı | Müzik. Kurgu ızgarası müziğe göre kurulur |

Music-First'te tek bir tam parça bestelenir (aşağıdaki akış, tek cue = tüm film), `vurus analyze --meter 4`
ile vuruş ve ölçü başları çıkar, kesmeler `vurus plan` / `vurus snap <film> --grid bar` ile oturtulur.

## 2. Picture-First adım adım

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py besteci spot  $F                   # 06_ses/cue_sheet.json iskeleti (sahne başına cue)
python3 $S/sinema.py besteci tempo $F                   # BPM + ölçü; hit point -> ölçü:vuruş, hata ms
python3 $S/sinema.py besteci maket $F --cue 1M1         # maket.wav + maket.mid (kesin zamanlı)
python3 $S/sinema.py besteci uret  $F --cue 1M1 --dry-run   # isteği göster, süre tahmini ver, onay al
python3 $S/sinema.py besteci uret  $F --cue 1M1 --aday 3    # ACE-Step cover, 3 aday
python3 $S/sinema.py besteci qc    $F --cue 1M1         # qc.md: tempo, hit hatası, ton, tema benzerliği, LUFS, VO bandı
python3 $S/sinema.py besteci duzelt $F --cue 1M1 --dosya 06_ses/muzik/cues/1M1/aday_s43.wav --bas 12 --son 16
python3 $S/sinema.py besteci sec   $F --cue 1M1 --dosya 06_ses/muzik/cues/1M1/aday_s43.wav
python3 $S/sinema.py besteci birlestir $F               # MX_tam.wav + edit.json müzik şeridi + rights.json
python3 $S/sinema.py kurgu $F                           # FCPXML'de music rolü, rough MP4'te miksli
```

### 2.1 Spotting (`cue_sheet.json`)

Yönetmenle birlikte her cue için doldur:

| Alan | Anlamı |
|---|---|
| `giris`, `cikis` | Film zaman çizelgesinde saniye |
| `gorev` | Duygusal görev, Türkçe (ör. "yalnızlığı büyüt, umudu sakla") |
| `gorev_en` | Aynı görevin İngilizce prompt karşılığı (ör. "loneliness slowly widening, hope held back") |
| `rol` | `skor` (non-diegetic), `kaynak` (dünya içi), `sessizlik` |
| `dinamik` | `[[0, 3], [0.7, 8], [1, 4]]`: cue oranına göre 0-10 yoğunluk eğrisi |
| `hit` | `{"t": 6.2, "oncelik": 1, "not": "kapı çarpar"}`. Öncelik 1 = ölçü başına düşmeli, 2 = vuruşa yakın |
| `vo` | `[[1.5, 4.0]]`: üstünde konuşma olan aralıklar (QC bu aralıkta 1-4 kHz yoğunluğunu ölçer) |
| `tema`, `varyasyon` | `score_plan.json` teması ve dönüşümü (`ana`, `sakin`, `buyutme`, `tehdit`) |
| `giris_bicimi`, `cikis_bicimi`, `kuyruk_sn` | `yumusak` (1,5 sn fade) veya `sert`; kuyruk = cue bittikten sonra yankı payı |
| `keyscale`, `palet`, `prompt`, `gain_db` | Cue'ya özel geçersiz kılmalar |

Sessizlik de bir cue'dur: büyük darbeden 0,5 sn önce müziği çekmek etkiyi katlar. Bunu `cikis` ile işaretle.

### 2.2 Tempo haritası

`tempo` 60-140 BPM aralığında, 0,25 BPM adımla 4/4, 3/4, 6/8 ve 2/4'ü dener. Öncelik-1 hit'ler ölçü başına,
öncelik-2 hit'ler vuruşa ±1 kare (24 fps'de ~42 ms) içinde oturmalıdır. Tutmazsa üç seçenek: kesmeyi 1-2 kare
kaydır (`edit.json`), hit'i öncelik 2'ye indir, veya `--bpm-min/--bpm-max` aralığını genişlet. ACE-Step tek
tempo üretir; tempo rampası gerekiyorsa cue'yu iki cue'ya böl ve ölçü başından birleştir.

### 2.3 Skor planı (`score_plan.json`) ve tema onayı

`stil.keyscale` bütün filmin ton kilididir; cue'lar bundan sapacaksa (modülasyon) bilinçli olarak cue'ya yazılır.
`temalar.A.motif` nota dizisidir (`D4:1 F4:0.5 ...`, süre vuruş cinsinden, `R` sus), `akorlar` ölçü başına.
Tema onayı için: ana cue'nun maketini ve ACE-Step adaylarını dinlet. Onaylanan aday
`temalar.A.ref_audio` alanına yazılır; sonraki tüm cue'lar bu referansla üretilir (aynı tını ve renk).

### 2.4 ACE-Step üretimi

- **`--mod cover` (varsayılan):** kaynak = maket. ACE-Step yapıyı ve zamanlamayı maketten, tınıyı
  prompt ve `ref_audio`'dan alır. Cover'ın zamanlamayı ne kadar koruduğu QC'de ölçülür [denenmedi].
- **`--mod metin`:** maketsiz text2music. Yalnız hit'i olmayan atmosfer cue'ları ve pad katmanları için.
- **`--yapi`:** dinamik eğriden `[intro] [build] [climax] [outro]` yapı etiketleri gönderir.
- **Kilitler:** `bpm`, `keyscale`, `timesignature` her istekte gönderilir. Süre ölçü sayısına yuvarlanır.
- **`duzelt`:** ACE-Step repaint. İyi bir adayın kötü 4 saniyesini yalnız orada yeniden üretir.
- **`medya muzik-ayir`:** ACE-Step extract ile tek enstrüman katmanı (strings, piano, percussion) ayrılır;
  Fairlight'ta MX alt-stem'i olarak kullanılır.
- Alan adları MLX-Serve sürümüne göre değişebilir: `--ekstra '{"alan": değer}'` ile ham alan eklenir.
  İlk kullanımda `medya muzik --dry-run` çıktısını MLX-Serve belgesiyle karşılaştır.

### 2.5 QC ve dinleme kapısı

`qc.md` bir ön elemedir. Bakılanlar: tempo sapması (%), hit point'lere en yakın vuruşun hatası (ms), kroma
tabanlı ton tespiti ve `keyscale` uyumu, maketle tema benzerliği (kroma korelasyonu), LUFS ve LRA, VO aralığında
1-4 kHz yoğunluğu. Son karar yönetmenindir: resimle birlikte, kulaklık ve hoparlörde dinlet.

## 3. Kurallar

- **Tek kaynak:** Bu pakette müzik yalnız ACE-Step ile üretilir (MIT, ticari serbest). MusicGen (CC-BY-NC) yasak.
- **H3 içi müzik yasak:** H3 her klipte farklı müzik üretir; tüm H3 promptlarında `no music` kalır.
- **Ölçü başından kes:** Cue'ları rastgele saniyeden kesme; `birlestir` kuyrukları fade ile uzatır, ince ayar Fairlight'ta.
- **Ton kilidi:** Farklı tonlarda üretilmiş cue'ları arka arkaya koyma; tek film gibi duyulmaz.
- **Haklar:** Her üretimin yanına `<dosya>.wav.json` yazılır (model, prompt, seed, lisans). `birlestir` seçili cue'ları
  `rights.json → music`'e işler, `lisans` eksik kaydı uyarır.
