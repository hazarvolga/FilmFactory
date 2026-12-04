"""Look DNA onerisi: brief, anlatim, sinopsis ve sureklilik kurallarindan yerel dil modeliyle taslak.

Iki kullanim (tek kaynak):
  - GUI "Öner" dugmesi: `oner(film)` diske yazmaz, yonetmen gorup kaydeder.
  - Pilot look adimi: `sinema.py dna oner <film> --yaz` -> `bos_alanlara_yaz(film)`; yalniz bos (ya da sablonla ayni)
    alanlari doldurur, yonetmenin yazdigina ve kilitli DNA'ya dokunmaz. Kilit Karar A'nin parcasidir; burada verilmez.
"""

from __future__ import annotations

import copy
import json
import urllib.error
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _look_dna

GORSEL_PROFIL_IDLERI = (
    "barok_chiaroscuro",
    "siirsel_uzun_plan",
    "dogal_el_kamerasi",
    "simetrik_mimari",
    "yuksek_kinetik",
    "belgesel_gozlemci",
)

ONERI_ALANLARI = (
    "referans_etiket",
    "kamera_mizaci",
    "kurgu_ritmi",
    "alan_derinligi",
    "en_boy_orani",
    "kamera_hareket_siniri",
    "renk_notrlugu",
    "ana_yon",
    "kontrast_duzeyi",
    "sicaklik_tanim",
    "golge_sertligi",
)

# alan -> look_dna.json icindeki grup
_GRUP = {
    "referans_etiket": "yonetmen_dili", "kamera_mizaci": "yonetmen_dili", "kurgu_ritmi": "yonetmen_dili",
    "alan_derinligi": "yonetmen_dili", "en_boy_orani": "dp_lens_kilidi", "kamera_hareket_siniri": "dp_lens_kilidi",
    "renk_notrlugu": "dp_lens_kilidi", "ana_yon": "isik_profili", "kontrast_duzeyi": "isik_profili",
    "sicaklik_tanim": "isik_profili", "golge_sertligi": "isik_profili",
}

ONERI_SEMA = {
    "type": "object",
    "properties": {
        **{k: {"type": "string"} for k in ONERI_ALANLARI},
        "referans_etiket": {"type": "string", "enum": list(GORSEL_PROFIL_IDLERI)},
    },
    "required": list(ONERI_ALANLARI),
    "additionalProperties": False,
}

ONERI_SISTEM = (
    "Sen bir sinema goruntu yonetmeni asistanisin. Verilen brief, anlatim ve sureklilik kurallarindan "
    "filmin Look DNA (gorsel anayasa) alanlarini kisa, net Turkce ifadelerle doldurursun.\n"
    "KURALLAR:\n"
    "- ASLA yonetmen, goruntu yonetmeni (DP), film veya ekipman/marka adi yazma (ARRI, Kessler, Aputure, "
    "5600K, 8:1, neon glow yasak).\n"
    "- referans_etiket alanina su 6 gozlenebilir profilden en uygun tek birini sec: "
    + ", ".join(GORSEL_PROFIL_IDLERI) + ".\n"
    "- Yalnizca gozlenebilir nitelikler yaz (orn. 'sabit, nefes alan el kamerasi', 'soldan yumusak yan isik', "
    "'soguk golge, sicak vurgu', 'notr, LUT yok').\n"
    "- Her alan en fazla 1 kisa ifade (4-10 kelime) olsun.\n"
    "- en_boy_orani alanina metinde gecen orani (orn. '16:9', '2.39:1', '9:16') yaz; yoksa '16:9' yaz."
)

ALAN_SINIRI = 160
_KAYNAKLAR = (("Brief", "00_brief/brief.md", 3500), ("Anlatim", "00_brief/anlatim.md", 4000),
              ("Sinopsis", "02_senaryo/sinopsis.md", 2500))
_KURAL_ANAHTARLARI = ("donem", "camera_rules", "lighting_rules", "color_palette", "kacinilacaklar")


class LookOneriHatasi(Exception):
    """kod: kaynak_yok | model_yok | yanit_bozuk | kilitli."""

    def __init__(self, kod: str, mesaj: str):
        super().__init__(mesaj)
        self.kod = kod


def kaynak_metni(film) -> str:
    film = Path(film)
    parcalar: list[str] = []
    for baslik, rel, limit in _KAYNAKLAR:
        yol = film / rel
        if yol.is_file():
            txt = yol.read_text(encoding="utf-8", errors="replace").strip()
            if txt:
                parcalar.append(f"[{baslik}]\n{txt[:limit]}")
    try:
        cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cont = {}
    if isinstance(cont, dict):
        secili = {k: cont[k] for k in _KURAL_ANAHTARLARI if cont.get(k)}
        if secili:
            parcalar.append("[Sureklilik Kurallari]\n" + json.dumps(secili, ensure_ascii=False)[:2500])
    return "\n\n".join(parcalar)


def _varsayilan_gonder() -> Callable[[dict[str, Any]], dict[str, Any]]:
    import _yorumcu
    return lambda g: _yorumcu._post("/v1/chat/completions", g)


def _model_alanlari(kaynak: str, gonder) -> dict[str, str]:
    import _yorumcu
    govde = {
        "model": _yorumcu._model(),
        "temperature": 0,
        "max_tokens": 500,
        "messages": [{"role": "system", "content": ONERI_SISTEM}, {"role": "user", "content": kaynak}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "look_dna_onerisi", "strict": True, "schema": ONERI_SEMA}},
    }
    try:
        ham = json.loads(gonder(govde)["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise LookOneriHatasi("model_yok", "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LookOneriHatasi("yanit_bozuk", "Dil modelinin Look DNA yaniti okunamadi; tekrar deneyin.") from exc
    if not isinstance(ham, dict):
        raise LookOneriHatasi("yanit_bozuk", "Dil modelinin Look DNA yaniti beklenen bicimde degil.")
    alanlar = {k: str(ham.get(k, "")).strip()[:ALAN_SINIRI] for k in ONERI_ALANLARI}
    if alanlar["referans_etiket"] not in GORSEL_PROFIL_IDLERI:
        alanlar["referans_etiket"] = ""
    return {k: v for k, v in alanlar.items() if v}


def _uygula(dna: dict, alanlar: dict[str, str], yalniz_bos: bool) -> dict:
    sonuc = copy.deepcopy(dna)
    sablon = _look_dna.sablon()
    for alan, deger in alanlar.items():
        grup = _GRUP[alan]
        hedef = sonuc.setdefault(grup, {})
        if not isinstance(hedef, dict):
            continue
        mevcut = hedef.get(alan)
        bos = mevcut in ("", None) or mevcut == (sablon.get(grup) or {}).get(alan)
        if not yalniz_bos or bos:
            hedef[alan] = deger
    return sonuc


def oner(film, gonder=None) -> dict:
    """Taslak DNA (mevcut + model alanlari, ustune yazar). Diske yazmaz."""
    kaynak = kaynak_metni(film)
    if not kaynak:
        raise LookOneriHatasi("kaynak_yok",
                              "Once Başlangıç (brief.md), Brief (anlatim.md) veya süreklilik kurallarından en az birini doldurun.")
    alanlar = _model_alanlari(kaynak, gonder or _varsayilan_gonder())
    mevcut = _look_dna.yukle(film)
    return _uygula(mevcut or _look_dna.sablon(), alanlar, yalniz_bos=False)


def bos_alanlara_yaz(film, gonder=None) -> dict:
    """Pilot look adimi: yalniz bos alanlari doldurup kaydeder. Kilitli DNA'ya dokunmaz."""
    mevcut = _look_dna.yukle(film)
    if mevcut.get("kilitli"):
        raise LookOneriHatasi("kilitli", "Look DNA kilitli (Karar A ile); oneri yazilmaz.")
    kaynak = kaynak_metni(film)
    if not kaynak:
        raise LookOneriHatasi("kaynak_yok",
                              "Once Başlangıç (brief.md), Brief (anlatim.md) veya süreklilik kurallarından en az birini doldurun.")
    alanlar = _model_alanlari(kaynak, gonder or _varsayilan_gonder())
    dna = _uygula(mevcut or _look_dna.sablon(), alanlar, yalniz_bos=True)
    _look_dna.kaydet(film, dna)
    return _look_dna.yukle(film)
