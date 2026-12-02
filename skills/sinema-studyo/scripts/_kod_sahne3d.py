"""sinema-studyo kod --sablon sahne3d: projenin gercek .glb 3B modellerini Three.js GLTFLoader ile render eder.

Hunyuan3D-2.1-mlx ile uretilen (veya proje klasorune eklenen) .glb dosyalari
01_bible/referans/{nesne,karakter,mekan}/_glb/*.glb altindan otomatik bulunur.
Iskelet animasyonlu (rigged) .glb dosyalari THREE.AnimationMixer ile otomatik oynatilir.
"""

from __future__ import annotations

import base64
import json
import struct
from pathlib import Path

import _kod_mimari

SABLON_HTML = Path(__file__).resolve().parent / "_kod_sahne3d.html"
KAMERALAR = ("orbit", "dolly", "crane", "push_in", "low_angle")
ORTAMLAR = ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi")
ANIM_KLIPLER = ("auto", "walk", "run", "idle")
# standart: nesne/karakter olceginde sahne. yuksek_yapi: kule gibi yuksek mekan modeli kadraja sigar,
# kamera modelin yuksekligine gore gezer, insan olceginde sokak lambalari eklenmez.
KADRAJLAR = ("standart", "yuksek_yapi")
ANIM_BASLANGIC_MAKS_S = 3600.0
# Ana nesne (planin ilk nesnesi) icin renk, isima ve hareket
HAREKETLER = ("sabit", "yukselme", "alcalma", "yorunge")
EMISYON_MAKS = 5.0
HAREKET_MESAFE_VARSAYILAN = 1.5
HAREKET_MESAFE_MAKS = 50.0
RENK_ADLARI = {
    "turuncu": "#ff7a1a", "orange": "#ff7a1a",
    "kirmizi": "#e02020", "red": "#e02020",
    "mavi": "#2a6df4", "blue": "#2a6df4",
    "yesil": "#22b04a", "green": "#22b04a",
    "sari": "#ffd21a", "yellow": "#ffd21a",
    "mor": "#8a3fd1", "purple": "#8a3fd1",
    "pembe": "#ff6fae", "pink": "#ff6fae",
    "beyaz": "#ffffff", "white": "#ffffff",
    "siyah": "#111111", "black": "#111111",
    "gri": "#808080", "gray": "#808080", "grey": "#808080",
    "turkuaz": "#1fc7c7", "cyan": "#1fc7c7",
    "altin": "#e6b422", "gold": "#e6b422",
}
DRACO_UZANTI = "KHR_draco_mesh_compression"
DRACO_KOK = ("examples", "jsm", "libs", "draco", "gltf")

# Her sahne icin en fazla 6 .glb gomulur (HTML bellek guvenligi; GUI upload limiti ile esit: 35 MB)
MAX_GLB = 6
MAX_GLB_BYTES = 35 * 1024 * 1024


def plan_varlik_adlari(shot):
    """Planin basvurdugu varlik kimlikleri (props, characters, location), kucuk harfle."""
    adlar = set()
    if isinstance(shot, dict):
        for k in ("props", "characters"):
            for v in (shot.get(k) or []):
                if str(v).strip():
                    adlar.add(str(v).strip().lower())
        if str(shot.get("location") or "").strip():
            adlar.add(str(shot["location"]).strip().lower())
    return adlar


def glb_varliklari_bul(film_dir, shot=None):
    """Film klasorundeki .glb 3B modelleri listeler.

    Plan bir varliga (props/characters/location) basvuruyorsa YALNIZ eslesen .glb'ler doner: projede ayni
    varlik icin yinelenen model (ornegin turuncu_kure.glb + orange_sphere.glb) sahnede ikinci nesne olmaz.
    Plan hicbir varliga basvurmuyorsa eski davranis: tum .glb'ler (rol sirasiyla).
    """
    film = Path(film_dir)
    ref_kok = film / "01_bible" / "referans"
    if not ref_kok.is_dir():
        return []
    hedef_adlar = plan_varlik_adlari(shot)

    bulunan = []
    gorulen = set()
    gorulen_ad = set()
    gruplar = [("nesne", "object"), ("karakter", "character"), ("mekan", "location")]
    for klasor, rol in gruplar:
        for glb_dir in (ref_kok / klasor / "_glb", ref_kok / klasor):
            if not glb_dir.is_dir():
                continue
            for p in sorted(glb_dir.glob("*.glb")):
                if p.resolve() in gorulen or not p.is_file() or p.stat().st_size == 0 or p.stat().st_size > MAX_GLB_BYTES:
                    continue
                gorulen.add(p.resolve())
                stem_low = p.stem.lower()
                if (rol, stem_low) in gorulen_ad:
                    continue
                gorulen_ad.add((rol, stem_low))
                eslesti = any(h and (h in stem_low or stem_low in h) for h in hedef_adlar)
                bulunan.append({
                    "ad": p.stem,
                    "rol": rol,
                    "path": p,
                    "eslesti": eslesti,
                })
    # Once planla eslesenler, sonra mekan -> nesne -> karakter sirasi
    rol_sira = {"location": 0, "object": 1, "character": 2}
    bulunan.sort(key=lambda x: (0 if x["eslesti"] else 1, rol_sira.get(x["rol"], 9), x["ad"]))
    if hedef_adlar:
        bulunan = [x for x in bulunan if x["eslesti"]]
    return bulunan[:MAX_GLB]


def planli_glb_var_mi(film_dir, shot):
    """Plan bir varliga basvuruyor VE o varligin .glb'si diskte var mi (kod sablonu otomatik secimi)."""
    return bool(plan_varlik_adlari(shot)) and any(v["eslesti"] for v in glb_varliklari_bul(film_dir, shot))


def sablon_otomatik(shot, film_dir, three_var=None):
    """Acik `kod_sablon` yokken sablon: planli varligin .glb'si ve three.js varsa `sahne3d`, yoksa `pafta`."""
    if three_var is None:
        three_var = _kod_mimari.three_yolu() is not None
    return "sahne3d" if three_var and planli_glb_var_mi(film_dir, shot) else "pafta"


def glb_draco_mu(veri):
    """.glb'nin JSON parcasi Draco sikistirmasi kullaniyor mu (bozuk dosyada False)."""
    try:
        sihir, _surum, _uzunluk = struct.unpack_from("<4sII", veri, 0)
        parca_boy, parca_tur = struct.unpack_from("<I4s", veri, 12)
        if sihir != b"glTF" or parca_tur != b"JSON":
            return False
        govde = json.loads(veri[20:20 + parca_boy].decode("utf-8"))
    except (struct.error, ValueError, UnicodeDecodeError):
        return False
    return isinstance(govde, dict) and DRACO_UZANTI in (govde.get("extensionsUsed") or [])


def draco_cozucu():
    """three ile gelen Draco cozucusunu sayfaya gomulecek bicimde dondurur.

    Sayfa file:// ile acildigi icin cozucu agdan ya da diskten cekilemez; base64 gomulur.
    """
    kok = _kod_mimari.THREE_KOK.joinpath(*DRACO_KOK)
    js, wasm = kok / "draco_wasm_wrapper.js", kok / "draco_decoder.wasm"
    if not (js.is_file() and wasm.is_file()):
        raise FileNotFoundError(f"Draco cozucusu bulunamadi: {kok} (depo kokunde `npm install` calistirin)")
    return {
        "js_b64": base64.b64encode(js.read_bytes()).decode("ascii"),
        "wasm_b64": base64.b64encode(wasm.read_bytes()).decode("ascii"),
    }


def _anim_baslangic(ham):
    """Animasyonun plan basindaki saniyesi; verilmemis ya da gecersizse None (animasyon 0'dan doner)."""
    if ham is None or isinstance(ham, bool):
        return None
    try:
        deger = float(ham)
    except (TypeError, ValueError):
        return None
    return deger if 0.0 <= deger <= ANIM_BASLANGIC_MAKS_S else None


def _yazi_konumu(shot):
    """Planin yazi bindirmesi hangi kenarda (sol/sag); yazi yoksa None. Model karsi tarafa kaydirilir."""
    yazi = shot.get("yazi") if isinstance(shot.get("yazi"), dict) else None
    if not yazi or not str(yazi.get("baslik") or "").strip():
        return None
    return "sag" if str(yazi.get("konum") or "").strip().lower() == "sag" else "sol"


def renk_coz(ham):
    """'#ff7a1a', '#f80' ya da TR/EN renk adi -> '#rrggbb'; bos -> None; taninmayan -> ValueError."""
    if ham is None or (isinstance(ham, str) and not ham.strip()):
        return None
    if not isinstance(ham, str):
        raise ValueError(f"sahne3d.nesne_renk metin olmali: {ham!r}")
    v = ham.strip().lower()
    if v in RENK_ADLARI:
        return RENK_ADLARI[v]
    if v.startswith("#") and all(c in "0123456789abcdef" for c in v[1:]):
        if len(v) == 4:
            return "#" + "".join(c * 2 for c in v[1:])
        if len(v) == 7:
            return v
    raise ValueError(f"sahne3d.nesne_renk taninmadi: {ham!r} (#rrggbb ya da {', '.join(sorted(RENK_ADLARI))})")


def _sayi(ham, ad, alt, ust):
    if isinstance(ham, bool):
        raise ValueError(f"sahne3d.{ad} sayi olmali.")
    try:
        v = float(ham)
    except (TypeError, ValueError):
        raise ValueError(f"sahne3d.{ad} sayi olmali: {ham!r}") from None
    if not alt <= v <= ust:
        raise ValueError(f"sahne3d.{ad} {alt:g}..{ust:g} araliginda olmali: {v:g}")
    return v


def nesne_ayarlari_coz(ham):
    """sahne3d sozlugunden ana nesne ayarlari: renk, emisyon, hareket, hareket_mesafe (gecersiz -> ValueError)."""
    ham = ham if isinstance(ham, dict) else {}
    hareket = str(ham.get("hareket") or "sabit").strip().lower()
    if hareket not in HAREKETLER:
        raise ValueError(f"sahne3d.hareket gecersiz: {hareket!r} (secenekler: {', '.join(HAREKETLER)})")
    emisyon = 0.0 if ham.get("emisyon") in (None, "") else _sayi(ham["emisyon"], "emisyon", 0.0, EMISYON_MAKS)
    mesafe = (HAREKET_MESAFE_VARSAYILAN if ham.get("hareket_mesafe") in (None, "")
              else _sayi(ham["hareket_mesafe"], "hareket_mesafe", 0.01, HAREKET_MESAFE_MAKS))
    return {"nesne_renk": renk_coz(ham.get("nesne_renk")), "emisyon": emisyon,
            "hareket": hareket, "hareket_mesafe": mesafe}


def _param_coz(shot):
    ham = shot.get("sahne3d") if isinstance(shot.get("sahne3d"), dict) else {}
    kamera = str(ham.get("kamera") or "").strip().lower()
    if kamera not in KAMERALAR:
        move = str(shot.get("move") or "").lower()
        if "crane" in move or "aerial" in move:
            kamera = "crane"
        elif "push" in move or "zoom" in move:
            kamera = "push_in"
        elif "dolly" in move or "track" in move:
            kamera = "dolly"
        elif "low" in str(shot.get("angle") or "").lower():
            kamera = "low_angle"
        else:
            kamera = "orbit"
    ortam = str(ham.get("ortam") or "gece_sis").strip().lower()
    if ortam not in ORTAMLAR:
        ortam = "gece_sis"
    try:
        suru = max(1, min(24, int(ham.get("suru_sayisi") or 1)))
    except (TypeError, ValueError):
        suru = 1
    anim_klip = str(ham.get("anim_klip") or "auto").strip().lower()
    if anim_klip not in ANIM_KLIPLER:
        anim_klip = "auto"
    kadraj = str(ham.get("kadraj") or "standart").strip().lower()
    if kadraj not in KADRAJLAR:
        kadraj = "standart"
    # ortam_son: plan boyunca isik `ortam`dan bu ortama gecer (yalniz yuksek_yapi kadrajinda etkilidir)
    ortam_son = str(ham.get("ortam_son") or "").strip().lower()
    if ortam_son not in ORTAMLAR or ortam_son == ortam:
        ortam_son = None
    return {"kamera": kamera, "ortam": ortam, "ortam_son": ortam_son, "suru_sayisi": suru, "anim_klip": anim_klip,
            "kadraj": kadraj, "anim_baslangic_s": _anim_baslangic(ham.get("anim_baslangic_s")),
            **nesne_ayarlari_coz(ham)}


def ana_nesne_indeksi(varliklar):
    """Renk/isima/hareketin uygulanacagi ana nesne: ilk 'object' rolu, yoksa ilk karakter, yoksa None (mekan degil)."""
    for rol in ("object", "character"):
        for i, v in enumerate(varliklar):
            if v["rol"] == rol:
                return i
    return None


def html_uret(shot, film_dir, width, height, fps, renk=None, overlay=False, asset_sunucu=None):
    """capture.mjs sozlesmesine uygun Three.js GLTFLoader sahnesi uretir (asset_sunucu varsa HTTP stream, yoksa base64)."""
    three = _kod_mimari.three_yolu()
    if not three:
        raise FileNotFoundError(f"three.js bulunamadi: {_kod_mimari.THREE_KOK} (depo kokunde `npm install` calistirin)")
    sure = max(1.0, float(shot.get("duration_s") or 3.5))
    frames = max(2, int(round(sure * fps)))
    p = _param_coz(shot)

    varliklar = glb_varliklari_bul(film_dir, shot)
    glb_items = []
    draco_gerekli = False
    ana_idx = ana_nesne_indeksi(varliklar)
    for idx, v in enumerate(varliklar):
        veri = v["path"].read_bytes()
        draco_gerekli = draco_gerekli or glb_draco_mu(veri)
        if asset_sunucu is not None:
            url = asset_sunucu.kaydet(v["path"])
            b64 = ""
        else:
            url = ""
            b64 = base64.b64encode(veri).decode("ascii")
        glb_items.append({
            "ad": v["ad"],
            "rol": v["rol"],
            "index": idx,
            "ana": idx == ana_idx,
            "url": url,
            "glb_b64": b64,
        })

    importmap = json.dumps({
        "imports": {
            "three": three.resolve().as_uri(),
            "three/addons/": (_kod_mimari.THREE_KOK / "examples" / "jsm").resolve().as_uri() + "/",
        }
    })
    metin = " ".join(
        str(shot.get(k) or "") for k in ("purpose", "notes_tr", "action", "slugline")
    ).lower()
    s3d = shot.get("sahne3d") if isinstance(shot.get("sahne3d"), dict) else {}
    prosedurel_proplar = []
    if any(k in metin for k in ("karantina", "quarantine", "tabela")):
        prosedurel_proplar.append("karantina_tabelasi")
    if any(k in metin for k in ("bariyer", "barrier", "barikat")):
        prosedurel_proplar.append("bariyer")
    if any(k in metin for k in ("sokak lambasi", "sokak lambası", "sokak_lambasi", "street lamp")):
        prosedurel_proplar.append("sokak_lambasi")
    for oge in (s3d.get("prosedurel_proplar") or []):
        ad = str(oge).strip().lower()
        if ad in ("karantina_tabelasi", "bariyer", "sokak_lambasi") and ad not in prosedurel_proplar:
            prosedurel_proplar.append(ad)
    tabela_metin = str(s3d.get("tabela_metin") or "").strip()[:80]

    cfg = {
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
        "overlay": bool(overlay),
        "kamera": p["kamera"],
        "ortam": p["ortam"],
        "ortam_son": p["ortam_son"],
        "yazi_konum": _yazi_konumu(shot),
        "suru_sayisi": p["suru_sayisi"],
        "anim_klip": p["anim_klip"],
        "kadraj": p["kadraj"],
        "anim_baslangic_s": p["anim_baslangic_s"],
        "nesne_renk": p["nesne_renk"],
        "emisyon": p["emisyon"],
        "hareket": p["hareket"],
        "hareket_mesafe": p["hareket_mesafe"],
        "draco": draco_cozucu() if draco_gerekli else None,
        "baslik": str(shot.get("purpose") or shot.get("id") or "3B Sahne"),
        "tabela_metin": tabela_metin,
        "prosedurel_proplar": prosedurel_proplar,
        "varliklar": glb_items,
    }
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    return SABLON_HTML.read_text(encoding="utf-8").replace("__IMPORTMAP__", importmap).replace("__CFG__", cfg_json)
