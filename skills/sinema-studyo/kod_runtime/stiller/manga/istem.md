# Manga / çizgi roman stil paketi

Bu paket sahneyi siyah-beyaz çizgi roman karesi gibi gösterir. Yalnız ışık ve biçim kuralları vardır.

## Uygulama
- `init` içinde, bütün nesneler sahneye eklendikten sonra `ctx.parca.stil.uygula('manga', {})` çağır.
- Bu çağrı standart malzemeleri üç basamaklı (gölge, yarı ton, ışık) toon malzemeye çevirir ve
  `ctx.post.kontur({ kalinlik_px: 1.5 })` ile mürekkep çizgisini açar. Konturu ayrıca kurma.
- Aynı çağrı gölge bölgesine ekran tonu (screentone) noktaları basar, hacimli nesnelere siluet mürekkebi
  (ters kabuk; yakında kalın, uzakta ince) ekler ve fona odak hız çizgileri koyar. Kapatmak için
  `{ ekran_tonu: false }`, `{ kabuk: false }`, `{ hiz_cizgisi: false }`. Düz zemin (`PlaneGeometry`) kabuk almaz.
- Kendi malzemeni yazacaksan `MeshStandardNodeMaterial` kullan; stil onu çevirir.

## Işık
- Tek güçlü anahtar ışık: `parca.isik.kur({ anahtar_derece: [40, 35], anahtar_guc: 1.2, dolgu_orani: 0.15 })`.
- Dolgu düşük kalsın; gölge bölgesi okunur ve geniş olsun. Arka ışık siluet kenarını ayırır.
- Işık rengi beyaz ya da kâğıt beyazı (`#f4f1ea`). Başka ışık rengi kullanma.

## Biçim
- Fon düz ve açık: `scene.background = new THREE.Color(0.93, 0.93, 0.92)` (kâğıt). Atmosfer kullanacaksan
  `sis` düşük yoğunlukta kalsın; parçacıklı atmosferler kontur gürültüsü yapar.
- Nesneler net hacimli olsun: küp, silindir, heykel, kedi silueti. İnce tel ve toz kontur kirliliği yapar.
- Malzeme renkleri nötr gri tonlarda kalsın (açık gri yüzey, koyu gri zemin). Değerler basamaklarla ayrışır.

## Kamera
- Eğilim: `sabit`, `push_in`, `dolly_in`, kısa `el_kamerasi`. 35 ile 50 mm arası.
- Hafif alt açı (yükselme -8 ile 4 derece) dramatik kare verir.
- Alan derinliği kapalı kalsın; bulanıklık mürekkep çizgisini yumuşatır.

## Hareket
- Hareket kısa ve vurgulu: `egri.cikis` ile hızlı başlayıp duran hareketler.
- Patlama ve toplanma (`donusum.patlama_toplanma`) iyi çalışır; nokta bulutu bu pakete uymaz.

## Yasak
- Nokta bulutu dönüşümü ve hologram stili.
- `ctx.post` dışında son işlem, piksel düzeyinde renk değişimi.
