"""Kadro (karakter, mekan) metinleri: Turkce <-> Ingilizce ceviri, karakter yapilandirma (Tarif Motoru v2)
ve Turkce revize notu -> Ingilizce talimat.

Hikaye dil modeliyle (`_yorumcu.hikaye_modeli` / `_yorumcu.hikaye_sohbet`; BYOK secili degilse yerel MLX-Serve)
calisir. Hicbir sey kaydedilmez; cagiran sonucu gosterir. `unload_model()` `_yorumcu.hikaye_bosalt()` cagirir
(BYOK seciliyse MLX-Serve'e dokunmaz).
"""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu  # puts the skill scripts on sys.path

import _kart_oner  # skill module  # isort: skip
import _kart_profil  # skill module  # isort: skip
import _look_dna  # skill module  # isort: skip
import _mlx_istemci  # skill module  # isort: skip
import _ortak  # skill module  # isort: skip
import _prompt_saglayici  # skill module  # isort: skip
import _tarif_denetim  # skill module  # isort: skip

MAX_METIN = 2000
AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
KINDS = {"karakter": "a person or creature", "mekan": "a place", "saat": "a time of day and lighting",
         "nesne": "a vessel or object",
         "kural": "a camera, color, sound or quality rule for the film's images"}

SISTEM = {
    "tr2en": """You write one short English description for an image model from the director's Turkish description of {kind} in a film.
Keep concrete visual details (age, face, clothing, props, materials, light). Keep proper nouns. Do not invent new details.
One or two comma-separated phrases, no markdown, no director names. Return only JSON.""",
    "note2en": """You turn a Turkish revision note about {kind} into ONE short English edit instruction for an image editor,
for example "Make the beard shorter and the coat red". Say only what changes. No markdown. Return only JSON.""",
    "neg2en": """You turn a Turkish list of things that must NEVER appear in a film image into a short comma-separated English negative prompt
(nouns and short phrases only, for example "crenellated castle, electric wires, modern buildings"). Return only JSON.""",
    "rule2en": """You turn the director's Turkish film rule into the precise English phrase an image/video prompt needs.
Keep technical terms (35mm, anamorphic, Rec.709, LUFS, chiaroscuro). Concise, comma-separated, no markdown. Return only JSON.""",
    "en2tr": (
        "You translate a short English visual description of {kind} in a film into natural, idiomatic Turkish for the director. "
        "Translate by concrete visual meaning and craft usage, never word-for-word literal nonsense "
        "(for example, translate 'waxed mustache' as 'uçları balmumuyla kıvrılmış bıyık', never 'balmumu kokulu bıyık'). "
        "Keep details concise and natural, no em dashes, no filler cliches. Return only JSON."
    ),
}
SEMA = {"type": "object", "additionalProperties": False, "required": ["text"], "properties": {"text": {"type": "string"}}}

_YAPILANDIR_ALANLARI = tuple(k for a in _kart_profil.KARAKTER_GORSEL_ALANLARI for k in (a, f"{a}_tr"))
KARAKTER_YAPILANDIR_SEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tur", *_YAPILANDIR_ALANLARI, "onerilen_alanlar", "ayiklanan"],
    "properties": {
        "tur": {"type": "string", "enum": list(_kart_profil.KARAKTER_TURLERI)},
        **{k: {"type": "string"} for k in _YAPILANDIR_ALANLARI},
        "onerilen_alanlar": {
            "type": "array",
            "items": {"type": "string", "enum": list(_kart_profil.KARAKTER_GORSEL_ALANLARI)},
        },
        "ayiklanan": {"type": "array", "items": {"type": "string"}},
    },
}

KARAKTER_YAPILANDIR_SISTEM = (
    "You are a film production designer structuring a director's Turkish character note into a 13-field Character Identity Lock "
    "(tur + 12 visual fields) for FLUX character sheets.\n"
    "FIELDS:\n"
    "- tur: 'insan' | 'hayvan' | 'yaratik'. Similes such as 'hayalet gibi' or 'canavar gibi' describe a human's appearance; "
    "NEVER classify a human as 'yaratik' because of a simile.\n"
    + "\n".join(f"- {a} / {a}_tr: {aciklama}" for a, aciklama in _kart_profil.PROFILLER["characters"].alanlar)
    + "\n- onerilen_alanlar: list of keys (ONLY from the 12 visual fields) that the director did NOT mention and that you proposed "
    "from the film era or screenplay context.\n"
    "- ayiklanan: list of Turkish phrases stripped from the director's note because they belong to locations, scene actions, "
    "weather or time of day (NOT to the character's permanent visual identity).\n"
    "HARD RULES:\n"
    "1. Translate idioms and similes by concrete visual meaning, NEVER word-for-word: "
    "'Arnavut kaldırımı' means cobblestone street (NEVER 'Albanian'), and because it is a location, put it in ayiklanan and NOT in any character field; "
    "'hayalet gibi' means concrete visual traits such as 'gaunt, pale, hollow-cheeked', NEVER 'ghost-like' or 'ghostly'. "
    "NEVER use any hyphenated '-like' adjective in English or 'gibi' in Turkish `_tr` twins; "
    "describe concrete textures and shapes directly (e.g. 'tangled moss', 'cracked rough hide', 'sıska, solgun, çökük yanaklı'). "
    "English adjectives built on a comparison (leathery, ghostly, catlike) must become the plain trait in Turkish: "
    "'leathery skin' -> 'sertleşmiş, kalın dokulu ten', never 'deri gibi ten'.\n"
    "2. Location, scene action (walking, running, struggling, standing in...) and weather/time words (raining, foggy, moonlit, at night) "
    "MUST NEVER enter any of the 12 character fields; place stripped Turkish fragments into ayiklanan. "
    "Apply this to ALL 12 fields including `ayirt`: describe luminous traits on the body alone (e.g. 'faintly glowing pale green irises') "
    "with zero environment, darkness, shadow or night references.\n"
    "3. Keep each English visual field concise (3-7 concrete words, ENGLISH ONLY) so the compiled human description stays between 55 and 85 words. "
    "Word budget: 12 fields x about 6 words is the target; never exceed 7 words in any single field. "
    "Write natural, idiomatic Turkish in every `_tr` twin (no em dashes, no literal awkward phrasing).\n"
    "4. For 'insan': fill every visual field (only `tasinan` may be 'none' if carrying nothing). "
    "Never leave `kiyafet` or `ayakkabi` empty for a human: if the note omits clothing, propose era-appropriate clothing and list the key in onerilen_alanlar; "
    "if the character is barefoot, write 'barefoot, ' plus the visible state of the feet in `ayakkabi`. "
    "For 'hayvan': natural animal anatomy and coat only, set `kiyafet`, `ayakkabi`, `eller`, `tasinan` to 'none'. "
    "For 'yaratik': `kiyafet`, `ayakkabi`, `eller`, `tasinan` may be 'none' when not worn, while `yas`, `yapi`, `yuz`, `goz`, `sac`, `ten`, `palet`, `ayirt` MUST NEVER be empty or 'none' (describe hair, fur, mossy scalp or bare head surface in `sac`).\n"
    "5. Match the film era strictly (never modern items such as jeans, zipper, sneakers, plastic, nylon, sunglasses in historical eras). "
    "Never use forbidden Look DNA terms. Never name or copy sibling characters. Preserve exact item counts from the director's note.\n"
    "6. Director-note fidelity FIRST: map EVERY concrete physical trait explicitly stated in the director's Turkish note into its matching field BEFORE adding invented era details. "
    "Never drop or alter stated ages (keep the exact age or decade, e.g. 'ten-year-old boy', 'man in his fifties'), "
    "headwear (caps, hats, fur caps, headgear), facial hair and scalp (mustaches, beards, bald heads), "
    "garment details (rolled-up sleeves, waist sashes, patches, footwear), scars, or exact body-part and item counts (keep the number and noun intact, e.g. 'three long fingers'). "
    "Put size and texture adjectives BEFORE colour in natural English order (e.g. 'coarse black fur', 'weathered dark wool').\n"
    "Return only JSON matching the schema."
)


def _cagir_llm(
    govde: dict[str, Any],
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None,
) -> tuple[dict[str, Any], str]:
    cagir = gonder or _yorumcu.hikaye_sohbet
    try:
        yanit = cagir(govde)
        ham_metin = yanit["choices"][0]["message"]["content"]
        return json.loads(ham_metin), ham_metin
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from None
    except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
        raise HTTPException(status_code=503, detail=getattr(exc, "mesaj", None) or str(exc)) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc


def translate(text: str, mode: str, kind: str = "karakter",
              gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None, context: str = "") -> str:
    text = (text or "").strip()
    if mode not in SISTEM or kind not in KINDS:
        raise HTTPException(status_code=422, detail="Gecersiz ceviri istegi.")
    if not text:
        raise HTTPException(status_code=422, detail="Metin bos.")
    if len(text) > MAX_METIN:
        raise HTTPException(status_code=422, detail=f"Metin en fazla {MAX_METIN} karakter olmali.")
    govde = {
        "model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": 400,
        "messages": [{"role": "system", "content": SISTEM[mode].format(kind=KINDS[kind])},
                     {"role": "user", "content": text if not context.strip()
                      else f"{text}\n\n(Current English description, only to resolve ambiguous words: {context.strip()[:600]})"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "ceviri", "strict": True, "schema": SEMA}},
    }
    sonuc, _ = _cagir_llm(govde, gonder)
    metin = str(sonuc.get("text", "")).strip() if isinstance(sonuc, dict) else ""
    if not metin:
        raise HTTPException(status_code=502, detail="Dil modeli bos ceviri dondurdu; tekrar deneyin.")
    return metin


def _ornek_mesajlari() -> list[dict[str, str]]:
    ornek = _kart_profil.karakter_ornegi()
    if not ornek:
        return []
    cikti = ornek["cikti"]
    hedef = {"tur": cikti.get("tur", "insan")}
    for a in _kart_profil.KARAKTER_GORSEL_ALANLARI:
        hedef[a] = str(cikti.get(a) or "")
        hedef[f"{a}_tr"] = str(cikti.get(f"{a}_tr") or "")
    hedef["onerilen_alanlar"] = [a for a in (cikti.get("onerilen_alanlar") or []) if a in _kart_profil.KARAKTER_GORSEL_ALANLARI]
    hedef["ayiklanan"] = [str(x) for x in (cikti.get("ayiklanan") or []) if str(x).strip()]
    return [
        {"role": "user", "content": f"{_kart_profil.ORNEK_UYARISI}\n{json.dumps(ornek.get('girdi') or {}, ensure_ascii=False)}"},
        {"role": "assistant", "content": json.dumps(hedef, ensure_ascii=False)},
    ]


def _proje_baglami(film_dir: Path | None, item_id: str) -> dict[str, Any]:
    """Proje klasorunden salt-okunur sureklilik, donem, Look DNA, mekan, kardes ve senaryo baglamini toplar."""
    bos = {
        "donem": "", "yasakli_terimler": [], "mekan_kartlari": {}, "kardes_kartlar": {},
        "sahneler": [], "planlar": [], "hikaye": [], "mevcut_en": "", "etiket_tr": "", "mevcut_tur": "",
    }
    if film_dir is None or not Path(film_dir).is_dir():
        return bos
    film = Path(film_dir)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    if not isinstance(cont, dict):
        cont = {}
    donem = _ortak.donem(cont)
    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    characters = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    kardes_kartlar = {k: v for k, v in characters.items() if not item_id or k != item_id}
    yasakli = []
    try:
        dna = _look_dna.yukle(film) or {}
        if isinstance(dna, dict) and isinstance(dna.get("yasakli_terimler"), list):
            yasakli = [str(x).strip() for x in dna["yasakli_terimler"] if str(x).strip()]
    except Exception:  # noqa: BLE001
        yasakli = []

    if item_id:
        b = _kart_oner.baglam_topla(film, cont, "characters", item_id)
        return {
            "donem": donem, "yasakli_terimler": yasakli, "mekan_kartlari": locations,
            "kardes_kartlar": kardes_kartlar, "sahneler": b.get("sahneler") or [],
            "planlar": b.get("planlar") or [], "hikaye": b.get("hikaye") or [],
            "mevcut_en": b.get("mevcut_en") or "", "etiket_tr": b.get("etiket_tr") or "",
            "mevcut_tur": b.get("tur") or "",
        }
    return {**bos, "donem": donem, "yasakli_terimler": yasakli, "mekan_kartlari": locations, "kardes_kartlar": kardes_kartlar}


def _yapilandir_kullanici_mesaji(text: str, item_id: str, b: dict[str, Any]) -> str:
    satirlar = [f"DIRECTOR TURKISH CHARACTER NOTE:\n{text}"]
    if item_id:
        tur_ek = f" | saved kind: {b['mevcut_tur']}" if b.get("mevcut_tur") else ""
        satirlar.append(f"CHARACTER ID: {item_id}{tur_ek} | Turkish label: {b.get('etiket_tr') or '-'}")
    if b.get("mevcut_en"):
        satirlar.append(f"CURRENT ENGLISH DESCRIPTION (context only): {b['mevcut_en']}")
    if b.get("donem"):
        satirlar.append(f"FILM ERA (all clothing and props must fit this era): {b['donem']}")
    if b.get("yasakli_terimler"):
        satirlar.append("FORBIDDEN LOOK DNA TERMS (never use): " + ", ".join(b["yasakli_terimler"]))
    if b.get("mekan_kartlari"):
        mekan_ozet = ", ".join(list(b["mekan_kartlari"])[:10])
        satirlar.append(f"FILM LOCATIONS (never leak location words into character fields; put stripped phrases in ayiklanan): {mekan_ozet}")
    if b.get("kardes_kartlar"):
        kardes_ozet = [
            f"{k}: {_ortak.sureklilik_tarifi(v)[:90]}"
            for k, v in list(b["kardes_kartlar"].items())[:6]
        ]
        satirlar.append("SIBLING CHARACTERS (do NOT name or copy these):\n- " + "\n- ".join(kardes_ozet))
    for baslik, anahtar in (("SCREENPLAY SCENES", "sahneler"), ("PLANS", "planlar"), ("STORY NOTES", "hikaye")):
        if b.get(anahtar):
            satirlar.append(f"{baslik}:\n- " + "\n- ".join(b[anahtar]))
    satirlar.append("Structure the character into the 13-field JSON schema.")
    return "\n\n".join(satirlar)


def _ayristir_ve_denetle(
    ham: Any,
    text: str,
    item_id: str,
    b: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if not isinstance(ham, dict):
        return None, {
            "gecti": False,
            "sorunlar": [{"kural": "sema", "mesaj_en": "Output must be a JSON object matching the schema.", "mesaj_tr": "Model yanıtı beklenen JSON biçiminde değil"}],
            "geri_bildirim_en": "Self-check failed. Return a valid JSON object matching the schema.",
            "neden_tr": "Model yanıtı beklenen JSON biçiminde değil",
        }
    der = _kart_profil.derle_karakter(ham, varsayilan_tur=b.get("mevcut_tur") or "", baslik_gerekli=False, esnek=True)
    if not der:
        return None, {
            "gecti": False,
            "sorunlar": [{"kural": "bos_alan", "mesaj_en": "Empty character fields.", "mesaj_tr": "Karakter alanları boş"}],
            "geri_bildirim_en": "Self-check failed. Fill every required visual field in English and Turkish.",
            "neden_tr": "Karakter alanları boş",
        }

    denetim = _tarif_denetim.denetle(
        der,
        tur=der["tur"],
        donem=b["donem"],
        yasakli_terimler=b["yasakli_terimler"],
        mekan_kartlari=b["mekan_kartlari"],
        kardes_kartlar=b["kardes_kartlar"],
        kaynak_tarif=text,
        item_id=item_id,
        etiket_tr=b.get("etiket_tr") or "",
        desc_tr=der["desc_tr"],
    )

    # Dolu her Ingilizce alanin Turkce karsiligi da dolu olmali
    eksik_tr = [
        a for a in _kart_profil.KARAKTER_GORSEL_ALANLARI
        if der["alanlar"].get(a, "").lower() not in _kart_profil.BOS_DEGERLER
        and not str(der["alanlar_tr"].get(a) or "").strip()
    ]
    if eksik_tr:
        tr_sorun = {
            "kural": "bos_alan_tr",
            "mesaj_en": f"Missing Turkish `_tr` twin for fields: {', '.join(eksik_tr)}. Fill every `_tr` field in natural Turkish.",
            "mesaj_tr": f"Eksik Türkçe karşılık alanları: {', '.join(eksik_tr)}",
        }
        sorunlar = [*denetim["sorunlar"], tr_sorun]
        denetim = {
            "gecti": False,
            "sorunlar": sorunlar,
            "geri_bildirim_en": "Self-check failed. Fix every issue below and return the complete valid JSON again:\n"
            + "\n".join(f"- {s['mesaj_en']}" for s in sorunlar),
            "neden_tr": "; ".join(dict.fromkeys(s["mesaj_tr"] for s in sorunlar)),
        }

    onerilen = list(dict.fromkeys(
        str(k).strip() for k in (ham.get("onerilen_alanlar") or [])
        if str(k).strip() in _kart_profil.KARAKTER_GORSEL_ALANLARI
    ))
    ayiklanan = list(dict.fromkeys(
        str(x).strip() for x in (ham.get("ayiklanan") or [])
        if str(x).strip()
    ))
    cikti = {
        "text": der["desc_en"],
        "desc_tr": der["desc_tr"],
        "tur": der["tur"],
        "alanlar": der["alanlar"],
        "alanlar_tr": der["alanlar_tr"],
        "onerilen_alanlar": onerilen,
        "ayiklanan": ayiklanan,
    }
    return cikti, denetim


def structure_character(
    text: str,
    *,
    film_dir: Path | None = None,
    item_id: str = "",
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Yonetmenin Turkce karakter metnini 13 alanli Karakter Kimlik Kilidi semasina ayristirir.
    `_tarif_denetim.denetle(...)` duserse modele BIR KEZ Ingilizce geri bildirimle tekrar sorar;
    yine duserse hicbir sey yazmaz ve HTTP 422 ile acik Turkce `detail` dondurur."""
    text = (text or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="Metin bos.")
    if len(text) > MAX_METIN:
        raise HTTPException(status_code=422, detail=f"Metin en fazla {MAX_METIN} karakter olmali.")
    item_id = (item_id or "").strip()
    if item_id and not AD_RE.match(item_id):
        raise HTTPException(status_code=422, detail="Kısa ad yalnız küçük harf, rakam ve alt çizgi içermeli.")

    b = _proje_baglami(film_dir, item_id)
    mesajlar: list[dict[str, str]] = [
        {"role": "system", "content": KARAKTER_YAPILANDIR_SISTEM},
        *_ornek_mesajlari(),
        {"role": "user", "content": _yapilandir_kullanici_mesaji(text, item_id, b)},
    ]
    govde = {
        "model": _yorumcu.hikaye_modeli(),
        "temperature": 0,
        "max_tokens": 1400,
        "messages": mesajlar,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "karakter_yapilandir", "strict": True, "schema": KARAKTER_YAPILANDIR_SEMA},
        },
    }

    ham, ham_metin = _cagir_llm(govde, gonder)
    cikti, denetim = _ayristir_ve_denetle(ham, text, item_id, b)
    if denetim["gecti"] and cikti is not None:
        return cikti

    # Oz-denetim dustu: modele BIR KEZ Ingilizce geri bildirimle tekrar sor
    govde2 = {
        **govde,
        "messages": [
            *mesajlar,
            {"role": "assistant", "content": ham_metin},
            {"role": "user", "content": denetim["geri_bildirim_en"]},
        ],
    }
    ham2, _ = _cagir_llm(govde2, gonder)
    cikti2, denetim2 = _ayristir_ve_denetle(ham2, text, item_id, b)
    if denetim2["gecti"] and cikti2 is not None:
        return cikti2

    raise HTTPException(
        status_code=422,
        detail=denetim2["neden_tr"] or "Karakter tarifi öz-denetimden geçemedi.",
    )


def unload_model() -> None:
    _yorumcu.hikaye_bosalt()
