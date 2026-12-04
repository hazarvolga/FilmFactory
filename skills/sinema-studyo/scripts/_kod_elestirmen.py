"""Code ile Uret serbest sahne elestirmeni: hedef keyframe'e gorsel benzerlik (SSIM) + yerel VLM karari.

Hedef yalniz planin secili `keyframe` alanidir; elestirmen onay yazmaz. VLM'e ulasilamazsa karar
`vlm_yok` olur ve engellemez (uyari). Gecis: VLM uygun ya da yok, ve benzerlik yoksa ya da esigin ustunde.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

SSIM_ESIK = 0.35
KARSILASTIRMA_PX = 512
VLM_MAX_TOKEN = 300
VLM_KARARLARI = ("uygun", "duzelt")
VLM_SEMASI: dict[str, Any] = {
    "type": "object",
    "properties": {
        "karar": {"type": "string", "enum": list(VLM_KARARLARI)},
        "notlar": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["karar", "notlar"],
    "additionalProperties": False,
}
VLM_ISTEM = (
    "Bir film planı için kodla üretilmiş bir kareyi değerlendiriyorsun. Plan: {plan}.{stil}{hedef}\n"
    "Kare planı karşılıyor mu? Kadraj, özne, hareket izi ve ışık bakımından değerlendir; renk tonunu değerlendirme "
    "(renk ayrı katmanda verilir). Karşılıyorsa karar 'uygun', değilse 'duzelt' ve kısa, uygulanabilir Türkçe notlar ver."
)

Gonder = Callable[[dict[str, Any]], dict[str, Any]]


def hedef_keyframe(film: Path, shot: dict[str, Any]) -> Path | None:
    """Planin secili keyframe'i (film icinde ve dosya ise); yoksa None."""
    rel = shot.get("keyframe") if isinstance(shot, dict) else None
    if not isinstance(rel, str) or not rel.strip():
        return None
    kok = Path(film).resolve()
    yol = (kok / rel).resolve()
    if kok not in yol.parents or not yol.is_file():
        return None
    return yol


def _gri(yol: Path, boyut: tuple[int, int] | None = None):
    import cv2
    import numpy as np
    img = cv2.imread(str(yol), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Görsel okunamadı: {yol}")
    if boyut is None:
        h, w = img.shape
        oran = KARSILASTIRMA_PX / max(h, w)
        boyut = (max(1, round(w * oran)), max(1, round(h * oran)))
    return cv2.resize(img, boyut, interpolation=cv2.INTER_AREA).astype(np.float64)


def benzerlik(kare: Path, hedef: Path) -> float:
    """Gri tonlu SSIM (uzun kenar 512 px; hedef karenin boyutuna olceklenir)."""
    import cv2
    a = _gri(kare)
    b = _gri(hedef, (a.shape[1], a.shape[0]))
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2

    def bulanik(x):
        return cv2.GaussianBlur(x, (11, 11), 1.5)

    mu_a, mu_b = bulanik(a), bulanik(b)
    var_a = bulanik(a * a) - mu_a ** 2
    var_b = bulanik(b * b) - mu_b ** 2
    kov = bulanik(a * b) - mu_a * mu_b
    harita = ((2 * mu_a * mu_b + c1) * (2 * kov + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2))
    return float(harita.mean())


def _data_uri(yol: Path) -> str:
    import _referans
    ham = Path(yol).read_bytes()
    return f"data:image/{_referans._gorsel_mime_alt(yol, ham)};base64,{base64.b64encode(ham).decode('ascii')}"


def _vlm_bosalt() -> None:
    """Goru modelini bellekten bosaltir (gorsel._vlm_bosalt esi); hata yutulur."""
    try:
        import _yorumcu
        import mlx_medya
        _yorumcu.bosalt(mlx_medya.model_sec("vision"))
    except (SystemExit, Exception):  # noqa: BLE001
        pass


def _varsayilan_gonder(govde: dict[str, Any]) -> dict[str, Any]:
    import _yorumcu
    return _yorumcu._post("/v1/chat/completions", govde)


def _karar_coz(yanit: dict[str, Any]) -> dict[str, Any]:
    veri = json.loads(yanit["choices"][0]["message"]["content"])
    karar = veri.get("karar") if isinstance(veri, dict) else None
    notlar = veri.get("notlar") if isinstance(veri, dict) else None
    if karar not in VLM_KARARLARI or not isinstance(notlar, list):
        raise ValueError("VLM yanıtı şemaya uymuyor.")
    return {"karar": karar, "notlar": [str(n)[:300] for n in notlar][:8]}


def vlm_karar(kare: Path, plan_metni: str, hedef: Path | None, stil: str | None,
              gonder: Gonder | None = None) -> dict[str, Any]:
    """{"karar": "uygun"|"duzelt"|"vlm_yok", "notlar": [...]}. Hedef kare varsa ikinci gorsel olarak gider."""
    istem = VLM_ISTEM.format(
        plan=plan_metni or "(plan metni yok)",
        stil=f" Stil paketi: {stil}." if stil else "",
        hedef=" İkinci görsel yönetmenin seçtiği hedef karedir; kompozisyonu ona yakın olmalı." if hedef else "",
    )
    try:
        icerik: list[dict[str, Any]] = [{"type": "text", "text": istem},
                                        {"type": "image_url", "image_url": {"url": _data_uri(kare)}}]
        if hedef:
            icerik.append({"type": "image_url", "image_url": {"url": _data_uri(hedef)}})
        model = "test" if gonder is not None else _goru_modeli()
        govde = {"model": model, "temperature": 0, "max_tokens": VLM_MAX_TOKEN,
                 "messages": [{"role": "user", "content": icerik}],
                 "response_format": {"type": "json_schema",
                                     "json_schema": {"name": "kod_elestiri", "strict": True, "schema": VLM_SEMASI}}}
        return _karar_coz((gonder or _varsayilan_gonder)(govde))
    except (SystemExit, OSError, ValueError, KeyError, IndexError, TypeError) as e:
        return {"karar": "vlm_yok", "notlar": [f"Görsel değerlendirme yapılamadı ({type(e).__name__})."]}
    finally:
        if gonder is None:
            _vlm_bosalt()


def _goru_modeli() -> str:
    import mlx_medya
    return mlx_medya.model_sec("vision")


def elestir(kareler: list[Path], film: Path, shot: dict[str, Any], stil: str | None,
            gonder: Gonder | None = None) -> dict[str, Any]:
    """Orta kareyi hedefle ve plan metniyle degerlendirir: {"benzerlik", "vlm", "gecti", "uyarilar"}."""
    if not kareler:
        return {"benzerlik": None, "vlm": {"karar": "vlm_yok", "notlar": ["Değerlendirilecek kare yok."]},
                "gecti": False, "uyarilar": ["Değerlendirilecek kare yok."]}
    import kod
    kare = Path(kareler[len(kareler) // 2])
    hedef = hedef_keyframe(film, shot)
    oran = round(benzerlik(kare, hedef), 4) if hedef else None
    metin = kod.plan_metni(shot, Path(film).name)
    plan = " ".join(x for x in (metin["baslik"], metin["aciklama"]) if x)
    vlm = vlm_karar(kare, plan, hedef, stil, gonder=gonder)
    uyarilar = ["Görsel değerlendirme modeli yok; yalnız denetim ve benzerlik kullanıldı."] \
        if vlm["karar"] == "vlm_yok" else []
    gecti = vlm["karar"] in ("uygun", "vlm_yok") and (oran is None or oran >= SSIM_ESIK)
    return {"benzerlik": oran, "vlm": vlm, "gecti": gecti, "uyarilar": uyarilar}
