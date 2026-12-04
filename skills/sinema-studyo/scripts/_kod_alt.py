"""`sinema.py kod <alt komut>` dagitimi (Code ile Uret).

  sinema.py kod katalog [--json]
  sinema.py kod tarif <film> --plan ID [--tarif-json J | --goster] [--mod sablon|serbest] [--set ID] [--stil ID] [--json]
  sinema.py kod set <film> --set ID [--set-json J | --goster] [--json]
  sinema.py kod denetle <film> --plan ID [--dinamik] [--json]
  sinema.py kod sahne-uret <film> --plan ID [--stil ID] [--tur 1..3] [--duzeltme METIN] [--kayitli-yanit DIZIN]
                           [--dry-run] [--json]
  sinema.py kod sablona-don <film> --plan ID [--json]
  sinema.py kod yonlendir <film> [--plan ID] [--json]
  sinema.py kod bake <film> --plan ID [--json]

Eski `sinema.py kod <film> ...` cagrisi kod.py'de aynen kalir. Ajan onay yazmaz; bu komutlar
yalniz plan alanlarini, set dosyasini ve denetim kaydini yazar.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import re
import shutil
import subprocess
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
SONRAKI_FAZ: tuple[str, ...] = ()
BAKE_MAKS_BAYT = 64 * 1024 * 1024
BAKE_ZAMAN_ASIMI_SN = 600
BAKE_EXPORT_RE = re.compile(r"\bexport\s+(?:async\s+)?function\s+bake\s*\(|\bexport\s+const\s+bake\s*=")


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
    if not _kod_tarif.SET_ID_RE.fullmatch(a.set_id):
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
    kaynak = modul.read_bytes()
    statik = _kod_denetim.statik_denetle(kaynak.decode("utf-8"), mod="serbest")
    # M3: ozet denetimin basinda okunan baytlardan; denetim surerken modul degisirse yeni icerik muhurlenmez.
    rapor: dict[str, Any] = {"plan": plan, "statik": statik, "dinamik": None, "uyarilar": [],
                             "zaman": _kod_denetim.zaman_damgasi(), "modul_sha256": hashlib.sha256(kaynak).hexdigest()}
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
    return {**rapor, **_kod_denetim.denetim_muhru(film, plan, rapor["modul_sha256"], rapor["zaman"])}


def denetim_kaydet(film: Path, plan: str, rapor: dict[str, Any], modul: Path) -> None:
    """Raporu denetim/<plan>.json'a, ozeti serbest/<plan>.json'a yazar. Yalniz 'gecti' gecerli sayilir."""
    _kod_denetim.denetim_yaz(film, plan, rapor)
    onceki = koken_oku(film, plan).get("denetim") or {}
    modul_sha = rapor.get("modul_sha256") or _kod_denetim.dosya_sha256(modul)
    if rapor["durum"] != "gecti" and rapor["statik"]["ok"] and rapor["dinamik"] is None \
            and onceki.get("durum") == "gecti" and onceki.get("modul_sha256") == modul_sha:
        return
    if rapor["durum"] == "gecti":
        ozet = {k: rapor[k] for k in ("durum", "modul_sha256", "runtime_surum", "bake_sha256", "zaman")}
    else:
        ozet = {"durum": rapor["durum"], "modul_sha256": modul_sha, "zaman": rapor["zaman"]}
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


def _tur_sayisi(deger: str) -> int:
    import _kod_onarim
    try:
        n = int(deger)
    except ValueError as e:
        raise argparse.ArgumentTypeError("tur sayısı tam sayı olmalı") from e
    if not 1 <= n <= _kod_onarim.MAX_TUR:
        raise argparse.ArgumentTypeError(f"tur sayısı 1 ile {_kod_onarim.MAX_TUR} arasında olmalı")
    return n


def _uretim_uyarilari(film: Path, shot: dict[str, Any], hazir: bool) -> list[str]:
    import _kod_elestirmen
    uyarilar = []
    if not hazir:
        uyarilar.append("Kod modeli MLX-Serve'de hazır görünmüyor; önce modeli yükleyin.")
    if not (_kod_runtime.runtime_kok() / "denetim" / "statik.mjs").is_file() or not shutil.which("node"):
        uyarilar.append("Statik denetleyici çalıştırılamıyor (node ya da kod_runtime eksik); sahne denetimden geçemez.")
    if _kod_denetim._capture_yolu() is None:
        uyarilar.append("cinecode capture.mjs bulunamadı; dinamik denetim yapılamaz.")
    if _kod_elestirmen.hedef_keyframe(film, shot) is None:
        uyarilar.append("Planın seçili keyframe'i yok; eleştirmen yalnız görsel değerlendirmeyle çalışır.")
    uyarilar.append("Kod modeli ve görsel model belleği kullanır; H3 çekimiyle aynı anda başlatmayın.")
    return uyarilar


def k_sahne_uret(argv: list[str]) -> int:
    import _kod_onarim
    import _kod_serbest
    ap = argparse.ArgumentParser(prog="sinema.py kod sahne-uret", description="Serbest sahne modülü üret ve denetle")
    ap.add_argument("film")
    hedef = ap.add_mutually_exclusive_group(required=True)
    hedef.add_argument("--plan")
    hedef.add_argument("--set", dest="set_id")
    ap.add_argument("--stil", default=None)
    ap.add_argument("--tur", type=_tur_sayisi, default=_kod_onarim.MAX_TUR)
    ap.add_argument("--duzeltme", default=None)
    ap.add_argument("--kayitli-yanit", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    if a.set_id is not None:
        raise AltKomutHatasi("Set modülü üretimi henüz yok; sahneyi plan için üretin.")
    film = _ortak.film_yolu(a.film)
    sl = shotlist_oku(film)
    shot = plan_bul(sl, a.plan)
    if a.stil is not None:
        _stil_dogrula(a.stil, _katalog())
    if a.duzeltme is not None and len(a.duzeltme.encode("utf-8")) > JSON_MAKS_BAYT:
        raise AltKomutHatasi(f"Düzeltme metni en fazla {JSON_MAKS_BAYT} bayt olabilir.")
    kayitli = Path(a.kayitli_yanit).expanduser() if a.kayitli_yanit else None
    if kayitli is not None and not kayitli.is_dir():
        raise AltKomutHatasi(f"Kayıtlı yanıt klasörü yok: {kayitli}")
    model = _kod_serbest._kod_modeli(None)
    stil = a.stil or shot.get("kod_stil")
    if a.dry_run:
        hazir = True if kayitli else _kod_onarim.model_hazir(model)
        veri = {"durum": "dry-run", "plan": a.plan, "model": model, "model_hazir": hazir, "stil": stil,
                "tur": a.tur, "tahmin_dk": _kod_onarim.tahmin_dk(a.tur),
                "uyarilar": _uretim_uyarilari(film, shot, hazir)}
        _yaz(veri, a.as_json, f"{a.plan}: en fazla {a.tur} tur, yaklaşık {veri['tahmin_dk']} dk ({model})")
        return 0
    w, h, fps = plan_boyutu(sl)
    gonder = _kod_serbest.kayitli_gonder(kayitli) if kayitli else None
    sonuc = _kod_onarim.dongu(film, shot, max_tur=a.tur, stil=stil, duzeltme=a.duzeltme, gonder=gonder,
                              width=w, height=h, fps=fps)
    if sonuc.durum == "gecti":
        plan_guncelle(film, a.plan, {"kod_mod": "serbest", **({"kod_stil": stil} if stil else {})})
    veri = {"plan": a.plan, "model": model, "stil": stil, **_kod_onarim.sonuc_dict(sonuc, film)}
    _yaz(veri, a.as_json, f"{a.plan}: {sonuc.durum} ({len(sonuc.turlar)} tur)")
    return 0 if sonuc.durum == "gecti" else 1


def _arsiv_klasoru(film: Path, plan: str) -> Path:
    damga = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    taban = _kod_denetim.koken_yolu(film, plan).parent / "arsiv"
    aday = taban / f"{plan}_{damga}"
    n = 2
    while aday.exists():
        aday = taban / f"{plan}_{damga}_{n}"
        n += 1
    return aday


def k_sablona_don(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod sablona-don", description="Serbest sahneyi arşivle, şablona dön")
    ap.add_argument("film")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    plan_bul(shotlist_oku(film), a.plan)
    koken = _kod_denetim.koken_yolu(film, a.plan)
    kd = koken.parent.parent
    adaylar = [koken.with_suffix(".mjs"), koken.parent / f"{a.plan}.taslak.mjs"]
    if koken.is_file():
        adaylar += [kd / f"{a.plan}.html", kd / "denetim" / f"{a.plan}.json", koken]
    adaylar.append(_kod_denetim.bake_yolu(film, a.plan))  # M4: bake de arsive (silinmez)
    tasinacak = [p for p in adaylar if p.is_file()]
    tasinan = []
    if tasinacak:
        arsiv = _arsiv_klasoru(film, a.plan)
        arsiv.mkdir(parents=True)
        for p in tasinacak:
            hedef = arsiv / p.name if p.parent.name != "denetim" else arsiv / f"denetim_{p.name}"
            shutil.move(str(p), str(hedef))
            tasinan.append(str(hedef.relative_to(film)))
    plan_guncelle(film, a.plan, {"kod_mod": "sablon"})
    _yaz({"durum": "sablona_dondu", "plan": a.plan, "tasinan": tasinan}, a.as_json,
         f"{a.plan}: şablona dönüldü, {len(tasinan)} dosya arşivlendi.")
    return 0


def k_yonlendir(argv: list[str]) -> int:
    import _kod_yonlendirici
    ap = argparse.ArgumentParser(prog="sinema.py kod yonlendir", description="Plan için motor katmanı önerisi")
    ap.add_argument("film")
    ap.add_argument("--plan", default=None)
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    sl = shotlist_oku(film)
    shots = [plan_bul(sl, a.plan)] if a.plan else [s for s in sl.get("shots") or [] if isinstance(s, dict)]
    cont_yol = film / _ortak.CONTINUITY_DOSYA
    try:
        cont = json.loads(cont_yol.read_text(encoding="utf-8")) if cont_yol.is_file() else {}
    except ValueError:
        cont = {}
    try:
        katalog = _kod_tarif.katalog_yukle(_kod_runtime.runtime_kok())
        uyarilar: list[str] = []
    except (FileNotFoundError, ValueError) as e:
        katalog, uyarilar = {}, [f"Parça kataloğu okunamadı, 3B şablon önerilmez: {e}"]
    planlar = [_kod_yonlendirici.yonlendir(s, cont, katalog) for s in shots]
    metin = "\n".join(f"- {p['shot_id']}: {p['katman']} ({p['gerekce']})" for p in planlar)
    _yaz({"durum": "tamam", "planlar": planlar, "uyarilar": uyarilar}, a.as_json, metin or "Plan yok.")
    return 0


def _bake_calistir(film: Path, shot: dict[str, Any], modul: Path) -> bytes:
    """Host'u `?bake=1` kipinde tek kare calistirir; captureFrame(0) bake verisini data URL olarak dondurur
    ve capture.mjs onu ham bayt olarak 000000.png'ye yazar (1B host sozlesmesi)."""
    import kod
    node, cap = kod.node_bul(), _kod_denetim._capture_yolu()
    if not node or not cap:
        raise AltKomutHatasi("Bake için node ve cinecode capture.mjs gerekir.")
    w, h, fps = plan_boyutu(shotlist_oku(film))
    with tempfile.TemporaryDirectory(prefix="ff-bake-") as tmp:
        html = Path(tmp) / f"{shot['id']}.html"
        html.write_text(_kod_runtime.serbest_html(shot, film, modul, w, h, fps), encoding="utf-8")
        cikti = Path(tmp) / "bake"
        komut = [node, str(cap), "--url", str(html), "--params", _kod_runtime.BAKE_PARAMETRE, "--frames", "0", "--out", str(cikti),
                 "--format", "png", "--fresh"]
        if _kod_runtime.CHROME_EK_BAYRAK:
            komut += ["--flags", _kod_runtime.CHROME_EK_BAYRAK]
        try:
            r = subprocess.run(komut, capture_output=True, text=True, timeout=BAKE_ZAMAN_ASIMI_SN)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ValueError(f"Bake çalışmadı: {type(e).__name__}") from e
        veri_yol = cikti / "000000.png"
        if r.returncode != 0 or not veri_yol.is_file():
            raise ValueError("Bake çalışmadı: " + ((r.stderr or r.stdout or "")[-300:]).strip())
        return veri_yol.read_bytes()


def k_bake(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="sinema.py kod bake", description="Ağır simülasyonu önceden hesapla")
    ap.add_argument("film")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    shot = plan_bul(shotlist_oku(film), a.plan)
    modul = _kod_denetim.koken_yolu(film, a.plan).with_suffix(".mjs")
    if not modul.is_file():
        raise AltKomutHatasi(f"Serbest sahne modülü yok: {modul.relative_to(film)}")
    ham = modul.read_bytes()
    kaynak = ham.decode("utf-8")
    if not BAKE_EXPORT_RE.search(kaynak):
        _yaz({"durum": "atlandi", "plan": a.plan, "mesaj": "Modülde bake işlevi yok."}, a.as_json,
             f"{a.plan}: bake işlevi yok, atlandı.")
        return 0
    statik = _kod_denetim.statik_denetle(kaynak, mod="serbest")
    if not statik["ok"]:
        _yaz({"durum": "kaldi", "plan": a.plan, "statik": statik}, a.as_json, f"{a.plan}: statik denetim geçmedi.")
        return 1
    try:
        veri = _bake_calistir(film, shot, modul)
    except ValueError as e:
        _yaz({"durum": "hata", "plan": a.plan, "mesaj": str(e)}, a.as_json, f"{a.plan}: {e}")
        return 1
    if not veri or len(veri) % 4 or len(veri) > BAKE_MAKS_BAYT:
        _yaz({"durum": "hata", "plan": a.plan, "mesaj": f"Bake verisi geçersiz ({len(veri)} bayt)."}, a.as_json,
             f"{a.plan}: bake verisi geçersiz.")
        return 1
    yol = _kod_denetim.bake_yolu(film, a.plan)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(veri)
    ozet = _kod_denetim.dosya_sha256(yol)
    koken_yaz(film, a.plan, {"bake_sha256": ozet, "bake_modul_sha256": hashlib.sha256(ham).hexdigest()})
    _yaz({"durum": "tamam", "plan": a.plan, "bake": str(yol.relative_to(film)), "bayt": len(veri),
          "bake_sha256": ozet, "uyarilar": ["Bake değişti; render öncesi sahneyi yeniden denetleyin."]},
         a.as_json, f"{a.plan}: bake yazıldı ({len(veri)} bayt); yeniden denetleyin.")
    return 0


KOMUTLAR: dict[str, Callable[[list[str]], int]] = {
    "katalog": k_katalog, "tarif": k_tarif, "set": k_set, "denetle": k_denetle,
    "sahne-uret": k_sahne_uret, "sablona-don": k_sablona_don, "yonlendir": k_yonlendir,
    "bake": k_bake,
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
