#!/usr/bin/env python3
"""sinema-studyo: haklar ve lisans raporu -> 08_teslim/LICENSE_REPORT.md (Python 3 stdlib).

  lisans_raporu.py Filmler/<slug> [--gelir-usd 0]

shotlist.json (bolge, motorlar, h3_lisans_kabul), continuity.json (GLB uretim izi: Hunyuan3D bolge kisiti),
04_cekim/take-log.csv (kullanilan take'ler) ve
08_teslim/rights.json (muzik, kisi, marka, font, stok, ek modeller) dosyalarini okuyup teslimat
oncesi haklar kontrol raporunu yazar. Hukuki tavsiye degildir; baglayici olan lisans metinleridir.
"""
import argparse
import csv
import datetime
import json
import os
import sys
from pathlib import Path

# Haklar semasi `_ortak.HAKLAR_ALANLARI` icinde tanimli; burada yalniz rapor basliklari.
HAKLAR_BASLIKLARI = {
    "music": "Muzik", "people": "Gercek Kisiler / Seslendirme", "brands": "Marka / Logo",
    "fonts": "Fontlar", "stock": "Stok Medya (Poly Haven CC0 dahil)", "other_models": "Ek AI Modelleri",
}


def yapay_ses_uyarisi(film):
    """06_ses altinda VoxCPM2 ile uretilmis VO varsa tek ZORUNLU satir (Apache-2.0; yapay ses izleyiciye belirtilir)."""
    kok = film / "06_ses"
    dosyalar = []
    for yan in sorted(kok.rglob("*.wav.json")) if kok.exists() else []:
        try:
            meta = json.loads(yan.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if meta.get("saglayici") == "voxcpm2":
            dosyalar.append(str(yan.relative_to(film))[:-5])
    if not dosyalar:
        return []
    return [f"ZORUNLU: {len(dosyalar)} VO VoxCPM2 (Apache-2.0) ile yapay olarak uretildi ({', '.join(dosyalar[:3])}"
            f"{' ...' if len(dosyalar) > 3 else ''}); izleyiciye yapay zeka sesi oldugunu belirt."]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", help="film klasoru (Filmler/<slug>)")
    ap.add_argument("--gelir-usd", type=float, default=0.0, help="yillik ticari gelir tahmini (USD)")
    a = ap.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _lisans_hunyuan
    import _ortak
    film = _ortak.film_yolu(a.film)
    sl_yol = film / "03_previz" / "shotlist.json"
    if not sl_yol.exists():
        sys.exit(f"HATA: shotlist.json bulunamadi: {sl_yol}")
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))

    rights_yol = film.joinpath(*_ortak.HAKLAR_YOLU)
    rights = json.loads(rights_yol.read_text(encoding="utf-8")) if rights_yol.exists() else {}

    log_yol = film / "04_cekim" / "take-log.csv"
    secili_say = 0
    if log_yol.exists():
        with open(log_yol, newline="", encoding="utf-8") as f:
            secili_say = sum(1 for r in csv.DictReader(f) if r.get("karar", "").upper() == "SECILDI")

    bolgeler = _ortak.bolge_listesi(sl.get("territory"))
    motorlar = sorted({s.get("engine", _ortak.varsayilan_motor()) for s in sl.get("shots", [])})
    h3_var = "h3" in motorlar
    yasak = sorted(set(bolgeler) & _ortak.H3_YASAKLI_BOLGE)

    uyarilar = []
    if h3_var:
        if not bolgeler:
            uyarilar.append("KRITIK: Gosterim bolgesi (territory) bos. Belirsiz bolgede MiniMax H3 ciktisi yayinlanamaz.")
        elif yasak:
            uyarilar.append(f"KRITIK: MiniMax H3 Community License (V.4) kapsam disi bolge tespit edildi: {', '.join(yasak)}.")
        if sl.get("h3_lisans_kabul") is not True:
            uyarilar.append("KRITIK: h3_lisans_kabul true degil (kullanici lisansi kabul etmemis).")
        if a.gelir_usd > 20_000_000:
            uyarilar.append("KRITIK: Yillik gelir $20M uzerinde; MiniMax H3 (IV.1) icin onceden yazili izin gerekir.")
        uyarilar.append("ZORUNLU: Kamuya acik paylasimda gorunur yapay zeka etiketi (finish.py label) ve ticari urunde 'MiniMax H3' atifi (IV.2 / Annex A-12).")

    kayitli = {str(m.get("file")) for m in rights.get("music", [])}
    for yan in sorted((film / "06_ses").rglob("*.wav.json")) if (film / "06_ses").exists() else []:
        try:
            meta = json.loads(yan.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        dosya = str(yan.relative_to(film))[:-5]
        if "saglayici" in meta:
            continue
        if meta.get("ticari") is False:
            uyarilar.append(f"KRITIK: ticari olmayan modelle uretilmis ses: {dosya} ({meta.get('model')}).")
    uyarilar.extend(yapay_ses_uyarisi(film))
    hunyuan_glb = _lisans_hunyuan.glb_kayitlari(film, _ortak.json_oku(film / "continuity.json", {}) or {})
    hunyuan_uyari = _lisans_hunyuan.uyari(hunyuan_glb, bolgeler)
    if hunyuan_uyari:
        uyarilar.append(hunyuan_uyari)
    for p_ in rights.get("people", []):
        if str(p_.get("consent", "")).upper() in ("", "BELIRTILMEDI", "YOK", "HAYIR"):
            uyarilar.append(f"KRITIK: ses klonlama / kisi kullanimi icin yazili izin kaydi yok: {p_.get('file', p_.get('name', '?'))}.")
    for prof in sorted((Path(__file__).resolve().parent.parent / "engines").glob("*.json")):
        pj = json.loads(prof.read_text(encoding="utf-8"))
        if pj.get("name") in motorlar and pj.get("name") != "videoturko-h3":
            uyarilar.append(f"KONTROL: {pj['name']} motoru lisansi: {pj.get('license', {}).get('name', '?')} "
                            f"({pj.get('license', {}).get('commercial', 'ticari kullanim kosullarini kontrol et')}).")
    secili_cue = []
    cs_yol = film / "06_ses" / "cue_sheet.json"
    if cs_yol.exists():
        cs = json.loads(cs_yol.read_text(encoding="utf-8"))
        secili_cue = [c["secili"] for c in cs.get("cues", []) if c.get("secili")]
        for f in secili_cue:
            if f not in kayitli:
                uyarilar.append(f"EKSIK: secili cue rights.json -> music'te yok: {f} (besteci.py birlestir kaydeder).")

    for m in rights.get("music", []):
        if "musicgen" in str(m.get("source", "")).lower() or "cc-by-nc" in str(m.get("license", "")).lower():
            uyarilar.append(f"KRITIK: Ticari kullanim yasakli muzik tespit edildi: {m.get('title', '?')} ({m.get('license', '?')}).")

    satirlar = [
        f"# Lisans ve Haklar Raporu: {sl.get('film', film.name)}",
        "",
        f"> Olusturma: {datetime.date.today().isoformat()} · Bu dosya kontrol listesidir, hukuki tavsiye degildir.",
        "",
        "## 1. Ozet",
        f"- **Gosterim bolgesi:** {', '.join(bolgeler) if bolgeler else '(belirtilmedi)'}",
        f"- **Kullanilan motorlar:** {', '.join(motorlar) if motorlar else '(yok)'}",
        f"- **MiniMax H3 kullanimi:** {'EVET' if h3_var else 'HAYIR'} (kullanici kabul: {sl.get('h3_lisans_kabul')})",
        f"- **Hunyuan3D-2.1 GLB:** {'EVET (' + str(len(hunyuan_glb)) + ')' if hunyuan_glb else 'HAYIR'}",
        f"- **Take log SECILDI sayisi:** {secili_say}",
        f"- **Secili muzik cue sayisi:** {len(secili_cue)}",
        f"- **Beyan edilen yillik gelir (USD):** ${a.gelir_usd:,.0f}",
        "",
        "## 2. Uyarilar ve Zorunlu Adimlar",
    ]
    if uyarilar:
        satirlar += [f"- {u}" for u in uyarilar]
    else:
        satirlar.append("- Kritik lisans engeli gorulmedi.")

    satirlar += ["", "## 3. Haklar Envanteri (`08_teslim/rights.json`)"]
    for anahtar, baslik in [(k, HAKLAR_BASLIKLARI.get(k, k)) for k in _ortak.HAKLAR_ALANLARI]:
        liste = rights.get(anahtar) or []
        satirlar.append(f"### {baslik} ({len(liste)})")
        if not liste:
            satirlar.append("- (kayit yok)")
        else:
            for item in liste:
                satirlar.append("- " + ", ".join(f"{k}: {v}" for k, v in item.items()))
        satirlar.append("")

    hedef = film / "08_teslim" / "LICENSE_REPORT.md"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    print(f"Rapor yazildi: {hedef}")
    if any(u.startswith("KRITIK:") for u in uyarilar):
        print("SONUC: KRITIK UYARI VAR (raporu incele).", file=sys.stderr)
        sys.exit(2)
    print("SONUC: TEMIZ (zorunlu etiket/atif maddelerini kontrol et).")


if __name__ == "__main__":
    main()
