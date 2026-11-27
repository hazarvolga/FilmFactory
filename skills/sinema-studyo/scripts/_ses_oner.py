"""Ses efekti ve ortam sesi onerisi: senaryo ses notlari (06_ses/ses_taslagi.json) -> 06_ses/sound.json (debug Faz B).

Senaryo her sahneye Turkce kisa not yazar ("Santiye ugultusu", "Tablet bip sesi"). Bunlar:
  - ardisik ayni notlar tek oneride birlesir (her sahnede bip calmaz);
  - efekt: notun basladigi saniyenin 0,3 sn sonrasina, en fazla EFEKT_MAKS_SN tek vurus;
  - ortam: notun surdugu araliga yatak; model en fazla ORTAM_MAKS_SN urettigi icin ayni dosya art arda yerlesir;
  - Ingilizce Stable Audio istemine yerel dil modeliyle cevrilir ("<source, action, space>. TrackType: SFX").
`yaz` yalniz `kaynak: otomatik` ogeleri yeniler; elle eklenen ogeler korunur. Uretim: `sinema.py medya toplu`.
"""
import json
import re
import urllib.error
from pathlib import Path

import _ortak
import _yorumcu

EFEKT_MAKS_SN = 3.0
ORTAM_MAKS_SN = 10.0
EFEKT_GECIKME_SN = 0.3
GAIN_DB = {"effects": -6.0, "ambience": -18.0}
BOS_NOTLAR = {"", "_yok", "yok", "-", "none"}
SFX_ETIKET = "TrackType: SFX"

SISTEM = """You write prompts for a sound-effects generator (Stable Audio). Each Turkish note describes a sound in a short
commercial film. For each note write one short English prompt: the sound source, the action and the space it is heard in
(for example "short soft confirmation beep from a tablet, close, quiet outdoor construction site"). Ambience notes become a
continuous background bed ("distant construction site ambience, machinery hum, light wind, outdoors, no voices").
Never add music, voices or speech. Return only the JSON."""

SEMA = {"type": "object", "additionalProperties": False, "required": ["istemler"],
        "properties": {"istemler": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["not_tr", "prompt"],
            "properties": {"not_tr": {"type": "string"}, "prompt": {"type": "string"}}}}}}


YOK_DESENI = re.compile(r"(^|\s)yok\.?$|^sessizlik\.?$|^no \w+\.?$", re.IGNORECASE)


def _norm(metin):
    m = re.sub(r"\s+", " ", str(metin or "")).strip()
    return "" if m.lower() in BOS_NOTLAR or YOK_DESENI.search(m) else m


def _kosular(sahneler, alan):
    """(not, bas, son) ardisik kosulari; bos not kosuyu keser."""
    kosular = []
    for s in sahneler:
        n = _norm(s.get(alan))
        bas, son = float(s.get("giris") or 0), float(s.get("cikis") or 0)
        if not n:
            kosular.append(None)
            continue
        if kosular and kosular[-1] and kosular[-1][0] == n:
            kosular[-1] = (n, kosular[-1][1], son)
        else:
            kosular.append((n, bas, son))
    return [k for k in kosular if k]


def oneriler(taslak):
    """ses_taslagi -> [{not_tr, rol, at, sure, yerlesim:[{at, sure}]}] (efektler sonra ortamlar)."""
    sahneler = sorted((taslak or {}).get("sahneler") or [], key=lambda s: float(s.get("giris") or 0))
    out = []
    for n, bas, son in _kosular(sahneler, "efekt"):
        at = round(bas + EFEKT_GECIKME_SN, 3)
        sure = round(max(0.5, min(EFEKT_MAKS_SN, son - bas)), 3)
        out.append({"not_tr": n, "rol": "effects", "at": at, "sure": sure, "yerlesim": [{"at": at, "sure": sure}]})
    for n, bas, son in _kosular(sahneler, "ortam"):
        sure = round(min(ORTAM_MAKS_SN, son - bas), 3)
        yer, t = [], bas
        while t < son - 0.05:
            yer.append({"at": round(t, 3), "sure": round(min(ORTAM_MAKS_SN, son - t), 3)})
            t += ORTAM_MAKS_SN
        out.append({"not_tr": n, "rol": "ambience", "at": round(bas, 3), "sure": sure, "yerlesim": yer})
    return out


def cevir(notlar, gonder=None):
    """{not_tr: ingilizce istem}; cevrilemeyen not sonuctan cikar (Turkce istem modele gitmez)."""
    tekil = list(dict.fromkeys(n for n in notlar if n))
    if not tekil:
        return {}
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 900,
        "messages": [{"role": "system", "content": SISTEM},
                     {"role": "user", "content": "NOTES:\n" + json.dumps(tekil, ensure_ascii=False)}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "sfx_istemleri", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        ham = json.loads(gonder(govde)["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError("Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Dil modelinin yaniti okunamadi.") from exc
    sonuc = {}
    for x in ham.get("istemler") or []:
        n, p = _norm((x or {}).get("not_tr")), str((x or {}).get("prompt") or "").strip().rstrip(".")
        if n in tekil and p and not _yorumcu._turkce_kalan(p, set()):
            sonuc[n] = p if SFX_ETIKET in p else f"{p}. {SFX_ETIKET}"
    return sonuc


def yaz(film, oneri_listesi, istemler, seed=42):
    """sound.json'daki otomatik ogeleri yeniler; elle eklenenler korunur. Yazilan otomatik ogeleri doner."""
    yol = Path(film) / "06_ses" / "sound.json"
    plan = _ortak.json_oku(yol, {"items": []}) or {"items": []}
    elle = [i for i in plan.get("items") or [] if i.get("kaynak") != "otomatik"]
    yeni = []
    for o in oneri_listesi:
        prompt = istemler.get(o["not_tr"])
        if not prompt:
            continue
        iid = f"sfx{len(yeni) + 1:02d}"
        yeni.append({"id": iid, "tur": "efekt", "prompt": prompt, "sure": o["sure"], "seed": seed,
                     "out": f"06_ses/sfx/{iid}.wav", "rol": o["rol"], "yerlesim": o["yerlesim"],
                     "gain_db": GAIN_DB[o["rol"]], "not_tr": o["not_tr"], "kaynak": "otomatik"})
    yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(yol, {**plan, "items": elle + yeni})
    return yeni
