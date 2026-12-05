#!/usr/bin/env python3
"""Kunye (roller, isimler, AI arac beyani) tek kaynagi: 08_teslim/kunye.json.

- 08_teslim/kunye.txt bu kayittan turetilir (afis kunye blogu onu okur); elle duzenlenmez.
- Jenerik metni (`finish.py credits --film`) bu kayittan uretilir; son satir AI etiketidir ve silinemez.
- kunye.json yoksa eski kunye.txt okunur (goc); hic kayit yoksa bos iskelet doner.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

KUNYE_JSON = (_ortak.TESLIM_DIZINI, "kunye.json")
KUNYE_TXT = (_ortak.TESLIM_DIZINI, "kunye.txt")
AI_ETIKETI = "Bu filmde yapay zekâ araçları kullanılmıştır · AI-generated content"
AI_BASLIK = "YAPAY ZEKÂ ARAÇLARI"
MAX_METIN = 200
MAX_SATIR = 200
_YER_TUTUCU = re.compile(r"\[[^\]]*\]|\{\{[^}]*\}\}")


def tr_buyuk(metin):
    """Turkce buyuk harf: i -> İ, ı -> I (str.upper yerel ayari bilmez)."""
    return str(metin).replace("i", "İ").replace("ı", "I").upper()


def _metin(deger, alan):
    if deger is None:
        return ""
    if not isinstance(deger, str):
        raise ValueError(f"{alan} metin olmali")
    deger = deger.strip()
    if len(deger) > MAX_METIN:
        raise ValueError(f"{alan} en fazla {MAX_METIN} karakter olabilir")
    return deger


def _liste(deger, alan):
    if deger is None:
        return []
    if not isinstance(deger, list) or len(deger) > MAX_SATIR:
        raise ValueError(f"{alan} en fazla {MAX_SATIR} ogeli liste olmali")
    return deger


def _rol(ham, i):
    if not isinstance(ham, dict):
        raise ValueError(f"roller[{i}] nesne olmali")
    rol = _metin(ham.get("rol"), f"roller[{i}].rol")
    if not rol:
        raise ValueError(f"roller[{i}].rol bos olamaz")
    isimler = ham.get("isimler", [])
    if not isinstance(isimler, list):
        raise ValueError(f"roller[{i}].isimler liste olmali")
    return {"rol": rol, "isimler": [x for x in (_metin(n, f"roller[{i}].isimler") for n in isimler) if x]}


def _arac(ham, i):
    if not isinstance(ham, dict):
        raise ValueError(f"ai_araclari[{i}] nesne olmali")
    arac = _metin(ham.get("arac"), f"ai_araclari[{i}].arac")
    if not arac:
        raise ValueError(f"ai_araclari[{i}].arac bos olamaz")
    return {"arac": arac, "kullanim": _metin(ham.get("kullanim"), f"ai_araclari[{i}].kullanim")}


class KunyeBozuk(ValueError):
    """Diskteki kunye.json okunamiyor ya da gecersiz (AI etiketi degistirilmis vb.); Turkce neden tasir."""


def _json_kaydi(js):
    """Diskteki kunye.json'u okur ve dogrular; bozuksa KunyeBozuk (sys.exit yok: GUI rotalari 409 doner)."""
    cozum = "Kunye ekranindan yeniden kaydedin ya da dosyayi duzeltin."
    try:
        ham = json.loads(js.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise KunyeBozuk(f"08_teslim/kunye.json okunamadi ({e}). {cozum}") from e
    try:
        return dogrula(ham)
    except ValueError as e:
        raise KunyeBozuk(f"08_teslim/kunye.json gecersiz: {e}. {cozum}") from e


def dogrula(veri):
    """Gelen kunyeyi temizler; hatada ValueError (Turkce neden). AI etiketi sunucu sabitidir: farkli gelirse reddedilir."""
    if not isinstance(veri, dict):
        raise ValueError("kunye nesne olmali")
    etiket = veri.get("ai_etiketi")
    if etiket not in (None, AI_ETIKETI):
        raise ValueError("AI etiketi satiri degistirilemez ve silinemez")
    return {
        "baslik": _metin(veri.get("baslik"), "baslik"),
        "roller": [_rol(r, i) for i, r in enumerate(_liste(veri.get("roller"), "roller"))],
        "ai_araclari": [_arac(a, i) for i, a in enumerate(_liste(veri.get("ai_araclari"), "ai_araclari"))],
        "ai_etiketi": AI_ETIKETI,
    }


def eksikler(veri):
    """Ismi girilmemis roller (jenerik/afis oncesi uyari)."""
    return [r["rol"] for r in veri.get("roller") or [] if not r.get("isimler")]


def kunye_txt(veri):
    """Afis kunye blogu bicimi: ilk satir baslik, sonra 'ROL Isim, Isim'. Ismi olmayan rol [İSİM] yer tutucusuyla kalir."""
    satirlar = [veri.get("baslik") or "{{BASLIK}}"]
    for r in veri.get("roller") or []:
        satirlar.append(f"{tr_buyuk(r['rol'])} {', '.join(r['isimler']) if r['isimler'] else '[İSİM]'}")
    return "\n".join(satirlar) + "\n"


def jenerik_metni(veri):
    """Kayan jenerik metni: baslik, rol bloklari, AI arac beyani, en sonda zorunlu AI etiketi."""
    satirlar = [tr_buyuk(veri["baslik"])] if veri.get("baslik") else []
    for r in veri.get("roller") or []:
        if r.get("isimler"):
            satirlar += ["", tr_buyuk(r["rol"]), *r["isimler"]]
    araclar = veri.get("ai_araclari") or []
    if araclar:
        satirlar += ["", AI_BASLIK, *(f"{a['arac']}: {a['kullanim']}" if a.get("kullanim") else a["arac"] for a in araclar)]
    satirlar += ["", AI_ETIKETI]
    return "\n".join(satirlar).lstrip("\n")


def yaz(film, veri):
    """Dogrulanmis kunyeyi kunye.json'a yazar ve kunye.txt'yi ondan yeniden uretir. Yazilan kaydi doner."""
    temiz = dogrula(veri)
    film = Path(film)
    _ortak.json_yaz(film.joinpath(*KUNYE_JSON), temiz)
    txt = film.joinpath(*KUNYE_TXT)
    with _ortak.dosya_kilidi(txt):
        tmp = txt.with_name(txt.name + ".tmp")
        tmp.write_text(kunye_txt(temiz), encoding="utf-8")
        os.replace(tmp, txt)
    return temiz


def _txt_satir(satir):
    """'GÖRÜNTÜ YÖNETMENİ Ali Veli' -> (rol, [isim]). Rol: bastaki buyuk harfli kelimeler; yer tutucudan sonrasi okunmaz."""
    kelimeler = _YER_TUTUCU.split(satir)[0].split()
    i = 0
    while i < len(kelimeler) and (kelimeler[i].isupper() or kelimeler[i] == "&"):
        i += 1
    isim = " ".join(kelimeler[i:])
    return " ".join(kelimeler[:i]), [isim] if isim else []


def _txt_den(metin):
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    if not satirlar:
        return {"baslik": "", "roller": [], "ai_araclari": [], "ai_etiketi": AI_ETIKETI}
    baslik = "" if _YER_TUTUCU.fullmatch(satirlar[0]) else satirlar[0]
    roller = []
    for s in satirlar[1:]:
        rol, isimler = _txt_satir(s)
        if rol:
            roller.append({"rol": rol, "isimler": isimler})
    return {"baslik": baslik, "roller": roller, "ai_araclari": [], "ai_etiketi": AI_ETIKETI}


def oku(film):
    """kunye.json (tek kaynak) -> yoksa eski kunye.txt'den goc -> yoksa bos iskelet. `kaynak` alani nereden okundugunu soyler."""
    film = Path(film)
    js = film.joinpath(*KUNYE_JSON)
    if js.is_file():
        return {**_json_kaydi(js), "kaynak": "kunye.json"}
    txt = film.joinpath(*KUNYE_TXT)
    if txt.is_file():
        return {**_txt_den(txt.read_text(encoding="utf-8")), "kaynak": "kunye.txt"}
    return {"baslik": "", "roller": [], "ai_araclari": [], "ai_etiketi": AI_ETIKETI, "kaynak": None}
