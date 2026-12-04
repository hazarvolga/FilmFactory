"""`sinema.py kod <alt komut>` dagitimi (Code ile Uret).

  sinema.py kod katalog [--json]
  sinema.py kod tarif <film> --plan ID [--tarif-json J | --goster] [--mod sablon|serbest] [--set ID] [--stil ID] [--json]
  sinema.py kod set <film> --set ID [--set-json J | --goster] [--json]
  sinema.py kod denetle <film> --plan ID [--dinamik] [--json]

Eski `sinema.py kod <film> ...` cagrisi kod.py'de aynen kalir. Ajan onay yazmaz; bu komutlar
yalniz plan alanlarini, set dosyasini ve denetim kaydini yazar.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _kod_denetim
import _kod_runtime
import _kod_tarif
import _ortak

JSON_MAKS_BAYT = 16384
KOD_MODLARI = ("sablon", "serbest")
SONRAKI_FAZ = ("yonlendir", "sahne-uret", "sablona-don", "bake")


class AltKomutHatasi(ValueError):
    """Kullaniciya gosterilecek Turkce hata (cikis 2)."""


def _yaz(veri: dict[str, Any], as_json: bool, metin: str) -> None:
    if as_json:
        print(json.dumps(veri, ensure_ascii=False, indent=2))
    else:
        print(metin)


def _hata(mesaj: str, as_json: bool, **ek: Any) -> int:
    if as_json:
        print(json.dumps({"durum": "hata", "mesaj": mesaj, **ek}, ensure_ascii=False, indent=2))
    else:
        print(f"HATA: {mesaj}", file=sys.stderr)
    return 2


def _json_coz(metin: str, ad: str) -> dict[str, Any]:
    if len(metin.encode("utf-8")) > JSON_MAKS_BAYT:
        raise AltKomutHatasi(f"{ad} en fazla {JSON_MAKS_BAYT} bayt olabilir.")
    try:
        veri = json.loads(metin)
    except ValueError as e:
        raise AltKomutHatasi(f"{ad} geçerli JSON değil: {e.msg}") from e
    if not isinstance(veri, dict):
        raise AltKomutHatasi(f"{ad} bir nesne olmalı.")
    return veri


def shotlist_oku(film: Path) -> dict[str, Any]:
    yol = Path(film) / "03_previz" / "shotlist.json"
    if not yol.is_file():
        raise AltKomutHatasi(f"shotlist.json bulunamadı: {yol}")
    return json.loads(yol.read_text(encoding="utf-8"))


def plan_bul(sl: dict[str, Any], plan: str) -> dict[str, Any]:
    for s in sl.get("shots") or []:
        if isinstance(s, dict) and s.get("id") == plan:
            return s
    raise AltKomutHatasi(f"shotlist.json'da plan yok: {plan}")


def plan_guncelle(film: Path, plan: str, alanlar: dict[str, Any]) -> dict[str, Any]:
    """Plani yeni nesneyle degistirip shotlist'i atomik yazar; guncel plani dondurur."""
    sl = shotlist_oku(film)
    plan_bul(sl, plan)
    yeni = [({**s, **copy.deepcopy(alanlar)} if isinstance(s, dict) and s.get("id") == plan else s)
            for s in sl.get("shots") or []]
    _ortak.json_yaz(Path(film) / "03_previz" / "shotlist.json", {**sl, "shots": yeni})
    return plan_bul({"shots": yeni}, plan)


def plan_boyutu(sl: dict[str, Any]) -> tuple[int, int, int]:
    import kod
    oran = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip()
    w, h = kod.boyut_coz(kod.ORAN_BOYUT.get(oran, "1920x1080"))
    fps = sl.get("fps") if isinstance(sl.get("fps"), int) and sl.get("fps") > 0 else 24
    return w, h, fps


def _katalog() -> dict[str, Any]:
    try:
        return _kod_tarif.katalog_yukle(_kod_runtime.runtime_kok())
    except (FileNotFoundError, ValueError) as e:
        raise AltKomutHatasi(str(e)) from e


def _stiller(katalog: dict[str, Any]) -> list[dict[str, str]]:
    sonuc = []
    for sid, bilgi in (katalog.get("stil") or {}).items():
        ad = bilgi.get("ad_tr") if isinstance(bilgi, dict) else None
        paket = _kod_runtime.runtime_kok() / "stiller" / sid / "paket.json"
        if paket.is_file():
            try:
                ad = json.loads(paket.read_text(encoding="utf-8")).get("ad_tr") or ad
            except (OSError, ValueError):
                pass
        sonuc.append({"id": sid, "ad_tr": str(ad or sid)})
    return sonuc


def k_katalog(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod katalog", description="Parça kataloğu ve stil paketleri")
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    katalog = _katalog()
    veri = {"katalog": katalog, "stiller": _stiller(katalog), "rendererler": list(_kod_runtime.RENDERER_SECENEKLERI),
            "renderer_varsayilan": _kod_runtime.RENDERER_VARSAYILAN}
    ozet = ", ".join(f"{g}: {len(katalog.get(g) or {})}" for g in ("atmosfer", "donusum", "kamera", "ozne", "stil"))
    _yaz(veri, a.as_json, f"Katalog ({ozet}); varsayılan renderer {_kod_runtime.RENDERER_VARSAYILAN}")
    return 0


def _stil_dogrula(stil: str | None, katalog: dict[str, Any]) -> None:
    if stil is not None and stil not in (katalog.get("stil") or {}):
        raise AltKomutHatasi(f"Bilinmeyen stil: {stil}. Seçenekler: {', '.join(katalog.get('stil') or {})}.")


def k_tarif(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod tarif", description="Plan sahne tarifini yaz ya da göster")
    ap.add_argument("film")
    ap.add_argument("--plan", required=True)
    grup = ap.add_mutually_exclusive_group()
    grup.add_argument("--tarif-json")
    grup.add_argument("--goster", action="store_true")
    ap.add_argument("--mod", choices=KOD_MODLARI, default=None)
    ap.add_argument("--set", dest="set_id", default=None)
    ap.add_argument("--stil", default=None)
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    katalog = _katalog()
    shot = plan_bul(shotlist_oku(film), a.plan)
    if a.goster:
        try:
            tarif = _kod_tarif.birlesik_tarif(shot, film, katalog)
            hatalar: list[str] = []
        except ValueError as e:
            tarif, hatalar = None, [str(e)]
        veri = {"durum": "goster", "plan": a.plan, "kod_tarif": shot.get("kod_tarif"), "tarif": tarif,
                "hatalar": hatalar, "kod_mod": shot.get("kod_mod", "sablon"), "kod_set": shot.get("kod_set"),
                "kod_stil": shot.get("kod_stil")}
        _yaz(veri, a.as_json, json.dumps(tarif or shot.get("kod_tarif"), ensure_ascii=False, indent=2))
        return 0
    alanlar: dict[str, Any] = {"kod_sablon": "tarif", "kod_mod": a.mod or shot.get("kod_mod") or "sablon"}
    if a.tarif_json is not None:
        ham = _json_coz(a.tarif_json, "Tarif")
        _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
        if hatalar:
            _yaz({"durum": "gecersiz", "plan": a.plan, "hatalar": hatalar}, a.as_json, "\n".join(hatalar))
            return 2
        alanlar["kod_tarif"] = ham
    if a.set_id is not None:
        if _kod_tarif.set_oku(film, a.set_id) is None:
            raise AltKomutHatasi(f"Set bulunamadı: {a.set_id}")
        alanlar["kod_set"] = a.set_id
    if a.stil is not None:
        _stil_dogrula(a.stil, katalog)
        alanlar["kod_stil"] = a.stil
    try:
        tarif = _kod_tarif.birlesik_tarif({**shot, **alanlar}, film, katalog)
    except ValueError as e:
        _yaz({"durum": "gecersiz", "plan": a.plan, "hatalar": [str(e)]}, a.as_json, str(e))
        return 2
    plan_guncelle(film, a.plan, alanlar)
    _yaz({"durum": "yazildi", "plan": a.plan, "alanlar": alanlar, "tarif": tarif}, a.as_json,
         f"{a.plan}: tarif yazıldı (mod {alanlar['kod_mod']}).")
    return 0


def k_set(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod set", description="Sekans setini yaz ya da göster")
    ap.add_argument("film")
    ap.add_argument("--set", dest="set_id", required=True)
    grup = ap.add_mutually_exclusive_group()
    grup.add_argument("--set-json")
    grup.add_argument("--goster", action="store_true")
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    if not _kod_tarif.SET_ID_RE.match(a.set_id):
        raise AltKomutHatasi(f"Geçersiz set kimliği: {a.set_id!r}")
    if a.set_json is None:
        veri = _kod_tarif.set_oku(film, a.set_id)
        if veri is None:
            raise AltKomutHatasi(f"Set bulunamadı: {a.set_id}")
        _yaz({"durum": "goster", "set": veri}, a.as_json, json.dumps(veri, ensure_ascii=False, indent=2))
        return 0
    ham = _json_coz(a.set_json, "Set")
    if ham.get("set_id", a.set_id) != a.set_id:
        raise AltKomutHatasi(f"Set kimliği uyuşmuyor: {ham.get('set_id')!r} ve {a.set_id!r}.")
    veri, hatalar = _kod_tarif.set_dogrula({**ham, "set_id": a.set_id}, _katalog())
    if hatalar:
        _yaz({"durum": "gecersiz", "set_id": a.set_id, "hatalar": hatalar}, a.as_json, "\n".join(hatalar))
        return 2
    yol = _kod_tarif.set_yaz(film, veri)
    _yaz({"durum": "yazildi", "set": veri, "yol": str(yol.relative_to(film))}, a.as_json, f"Set yazıldı: {yol}")
    return 0


def koken_oku(film: Path, plan: str) -> dict[str, Any]:
    yol = _kod_denetim.koken_yolu(film, plan)
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def koken_yaz(film: Path, plan: str, guncelleme: dict[str, Any]) -> dict[str, Any]:
    taban = {"surum": 1, "model": None, "istem_sha256": None, "stil": None, "seed": None, "turlar": [],
             "denetim": None}
    veri = {**taban, **koken_oku(film, plan), **guncelleme}
    _ortak.json_yaz(_kod_denetim.koken_yolu(film, plan), veri)
    return veri


def serbest_denetle(film: Path, shot: dict[str, Any], modul: Path, dinamik: bool,
                    dinamik_fn: Callable[..., dict[str, Any]] | None = None) -> dict[str, Any]:
    """Statik (+ dinamik) denetim; gecerse capture HTML'ini yazar. Donus: rapor (durum gecti|kaldi)."""
    plan = shot["id"]
    statik = _kod_denetim.statik_denetle(modul.read_text(encoding="utf-8"), mod="serbest")
    rapor: dict[str, Any] = {"plan": plan, "statik": statik, "dinamik": None, "uyarilar": [],
                             "zaman": _kod_denetim.zaman_damgasi()}
    if not statik["ok"]:
        return {**rapor, "durum": "kaldi"}
    if not dinamik:
        return {**rapor, "durum": "kaldi", "uyarilar": ["Dinamik denetim yapılmadı; render için gerekli."]}
    w, h, fps = plan_boyutu(shotlist_oku(film))
    html = _kod_runtime.serbest_html(shot, film, modul, w, h, fps)
    frames = max(1, round(max(0.5, float(shot.get("duration_s") or 4.0)) * fps))
    with tempfile.TemporaryDirectory(prefix="ff-denetim-") as tmp:
        tmp_html = Path(tmp) / f"{plan}.html"
        tmp_html.write_text(html, encoding="utf-8")
        din = (dinamik_fn or _kod_denetim.dinamik_denetle)(tmp_html, Path(tmp) / "kare", frames)
        uyarilar = _kod_denetim.look0_dinamik_uyari([Path(k) for k in din.get("kareler") or []]) if din["ok"] else []
    rapor = {**rapor, "dinamik": din, "uyarilar": uyarilar}
    if not din["ok"]:
        return {**rapor, "durum": "kaldi"}
    html_yol = Path(film) / "03_previz" / "kod" / f"{plan}.html"
    html_yol.parent.mkdir(parents=True, exist_ok=True)
    html_yol.write_text(html, encoding="utf-8")
    return {**rapor, "durum": "gecti", "html_sha256": _kod_denetim.dosya_sha256(html_yol),
            "modul_sha256": _kod_denetim.dosya_sha256(modul)}


def denetim_kaydet(film: Path, plan: str, rapor: dict[str, Any], modul: Path) -> None:
    """Raporu denetim/<plan>.json'a, ozeti serbest/<plan>.json'a yazar. Yalniz 'gecti' gecerli sayilir."""
    _kod_denetim.denetim_yaz(film, plan, rapor)
    onceki = koken_oku(film, plan).get("denetim") or {}
    modul_sha = _kod_denetim.dosya_sha256(modul)
    if rapor["durum"] != "gecti" and rapor["statik"]["ok"] and rapor["dinamik"] is None \
            and onceki.get("durum") == "gecti" and onceki.get("modul_sha256") == modul_sha:
        return
    ozet = {"durum": rapor["durum"], "html_sha256": rapor.get("html_sha256"), "modul_sha256": modul_sha,
            "zaman": rapor["zaman"]}
    koken_yaz(film, plan, {"denetim": ozet})


def k_denetle(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod denetle", description="Serbest sahne modülünü denetle")
    ap.add_argument("film")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--dinamik", action="store_true")
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    shot = plan_bul(shotlist_oku(film), a.plan)
    modul = _kod_denetim.koken_yolu(film, a.plan).with_suffix(".mjs")
    if not modul.is_file():
        raise AltKomutHatasi(f"Serbest sahne modülü yok: {modul.relative_to(film)}")
    rapor = serbest_denetle(film, shot, modul, a.dinamik)
    denetim_kaydet(film, a.plan, rapor, modul)
    ihlal_sayisi = len(rapor["statik"]["ihlaller"]) + len((rapor["dinamik"] or {}).get("ihlaller") or [])
    _yaz(rapor, a.as_json, f"{a.plan}: denetim {rapor['durum']} ({ihlal_sayisi} ihlal)")
    return 0 if rapor["durum"] == "gecti" else 1


KOMUTLAR: dict[str, Callable[[list[str]], int]] = {
    "katalog": k_katalog, "tarif": k_tarif, "set": k_set, "denetle": k_denetle,
}


def calistir(argv: list[str]) -> int:
    """argv[0] alt komut adidir. Bilinen hatalar Turkce mesaj ve cikis 2 ile doner."""
    komut, geri = argv[0], list(argv[1:])
    as_json = "--json" in geri
    if komut in SONRAKI_FAZ and komut not in KOMUTLAR:
        return _hata(f"'{komut}' alt komutu henüz yok.", as_json)
    try:
        return KOMUTLAR[komut](geri)
    except AltKomutHatasi as e:
        return _hata(str(e), as_json)
    except ValueError as e:
        return _hata(str(e), as_json)
