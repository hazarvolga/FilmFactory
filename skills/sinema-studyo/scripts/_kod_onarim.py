"""Code ile Uret serbest sahne onarim dongusu: istem, modul, statik, host HTML, dinamik, elestirmen.

Her tur basarisizsa ihlal ve elestiri notlari bir sonraki isteme doner (en fazla MAX_TUR).
Basarida `serbest/<plan>.mjs`, `<plan>.html` (capture kipi) ve `serbest/<plan>.json` (S6) yazilir.
Tukenirse yalniz `serbest/<plan>.taslak.mjs` yazilir; var olan gecerli sahneye dokunulmaz.
Gercek model yalniz `gonder=None` iken cagrilir ve dongu bitince bellekten bosaltilir.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import _kod_denetim
import _kod_elestirmen
import _kod_runtime
import _kod_serbest
import _ortak

MAX_TUR = 3
TUR_DURUMLARI = ("statik_kaldi", "dinamik_kaldi", "elestiri_duzelt", "gecti")
DONGU_DURUMLARI = ("gecti", "basarisiz")
TAHMIN_DK_TUR = 2.0


@dataclass(frozen=True)
class TurSonucu:
    tur: int
    durum: str
    ihlaller: tuple[dict, ...]
    elestiri: dict | None


@dataclass(frozen=True)
class DonguSonucu:
    durum: str
    turlar: tuple[TurSonucu, ...]
    modul_yol: Path | None
    html_yol: Path | None


def model_hazir(model: str) -> bool:
    """MLX-Serve kod modelini listeliyor mu (salt okunur, 5 sn zaman asimi)?"""
    import _modeller
    sunucu, _ = _modeller.fetch_server_models()
    return any(m.get("id") == model for m in sunucu)


def _tur_dict(t: TurSonucu) -> dict[str, Any]:
    return {**asdict(t), "ihlaller": list(t.ihlaller)}


def _kod_dir(film: Path) -> Path:
    return Path(film) / "03_previz" / "kod"


def _aday_denetle(film: Path, shot: dict[str, Any], modul: str, tmp: Path, ayar: dict[str, Any],
                  tur: int) -> tuple[TurSonucu, list[str]]:
    """Tek adayi statik, dinamik ve elestirmenden gecirir."""
    statik = ayar["statik"](modul, mod="serbest")
    if not statik["ok"]:
        return TurSonucu(tur, "statik_kaldi", tuple(statik["ihlaller"]), None), []
    modul_yol = tmp / f"{shot['id']}.mjs"
    modul_yol.write_text(modul, encoding="utf-8")
    html_yol = tmp / f"{shot['id']}.html"
    try:
        html_yol.write_text(_kod_runtime.serbest_html(shot, film, modul_yol, ayar["width"], ayar["height"],
                                                      ayar["fps"]), encoding="utf-8")
    except ValueError as e:
        return TurSonucu(tur, "statik_kaldi", ({"kural": "boyut", "mesaj": str(e)},), None), []
    sure = max(0.5, float(shot.get("duration_s") or 4.0))
    din = ayar["dinamik"](html_yol, tmp / f"kare{tur}", max(1, round(sure * ayar["fps"])))
    if not din["ok"]:
        return TurSonucu(tur, "dinamik_kaldi", tuple(din["ihlaller"]), None), []
    kareler = [Path(k) for k in din.get("kareler") or []]
    elestiri = _kod_elestirmen.elestir(kareler, film, shot, ayar["stil"], gonder=ayar["vlm_gonder"])
    uyarilar = list(elestiri.get("uyarilar") or []) + _kod_denetim.look0_dinamik_uyari(kareler)
    durum = "gecti" if elestiri["gecti"] else "elestiri_duzelt"
    return TurSonucu(tur, durum, (), elestiri), uyarilar


def _basari_yaz(film: Path, shot: dict[str, Any], modul: str, koken: dict[str, Any],
                ayar: dict[str, Any]) -> tuple[Path, Path]:
    plan = shot["id"]
    kd = _kod_dir(film)
    modul_yol = kd / "serbest" / f"{plan}.mjs"
    modul_yol.parent.mkdir(parents=True, exist_ok=True)
    modul_yol.write_text(modul, encoding="utf-8")
    html_yol = kd / f"{plan}.html"
    html_yol.write_text(_kod_runtime.serbest_html(shot, film, modul_yol, ayar["width"], ayar["height"], ayar["fps"]),
                        encoding="utf-8")
    denetim = {"durum": "gecti", "html_sha256": _kod_denetim.dosya_sha256(html_yol),
               "modul_sha256": _kod_denetim.dosya_sha256(modul_yol), "zaman": _kod_denetim.zaman_damgasi(),
               "bake_sha256": _kod_denetim.bake_ozeti(film, plan)}
    _ortak.json_yaz(_kod_denetim.koken_yolu(film, plan), {**koken, "denetim": denetim, "son_deneme": None})
    _kod_denetim.denetim_yaz(film, plan, {"plan": plan, "durum": "gecti", **denetim, "turlar": koken["turlar"]})
    return modul_yol, html_yol


def _basarisiz_yaz(film: Path, shot: dict[str, Any], modul: str | None, koken: dict[str, Any]) -> None:
    plan = shot["id"]
    kd = _kod_dir(film)
    if modul:
        taslak = kd / "serbest" / f"{plan}.taslak.mjs"
        taslak.parent.mkdir(parents=True, exist_ok=True)
        taslak.write_text(modul, encoding="utf-8")
    html_yol = kd / f"{plan}.html"
    onceki_gecerli = html_yol.is_file() and _kod_denetim.denetim_gecerli_mi(film, plan, html_yol)[0]
    eski = {}
    try:
        eski = json.loads(_kod_denetim.koken_yolu(film, plan).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        eski = {}
    son = {"durum": "kaldi", "turlar": koken["turlar"], "zaman": _kod_denetim.zaman_damgasi(),
           "model": koken["model"], "istem_sha256": koken["istem_sha256"]}
    if onceki_gecerli:
        yeni = {**eski, "son_deneme": son}
    else:
        denetim = {"durum": "kaldi", "html_sha256": None, "modul_sha256": None, "zaman": son["zaman"]}
        yeni = {**koken, "denetim": denetim, "son_deneme": son}
    _ortak.json_yaz(_kod_denetim.koken_yolu(film, plan), yeni)
    _kod_denetim.denetim_yaz(film, plan, {"plan": plan, "durum": "kaldi", "turlar": koken["turlar"],
                                          "zaman": son["zaman"]})


def dongu(film: Path, shot: dict[str, Any], *, max_tur: int = MAX_TUR, stil: str | None, duzeltme: str | None,
          gonder: Callable | None = None, vlm_gonder: Callable | None = None,
          denetle_statik: Callable | None = None, denetle_dinamik: Callable | None = None,
          width: int = 1280, height: int = 720, fps: int = 24) -> DonguSonucu:
    """Onarim dongusu. Model ya da yanit hatasi o turu `statik_kaldi` (kural model_hatasi) yapar ve donguyu bitirir."""
    if not 1 <= int(max_tur) <= MAX_TUR:
        raise ValueError(f"Tur sayısı 1 ile {MAX_TUR} arasında olmalı.")
    film = Path(film)
    stil = stil or shot.get("kod_stil")
    calisan = {**shot, "kod_stil": stil} if stil else dict(shot)
    ayar = {"statik": denetle_statik or _kod_denetim.statik_denetle,
            "dinamik": denetle_dinamik or _kod_denetim.dinamik_denetle, "width": width, "height": height,
            "fps": fps, "stil": stil, "vlm_gonder": vlm_gonder}
    model = _kod_serbest._kod_modeli(None)
    turlar: list[TurSonucu] = []
    uyarilar: list[str] = []
    son_modul: str | None = None
    istem_sha = ""
    try:
        baglam = _kod_serbest.baglam_topla(film, calisan)
        with tempfile.TemporaryDirectory(prefix="ff-onarim-") as tmp_ad:
            for tur in range(1, int(max_tur) + 1):
                mesajlar = _kod_serbest.istem_kur(baglam, onceki=[_tur_dict(t) for t in turlar], duzeltme=duzeltme)
                istem_sha = hashlib.sha256(json.dumps(mesajlar, ensure_ascii=False).encode("utf-8")).hexdigest()
                try:
                    yanit = _kod_serbest.modul_iste(mesajlar, gonder=gonder)
                except (OSError, ValueError) as e:
                    turlar.append(TurSonucu(tur, "statik_kaldi",
                                            ({"kural": "model_hatasi", "mesaj": f"Kod modeli yanıt vermedi: {e}"},), None))
                    break
                son_modul = yanit["modul"]
                sonuc, ek = _aday_denetle(film, calisan, son_modul, Path(tmp_ad), ayar, tur)
                turlar.append(sonuc)
                uyarilar.extend(ek)
                if sonuc.durum == "gecti":
                    break
    finally:
        if gonder is None:
            _kod_serbest.model_bosalt(model)
    koken = {"surum": 1, "model": model, "istem_sha256": istem_sha, "stil": stil,
             "seed": _kod_runtime.plan_seed(shot), "turlar": [_tur_dict(t) for t in turlar],
             "uyarilar": list(dict.fromkeys(uyarilar))}
    if turlar and turlar[-1].durum == "gecti" and son_modul is not None:
        modul_yol, html_yol = _basari_yaz(film, calisan, son_modul, koken, ayar)
        return DonguSonucu("gecti", tuple(turlar), modul_yol, html_yol)
    _basarisiz_yaz(film, calisan, son_modul, koken)
    return DonguSonucu("basarisiz", tuple(turlar), None, None)


def sonuc_dict(s: DonguSonucu, film: Path) -> dict[str, Any]:
    def rel(p: Path | None) -> str | None:
        return str(p.relative_to(film)) if p else None
    return {"durum": s.durum, "turlar": [_tur_dict(t) for t in s.turlar], "modul": rel(s.modul_yol),
            "html": rel(s.html_yol)}


def tahmin_dk(tur: int) -> float:
    return round(tur * TAHMIN_DK_TUR, 1)
