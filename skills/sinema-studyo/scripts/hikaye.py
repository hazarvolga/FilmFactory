#!/usr/bin/env python3
"""sinema-studyo hikaye: anlatim -> sinopsis (-> senaryo) zinciri. Her halka bir oncekine bagli, yonetmen onaylar.

  hikaye.py sinopsis <film> [--yeniden] [--json]                 anlatimdan sinopsis taslagi (yerel model)
  hikaye.py kaydet <film> sinopsis (--dosya f | --metin "...") [--json]   elle duzenlenen metni taslak olarak kaydeder
  hikaye.py onayla <film> sinopsis --not "..." [--json]          yonetmen onayi (not zorunlu)
  hikaye.py durum <film> [--json]                                halkalarin durumu: yok | taslak | onayli | bayat

Dosyalar: 00_brief/anlatim.md (kaynak) -> 02_senaryo/sinopsis.md; durum ve ozetler 02_senaryo/hikaye.json.
Ust halka degisirse alttaki 'bayat' olur ve uzerine yazilmaz. Var olan sinopsis yalniz --yeniden ile ezilir
(eskisi sinopsis.md.bak olarak saklanir). Model kapaliysa hicbir dosyaya dokunulmaz.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _yorumcu  # noqa: E402

SISTEM = """Sen bir film yapimcisinin yazi asistanisin. Yonetmenin anlatimindan Turkce bir SINOPSIS yaz.
Kurallar: yalniz anlatimda olanlardan yaz; yeni olay, karakter, yer ya da son uydurma. Anlatim spoiler icermiyorsa sen de icermeyen bir ozet yaz.
Uc perdeli akis (kurulum, catisma, doruk) tek bir metinde, 150 ile 300 kelime, duz paragraflar, baslik ve madde isareti yok.
Anlatimdaki ozel adlari aynen koru. Filmde tanimli ogeler verilirse (karakter, mekan, nesne) adlarini degistirme ve
birbirine karistirma: ayri adlar ayri seylerdir (ornegin iki ayri gemi ayri gemidir). Markdown, baslik ve kalin yazi kullanma.
Sadece sinopsis metnini dondur."""
MAX_ANLATIM = 30000


def bilinenler(film):
    """continuity.json'daki adlandirilmis ogeler: modelin birbirine karistirmamasi icin kisa liste."""
    c = _ortak.json_oku(film / "continuity.json", {}) or {}
    etiket = {"characters": "Karakterler", "locations": "Mekanlar", "objects": "Nesneler"}
    satirlar = []
    for g, ad in etiket.items():
        parca = []
        for k, v in (c.get(g) or {}).items():
            tr = str((v or {}).get("tr") or "") if isinstance(v, dict) else ""
            baslik = tr.split(":")[0].strip() if ":" in tr[:40] else k.replace("_", " ")
            ayrinti = tr.split(":", 1)[1].strip() if ":" in tr[:40] else (tr or _ortak.sureklilik_tarifi(v))
            parca.append(f"{baslik} ({ayrinti[:70]})" if ayrinti else baslik)
        if parca:
            satirlar.append(f"{ad}: " + "; ".join(parca))
    return "\n".join(satirlar)


def temizle(metin):
    """Modelin istemeden ekledigi markdown'i ayiklar; yalniz isaretli (# ya da ** **) baslik satirini atar."""
    satirlar = metin.strip().splitlines()
    ilk = satirlar[0].strip() if satirlar else ""
    if len(satirlar) > 2 and (ilk.startswith("#") or (ilk.startswith("**") and ilk.endswith("**"))) and not satirlar[1].strip():
        satirlar = satirlar[2:]
    return "\n".join(s.lstrip("#").strip() if s.lstrip().startswith("#") else s for s in satirlar).replace("**", "").strip()


def ozet(metin):
    return hashlib.sha1(metin.strip().encode("utf-8")).hexdigest()[:12]


def yollar(film):
    return film / "00_brief" / "anlatim.md", film / "02_senaryo" / "sinopsis.md", film / "02_senaryo" / "hikaye.json"


def _oku(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def durum_hesapla(film):
    anlatim_p, sin_p, js_p = yollar(film)
    anlatim, sin = _oku(anlatim_p), _oku(sin_p)
    st = _ortak.json_oku(js_p, {}) or {}
    kayit = st.get("sinopsis") or {}
    if not sin.strip():
        d = "yok"
    elif kayit.get("ust_ozet") != ozet(anlatim):
        d = "bayat"
    elif kayit.get("metin_ozet") != ozet(sin):
        d = "taslak"  # elle ya da disaridan degisti: onay gecersiz
    else:
        d = kayit.get("durum", "taslak")
    return {"anlatim": {"var": bool(anlatim.strip()), "ozet": ozet(anlatim), "karakter": len(anlatim.strip())},
            "sinopsis": {"durum": d, "model": kayit.get("model", ""), "zaman": kayit.get("zaman", ""),
                         "onay": kayit.get("onay"), "karakter": len(sin.strip())}}


def _yaz_durum(film, sin_metin, durum, model="", onay=None, eski=None):
    anlatim_p, sin_p, js_p = yollar(film)
    st = _ortak.json_oku(js_p, {}) or {}
    kayit = {"durum": durum, "ust_ozet": ozet(_oku(anlatim_p)), "metin_ozet": ozet(sin_metin),
             "model": model or (eski or {}).get("model", ""), "zaman": dt.datetime.now().isoformat(timespec="seconds")}
    if onay:
        kayit["onay"] = onay
    _ortak.json_yaz(js_p, {**st, "sinopsis": kayit})


def _sinopsis_yaz(film, metin):
    _, sin_p, _ = yollar(film)
    sin_p.parent.mkdir(parents=True, exist_ok=True)
    if sin_p.exists():
        shutil.copy2(sin_p, sin_p.with_name(sin_p.name + ".bak"))
    tmp = sin_p.with_name(f".{sin_p.name}.tmp.{os.getpid()}")
    tmp.write_text(metin.strip() + "\n", encoding="utf-8")
    os.replace(tmp, sin_p)


def uret(anlatim, gonder=None, bilinen=""):
    """Anlatim -> sinopsis metni (yerel model). Hata: _ortak.hata (cikis kodu 3: model kapali)."""
    if not anlatim.strip():
        _ortak.hata("anlatim bos: once filmi anlatin (00_brief/anlatim.md)", 2)
    govde = {"model": _yorumcu._model(), "temperature": 0.3, "max_tokens": 900,
             "messages": [{"role": "system", "content": SISTEM},
                          {"role": "user", "content": anlatim.strip()[:MAX_ANLATIM]
                           + (f"\n\nFilmde tanimli ogeler (adlarini degistirme, birbirine karistirma):\n{bilinen}" if bilinen else "")}]}
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        metin = gonder(govde)["choices"][0]["message"]["content"]
    except (urllib.error.URLError, OSError):
        _ortak.hata("yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir); hicbir dosyaya dokunulmadi", 3)
    except (KeyError, IndexError, TypeError):
        _ortak.hata("dil modelinin yaniti okunamadi; tekrar deneyin", 4)
    if not str(metin).strip():
        _ortak.hata("dil modeli bos sinopsis dondurdu; tekrar deneyin", 4)
    return temizle(str(metin)), govde["model"]


def _cikti(a, veri, satir):
    print(json.dumps(veri, ensure_ascii=False) if a.json else satir)


def k_sinopsis(a, gonder=None):
    film = _ortak.film_yolu(a.film)
    anlatim_p, sin_p, _ = yollar(film)
    d = durum_hesapla(film)["sinopsis"]["durum"]
    if d != "yok" and not a.yeniden:
        _ortak.hata(f"sinopsis zaten var (durum: {d}); ezmek icin --yeniden (eskisi sinopsis.md.bak olur)", 2)
    metin, model = uret(_oku(anlatim_p), gonder, bilinenler(film))
    _sinopsis_yaz(film, metin)
    _yaz_durum(film, metin, "taslak", model)
    if gonder is None:
        _yorumcu.bosalt()
    _cikti(a, durum_hesapla(film), f"sinopsis taslagi yazildi: {sin_p} ({len(metin)} karakter, model {model})")


def k_kaydet(a):
    film = _ortak.film_yolu(a.film)
    metin = Path(a.dosya).read_text(encoding="utf-8") if a.dosya else (a.metin or "")
    if not metin.strip():
        _ortak.hata("kaydedilecek metin bos", 2)
    _sinopsis_yaz(film, metin)
    _yaz_durum(film, metin.strip(), "taslak", eski=(_ortak.json_oku(yollar(film)[2], {}) or {}).get("sinopsis"))
    _cikti(a, durum_hesapla(film), "sinopsis taslak olarak kaydedildi (onay icin: hikaye.py onayla)")


def k_onayla(a):
    film = _ortak.film_yolu(a.film)
    d = durum_hesapla(film)["sinopsis"]["durum"]
    if d == "yok":
        _ortak.hata("onaylanacak sinopsis yok", 2)
    if d == "bayat":
        _ortak.hata("sinopsis bayat: anlatim degisti; once sinopsisi yeniden yazin ya da kaydedin", 2)
    if not (a.not_ or "").strip():
        _ortak.hata("--not zorunlu: onay notunu kendi sozlerinizle yazin", 2)
    _, sin_p, js_p = yollar(film)
    eski = (_ortak.json_oku(js_p, {}) or {}).get("sinopsis")
    _yaz_durum(film, _oku(sin_p), "onayli", eski=eski,
               onay={"not": a.not_.strip(), "zaman": dt.datetime.now().isoformat(timespec="seconds")})
    _cikti(a, durum_hesapla(film), "sinopsis onaylandi")


def k_durum(a):
    film = _ortak.film_yolu(a.film)
    s = durum_hesapla(film)
    _cikti(a, s, f"anlatim: {'var' if s['anlatim']['var'] else 'yok'} | sinopsis: {s['sinopsis']['durum']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("sinopsis"); p.add_argument("film"); p.add_argument("--yeniden", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("kaydet"); p.add_argument("film"); p.add_argument("halka", choices=["sinopsis"])
    p.add_argument("--dosya"); p.add_argument("--metin"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("onayla"); p.add_argument("film"); p.add_argument("halka", choices=["sinopsis"])
    p.add_argument("--not", dest="not_", default=""); p.add_argument("--json", action="store_true")
    p = alt.add_parser("durum"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    {"sinopsis": k_sinopsis, "kaydet": k_kaydet, "onayla": k_onayla, "durum": k_durum}[a.komut](a)


if __name__ == "__main__":
    main()
