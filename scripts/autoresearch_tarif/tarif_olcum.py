"""Autoresearch olcumu: karakter tarifi sistem istemini (cast_ai.KARAKTER_YAPILANDIR_SISTEM) sabit bir not setiyle puanlar.

Kilitli: bu dosya, notlar.json, _tarif_denetim.py ve cast_ai.py'nin istem blogu disindaki her satir.
Dongu yalniz KARAKTER_YAPILANDIR_SISTEM metnini degistirir; bekci (`bekci_kontrol`) baska bir degisiklik gorurse olcum calismaz.
Ilk yanit puanlanir (oz-denetim tekrari yok), boylece istemin kendi kalitesi olculur.
Model: FF_PROMPT_* BYOK ucu (yerel GPU yok). Anahtar ortamdan okunur, hicbir yere yazilmaz.
Filmler/ okunmaz; STUDIO_FILMS_DIR bos bir gecici klasore yonlendirilir.

Kullanim: python scripts/autoresearch_tarif/tarif_olcum.py --set egitim --etiket "taban"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

KOK = Path(__file__).resolve().parents[2]
BURASI = Path(__file__).resolve().parent
NOTLAR = BURASI / "notlar.json"
SONUCLAR = BURASI / "results.tsv"
TABAN_ETIKET = "bc08a03"
CAST_AI = "skills/sinema-studyo/scripts/_karakter_yapilandir.py"
IZINLI_DIZIN = "scripts/autoresearch_tarif/"
ISTEM_BLOK = re.compile(r"KARAKTER_YAPILANDIR_SISTEM = \(\n.*?\n\)\n", re.S)
PARALEL = 2

AGIRLIK = {"gecti": 0.30, "tur": 0.15, "temiz": 0.15, "sizinti_yok": 0.15, "ayiklanan": 0.10, "ayrinti": 0.15}
SIZINTI_KURALLARI = {"mekan_eylem_hava", "turkce_sizinti"}
KURAL_TAVANI = 4


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(KOK), *args], check=True, capture_output=True, text=True).stdout


def bekci_kontrol() -> None:
    """Istem blogu disinda hicbir kilitli dosya degismemis olmali."""
    degisen = [s for s in _git("diff", "--name-only", TABAN_ETIKET).splitlines() if s]
    degisen += [s[3:] for s in _git("status", "--porcelain", "-uall").splitlines() if s[3:] not in degisen]
    yabanci = [d for d in degisen if d != CAST_AI and not d.startswith(IZINLI_DIZIN)]
    if yabanci:
        sys.exit(f"BEKCI: izin disi degisiklik: {yabanci}")
    taban = ISTEM_BLOK.sub("", _git("show", f"{TABAN_ETIKET}:{CAST_AI}"), count=1)
    simdi = ISTEM_BLOK.sub("", (KOK / CAST_AI).read_text(encoding="utf-8"), count=1)
    if taban != simdi:
        sys.exit("BEKCI: cast_ai.py istem blogu disinda degismis.")


def _hazirla() -> tuple[Any, Any, Any]:
    os.environ["STUDIO_FILMS_DIR"] = tempfile.mkdtemp(prefix="ar-tarif-films-")
    sys.path.insert(0, str(KOK))
    from gui.backend import cast_ai  # noqa: PLC0415
    import _prompt_saglayici  # noqa: PLC0415

    uc = _prompt_saglayici.ayar()
    if uc is None:
        sys.exit("FF_PROMPT_BASE_URL / FF_PROMPT_MODEL / FF_PROMPT_API_KEY ortamda yok; olcum BYOK ucu ister.")
    return cast_ai, _prompt_saglayici, uc


def _baglam(not_: dict[str, Any]) -> dict[str, Any]:
    return {
        "donem": not_["donem"], "yasakli_terimler": [], "mekan_kartlari": list(not_["mekanlar"]),
        "kardes_kartlar": {}, "sahneler": [], "planlar": [], "hikaye": [], "mevcut_en": "",
        "etiket_tr": "", "mevcut_tur": "",
    }


def _ayrinti_kontrol(korunmali: list[list[str]], desc_en: str, cikti_var: bool) -> tuple[float, list[str]]:
    if not korunmali:
        return (1.0 if cikti_var else 0.0), []
    if not cikti_var:
        return 0.0, [alts[0] for alts in korunmali if alts]
    metin = desc_en.lower()
    eksik: list[str] = []
    for alts in korunmali:
        if not alts:
            continue
        if not any(re.search(rf"(?<!\w){re.escape(a.lower())}(?!\w)", metin) for a in alts):
            eksik.append(alts[0])
    toplam = sum(1 for alts in korunmali if alts)
    return ((toplam - len(eksik)) / toplam if toplam else 1.0), eksik


def _puanla(not_: dict[str, Any], cikti: dict[str, Any] | None, denetim: dict[str, Any]) -> dict[str, Any]:
    kurallar = sorted({s["kural"] for s in denetim.get("sorunlar", [])})
    ayiklanan = (cikti or {}).get("ayiklanan") or []
    desc_en = (cikti or {}).get("text", "")
    ayrinti_puan, eksik_ayrinti = _ayrinti_kontrol(not_.get("korunmali") or [], desc_en, cikti is not None)
    parca = {
        "gecti": 1.0 if denetim.get("gecti") and cikti else 0.0,
        "tur": 1.0 if cikti and cikti.get("tur") == not_["beklenen_tur"] else 0.0,
        "temiz": max(0.0, 1.0 - len(kurallar) / KURAL_TAVANI),
        "sizinti_yok": 0.0 if SIZINTI_KURALLARI & set(kurallar) else 1.0,
        "ayiklanan": 1.0 if bool(ayiklanan) == bool(not_["ayiklanmali"]) else 0.0,
        "ayrinti": ayrinti_puan,
    }
    if cikti is None:
        parca = {k: 0.0 for k in parca}
    puan = sum(AGIRLIK[k] * v for k, v in parca.items())
    return {
        "id": not_["id"], "puan": round(puan, 3), "parca": parca, "kurallar": kurallar,
        "tur": (cikti or {}).get("tur"), "kelime": len(str(desc_en).split()),
        "ayiklanan": ayiklanan, "desc_en": desc_en, "eksik_ayrinti": eksik_ayrinti,
    }


def _olc_bir(cast_ai: Any, saglayici: Any, uc: Any, not_: dict[str, Any]) -> dict[str, Any]:
    b = _baglam(not_)
    govde = {
        "model": uc.model, "temperature": 0, "max_tokens": 1400,
        "messages": [
            {"role": "system", "content": cast_ai.KARAKTER_YAPILANDIR_SISTEM},
            *cast_ai._ornek_mesajlari(),
            {"role": "user", "content": cast_ai._yapilandir_kullanici_mesaji(not_["metin"], not_["id"], b)},
        ],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "karakter_yapilandir", "strict": True, "schema": cast_ai.KARAKTER_YAPILANDIR_SEMA}},
    }
    yanit = None
    for bekle in (2, 5, None):
        try:
            yanit = saglayici.sohbet(govde, uc)
            break
        except (saglayici.SaglayiciHatasi, urllib.error.URLError) as exc:
            kod = str(getattr(exc, "kod", "?")) if isinstance(exc, saglayici.SaglayiciHatasi) else "URLError"
            if bekle is None:
                return {**_puanla(not_, None, {}), "hata": f"{type(exc).__name__}({kod})", "saglayici_hata": kod}
            time.sleep(bekle)
    try:
        ham = json.loads(yanit["choices"][0]["message"]["content"])
        cikti, denetim = cast_ai._ayristir_ve_denetle(ham, not_["metin"], not_["id"], b)
    except Exception as exc:  # noqa: BLE001  (olcum: ilk yanit ayristirma/sema hatasi sifir puandir, tekrarlanmaz)
        return {**_puanla(not_, None, {}), "hata": type(exc).__name__}
    return _puanla(not_, cikti, denetim)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["egitim", "ayrilmis", "hepsi"], default="egitim")
    ap.add_argument("--etiket", required=True)
    ap.add_argument("--ayrinti", action="store_true")
    arg = ap.parse_args()

    bekci_kontrol()
    cast_ai, saglayici, uc = _hazirla()
    notlar = [n for n in json.loads(NOTLAR.read_text(encoding="utf-8"))["notlar"]
              if arg.set == "hepsi" or n["set"] == arg.set]
    bas = time.time()
    with ThreadPoolExecutor(PARALEL) as havuz:
        sonuclar = list(havuz.map(lambda n: _olc_bir(cast_ai, saglayici, uc, n), notlar))
    hatali = [(s["id"], s["saglayici_hata"]) for s in sonuclar if s.get("saglayici_hata")]
    if hatali:
        detay = ", ".join(f"{nid}={kod}" for nid, kod in hatali)
        print(f"GECERSIZ: saglayici hatasi ({detay})")
        sys.exit(3)
    ort = round(sum(s["puan"] for s in sonuclar) / len(sonuclar), 4)
    gecme = round(sum(s["parca"]["gecti"] for s in sonuclar) / len(sonuclar), 3)
    sizinti = sum(1 for s in sonuclar if s["parca"]["sizinti_yok"] == 0.0)
    commit = _git("rev-parse", "--short", "HEAD").strip()
    if not SONUCLAR.exists():
        SONUCLAR.write_text("zaman\tcommit\tset\tpuan\tgecme\tsizinti\tsure_sn\tetiket\n", encoding="utf-8")
    with SONUCLAR.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')}\t{commit}\t{arg.set}\t{ort}\t{gecme}\t{sizinti}\t{round(time.time() - bas)}\t{arg.etiket}\n")
    for s in sonuclar:
        satir = (
            f"{s['id']:<16} {s['puan']:.3f} tur={s['tur']} kelime={s['kelime']} "
            f"kurallar={','.join(s['kurallar']) or '-'} eksik={','.join(s['eksik_ayrinti']) or '-'}"
        )
        print(satir + (f" HATA={s['hata']}" if s.get("hata") else ""))
        if arg.ayrinti:
            print(f"    ayiklanan={s['ayiklanan']}\n    {s['desc_en']}")
    print(f"ORTALAMA {arg.set}: puan={ort} gecme={gecme} sizinti={sizinti} sure={round(time.time() - bas)}sn")


if __name__ == "__main__":
    main()
