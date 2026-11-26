# Yapım ofisi: inceleme turu, gece kuyruğu, arşiv

## 1. İnceleme turu (`inceleme.py`)

Yönetmen notu dağınık gelir ("12. saniyede müzik erken", "o el bozuk"). Bu araç her notu zaman çizelgesine,
plana ve cue'ya bağlar ve departman iş listesine çevirir.

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py inceleme not $F --tc 00:00:12:05 --metin "müzik burada çok erken giriyor"
python3 $S/sinema.py inceleme ice-aktar $F ~/Desktop/markers.edl      # Resolve marker EDL veya 'tc,not' CSV
python3 $S/sinema.py inceleme liste $F                                # 05_kurgu/is_listesi.md
python3 $S/sinema.py inceleme kapat $F --id 3 --cozum "kesme 4 kare öne alındı"
python3 $S/sinema.py inceleme isaretci $F                             # açık notlar -> Resolve'a marker EDL
```

- **Resolve'dan:** zaman çizelgesinde marker koy (renk departmanı ayırabilir), Timeline > Export > Timeline Markers
  to EDL. Resolve zaman çizelgesi 01:00:00:00'dan başlıyorsa betik bir saati otomatik düşer.
- **Departman tahmini** anahtar kelimeyle yapılır (müzik, ses, renk, kurgu, altyazı, aksi hâlde görüntü);
  yanlışsa `--departman` ile düzelt.
- İş listesindeki öneriler doğrudan çalıştırılabilir komutlardır (yeniden çekim seed'leri, `besteci duzelt`
  aralığı, grade.json anahtarı, mix.json zamanı). Açık not varken aşama kapısını geçme.
- **Rough Cut -> Pickup geri besleme:** Kaba kurguda saptanan eksik coverage (insert, reaction, cutaway,
  alternate angle, wild line, ambience) eski take'in üstüne yazılmaz; kaynak shot, gerekçe, öncelik
  (`blocker`/`onemli`/`polish`), hedef handle ve durumla yeni pickup çekimi olarak izlenir. Hareket,
  dudak, fizik ve ses kusurları yalnız tek kareyle kapatılmaz, oynatılarak onaylanır.

## 4. Mekân keşfi, kaynak güvenilirliği ve kural yönetişimi

- **Mekân keşfi şablonu:** Fiziksel veya hibrit çekimlerde `templates/mekan-kesif.md` (senaryo mekânı,
  sahneler, iç/dış, elektrik/güç, ses ortamı/soundscape, güvenlik ve erişim) kullanılır.
- **Yumuşak uyarı vs sert engel:** Yaratıcı gramer ilkeleri (eksik coverage, durağan sahne, 180° aks
  kırılımı) **yumuşak uyarı** üretir; gerekçe kayda geçerse bilinçli olarak aşılabilir. Bölge lisansı
  (H3), kişi/ses rızası, telif ve GPU/maliyet bütçesi ise **sert engeldir**, atlanamaz.
- **Hızla eskiyen bilgi politikası:** Sağlayıcı model adları, fiyatlar, süre tavanları, API bayrakları ve
  platform teknik şartnameleri kalıcı kural yapılmaz; bu kayıtlar mutlaka `source_url`, `verified_date`
  ve `scope` (sürüm/kapsam) metaverisiyle tutulur. Doğrulama tarihi olmayan satır yalnızca keşif notudur.

## 2. Gece kuyruğu (`kuyruk.py`)

```bash
python3 $S/sinema.py kuyruk ekle --tahmin 57 -- cekim $F --katman kilit --secilenler
python3 $S/sinema.py kuyruk ekle --tahmin 94 -- kurgu $F --surum master --upscale-eksik
python3 $S/sinema.py kuyruk ekle --tahmin 12 -- besteci uret $F --cue 1M2 --aday 3
python3 $S/sinema.py kuyruk liste
python3 $S/sinema.py kuyruk calistir --bitis 08:00 --dry-run
python3 $S/sinema.py kuyruk calistir --bitis 08:00          # Mac açık ve prizde kalsın
python3 $S/sinema.py kuyruk rapor                           # sabah
```

- Tahminleri SKILL.md'deki ölçülmüş bütçeden al (ör. H3 kilit 56 kare ≈ 9,5 dk/seed). Bitiş saatine sığmayan iş
  atlanır ve raporda görünür; sabah tekrar sıraya konur.
- macOS'ta `caffeinate -i` uykuyu engeller (ekran kapanabilir, Mac uyumaz). Kapak kapalı çalışma için harici ekran
  ve güç gerekir. Bitince bildirim gelir.
- Durdurma: `touch ~/.config/sinema-studyo/DUR` (çalışan iş biter, sonraki başlamaz). Devam için dosyayı sil.
- Rapor, gerçek/tahmin oranını verir: SKILL.md'deki bütçe tablosunu buna göre güncelle.
- **Kural:** kuyruğa yalnız kullanıcının onayladığı işler girer. Kuyruk, onay kapılarını atlamanın yolu değildir.

## 3. Arşiv ve yeniden üretim (`arsiv.py`)

```bash
python3 $S/sinema.py arsiv paketle $F --medya secili --zip     # 09_arsiv/<slug>_<tarih>/ + .zip
python3 $S/sinema.py arsiv paketle $F --medya yok              # yalnız planlar, promptlar, seed'ler (küçük)
python3 $S/sinema.py arsiv dogrula Filmler/<slug>/09_arsiv/<slug>_<tarih>.zip
```

İçerik: bible, senaryo, continuity.json, shotlist, storyboard, keyframe'ler, prompt dosyaları, take-log, paftalar,
edit/cue/score/sound/mix/dublaj JSON'ları, ACE-Step yan kayıtları, qc.md'ler, maket MIDI'leri, LUT'lar, rights.json,
lisans raporu, altyazılar ve kullanılan motor profilleri. `manifest.json` sürümleri (paket, Python, ffmpeg,
MLX-Serve modelleri, VideoTurko git hash'i, H3 model dosyaları) ve her dosyanın sha256'sını tutar.
`YENIDEN_URET.md` her seçili take ve cue için tek satırlık yeniden üretim komutunu verir.

Teslimden sonra `--medya secili` arşivi harici diske al; `04_cekim/raw` ve aday take'ler silinebilir, çünkü
seçili her çıktı seed + prompt + model kaydıyla yeniden üretilebilir (aynı sürümlerle).
