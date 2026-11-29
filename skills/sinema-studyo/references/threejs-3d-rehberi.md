# FilmFactory 3B Sahne (`sahne3d`) — Three.js r186 & `img2obj` Rehberi

Bu rehber `cloudai-x/threejs-skills` (r186) ve `vinhhien112/img2obj` (`ObjectSculptSpec`) ilkelerinin FilmFactory `sahne3d` hattına uyarlanmış özetidir.

## 1. Hangi Varlık Nasıl Üretilir?
- **Mimari / Mekanik Prop (Saat Kulesi, Karantina Tabelası, Sokak Lambası, Kapı):**
  - `img2obj` 4-fazlı disiplin: `blockout` (ana hacim ve oranlar) → `form` (silme, kemer, direk, menteşe) → `lookdev` (PBR bump/roughness, emissive cam/tabela) → `interaction` (pivot/socket tabanlı rüzgar sallanması, dönen akrep/tekerlek).
  - `_kod_sahne3d.html` içinde `addProceduralProps()` sahne metninden otomatik hareketli proplar (`karantina_tabelasi` vb.) ekler.
- **Organik Karakter / Sürü / Araç Gövdesi:**
  - Yerel `Hunyuan3D-2.1-mlx` (`sinema.py gorsel glb`) ile 1:1 temiz stüdyo kaynağından hızlı `.glb` üretilir; dokusuz kil mesh'lere `_kod_sahne3d.html` içindeki `makeProceduralPBR(rol)` otomatik bump/roughness yüzeyi giydirir.
  - Yürüyen/koşan animasyonlu ve PBR dokulu karakterler için Mixamo / Meshy / Blender `.glb` yüklemesi (`3D .glb Yükle`) + `SkeletonUtils.clone` (`suru_sayisi: 1..24`) kullanılır.

## 2. Three.js r186 Sinematik Kalite Kuralları (`threejs-skills`)
- **Işık & Ortam:** `ACESFilmicToneMapping`, `PCFSoftShadowMap`, 3 noktalı ışık + `PMREMGenerator` prosedürel ortam yansıması (`scene.environment`).
- **Bellek & Dayanıklılık:** Her GLB ayrıştırması `try/catch` ile izole edilir; `GlbViewerModal` kapanırken `geometry`, `material` ve tüm PBR texture kanalları (`map`, `normalMap`, `roughnessMap`, `metalnessMap`, `emissiveMap`, `aoMap`) `dispose()` edilir.
- **Sıkıştırma:** 10 MB+ harici `.glb` dosyaları `gltf-transform` (Draco / WebP) ile küçültülerek `sahne3d` render hızı artırılabilir.
