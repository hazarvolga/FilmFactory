# Blender departmanı: 3B set, plan sahnesi, ışık, kamera ve mekân referansı

Blender bu stüdyoda **referans ortamı** kurar: mekânın sabit geometrisi, kameranın yeri ve hareketi, ışığın yönü ve
kontrastı. Fotogerçekçi görüntüyü Blender vermez; FLUX boyar, H3 hareketlendirir. Blender çıktısı yönetmen bilerek
"3B stilize plan" seçmedikçe final take sayılmaz.

Tüm komutlar `python3 "$S/sinema.py" blender <alt-komut> ...` (`scripts/blender_kopru.py`). Blender
`/Applications/Blender*.app` altında ya da `BLENDER_PATH` ile bulunur; önce `blender durum` çalıştır.

## 1. Komutlar

| Komut | Ne yapar | Çıktı | GPU / onay |
|---|---|---|---|
| `blender durum [--json]` | Blender'ı bulur, sürümü söyler | — | yok |
| `blender kaynak polyhaven [<film>] --tur hdri\|texture\|model --ara "<sorgu>"` | Poly Haven CC0 arama; `--indir <id> --cozunurluk 2k` ile indirir | `01_bible/referans/polyhaven/<tur>/<id>/`, `08_teslim/rights.json → stock` (CC0 1.0) | ağ; indirmeden önce sor |
| `blender set-kur <film> --mekan <location_id>` | **Katman 1 · Master Set**: mekân arketipi, temel geometri, referans noktaları, HDRI, motive temel ışıklar | `01_bible/referans/mekan/<location_id>.blend` | hafif (headless); **var olan master'ın üstüne yazar**, bkz. §7 |
| `blender floorplan <film> --sahne sc01 [--blend]` | Üstten sahne planı: set sınırı, nesneler, kamera konumları ve FOV konileri, 180° aksı | `03_previz/floorplans/<sahne>_floorplan.svg` (`--blend`: ortografik `.blend/.png`) | yok (SVG) |
| `blender sahne-kur <film> --plan <shot_id>` / `--tumu` | **Katman 2 · Plan sahnesi**: master set'i miras alır; kamera animasyonu, lens, insan siluetleri, prop `.glb`'leri | `03_previz/blender/<shot_id>.blend` | hafif; master yoksa önce onu kurar; var olan `.blend`'e dokunmaz |
| `blender kareler <film> --shot <id> [--seed 42]` | Plan sahnesinden ilk + son kareyi EEVEE ile çizer, FLUX ile fotogerçekçi boyar, `shotlist.json`'a bağlar | `03_previz/keyframes/<id>__b3d_ilk__s<seed>.png`, `__b3d_son__` | **FLUX (GPU)**: önce sor |
| `blender cekim <film> --shot <id> [--motor eevee\|cycles] [--kare N] --onay` | Planın tamamını Blender'da render eder, mp4'e paketler | `04_cekim/blender/<id>/frames/`, `04_cekim/takes/`, `take-log.csv → katman=blender` | **ağır**: `--onay` olmadan yalnız süre tahmini verir |
| `blender ac <film> --grup nesne\|karakter\|mekan --ad <id>` | Kartın `.glb`'sini Blender arayüzünde açar (`--arka`: içe al + dışa aktar + kapat) | düzenleme sonrası `_blender_cikis/<ad>.glb` | yok |
| `blender glb-al <film> --grup ... --ad <id>` | Blender çıkışını doğrulayıp karta kilitler, eskisini `.bak` yapar, önizlemeyi yeniler | kartın `.glb`'si, `continuity.json → kaynak_glb: blender` | hafif; kilit yönetmen kararıdır |
| `blender donanim <film> --ad <id>` | Gemi gövdesini korur, direk/seren/yelken/halatı prosedürel yeniden kurar | `_blender_cikis/<ad>.glb` + 3 önizleme | hafif; kartı değiştirmez |
| `blender prop-kur <film> --ad <id> [--tip ...] [--yukseklik-m ...]` | Dönel simetrik prop'lar (kum saati, sürahi, şişe, namlu, sütun, fener) için Blender'da parametrik `.glb` kurar (adlı parçalar, metre, `z=0`, PBR cam/metal) | `_blender_cikis/<ad>.glb` + 3 önizleme | hafif (~3 sn); kartı değiştirmez (kilit: `glb-al`) |

GUI karşılıkları (`gui/backend/routes/blender.py`): mekân kartında **Blender set** (`.../locations/<id>/blender-set`),
planda **Blender sahne** (`.../shots/<id>/blender-scene`), **Blender kareler** (`.../blender-keyframes`), sahnede
**floorplan**, Çekim'de **Blender çekim** (`dry-run` → `start`), Poly Haven arama ve içe aktarma. GUI aynı modülleri
çağırır; ajanla aynı kurallar geçerlidir.

## 2. İki katman ve sahiplik

| | Katman 1 · Master Set | Katman 2 · Plan sahnesi |
|---|---|---|
| Dosya | `01_bible/referans/mekan/<location_id>.blend` | `03_previz/blender/<shot_id>.blend` |
| Sahibi | Mekân kilidi (Aşama 2, `continuity.json → locations`) | Plan (Aşama 4, `shotlist.json`) |
| İçerik | Zemin, hacimler, `spatial_layouts` referans noktaları, HDRI/dünya, motive temel ışık | Master'ın kopyası + kamera, lens, siluetler, prop'lar |
| Kural | Onaylandıktan sonra plan işi için değiştirilmez | Elle düzeltilebilir; tekrar `sahne-kur` el işini korur |

Plan sahnesinde mekân yanlışsa düzeltme master'da yapılır ve yönetmene sorularak etkilenen planlar yeniden kurulur. Tek
plan için master'ı değiştirme: o planın `.blend`'inde düzelt.

Mekân arketipi `continuity.json` mekân kimliği ve tarifinden otomatik seçilir: `acik_deniz`, `liman_rihtim`,
`dar_sokak`, `kapali_oda`, `genis_arazi`. Yanlış arketip seçilmişse tarifi netleştir; kodu tahminle zorlama.

## 3. Kamera: plan alanlarından Blender'a

`sahne-kur` kamerayı `shotlist.json`'daki `size`, `angle`, `move` alanlarından ve `look_dna.json → dp_lens_kilidi`
kilidinden kurar (1..56 kare, 24 fps; plan süresi uzunsa kare sayısı planınkidir).

- **Lens:** `dp_lens_kilidi.odak_araligi_mm` listesinden seçilir; geniş plan kısa uca, yakın plan uzun uca gider.
  Liste boşsa 24/35/50/85 mm. Lensi plan plan elle yazma, kilidi güncelle.
- **Mesafe (size):** EWS ~18, WS ~12, FS ~8,5, MLS ~7, MS ~5,2 birim; daha yakın planlar daha kısa.
- **Yükseklik (angle):** bird/top/overhead ~58°, high ~26°, göz hizası ~5°, low ~−10°, worm/ground ~−18°.
- **Hareket (move):** yalnız şu kökler tanınır: `static-shot`, `crane-up`, `crane-down`, `dolly-in`, `dolly-out`,
  `push-in`, `pull-out`, `arc-left`, `arc-right` (`orbit` → `arc-right`, `track` → `dolly-in`). **Tanınmayan hareket
  sessizce `static-shot` olur.** Bu yüzden `move` alanını `kamera ara` ile `references/kamera-hareketleri.json`'daki
  adla yaz; katalogda olup Blender'ın tanımadığı bir hareket (pan, tilt, handheld ...) seçildiyse yönetmene söyle,
  sahneyi Blender'da elle animasyonla ya da plan Blender dışı kalsın.
- **Süreklilik:** `--tumu` ardışık planları zincirler: her plan bir öncekinin **son pozundan** başlar (lens, mesafe,
  eksen, yükseklik, hedef), kesmede kadraj atlamaz. Tek plan yeniden kurulursa sonraki planları da yeniden kurmayı öner.
- Kamera haritası brief ve Look Bible'daki kamera kişiliğinden gelir; tekdüze `slow push-in` yığını yasak
  (`ogrenilenler.md` §46). Planda tek kamera hareketi (gramer kuralı) Blender'da da geçerlidir.
- Kamera yerleşimini yönetmene göstermek için `floorplan` en ucuz kanıttır: aks çizgisi ve FOV konileri tek SVG'de.

## 4. Işık: motive, tek kaynak mantığı, renk yok

- Master set ışıkları arketip + `look_dna.json → isik_profili` (`ana_yon`, `kontrast_duzeyi`, `sicaklik_tanim`,
  `golge_sertligi`, `pratik_kaynaklar`) + gece/gündüz ipucundan kurulur. Gece işareti (`time_of_day`, plan, Look DNA)
  aydınlık stüdyo profiline üstün gelir.
- Işık profili "aydınlık/high-key stüdyo" ise HDRI yerine nötr gri stüdyo zemini ve üç geniş ışık kullanılır.
- HDRI yalnız filmin yerel Poly Haven klasöründen seçilir (iç mekân/gece uyumlu). İndirilen her HDRI `rights.json`'a
  CC0 olarak yazılır; başka kaynaktan HDRI/doku eklenirse lisansını `rights.json`'a elle işle, yoksa kullanma.
- Blender ışığı bir **yön ve kontrast referansıdır**: ana kaynağın tarafı, gölge yönü, pratik kaynakların yeri. Renk
  yorumu verilmez: sahneler `view_transform=Standard`, `look=None` (`LOOK=0`) kaydedilir; renk ayrı katmanda (`07_renk/grade.json`).
- Işığı değiştirmek için önce `isik_profili`ni/`time_of_day`'i güncelle, sonra master'ı yeniden kur (onayla). Tek planlık
  ışık farkı o planın `.blend`'inde yapılır.

## 5. Mekân referansı ve keyframe hattı (standart yol: Yöntem B)

`ogrenilenler.md` §42'de ölçüldü ve kalıcı çalışma biçimidir:

1. `sahne-kur` → plan `.blend` (gerekirse Blender'da elle düzelt).
2. `blender kareler <film> --shot <id>` → ilk ve son kare çizilir, FLUX ile boyanır. İlk kare planın `start_state`,
   son kare `end_prompt` ile boyanır (§45).
3. Kareleri Read ile aç, göz denetimi yap (anatomi, mimari ölçek, ufuk çizgisi iki karede aynı mı, §44), keyframe
   kapısını `onay ver --kapi keyframe ...` ile kaydet.
4. Çekim: H3 `--init-img` + `--end-img` (FLF2V). [ölçüldü, 640×384, 56 kare] blockout ~5 sn + boyama + H3 ≈ **~2 dk**.

Kurallar:
- Blockout'u **H3 `--ref-video` / Ref2VA ile kullanma**: H3 kutuyu korunacak nesne sanar (karton kutu gemi) ve 9,4 kat
  yavaştır (~20 dk). `ref_video`/`ref_image` yalnız zaten fotogerçekçi referans içindir.
- Boyamaya `--ref` olarak yalnız `01_bible/referans/` altındaki **karakter ve nesne** kartları gider. Başka planların
  tam sahne keyframe'leri ve 2B mekân plakaları otomatik dışlanır (§43); bunu elle delme.
- Blockout'taki insanlar en az baş + omuz/pelerin + iki kol + adım atan iki bacak silueti taşır; düz silindir yasak (§45).
- Hareket ve derinliği birebir taşımak gerekiyorsa renkli kutu değil **derinlik videosu** + `--control-video` destekli
  motor (Wan 2.2 VACE / ComfyUI) gerekir; H3 bunu yapmaz.

2B mekân plakası (`gorsel mekan`) ile 3B master set birbirinin yerine geçmez: plaka görünüşü (doku, malzeme, atmosfer),
set geometriyi ve kamerayı kilitler. İkisi de Aşama 2'de onaylanır.

## 6. Modeller ve karakterler (`.glb`)

- Prop/karakter/mekân modelleri kartlara `.glb` olarak bağlanır; plan sahnesi bunları yerleştirir. `.glb` yoksa yer
  tutucu küp çizilir: bunu yönetmene "model eksik" diye söyle, keyframe'e boyatma.
- Elle düzeltme: `blender ac` → Blender'da düzenle → glTF 2.0 olarak `_blender_cikis/<ad>.glb` → `blender glb-al`.
  Kilitleme yönetmenin kararıdır; eski dosya `.bak` olarak kalır.
- Animasyonlu GLB dışa aktarırken tek klip için `export_anim_scene_split_object=False` (§39).

## 7. Onay ve güvenlik kuralları

- `blender cekim` ağır GPU işidir: önce `--onay`suz çalıştırıp süre tahminini göster, yönetmen onaylarsa `--onay` ile çalıştır.
  Cycles'ı yalnız gerekçeyle öner ([ölçüldü] 2 kare, 32 örnek, 320×180 ≈ 165 sn; EEVEE birkaç saniye).
- `blender kareler` FLUX çağırır: çalışma kuralı 1 gereği önce sor.
- **`set-kur` var olan master set'in üstüne koruma olmadan yazar.** Master daha önce kurulup onaylandıysa yeniden kurmadan
  önce yönetmene sor ve dosyayı `<location_id>.<tarih>.bak.blend` olarak kopyala.
- `sahne-kur` var olan plan `.blend`'ine dokunmaz. `--uzerine-yaz` elle yapılmış düzeltmeleri siler; yalnız yönetmen
  açıkça isterse kullan.
- Blender çıktısını storyboard onayı yerine sayma; Blender sahnesi de storyboard tahtasından ve plan niyetinden sonra gelir.
- Poly Haven dışı varlık, lisansı `rights.json`'a yazılmadan sahneye girmez.

## 8. Aşamalara yerleşim

| Aşama | Blender işi |
|---|---|
| 2 · Görünüm | Mekân kilidiyle birlikte `kaynak polyhaven` (HDRI) ve `set-kur` → Master Set onayı |
| 3 · Senaryo | Gerekirse `floorplan` ile blokaj ve aks |
| 4 · Previz | `sahne-kur --tumu`, `floorplan`, `kareler` → keyframe kapısı → storyboard tahtası |
| 5 · Çekim | Boyanmış ilk/son kare ile H3 FLF2V; `blender cekim` yalnız animatic/blockout önizleme ya da stilize 3B plan |

## 9. Blender paketi: QA, atmosfer, hava, turntable

EL4CTEO/blender-skills deposundan seçili 8 betik `vendor/blender-skills/` altında birebir durur (commit `71f20f2`,
MIT, sha256 `UPSTREAM.md`'de, yerel yama yok). Upstream CLI'ı ve `--save` hiç kullanılmaz: tek giriş
`scripts/_blender_paket_ic.py` dağıtıcısıdır (job.json sürüm 1, izin listesi `_blender_paket_kurallar.IZINLI`).
Blender 5.2+ gerekir (`blender durum` → `surum_uygun`); `--sadece-plan` sürüm kapısından muaftır.

| Komut | Ne yapar | Çıktı | Ağırlık |
|---|---|---|---|
| `blender qa <film> (--plan ID \| --mekan ID \| --grup G --ad ID) [--profil render\|game\|print] [--gorsel] [--audit]` | qa_check (+ scene_audit salt okuma, + Workbench temas levhası) | `03_previz/blender/qa/<ad>.qa.json` (+ `<ad>_review_solid.png`); `.blend` kaydı yok | hafif; `--gorsel` GPU kilidi |
| `blender atmosfer <film> (--plan ID \| --mekan ID) --zaman Z [--bulut 0..1] [--gorus-m N] [--yon D]` | scene_mood: gökyüzü, güneş/ay, sis | `03_previz/blender/<shot>.atmosfer.blend` ya da `01_bible/referans/mekan/<id>.atmosfer.blend` | hafif |
| `blender hava <film> --plan ID --tur yagmur\|kar\|toz\|kul\|kor [--siddet] [--islaklik] [--birikinti] [--kar-kati] [--simsek N] [--max-parcacik N]` | precipitation (+ surface_weather, + lightning) | `03_previz/blender/<shot>.hava.blend` (girdi: atmosfer varsa o) | hafif (render ayrı, `cekim` akışıyla) |
| `blender hava ... --kaldir` | surface_weather yüzey katmanını geri alır | `<shot>.hava.blend` → `<shot>.havasiz.blend` | hafif |
| `blender turntable <film> --grup karakter\|nesne --ad ID [--motor workbench\|eevee] [--boyut WxH] [--fon] --onay` | stüdyo 3 nokta ışık, dönen platform, 4 kare | `_blender_cikis/turntable/<ad>.turntable.blend` + `<ad>/on,uc_ceyrek,profil,arka.png` (0/45/90/180 derece) | ağır GPU: `--onay` olmadan yalnız süre tahmini |

- **Kaynak hiç ezilmez:** çıktı her zaman girdiden farklı yoldur; çıktı varsa `--uzerine-yaz` gerekir ve önce
  `<ad>.bak.blend` alınır (turntable türetilmiş çıktı olduğundan `.bak` alıp yeniler). Tüm yollar film klasörü içinde.
- **LOOK=0 kilidi:** scene_mood her zaman `keep_view=True, grade=False, use_exposure=False, mood="none"` ile çağrılır;
  dışarıdan bu anahtarlar verilemez. Dağıtıcı işten önce sahneyi Standard / look None / exposure 0 / gamma 1 yapar,
  her adımdan sonra denetler (compositing değişmemiş, `ENV_Grade*` düğüm yok). İhlalde kayıt yapılmaz, iş hata verir.
- **Renk önerisi (grade.json):** atmosferin renk niyeti render'a basılmaz; `07_renk/grade.json` `scenes["<no>"].extra`
  önerisi olarak yalnız üçü birden doğruysa yazılır: hedef plan ve shotlist'te sahne numarası var; grade.json yok ya da
  `kaynak: otomatik`; o sahne boş. Yönetmen kararı ve dolu sahne asla ezilmez, `default`/`shots` değişmez.
  Öneri her durumda `07_renk/atmosfer_onerileri.json`'a ve komut çıktısının `renk_onerisi` alanına düşer.
  `--renk-yazma` grade.json yazımını kapatır. noon için öneri yoktur.
- **GUI:** `POST shots/{id}/blender-qa|blender-atmosfer|blender-hava` (`dry_run` plan, değilse iş) ve
  `POST cast/(characters|objects)/{ad}/blender-turntable` (dry-run + `confirm_token`, MLX boşaltma, RAM ön kontrolü).
  Mekân atmosferi bu sürümde yalnız CLI.
- **Kapsam dışı:** terrain, scatter, kit_check, sim_setup, garment, groom, shapekeys, rigify/bind/rig_check,
  stress_poses, render_batch, bake_maps, export_asset, batch_process, run_in_blender.
