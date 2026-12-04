"""Hunyuan3D-2.1 bolge kisiti (vendor/hunyuan3d-mlx/LICENSE, Tencent Hunyuan 3D 2.1 Community License).

Lisans AB, Birlesik Krallik ve Guney Kore'de gecerli degil ("Territory" bu bolgeleri disarida birakir).
Uretim izi `continuity.json` kaydindadir:
- `kaynak_glb`: GLB'yi kim yazdi ("hunyuan3d-2.1" | "blender" | "meshy" | "unity" | "yukleme").
- `glb_turetildigi`: Blender'da duzenlenen GLB'nin Hunyuan3D kokeni (duzenleme lisans kisitini kaldirmaz).
Iz alani olmayan eski filmlerde `<ad>__glb_onizleme` klasoru (yalniz Hunyuan uretimi yazar) "olasi" sayilir.
Rapor uyarisi teslimi durdurmaz; sert kapi degildir.
"""
from pathlib import Path

import _ortak

KAYNAK = "hunyuan3d-2.1"
GRUPLAR = {"characters": "karakter", "locations": "mekan", "objects": "nesne"}
# H3 listesiyle ayni AB/BK/GK ve dunya geneli kodlari; ABD Hunyuan3D lisansinin kapsami icinde.
KAPSAM_DISI = frozenset(_ortak.H3_YASAKLI_BOLGE - {"US", "USA", "ABD"})


def turetilmis_izi(kayit):
    """GLB degistirilirken Hunyuan kokenini tasir (Blender duzenlemesi): {"glb_turetildigi": ...} ya da {}."""
    if not isinstance(kayit, dict):
        return {}
    if kayit.get("kaynak_glb") == KAYNAK or kayit.get("glb_turetildigi") == KAYNAK:
        return {"glb_turetildigi": KAYNAK}
    return {}


def _olasi_eski_uretim(film, klasor, ad, kayit):
    glb = str(kayit.get("glb") or "")
    return ("kaynak_glb" not in kayit and "/_glb/" not in glb
            and (Path(film) / "01_bible" / "referans" / klasor / f"{ad}__glb_onizleme").is_dir())


def glb_kayitlari(film, cont):
    """[{grup, ad, kesin}]: Hunyuan3D ile uretilmis (ya da ondan turetilmis) GLB'si olan kadro kayitlari."""
    sonuc = []
    for grup, klasor in GRUPLAR.items():
        bolum = (cont or {}).get(grup)
        for ad, kayit in (bolum.items() if isinstance(bolum, dict) else []):
            if not isinstance(kayit, dict) or not str(kayit.get("glb") or "").strip():
                continue
            if turetilmis_izi(kayit):
                sonuc.append({"grup": klasor, "ad": ad, "kesin": True})
            elif _olasi_eski_uretim(film, klasor, ad, kayit):
                sonuc.append({"grup": klasor, "ad": ad, "kesin": False})
    return sonuc


def uyari(kayitlar, bolgeler):
    """Bolge kapsam disiysa (ya da belirsizse) tek UYARI satiri; degilse None."""
    if not kayitlar:
        return None
    disarida = sorted(set(bolgeler) & KAPSAM_DISI)
    if bolgeler and not disarida:
        return None
    adlar = ", ".join(f"{k['grup']}:{k['ad']}{'' if k['kesin'] else ' (kaynak kaydi yok, olasi)'}" for k in kayitlar)
    neden = (f"gosterim bolgesi lisans disi: {', '.join(disarida)}" if disarida
             else "gosterim bolgesi belirtilmedi")
    return (f"UYARI: Hunyuan3D-2.1 ile uretilmis GLB kullaniliyor ({adlar}); Tencent Hunyuan 3D 2.1 Community "
            f"License AB, Birlesik Krallik ve Guney Kore'de gecerli degil ({neden}). Bu bolgelerde dagitimdan once "
            "GLB'yi yukleme ya da baska bir 3B yoluyla degistir veya bolgeyi daralt.")
