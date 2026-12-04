"""scene_mood renk niyeti -> grade.json `scenes["<no>"]` onerisi (Karar 3, alt plan faz B).

Renk render'a basilmaz (LOOK=0); atmosfer isi `ok` dondukten sonra burada yalniz renk katmanina oneri olarak gider.
grade.json'a YALNIZ su uc kosul birden dogruysa yazilir:
  - hedef bir plan ve shotlist'te sahne numarasi var,
  - grade.json yok ya da `kaynak == "otomatik"` (kaynak yoksa yonetmen sayilir),
  - `scenes[<no>]` yok.
`default` ve `shots` hic degismez; yonetmen karari asla ezilmez. Oneri her durumda `07_renk/atmosfer_onerileri.json`
yan dosyasina (plan ya da mekan basina son kayit) ve komut ciktisinin `renk_onerisi` alanina duser.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import _blender_paket_hedef as hd
import _blender_paket_kurallar as kur
import _ortak
import _renk

YAN_REL = "07_renk/atmosfer_onerileri.json"


def _neden_ve_yaz(film: Path, sahne: str | None, extra: str | None, shot_id: str | None, yaz: bool,
                  onizle: bool = False) -> tuple[bool, str]:
    if extra is None:
        return False, "Öneri yok: öğle ışığı nötr."
    if not shot_id:
        return False, "mekân hedefi: sahne numarası yok, grade.json'a yazılmaz."
    if sahne is None:
        return False, f"{shot_id} planının sahne numarası shotlist'te yok, grade.json'a yazılmaz."
    if not yaz:
        return False, "--renk-yazma: grade.json'a yazılmadı."
    try:
        grade, _ = _renk.oku(film)
    except _renk.RenkHatasi as exc:
        return False, f"grade.json okunamadı, dokunulmadı: {exc}"
    if grade is not None and grade.get("kaynak") != "otomatik":
        return False, "yönetmen kararı: grade.json korunur (kaynak otomatik değil)."
    if grade is not None and sahne in (grade.get("scenes") or {}):
        return False, f"sahne {sahne} dolu: ezilmez."
    if onizle:
        return True, f"sahne {sahne} için otomatik katmana öneri yazılacak."
    yeni ={"kaynak": "otomatik", "scenes": {sahne: {"extra": extra}}} if grade is None else {
        **grade, "scenes": {**(grade.get("scenes") or {}), sahne: {"extra": extra}}}
    try:
        _renk.yaz(film, yeni)
    except _renk.RenkHatasi as exc:
        return False, f"grade.json yazılamadı: {exc}"
    return True, f"sahne {sahne} için otomatik katmana öneri yazıldı."


def _yan_kaydet(film: Path, kayit: dict) -> None:
    yol = film / YAN_REL
    with _ortak.dosya_kilidi(yol):
        try:
            eski = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            eski = []
        eski = [k for k in eski if isinstance(k, dict)] if isinstance(eski, list) else []
        anahtar = (kayit["plan"], kayit["mekan"])
        _ortak.json_yaz(yol, [k for k in eski if (k.get("plan"), k.get("mekan")) != anahtar] + [kayit])


def oneri_onizle(film, shot_id: str | None, zaman: str, bulut: float, yaz: bool = True) -> dict[str, Any]:
    """Hic yazmadan: oneri grade.json'a yazilir mi, neden (dry-run penceresi icin). {extra, sahne, yazilir, neden}."""
    film = Path(film).resolve()
    extra = kur.renk_onerisi(zaman, bulut)
    sahne = hd.sahne_no(film, shot_id) if shot_id else None
    yazilir, neden = _neden_ve_yaz(film, sahne, extra, shot_id, yaz, onizle=True)
    return {"extra": extra, "sahne": sahne, "yazilir": yazilir, "neden": neden}


def oneri_isle(film, shot_id: str | None, zaman: str, bulut: float, yaz: bool = True, mekan: str | None = None) -> dict[str, Any]:
    """Atmosfer isi basarili olduktan sonra cagrilir. Donus: {extra, sahne, yazildi, neden}."""
    film = Path(film).resolve()
    extra = kur.renk_onerisi(zaman, bulut)
    sahne = hd.sahne_no(film, shot_id) if shot_id else None
    yazildi, neden = _neden_ve_yaz(film, sahne, extra, shot_id, yaz)
    _yan_kaydet(film, {"sahne": sahne, "plan": shot_id, "mekan": mekan, "zaman": zaman, "bulut": bulut,
                       "extra": extra, "yazildi": yazildi, "neden": neden})
    return {"extra": extra, "sahne": sahne, "yazildi": yazildi, "neden": neden}
