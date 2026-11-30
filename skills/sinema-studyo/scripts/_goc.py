#!/usr/bin/env python3
"""sinema-studyo sema gocu: v3 oncesi filmleri yeni semaya tasir.

Kullanim:
  sinema.py goc <film>                 # VARSAYILAN: kuru kosu, hicbir sey yazmaz, rapor basar
  sinema.py goc <film> --uygula        # yedek alir (<film>/.goc_yedek/<zaman>/) sonra yazar
  sinema.py goc <film> --geri-al       # son yedekten byte-esdeger geri yukler

Gocun yaptiklari:
  - continuity.json + senaryo.json: schema_version; continuity: asset_states, spatial_layouts varsayilanlari
  - 01_bible/look_dna.json: bible'dan (05-look-bible.md) uretilir, ACIK (kilitli=False); asla otomatik kilitlenmez
  - 03_previz/coverage_map.json: _lining ile hesaplanir (yoksa)
  - 03_previz/blender/*_set_*.blend -> continuity.locations[<id>].master_blend; yalniz belirsizlik yoksa yazilir,
    aksi halde rapordaki 'karar_gerekli' listesinde kalir (yonetmen/kullanici karar verir).
Idempotent: ikinci --uygula degisecek bir sey bulmaz ve yedek acmaz.
"""
import argparse
import copy
import datetime
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lining  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402

SEMA_SURUMU = "2.0"
YEDEK_KLASORU = ".goc_yedek"
MANIFEST = "manifest.json"
CONT_REL = "continuity.json"
SENARYO_REL = "02_senaryo/senaryo.json"
DNA_REL = "01_bible/look_dna.json"
COVERAGE_REL = "03_previz/coverage_map.json"
BLENDER_REL = "03_previz/blender"

# TR <-> EN es anlam gruplari (el yapimi set adlari ile mekan kimlikleri arasinda kopru).
_ES_GRUPLAR = [
    {"guverte", "deck"}, {"kamara", "cabin"}, {"tersane", "boatyard", "shipyard", "dockyard"},
    {"halic", "gulf", "bay", "harbor", "harbour"}, {"kiyi", "quay", "shore"}, {"deniz", "sea"},
]


def _kanon(token: str) -> str:
    for g in _ES_GRUPLAR:
        if token in g:
            return sorted(g)[0]
    return token


def _tokenlar(metin: str) -> set[str]:
    return {_kanon(t) for t in metin.lower().replace("-", "_").split("_") if len(t) >= 4}


def _set_adayi_tokenlari(stem: str) -> set[str]:
    kalan = stem.lower().split("_set_", 1)[-1]
    return _tokenlar(kalan)


def _json_dosya(film: Path, rel: str):
    yol = film / rel
    if not yol.is_file():
        return None
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def master_esleme_oner(film: Path, continuity: dict) -> dict:
    """Mekan kimlikleri ile 03_previz/blender/*_set_*.blend dosyalarini eslestirir.

    Doner: {"kesin": {loc_id: rel}, "karar_gerekli": [{"mekan", "adaylar", "neden"}], "eslesmeyen": [loc_id]}.
    Kesin = mekanin tek en yuksek puanli adayi var VE o dosya baska mekana da aday degil.
    """
    locs = continuity.get("locations") if isinstance(continuity.get("locations"), dict) else {}
    klasor = film / BLENDER_REL
    setler = sorted(klasor.glob("*_set_*.blend")) if klasor.is_dir() else []
    set_tok = {f.name: _set_adayi_tokenlari(f.stem) for f in setler}

    adaylar: dict[str, list[str]] = {}
    for loc_id, loc in locs.items():
        acik = str((loc or {}).get("master_blend") or "").strip() if isinstance(loc, dict) else ""
        if acik and (film / acik).is_file():
            continue  # zaten tanimli ve dosya var
        lt = _tokenlar(str(loc_id))
        puan = {ad: len(lt & tok) for ad, tok in set_tok.items() if lt & tok}
        if puan:
            en = max(puan.values())
            adaylar[loc_id] = sorted(ad for ad, p in puan.items() if p == en)

    talep: dict[str, list[str]] = {}
    for loc_id, adlar in adaylar.items():
        for ad in adlar:
            talep.setdefault(ad, []).append(loc_id)

    kesin, karar = {}, []
    for loc_id, adlar in sorted(adaylar.items()):
        if len(adlar) == 1 and len(talep[adlar[0]]) == 1:
            kesin[loc_id] = f"{BLENDER_REL}/{adlar[0]}"
        else:
            neden = "birden fazla aday" if len(adlar) > 1 else f"{adlar[0]} birden fazla mekana aday: {talep[adlar[0]]}"
            karar.append({"mekan": loc_id, "adaylar": [f"{BLENDER_REL}/{a}" for a in adlar], "neden": neden})
    eslesmeyen = sorted(
        l for l, v in locs.items()
        if l not in adaylar and not (isinstance(v, dict) and str(v.get("master_blend") or "").strip())
    )
    return {"kesin": kesin, "karar_gerekli": karar, "eslesmeyen": eslesmeyen}


# ---------------------------------------------------------------- donusumler (saf, yeni nesne doner)
def _continuity_donustur(veri: dict, kesin: dict) -> dict:
    yeni = copy.deepcopy(veri)
    yeni.setdefault("schema_version", SEMA_SURUMU)
    if not isinstance(yeni.get("asset_states"), dict):
        yeni["asset_states"] = {}
    if not isinstance(yeni.get("spatial_layouts"), dict):
        yeni["spatial_layouts"] = {}
    locs = yeni.get("locations") if isinstance(yeni.get("locations"), dict) else {}
    for loc_id, rel in kesin.items():
        kayit = locs.get(loc_id)
        if isinstance(kayit, dict):
            if not str(kayit.get("master_blend") or "").strip():
                kayit["master_blend"] = rel
        elif isinstance(kayit, str):  # eski duz metin bicimi
            locs[loc_id] = {"description": kayit, "master_blend": rel}
    return yeni


def _senaryo_donustur(veri: dict) -> dict:
    yeni = copy.deepcopy(veri)
    yeni.setdefault("schema_version", SEMA_SURUMU)
    return yeni


def _dna_uret(film: Path) -> dict | None:
    """Bible'dan (veya mevcut dosyadan) Look DNA; kilitli=False. Bible bossa None."""
    veri = _look_dna.yukle(film)
    if not veri:
        return None
    veri = copy.deepcopy(veri)
    veri.setdefault("schema_version", _look_dna.SCHEMA_VERSION)
    veri["kilitli"] = False
    veri.setdefault("kilit_notu", "")
    veri.setdefault("kilit_tarihi", "")
    yd = veri.setdefault("yonetmen_dili", {})
    if isinstance(yd, dict):
        isim_var = any(
            _look_dna._isik_cevirici.yonetmen_adi_tara(m) for _, m in _look_dna._tum_metin_alanlari(veri)
        )
        yd["isim_yasagi_dogrulandi"] = not isim_var
    return veri


def plan_olustur(film: Path) -> dict:
    """Okuma-yalniz: ne degisecegini hesaplar. {'degisiklikler': [...], 'yeni_icerik': {rel: obj}, ...}."""
    cont = _json_dosya(film, CONT_REL)
    sen = _json_dosya(film, SENARYO_REL)
    eslesme = master_esleme_oner(film, cont if isinstance(cont, dict) else {})
    yeni_icerik: dict[str, dict] = {}
    degisiklikler: list[dict] = []

    if isinstance(cont, dict):
        yeni = _continuity_donustur(cont, eslesme["kesin"])
        if yeni != cont:
            yeni_icerik[CONT_REL] = yeni
            ek = [k for k in ("schema_version", "asset_states", "spatial_layouts") if k not in cont]
            degisiklikler.append({
                "dosya": CONT_REL, "islem": "guncelle", "eklenen_alanlar": ek,
                "master_blend_yazilacak": eslesme["kesin"],
            })
    if isinstance(sen, dict):
        yeni = _senaryo_donustur(sen)
        if yeni != sen:
            yeni_icerik[SENARYO_REL] = yeni
            degisiklikler.append({"dosya": SENARYO_REL, "islem": "guncelle", "eklenen_alanlar": ["schema_version"]})

    notlar: list[str] = []
    if not (film / DNA_REL).exists():
        dna = _dna_uret(film)
        if dna is None:
            notlar.append("look_dna.json uretilemedi: 01_bible/05-look-bible.md bos/yok")
        else:
            yeni_icerik[DNA_REL] = dna
            degisiklikler.append({"dosya": DNA_REL, "islem": "olustur", "kilitli": False, "kaynak": "05-look-bible.md"})
    if not (film / COVERAGE_REL).exists():
        if (film / SENARYO_REL).is_file() and (film / "03_previz/shotlist.json").is_file():
            yeni_icerik[COVERAGE_REL] = _lining.lining_hesapla(film)
            degisiklikler.append({"dosya": COVERAGE_REL, "islem": "olustur", "kaynak": "_lining"})
        else:
            notlar.append("coverage_map.json uretilemedi: senaryo.json veya shotlist.json yok")
    return {
        "degisiklikler": degisiklikler, "yeni_icerik": yeni_icerik,
        "karar_gerekli": eslesme["karar_gerekli"], "eslesmeyen_mekanlar": eslesme["eslesmeyen"],
        "notlar": notlar,
    }


def rapor(film: Path, plan: dict, uygulandi: bool = False, yedek: str | None = None) -> dict:
    return {
        "film": str(film),
        "mod": "uygulandi" if uygulandi else "kuru_kosu (hicbir sey yazilmadi)",
        "degisecek_dosya_sayisi": len(plan["degisiklikler"]),
        "degisiklikler": plan["degisiklikler"],
        "karar_gerekli": plan["karar_gerekli"],
        "eslesmeyen_mekanlar": plan["eslesmeyen_mekanlar"],
        "notlar": plan["notlar"],
        "yedek": yedek,
        "ozet_tr": (
            "Gocle degisecek bir sey yok (film guncel)." if not plan["degisiklikler"]
            else f"{len(plan['degisiklikler'])} dosya degisecek; karar gerekli: {len(plan['karar_gerekli'])} mekan."
        ),
    }


# ---------------------------------------------------------------- yedek / geri al
def _yedek_kok(film: Path) -> Path:
    return film / YEDEK_KLASORU


def yedek_al(film: Path, rels_mevcut: list[str], rels_yeni: list[str]) -> Path:
    damga = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    hedef = _yedek_kok(film) / damga
    hedef.mkdir(parents=True, exist_ok=False)
    for rel in rels_mevcut:
        kaynak = film / rel
        h = hedef / "dosyalar" / rel
        h.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kaynak, h)
    (hedef / MANIFEST).write_text(
        json.dumps({"zaman": damga, "yedeklenen": rels_mevcut, "yeni_olusturulan": rels_yeni}, indent=2) + "\n",
        encoding="utf-8",
    )
    return hedef


def uygula(film: Path, plan: dict) -> Path | None:
    yeni = plan["yeni_icerik"]
    if not yeni:
        return None
    mevcut = sorted(r for r in yeni if (film / r).exists())
    olusacak = sorted(r for r in yeni if not (film / r).exists())
    yedek = yedek_al(film, mevcut, olusacak)
    for rel, icerik in yeni.items():
        _ortak.json_guncelle(film / rel, lambda _eski, v=icerik: copy.deepcopy(v), varsayilan={})
    return yedek


def geri_al(film: Path) -> dict:
    kok = _yedek_kok(film)
    yedekler = sorted(d for d in kok.iterdir() if (d / MANIFEST).is_file()) if kok.is_dir() else []
    if not yedekler:
        _ortak.hata(f"geri alinacak yedek yok: {kok}")
    son = yedekler[-1]
    man = json.loads((son / MANIFEST).read_text(encoding="utf-8"))
    for rel in man["yedeklenen"]:
        kaynak = son / "dosyalar" / rel
        with _ortak.dosya_kilidi(film / rel):
            shutil.copy2(kaynak, film / rel)
    silinen = []
    for rel in man["yeni_olusturulan"]:
        p = film / rel
        if p.is_file():
            p.unlink()
            silinen.append(rel)
    return {"geri_yuklenen": man["yedeklenen"], "silinen_yeni_dosyalar": silinen, "yedek": str(son)}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sinema.py goc", description="v3 sema gocu (varsayilan kuru kosu)")
    p.add_argument("film")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--uygula", action="store_true", help="degisiklikleri yedek alarak yaz")
    g.add_argument("--geri-al", dest="geri_al", action="store_true", help="son yedekten geri yukle")
    return p


def main(argv=None) -> None:
    a = _parser().parse_args(argv)
    film = Path(a.film).resolve()
    if not film.is_dir():
        _ortak.hata(f"film klasoru yok: {film}")
    if a.geri_al:
        print(json.dumps(geri_al(film), ensure_ascii=False, indent=2))
        return
    plan = plan_olustur(film)
    yedek = uygula(film, plan) if a.uygula else None
    print(json.dumps(rapor(film, plan, bool(a.uygula), str(yedek) if yedek else None), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
