# Hologram nokta bulutu stil paketi

Özne, karanlık bir odada yansıtılmış ışıyan noktalardan oluşur. Yalnız ışık ve biçim kuralları vardır.

## Uygulama
- Önce özneyi kur, sonra nokta bulutunu, en son stili:
  ```js
  const ozne = await parca.ozne.kur({ tur: 'prosedurel', ad: 'kedi_siluet', olcek: 1, konum: [0, 0, 0] });
  const bulut = parca.donusum.kur('nokta_bulutu', ozne.nesne, { baslangic_s: 0, bitis_s: 1.5, renk: [0.12, 0.62, 0.95], boyut: 0.0045 });
  const stil = parca.stil.uygula('hologram', { ozne, donusum: bulut });
  ```
- `renderAt(t)` içinde `bulut.guncelle(t)` ve `stil.guncelle(t)` çağır (zemin tarama halkası).
- `donusum.nokta_bulutu` zorunludur; stil onsuz hata verir.

## Işık
- Noktalar kendi ışığını verir; ek anahtar ışık gerekmez. Neon ışıma rengi `#39e6ff`, ikinci ton `#8fd8ff`.
- Stil fonu neredeyse siyah yapar, neon ızgara zemin ve projektör halkası ekler, bloom'u güçlü açar
  (`esik 0.3, guc 0.85`). Bloom'u ayrıca kurma.
- Atmosfer kullanma ya da yalnız `uzay` kullan; parlak gök hologramı söndürür.

## Biçim
- Nokta sayısı 15 000 ile 40 000 arası. Nokta boyu küçük kalsın (0.003 ile 0.006, özne boyuna oranlı).
- Belirme `baslangic_s` ile `bitis_s` arasında aşağıdan yukarı olur (`yon: "yukari"`).
- Hacimli, okunur siluetler seç: `kedi_siluet`, `heykel`, ya da kayıtlı bir GLB.
- Kaide ve ek nesneler stil tarafından gizlenir.

## Kamera
- Eğilim: yavaş `orbit`, `push_in`, `dolly_in`, `crane`. 35 ile 50 mm arası.
- Hafif üst açı (yükselme 8 ile 20 derece) zemin ızgarasını gösterir.
- Alan derinliği kapalı kalsın; nokta keskinliği önemlidir.

## Yasak
- Manga stili ile birlikte kullanma.
- `ctx.post` dışında son işlem, piksel düzeyinde renk değişimi.
