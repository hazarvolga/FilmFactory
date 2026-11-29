"""Gemi donanimi plani (saf Python/numpy, bpy gerektirmez): meshten direkleri bulur, yelken/seren yerlesimini hesaplar.

`_blender_donanim.py` (Blender icinde) bu plani okuyup geometriyi kurar. Eksenler Blender'in: Z yukari, gemi boyu Y, genislik X.
Olculen (amat-v2 Hunyuan3D kalyonu, 29.11.2026): uc direk y ~ -0.40, 0.00, 0.44; kic (kasara) y>0 tarafinda; menzil ust bantta
merkez hatta direk noktalari sayisiyla ayrisir (stay hatlari tepe z profilini bozar, bu yuzden "en yuksek nokta" degil sayim)."""
import numpy as np

KESIM_ORANI = 0.34          # govde + kasaralarin ustu: z = zmin + 0.34 * boy (kalyonda ~ -0.20)
BANT = (0.5, 0.85)          # direk arama bandi (boyun orani)
KUTU = 0.04                 # y histogram kutusu
AYIRMA_ORANI = 0.15         # iki direk arasi en az bu kadar (gemi uzunlugunun orani)
SERBEST_KAT = {1: 1.0, 2: 0.95, 3: 0.8}
KAT_AGIRLIK = (1.5, 1.15, 0.85)      # asagidan yukari kat yuksekligi agirliklari
KAT_GENISLIK = (1.0, 0.8, 0.62)


def kesim_yuksekligi(noktalar):
    z = np.asarray(noktalar)[:, 2]
    return float(z.min() + KESIM_ORANI * (z.max() - z.min()))


def _yuzde_genislik(x):
    return float(np.percentile(x, 99) - np.percentile(x, 1))


def zemin_levha(noktalar):
    """Hunyuan3D'nin govdenin altinda biraktigi zemin tablasi: en alt %12'de, govdeden belirgin GENIS (1.35x) ince katman.
    Varsa tablanin ust z'sini (altindaki her sey silinir), yoksa None doner."""
    n = np.asarray(noktalar)
    z0, boy = float(n[:, 2].min()), float(n[:, 2].max() - n[:, 2].min())
    kutu = boy / 120
    govde = n[(n[:, 2] >= z0 + 0.15 * boy) & (n[:, 2] < z0 + 0.25 * boy)]
    if len(govde) < 50:
        return None
    esik = 1.35 * _yuzde_genislik(govde[:, 0])
    ust = None
    for k in range(int(0.12 * boy / kutu)):
        bant = n[(n[:, 2] >= z0 + k * kutu) & (n[:, 2] < z0 + (k + 1) * kutu)]
        if len(bant) >= 50 and _yuzde_genislik(bant[:, 0]) > esik:
            ust = z0 + (k + 1) * kutu
    return ust


def guverte_genisligi(noktalar, kesim, levha_z=None):
    """Guverte hizindaki govde genisligi (X): kesimin hemen alti, levha disarida; levha/yelken gibi gurultu sayilmaz."""
    n = np.asarray(noktalar)
    boy = float(n[:, 2].max() - n[:, 2].min())
    alt = (levha_z if levha_z is not None else float(n[:, 2].min()))
    bant = n[(n[:, 2] > max(kesim - 0.10 * boy, alt)) & (n[:, 2] <= kesim)]
    return _yuzde_genislik(bant[:, 0]) if len(bant) else _yuzde_genislik(n[:, 0])


def pruva_yonu(noktalar):
    """Pruvanin Y isareti (-1 ya da +1). Kic kasarasi buyuk bir kutle oldugundan, alt-orta bantta (|x| > 0.1) daha cok
    kose bulunan uc KIC, diger uc pruvadir."""
    n = np.asarray(noktalar)
    z0, boy = n[:, 2].min(), n[:, 2].max() - n[:, 2].min()
    y0, y1 = n[:, 1].min(), n[:, 1].max()
    orta = (y0 + y1) / 2
    bant = (n[:, 2] >= z0 + 0.15 * boy) & (n[:, 2] < z0 + 0.42 * boy) & (np.abs(n[:, 0]) > 0.1)
    uzak = 0.25 * (y1 - y0)
    eksi, arti = int((bant & (n[:, 1] < orta - uzak)).sum()), int((bant & (n[:, 1] > orta + uzak)).sum())
    return -1 if arti > eksi else 1          # kic hangi uctaysa pruva onun tersidir


def direk_bul(noktalar, say=3):
    """Merkez hatta, ust bantta noktalarin y'ye gore yogunlasmasindan direkleri bulur. y'ye gore sirali [{y, x, tepe_z, taban_z}]."""
    n = np.asarray(noktalar, dtype=np.float64)
    z0, z1 = n[:, 2].min(), n[:, 2].max()
    boy = z1 - z0
    tol = 0.07 * (n[:, 0].max() - n[:, 0].min())
    bant = (n[:, 2] > z0 + BANT[0] * boy) & (n[:, 2] < z0 + BANT[1] * boy) & (np.abs(n[:, 0]) < tol)
    if not bant.any():
        return []
    ymin, ymax = n[:, 1].min(), n[:, 1].max()
    kenar = np.arange(ymin, ymax + KUTU, KUTU)
    sayi, kenar = np.histogram(n[bant, 1], bins=kenar)
    puruz = np.convolve(sayi, np.ones(3), mode="same")                    # 3 kutu toplami: direk 1-2 kutuya yayilir
    esik = 0.25 * puruz.max()
    kalan = [i for i in np.argsort(-puruz) if puruz[i] >= esik]
    secilen = []
    for i in kalan:
        yc = kenar[i] + KUTU / 2
        if all(abs(yc - s) >= AYIRMA_ORANI * (ymax - ymin) for s in secilen):
            secilen.append(yc)
        if len(secilen) == say:
            break
    kesim = kesim_yuksekligi(n)
    direkler = []
    for yc in sorted(secilen):
        yakin = (np.abs(n[:, 1] - yc) < 1.5 * KUTU) & (np.abs(n[:, 0]) < tol)
        govde = yakin & bant
        direkler.append({"y": float(n[govde, 1].mean()), "x": float(n[govde, 0].mean()),
                         "tepe_z": float(n[yakin, 2].max()), "taban_z": float(kesim - 0.05)})
    return direkler


def _katlar(direk, guverte_z, genislik, kat_say, genislik_carpani):
    h = direk["tepe_z"] - guverte_z
    z0, z1 = guverte_z + 0.20 * h, direk["tepe_z"] - 0.05 * h
    bosluk = 0.025 * (z1 - z0)
    agirlik = KAT_AGIRLIK[:kat_say]
    yuk = [(z1 - z0 - bosluk * (kat_say - 1)) * a / sum(agirlik) for a in agirlik]
    katlar, z = [], z0
    for k, yk in enumerate(yuk):                                           # asagidan yukari
        w = min(genislik, 0.9 * genislik * genislik_carpani * KAT_GENISLIK[k])
        katlar.append({"z_alt": z, "z_ust": z + yk, "genislik": w, "kabarma": min(0.12, max(0.02, 0.3 * yk)),
                       "seren_z": z + yk, "seren_genislik": w * 1.1})
        z += yk + bosluk
    return katlar[::-1]                                                     # ustten alta


def donanim_plani(direkler, param, genislik, guverte_z, pruva=-1, y_on=None):
    """Yelken, seren, civadra, bas yelkenleri ve kic yelkeni yerlesimi (deterministik). `pruva`: bow'un Y isareti."""
    param = param or {}
    seren = int(param.get("seren_sayisi") or 2)
    ana = max(range(len(direkler)), key=lambda i: direkler[i]["tepe_z"]) if direkler else 0
    sirali = sorted(range(len(direkler)), key=lambda i: -pruva * direkler[i]["y"])     # pruvadan kica (pruva -1: kucuk y once)
    carpan = {sirali[0]: 0.95, sirali[-1]: 0.8} if len(direkler) > 2 else {}
    cikti = []
    for i, d in enumerate(direkler):
        kat = seren + (1 if i == ana else 0)
        cikti.append({"y": d["y"], "x": d["x"], "tepe_z": d["tepe_z"], "taban_z": d["taban_z"], "ana": i == ana,
                      "yelkenler": _katlar(d, guverte_z, genislik, kat, carpan.get(i, 1.0))})
    ys = [d["y"] for d in direkler] or [0.0]
    on = y_on if y_on is not None else (min(ys) - 0.6 if pruva < 0 else max(ys) + 0.6)
    ileri = float(pruva)
    civ = {"y0": on - ileri * 0.15, "z0": guverte_z + 0.02, "y1": on + ileri * 0.40, "z1": guverte_z + 0.22}
    civ["uzunluk"] = float(np.hypot(civ["y1"] - civ["y0"], civ["z1"] - civ["z0"]))
    on_direk = cikti[sirali[0]] if cikti else {"y": 0.0, "tepe_z": guverte_z + 1.0}
    bas = []
    for oran, yuk in ((1.0, 0.12), (0.62, 0.35)):
        tack = (civ["y0"] + (civ["y1"] - civ["y0"]) * oran, civ["z0"] + (civ["z1"] - civ["z0"]) * oran)
        bas.append({"uclar": [tack, (on_direk["y"], on_direk["tepe_z"] - yuk * (on_direk["tepe_z"] - guverte_z)),
                              (tack[0] + (on_direk["y"] - tack[0]) * 0.35, tack[1] - 0.08)], "kabarma": 0.03})
    kic = cikti[sirali[-1]] if cikti else {"y": 0.0, "tepe_z": guverte_z + 0.6}
    h = kic["tepe_z"] - guverte_z
    geri = -ileri
    kic_yelken = {"direk": sirali[-1] if cikti else 0, "kabarma": 0.03,
                  "uclar": [(kic["y"], guverte_z + 0.62 * h), (kic["y"] + geri * 0.38, guverte_z + 0.28 * h),
                            (kic["y"], guverte_z + 0.20 * h)]}
    return {"pruva": int(pruva), "direkler": cikti, "civadra": civ, "bas_yelkenleri": bas, "kic_yelkeni": kic_yelken}
