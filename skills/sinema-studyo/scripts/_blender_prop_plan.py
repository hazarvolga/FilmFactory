"""Parametrik donel simetrik prop plani (saf Python, bpy gerektirmez).

`_blender_prop.py` (Blender icinde) bu plani okuyup adli parcalar, metre birimi, taban ortasi pivot (z=0)
ve PBR malzemelerle gercek .glb uretir. Desteklenen arketipler: kum_saati, surahi, sise, namlu, sutun, fener.
"""
import math
import re

TIPLER = ("kum_saati", "surahi", "sise", "namlu", "sutun", "fener")

_TIP_ANAHTAR = (
    ("kum_saati", ("hourglass", "sand timer", "kum saati", "kum_saati")),
    ("surahi", ("pitcher", "ewer", "jug", "surahi", "sürahi", "ibrik")),
    ("sise", ("bottle", "flask", "decanter", "vase", "vazo", "sise", "şişe", "kadeh", "goblet")),
    ("namlu", ("cannon", "barrel", "howitzer", "namlu", "topu", "top_")),
    ("fener", ("lantern", "lamp", "fener", "kandil")),
    ("sutun", ("pillar", "column", "baluster", "sutun", "sütun", "direk")),
)

_VARSAYILAN_YUKSEKLIK = {
    "kum_saati": 0.28,
    "surahi": 0.30,
    "sise": 0.28,
    "namlu": 2.40,   # yatay uzunluk (m)
    "sutun": 2.60,
    "fener": 0.34,
}

PBR_PALET = {
    "cam": {"base_color": [0.92, 0.96, 0.97, 1.0], "metallic": 0.0, "roughness": 0.04, "transmission": 0.95, "ior": 1.52},
    "pirinc": {"base_color": [0.72, 0.54, 0.22, 1.0], "metallic": 0.92, "roughness": 0.30, "transmission": 0.0, "ior": 1.45},
    "bronz": {"base_color": [0.24, 0.22, 0.16, 1.0], "metallic": 0.88, "roughness": 0.42, "transmission": 0.0, "ior": 1.45},
    "ahsap_acik": {"base_color": [0.62, 0.44, 0.24, 1.0], "metallic": 0.0, "roughness": 0.52, "transmission": 0.0, "ior": 1.45},
    "ahsap_koyu": {"base_color": [0.20, 0.12, 0.07, 1.0], "metallic": 0.0, "roughness": 0.55, "transmission": 0.0, "ior": 1.45},
    "seramik_beyaz": {"base_color": [0.92, 0.91, 0.88, 1.0], "metallic": 0.0, "roughness": 0.14, "transmission": 0.0, "ior": 1.50},
    "seramik_koyu": {"base_color": [0.36, 0.24, 0.18, 1.0], "metallic": 0.0, "roughness": 0.28, "transmission": 0.0, "ior": 1.50},
    "demir": {"base_color": [0.16, 0.16, 0.17, 1.0], "metallic": 0.85, "roughness": 0.48, "transmission": 0.0, "ior": 1.45},
    "kum": {"base_color": [0.78, 0.62, 0.28, 1.0], "metallic": 0.0, "roughness": 0.88, "transmission": 0.0, "ior": 1.45},
    "tas": {"base_color": [0.58, 0.55, 0.50, 1.0], "metallic": 0.0, "roughness": 0.78, "transmission": 0.0, "ior": 1.45},
}


def _metin(ad, kayit):
    if isinstance(kayit, dict):
        parcalar = [ad, kayit.get("description") or "", kayit.get("tr") or "", kayit.get("lock_tokens") or ""]
        return " ".join(str(x) for x in parcalar if x).lower()
    return f"{ad} {kayit or ''}".lower()


def tip_cikar(ad, kayit=None):
    """Prop kimligi ve tarifinden donel simetrik arketipi secer."""
    t = _metin(ad, kayit)
    for tip, anahtarlar in _TIP_ANAHTAR:
        if any(k in t for k in anahtarlar):
            return tip
    return "sise"


def yukseklik_cikar(kayit, tip):
    """boyut_m veya metindeki cm/m degerinden metre olcusunu cikarir."""
    if isinstance(kayit, dict):
        bm = kayit.get("boyut_m") or {}
        if isinstance(bm, dict):
            for k in ("yukseklik", "uzunluk", "height", "length"):
                v = bm.get(k)
                if isinstance(v, (int, float)) and 0.02 <= float(v) <= 20.0:
                    return round(float(v), 4)
    t = _metin("", kayit)
    m_cm = re.search(r"\b(\d+(?:[.,]\d+)?)\s*cm\b", t)
    if m_cm:
        val = float(m_cm.group(1).replace(",", ".")) / 100.0
        if 0.03 <= val <= 5.0:
            return round(val, 4)
    m_m = re.search(r"\b(\d+(?:[.,]\d+)?)\s*m(?:\s+(?:tall|long|high))?\b", t)
    if m_m:
        val = float(m_m.group(1).replace(",", "."))
        if 0.05 <= val <= 15.0:
            return round(val, 4)
    return _VARSAYILAN_YUKSEKLIK.get(tip, 0.30)


def _govde_malzeme(t, tip):
    if tip == "kum_saati":
        if any(k in t for k in ("light-oak", "light oak", "oak", "wood", "ahşap", "ahsap", "meşe", "mese")) and "brass" not in t and "pirinç" not in t:
            return "ahsap_acik"
        return "pirinc"
    if tip == "surahi":
        if any(k in t for k in ("white", "porcelain", "beyaz", "ivory", "cream", "ceramic")):
            return "seramik_beyaz"
        if any(k in t for k in ("brass", "pirinç", "gold")):
            return "pirinc"
        return "seramik_koyu"
    if tip == "sise":
        return "cam" if any(k in t for k in ("glass", "cam", "crystal")) else "seramik_beyaz"
    if tip == "namlu":
        return "bronz" if any(k in t for k in ("bronze", "bronz", "brass")) else "demir"
    if tip == "fener":
        return "pirinc" if any(k in t for k in ("brass", "pirinç")) else "demir"
    return "tas" if any(k in t for k in ("stone", "marble", "taş", "tas")) else "ahsap_acik"


def _olcekle(profil, r_olcek, z_olcek):
    return [[round(r * r_olcek, 5), round(z * z_olcek, 5)] for r, z in profil]


def _plan_kum_saati(H, ana_mat):
    R = H * 0.24
    tabla_h = H * 0.085
    ust_z0 = H - tabla_h
    alt_prof = [
        [0.0, 0.0], [R, 0.0], [R, tabla_h * 0.45],
        [R * 0.94, tabla_h * 0.72], [R * 0.88, tabla_h], [0.0, tabla_h],
    ]
    ust_prof = [
        [0.0, ust_z0], [R * 0.88, ust_z0], [R * 0.94, ust_z0 + tabla_h * 0.28],
        [R, ust_z0 + tabla_h * 0.55], [R, H], [0.0, H],
    ]
    # Cift cam hazne + dar bogaz (tek donel profil)
    cam_z0, cam_z1 = tabla_h * 0.96, ust_z0 + tabla_h * 0.04
    cam_h = cam_z1 - cam_z0
    cam_r = R * 0.62
    cam_prof = []
    for i in range(25):
        u = i / 24.0
        z = cam_z0 + u * cam_h
        # 0 ve 1 ucunda tabana oturan, ortada (u=0.5) daralan simetrik kum saati egrisi
        bulge = abs(math.sin(math.pi * u * 2.0)) ** 0.72
        waist = 0.09
        r = cam_r * (waist + (1.0 - waist) * bulge)
        if i == 0 or i == 24:
            r = cam_r * 0.52
        cam_prof.append([round(r, 5), round(z, 5)])

    # Alt ve ust kum kutleleri + ince akis sutunu
    kum_alt = [
        [0.0, cam_z0 + 0.002], [cam_r * 0.50, cam_z0 + 0.002],
        [cam_r * 0.78, cam_z0 + cam_h * 0.14], [cam_r * 0.68, cam_z0 + cam_h * 0.24],
        [cam_r * 0.14, cam_z0 + cam_h * 0.30], [0.0, cam_z0 + cam_h * 0.31],
    ]
    kum_ust = [
        [0.0, cam_z0 + cam_h * 0.51], [cam_r * 0.08, cam_z0 + cam_h * 0.53],
        [cam_r * 0.58, cam_z0 + cam_h * 0.68], [0.0, cam_z0 + cam_h * 0.68],
    ]
    kum_akis = [
        [0.0, cam_z0 + cam_h * 0.29], [cam_r * 0.035, cam_z0 + cam_h * 0.29],
        [cam_r * 0.028, cam_z0 + cam_h * 0.52], [0.0, cam_z0 + cam_h * 0.52],
    ]

    # 4 torna sutun profili (yerel x, y etrafinda)
    sr = R * 0.085
    sutun_prof = [
        [sr * 1.45, tabla_h * 0.95], [sr * 1.25, tabla_h + cam_h * 0.06],
        [sr * 0.85, tabla_h + cam_h * 0.12], [sr * 0.95, tabla_h + cam_h * 0.45],
        [sr * 1.35, tabla_h + cam_h * 0.50], [sr * 0.95, tabla_h + cam_h * 0.55],
        [sr * 0.85, tabla_h + cam_h * 0.88], [sr * 1.25, tabla_h + cam_h * 0.94],
        [sr * 1.45, ust_z0 + tabla_h * 0.05],
    ]
    sutun_r = R * 0.76
    parcalar = [
        {"ad": "alt_tabla", "tur": "lathe", "profil": alt_prof, "segment": 64, "malzeme": ana_mat},
        {"ad": "ust_tabla", "tur": "lathe", "profil": ust_prof, "segment": 64, "malzeme": ana_mat},
        {"ad": "cam_hazne", "tur": "lathe", "profil": cam_prof, "segment": 64, "malzeme": "cam"},
        {"ad": "kum_alt", "tur": "lathe", "profil": kum_alt, "segment": 48, "malzeme": "kum"},
        {"ad": "kum_ust", "tur": "lathe", "profil": kum_ust, "segment": 48, "malzeme": "kum"},
        {"ad": "kum_akis", "tur": "lathe", "profil": kum_akis, "segment": 24, "malzeme": "kum"},
    ]
    for idx in range(4):
        aci = math.radians(45 + idx * 90)
        parcalar.append({
            "ad": f"sutun_{idx + 1}",
            "tur": "lathe",
            "profil": sutun_prof,
            "segment": 32,
            "konum": [round(sutun_r * math.cos(aci), 5), round(sutun_r * math.sin(aci), 5), 0.0],
            "malzeme": ana_mat,
        })
    return parcalar, ["cam", "kum", ana_mat], "dönel simetrik (ön yok)"


def _plan_surahi(H, ana_mat, kulp_ekle=True):
    R = H * 0.27
    prof = _olcekle([
        [0.0, 0.0], [0.58, 0.0], [0.62, 0.04], [0.50, 0.09],
        [0.72, 0.22], [0.98, 0.40], [0.95, 0.56], [0.64, 0.72],
        [0.44, 0.84], [0.46, 0.94], [0.56, 1.0], [0.48, 1.0],
        [0.39, 0.92], [0.38, 0.82],
    ], R, H)
    parcalar = [{"ad": "govde", "tur": "lathe", "profil": prof, "segment": 64, "malzeme": ana_mat}]
    if kulp_ekle:
        kulp_noktalari = [
            [round(R * 0.44, 5), 0.0, round(H * 0.88, 5)],
            [round(R * 1.15, 5), 0.0, round(H * 0.94, 5)],
            [round(R * 1.35, 5), 0.0, round(H * 0.72, 5)],
            [round(R * 1.05, 5), 0.0, round(H * 0.54, 5)],
            [round(R * 0.86, 5), 0.0, round(H * 0.48, 5)],
        ]
        parcalar.append({
            "ad": "kulp",
            "tur": "tube",
            "noktalar": kulp_noktalari,
            "yaricap": round(R * 0.11, 5),
            "malzeme": ana_mat,
        })
    return parcalar, [ana_mat], "emzik -X, kulp +X"


def _plan_namlu(L, ana_mat):
    """Yatay (+Y on) deniz topu namlusu + iki yan kulak (trunnion)."""
    R = L * 0.095
    # (r, y) profili: -L/2 arka topuz (cascabel), +L/2 namlu agzi (+Y ileri)
    ham = [
        [0.0, -0.50], [0.32, -0.49], [0.38, -0.46], [0.22, -0.43],
        [0.95, -0.41], [1.05, -0.39], [0.98, -0.37],
        [0.92, -0.12], [0.98, -0.10], [0.86, -0.08],
        [0.74, 0.22], [0.78, 0.24], [0.68, 0.26],
        [0.62, 0.45], [0.78, 0.48], [0.74, 0.50],
        [0.42, 0.50], [0.40, 0.36], [0.0, 0.36],
    ]
    prof = [[round(r * R, 5), round(y * L, 5)] for r, y in ham]
    tr_r = round(R * 0.34, 5)
    tr_len = round(R * 1.6, 5)
    tr_prof = [[0.0, 0.0], [tr_r, 0.0], [tr_r, tr_len], [0.0, tr_len]]
    parcalar = [
        {"ad": "namlu", "tur": "lathe_y", "profil": prof, "segment": 64, "malzeme": ana_mat},
        {"ad": "kulak_sag", "tur": "lathe_x", "profil": tr_prof, "segment": 24, "konum": [round(R * 0.75, 5), round(-L * 0.06, 5), 0.0], "malzeme": ana_mat},
        {"ad": "kulak_sol", "tur": "lathe_x", "profil": [[r, -x] for r, x in tr_prof], "segment": 24, "konum": [round(-R * 0.75, 5), round(-L * 0.06, 5), 0.0], "malzeme": ana_mat},
    ]
    return parcalar, [ana_mat], "namlu ağzı +Y ileri, arka topuz -Y"


def _plan_fener(H, ana_mat):
    R = H * 0.26
    alt_prof = _olcekle([[0.0, 0.0], [1.0, 0.0], [0.96, 0.08], [0.84, 0.14], [0.0, 0.14]], R, H)
    cam_prof = _olcekle([[0.68, 0.14], [0.72, 0.68], [0.66, 0.68], [0.62, 0.14]], R, H)
    kapak_prof = _olcekle([
        [0.0, 0.68], [0.98, 0.68], [0.92, 0.74], [0.46, 0.88],
        [0.32, 0.94], [0.16, 1.0], [0.0, 1.0],
    ], R, H)
    direk_prof = _olcekle([[0.055, 0.13], [0.055, 0.69]], R, H)
    parcalar = [
        {"ad": "alt_tabla", "tur": "lathe", "profil": alt_prof, "segment": 48, "malzeme": ana_mat},
        {"ad": "cam_silindir", "tur": "lathe", "profil": cam_prof, "segment": 48, "malzeme": "cam"},
        {"ad": "ust_kapak", "tur": "lathe", "profil": kapak_prof, "segment": 48, "malzeme": ana_mat},
    ]
    for idx in range(4):
        aci = math.radians(45 + idx * 90)
        parcalar.append({
            "ad": f"direk_{idx + 1}",
            "tur": "lathe",
            "profil": direk_prof,
            "segment": 16,
            "konum": [round(R * 0.82 * math.cos(aci), 5), round(R * 0.82 * math.sin(aci), 5), 0.0],
            "malzeme": ana_mat,
        })
    return parcalar, [ana_mat, "cam"], "dönel simetrik"


def _plan_sutun(H, ana_mat):
    R = H * 0.11
    prof = _olcekle([
        [0.0, 0.0], [1.35, 0.0], [1.35, 0.06], [1.15, 0.10], [0.95, 0.14],
        [0.86, 0.50], [0.80, 0.86], [1.05, 0.92], [1.30, 0.96], [1.30, 1.0], [0.0, 1.0],
    ], R, H)
    return [{"ad": "sutun_govde", "tur": "lathe", "profil": prof, "segment": 48, "malzeme": ana_mat}], [ana_mat], "dönel simetrik"


def prop_plani(ad, kayit=None, tip=None, yukseklik_m=None):
    """Parametrik Blender prop kurulumu icin tam JSON-uyumlu plan doner."""
    secili_tip = tip if tip in TIPLER else tip_cikar(ad, kayit)
    H = round(float(yukseklik_m), 4) if yukseklik_m is not None else yukseklik_cikar(kayit, secili_tip)
    if H <= 0.01 or H > 30.0:
        raise ValueError(f"Gecersiz yukseklik/uzunluk (m): {H}")
    t = _metin(ad, kayit)
    ana_mat = _govde_malzeme(t, secili_tip)
    if secili_tip == "kum_saati":
        parcalar, mat_adlari, on_yon = _plan_kum_saati(H, ana_mat)
    elif secili_tip == "surahi":
        parcalar, mat_adlari, on_yon = _plan_surahi(H, ana_mat, kulp_ekle=True)
    elif secili_tip == "sise":
        parcalar, mat_adlari, on_yon = _plan_surahi(H, ana_mat, kulp_ekle=False)
    elif secili_tip == "namlu":
        parcalar, mat_adlari, on_yon = _plan_namlu(H, ana_mat)
    elif secili_tip == "fener":
        parcalar, mat_adlari, on_yon = _plan_fener(H, ana_mat)
    else:
        parcalar, mat_adlari, on_yon = _plan_sutun(H, ana_mat)

    malzemeler = {m: dict(PBR_PALET[m]) for m in dict.fromkeys(mat_adlari)}
    return {
        "ad": ad,
        "tip": secili_tip,
        "birim": "m",
        "yukseklik_m": H,
        "pivot": "taban_ortasi",
        "on_yon": on_yon,
        "malzemeler": malzemeler,
        "parcalar": parcalar,
    }
