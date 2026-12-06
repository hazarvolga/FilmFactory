"""`gorsel sayfa` ve `gorsel sayfa-panel` komut govdeleri + `birlestir` (kurallar: _karakter_sayfa.py).

  sayfa       on (t2i ya da 3B turntable'dan edit) -> yuz_on ve diger paneller on.png'den, goz/yuz_profil yuz_on.png'den
              edit -> birlestir -> sayfa.json. Panel hatasinda klasor `.yarim` kalir, birlesik PNG yazilmaz (yarim sayfa
              aday olmaz). --dry-run hic yazmaz.
  sayfa-panel Kaynak sayfa dogrulanir, `_r<n>` surumune kopyalanir, yalniz hedef panel duzenlenir (edit ya da bolgesel
              `duzelt`), yeniden birlestirilir. Metinden sifir uretim (t2i) hic yapilmaz; kaynak sayfa bayti degismez.
`import gorsel` gec yapilir (gorsel bu modulu ice aktarir).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import _karakter
import _karakter_sayfa as ks
import _kart_profil
import _ortak

SN_PANEL = (30, 60)
_YAN_DOSYA = "sayfa.json"


def _gorsel():
    import gorsel
    return gorsel


def _yaz_cikti(a, veri: dict, satir: str) -> None:
    print(json.dumps(veri, ensure_ascii=False) if getattr(a, "json", False) else satir)


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _rel(film: Path, p: Path) -> str:
    return str(Path(p).relative_to(film))


def _kimlik(a) -> tuple[Path, str, dict, str, str]:
    """(film, tarif, cont, tur, donem); kimlik ya da tarif yoksa hata."""
    if not ks.AD_RE.fullmatch(str(a.ad or "")):
        _ortak.hata("kimlik yalniz kucuk harf, rakam ve alt cizgi icermeli")
    film = Path(_ortak.film_yolu(a.film))
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    kayit = (cont.get("characters") or {}).get(a.ad)
    tarif = _ortak.sureklilik_tarifi(kayit) if kayit is not None else ""
    if not str(tarif or "").strip():
        _ortak.hata(f"karakter tarifi yok: continuity.json characters.{a.ad}.description")
    return film, tarif, cont, _karakter.karakter_turu(kayit), _ortak.donem(cont)


def _boyut(panel: str) -> tuple[int, int]:
    return ks.BOYUT["tam" if panel in ks.UST else "detay"]


def _tahmin_dk(adet: int) -> int:
    return max(1, -(-adet * SN_PANEL[1] // 60))


def _alanlar(cont: dict, ad: str) -> dict[str, str] | None:
    """continuity.json karakter kaydindaki gorsel alanlari (yoksa None) okur."""
    kayit = (cont.get("characters") or {}).get(ad)
    okunan = _kart_profil.karakter_alanlari(kayit)
    return okunan or None


def _panel_plani(tarif, tur, donem, prop, yol, kareler, alanlar=None, mekan_kartlari=None) -> list[dict]:
    """[{panel, islem, kaynak, kaynak_panel, gorseller (sembolik: 'on'/'yuz_on' ya da turntable Path), istem}]"""
    plan = []
    uretildi: set[str] = set()
    for panel in ks.PANELLER:
        kp = ks.kaynak_paneli(panel, yol)
        if kp is not None and kp not in uretildi:
            raise ValueError(f"panel sirasi gecersiz: {panel} icin {kp} once uretilmeli")
        if yol == "3b" and panel in ks.UST:
            gorseller = [kareler[panel]] + ([kp] if kp else [])
            plan.append({"panel": panel, "islem": "edit", "kaynak": "3b+edit", "kaynak_panel": kp,
                         "gorseller": gorseller,
                         "istem": ks.panel_istemi(panel, tarif, tur, donem, prop, yapi=True, alanlar=alanlar,
                                                  mekan_kartlari=mekan_kartlari)})
        elif panel == "on":
            plan.append({"panel": panel, "islem": "t2i", "kaynak": "t2i", "kaynak_panel": None,
                         "gorseller": [],
                         "istem": ks.panel_istemi(panel, tarif, tur, donem, prop, alanlar=alanlar,
                                                  mekan_kartlari=mekan_kartlari)})
        else:
            plan.append({"panel": panel, "islem": "edit", "kaynak": "edit", "kaynak_panel": kp,
                         "gorseller": [kp],
                         "istem": ks.panel_istemi(panel, tarif, tur, donem, prop, alanlar=alanlar,
                                                  mekan_kartlari=mekan_kartlari)})
        uretildi.add(panel)
    return plan


def _gercek_girdiler(gorseller: list, klasor: Path) -> list[Path]:
    return [klasor / f"{g}.png" if isinstance(g, str) and g in ks.PANELLER else Path(g) for g in gorseller]


def _girdi_kaydi(film: Path, klasor: Path, yollar: list[Path]) -> list[dict]:
    kayit = []
    for p in yollar:
        rel = p.name if p.parent == klasor else (_rel(film, p) if p.is_relative_to(film) else str(p))
        kayit.append({"yol": rel, "sha256": _sha(p)})
    return kayit


def _sidecar_yolu_duzelt(eski: Path, yeni: Path) -> None:
    for yan in yeni.glob("*.png.json"):
        metin = yan.read_text(encoding="utf-8")
        if str(eski) in metin:
            yan.write_text(metin.replace(str(eski), str(yeni)), encoding="utf-8")


def _bitir(film: Path, yarim: Path, son: Path, veri: dict) -> Path:
    """sayfa.json -> birlestir (yarim icinde) -> klasoru adlandir -> PNG'yi yanina tasi -> yan dosya."""
    _ortak.json_yaz(yarim / _YAN_DOSYA, veri)
    gecici = yarim / "_birlesik.png"
    birlestir(yarim, gecici)
    yarim.rename(son)
    _sidecar_yolu_duzelt(yarim, son)
    png = son.with_name(son.name + ".png")
    os.replace(son / gecici.name, png)
    _ortak.json_yaz(png.with_name(png.name + ".json"), {"sayfa": _rel(film, son)})
    return png


def k_sayfa(a) -> None:
    film, tarif, cont, tur, donem = _kimlik(a)
    kok = ks.sayfa_kok(film)
    seed = int(a.seed) if a.seed is not None else ks.sonraki_tohum(kok, a.ad)
    try:
        sayfa = ks.sayfa_adi(a.ad, seed)
        secim = ks.yol_sec(film, a.ad, a.yol or "otomatik")
    except ValueError as exc:
        _ortak.hata(str(exc))
    son, yarim = kok / sayfa, kok / f"{sayfa}.yarim"
    if son.exists() or yarim.exists() or son.with_name(f"{sayfa}.png").exists():
        _ortak.hata(f"sayfa zaten var: {sayfa}")
    alanlar = _alanlar(cont, a.ad)
    mekan_kartlari = cont.get("locations") if isinstance(cont, dict) else None
    temiz_tarif, temiz_alanlar, ayiklanan = ks.tarif_ve_alan_temizle(tarif, alanlar, mekan_kartlari=mekan_kartlari)
    prop, prop_kaynak = ks.prop_sec(
        temiz_tarif, getattr(a, "prop", ""), alanlar=temiz_alanlar, mekan_kartlari=mekan_kartlari,
    )
    plan = _panel_plani(
        tarif, tur, donem, prop, secim["yol"], secim["kareler"], alanlar=alanlar, mekan_kartlari=mekan_kartlari,
    )
    ozet = {"sayfa": sayfa, "png": _rel(film, kok / f"{sayfa}.png"), "seed": seed, "yol": secim["yol"],
            "yol_neden": secim["neden"], "yol_neden_kod": secim.get("neden_kod"), "prop": prop,
            "prop_kaynak": prop_kaynak, "ayiklanan": ayiklanan,
            "tahmin_dk": _tahmin_dk(len(plan)),
            "tahmin": f"{len(plan)} x {SN_PANEL[0]}-{SN_PANEL[1]} sn",
            "paneller": [{"panel": p["panel"], "islem": p["islem"], "kaynak": p["kaynak"],
                          "kaynak_panel": p["kaynak_panel"], "seed": seed + i,
                          "gorseller": [g if (isinstance(g, str) and g in ks.PANELLER)
                                        else _rel(film, g) if Path(g).is_relative_to(film) else str(g)
                                        for g in p["gorseller"]]} for i, p in enumerate(plan)]}
    if a.dry_run:
        _yaz_cikti(a, {"dry_run": True, **ozet},
                   f"DRY-RUN {sayfa}: {secim['yol']} ({secim['neden']}), 10 panel, ~{ozet['tahmin_dk']} dk; dosya yazilmadi")
        return
    g = _gorsel()
    tur_neg = _karakter.negatif_ek(tur)
    negatif = g.negatif_listesi("karakter", cont, ", ".join(x for x in (getattr(a, "negatif", ""), tur_neg) if x))
    yarim.mkdir(parents=True)
    paneller = {}
    for i, p in enumerate(plan):
        girdiler = _gercek_girdiler(p["gorseller"], yarim)
        out = yarim / f"{p['panel']}.png"
        w, h = _boyut(p["panel"])
        try:
            panel_neg = negatif if p["islem"] == "t2i" else ks.panel_negatif(p["panel"], tur, temiz_tarif, temiz_alanlar)
            g.calistir_motor(p["islem"], p["istem"], out, w, h, seed + i, girdiler, False, panel_neg)
        except (SystemExit, Exception) as exc:  # noqa: BLE001 - yarim sayfa aday olmaz, hata kodu doner
            _ortak.hata(f"panel {p['panel']} uretilemedi ({exc}); yarim sayfa: {_rel(film, yarim)}", 3)
        paneller[p["panel"]] = {"dosya": out.name, "kaynak": p["kaynak"], "kaynak_panel": p["kaynak_panel"],
                                "seed": seed + i, "girdiler": _girdi_kaydi(film, yarim, girdiler)}
    veri = ks.sayfa_json_kur(kimlik=a.ad, tur=tur, seed=seed, yol=secim["yol"], yol_neden=secim["neden"], tarif=tarif,
                             paneller=paneller, prop_kaynak=prop_kaynak, ayiklanan=ayiklanan,
                             yol_neden_kod=secim.get("neden_kod"))
    try:
        png = _bitir(film, yarim, son, {**veri, "prop": prop})
    except (SystemExit, Exception) as exc:  # noqa: BLE001
        _ortak.hata(f"sayfa birlestirilemedi ({exc}); yarim sayfa: {_rel(film, yarim)}", 3)
    _yaz_cikti(a, {**ozet, "png": _rel(film, png)},
               f"sayfa: {png}\nSiradaki: 10 paneli gozle incele (bakis yonu, anatomi, prop), yonetmen kilitler.")


def _bolge_sinir(bolge, kaynak: Path, panel: str) -> None:
    """Bolge panelin icinde kalmali (disi `duzelt`'te 'bolge bos' verir ve yarim surum birakirdi)."""
    h, w = _gorsel().oku(kaynak / f"{panel}.png").shape[:2]
    x, y, bw, bh = bolge
    if x + bw > w or y + bh > h:
        _ortak.hata(f"--bolge panel disina tasiyor (panel {w}x{h})")


def _surum_kopyala(kaynak: Path, yarim: Path, veri: dict) -> None:
    """Yalniz dogrulanmis panel dosyalari, yan dosyalari ve sayfa.json kopyalanir (ek dosya ya da bag gecmez)."""
    yarim.mkdir(parents=True)
    for p in ks.PANELLER:
        dosya = kaynak / veri["paneller"][p]["dosya"]
        shutil.copyfile(dosya, yarim / f"{p}.png")
        yan = dosya.with_name(dosya.name + ".json")
        if yan.is_file() and not yan.is_symlink():
            shutil.copyfile(yan, yarim / f"{p}.png.json")
    shutil.copyfile(kaynak / _YAN_DOSYA, yarim / _YAN_DOSYA)


def _bolge(metin: str) -> tuple[int, int, int, int]:
    try:
        x, y, w, h = (int(v) for v in str(metin).split(","))
    except ValueError:
        _ortak.hata("--bolge x,y,w,h (4 tam sayi) olmali")
    if min(x, y) < 0 or min(w, h) <= 0:
        _ortak.hata("--bolge negatif ya da bos olamaz")
    return x, y, w, h


def _kaynak_dogrula(a, film: Path) -> tuple[Path, dict]:
    if not ks.sayfa_adi_gecerli(a.sayfa, a.ad):
        _ortak.hata(f"gecersiz sayfa adi: {a.sayfa!r}")
    if a.panel not in ks.PANELLER:
        _ortak.hata(f"bilinmeyen panel: {a.panel!r}")
    if not str(a.talimat or "").strip():
        _ortak.hata("--talimat bos: ne degisecegini Ingilizce yazin (GUI Turkce notu cevirir)")
    kaynak = ks.sayfa_kok(film) / a.sayfa
    try:
        return kaynak, ks.sayfa_dogrula(film, kaynak, a.ad)
    except ValueError as exc:
        _ortak.hata(f"sayfa gecersiz: {exc}")


def _duzeltme_temeli(panel: str, temel_tercih: str, bolge, yarim: Path) -> Path:
    """`goz` / `yuz_profil` yeniden uretilirken yuz_on.png varsa yakin kaynak olarak secilir (eski sayfalarda on.png yedegi)."""
    hedef = yarim / f"{panel}.png"
    if bolge or temel_tercih != "on":
        return hedef
    if panel in ks.YAKIN_KAYNAK and (yarim / "yuz_on.png").is_file():
        return yarim / "yuz_on.png"
    return yarim / "on.png"


def _panel_duzelt(
    a, yarim: Path, tarif, tur, donem, prop, seed, bolge, alanlar=None, mekan_kartlari=None,
) -> tuple[str, list[dict], str]:
    """Hedef paneli yerinde degistirir (once yeni dosyaya, sonra uzerine). Donus: (kaynak, girdi kaydi, kaynak_panel). Hic t2i yok."""
    g = _gorsel()
    hedef, yeni = yarim / f"{a.panel}.png", yarim / f"{a.panel}.yeni.png"
    talimat = str(a.talimat).strip().rstrip(".")
    temel = _duzeltme_temeli(a.panel, a.temel, bolge, yarim)
    kayit = [{"yol": temel.name, "sha256": _sha(temel)}]
    if bolge:
        g.k_duzelt(argparse.Namespace(goruntu=str(hedef), bolge=",".join(map(str, bolge)), maske=None, talimat=talimat,
                                      o=str(yeni), yumusak=8.0, sert=False, seed=seed, dry_run=False, hedef=1024,
                                      komut="duzelt", ref=[]))
    else:
        if temel != hedef:
            istem = (
                f"{ks.panel_istemi(a.panel, tarif, tur, donem, prop, alanlar=alanlar, mekan_kartlari=mekan_kartlari)} "
                f"Change only this: {talimat}."
            )
        else:
            istem = g.cerrahi_zarf_istem(talimat, ks._KELIME[tur])
        w, h = _boyut(a.panel)
        panel_neg = ks.panel_negatif(a.panel, tur, tarif, alanlar)
        g.calistir_motor("edit", istem, yeni, w, h, seed, [temel], False, panel_neg)
    os.replace(yeni, hedef)
    yan = yeni.with_name(yeni.name + ".json")
    if yan.exists():
        os.replace(yan, hedef.with_name(hedef.name + ".json"))
    return ("bolge" if bolge else "revize"), kayit, temel.stem


def k_sayfa_panel(a) -> None:
    film, tarif, cont, tur, donem = _kimlik(a)
    kaynak, veri = _kaynak_dogrula(a, film)
    bolge = _bolge(a.bolge) if getattr(a, "bolge", None) else None
    if bolge and a.temel == "on":
        _ortak.hata("--bolge ile --temel on birlikte verilemez: bolgesel duzeltme panelin kendisinde yapilir")
    if bolge:
        _bolge_sinir(bolge, kaynak, a.panel)
    kok = ks.sayfa_kok(film)
    n = ks.sonraki_rev(kok, a.sayfa)
    yeni_ad = ks.sayfa_adi(a.ad, int(ks.taban_ad(a.sayfa).rsplit("__s", 1)[1]), n)
    eski_seed = int((veri["paneller"].get(a.panel) or {}).get("seed") or 0)
    seed = int(a.seed) if a.seed is not None else eski_seed + 100 * n
    kaynak_panel_ozet = _duzeltme_temeli(a.panel, a.temel, bolge, kaynak.resolve()).stem
    ozet = {"sayfa": yeni_ad, "kaynak_sayfa": a.sayfa, "panel": a.panel, "seed": seed,
            "islem": "duzelt" if bolge else "edit", "temel": "panel" if bolge else a.temel,
            "kaynak_panel": kaynak_panel_ozet,
            "png": _rel(film, kok / f"{yeni_ad}.png"), "tahmin_dk": _tahmin_dk(1)}
    if a.dry_run:
        _yaz_cikti(a, {"dry_run": True, **ozet}, f"DRY-RUN {yeni_ad}: {a.panel} paneli duzeltilir; dosya yazilmadi")
        return
    yarim = kok / f"{yeni_ad}.yarim"
    _surum_kopyala(kaynak.resolve(), yarim, veri)
    alanlar = _alanlar(cont, a.ad)
    mekan_kartlari = cont.get("locations") if isinstance(cont, dict) else None
    temiz_tarif, temiz_alanlar, ayiklanan = ks.tarif_ve_alan_temizle(tarif, alanlar, mekan_kartlari=mekan_kartlari)
    prop = str(veri.get("prop") or ks.prop_sec(temiz_tarif, alanlar=temiz_alanlar, mekan_kartlari=mekan_kartlari)[0])
    try:
        islem_kaynak, girdiler, kaynak_panel = _panel_duzelt(
            a, yarim, tarif, tur, donem, prop, seed, bolge, alanlar=alanlar, mekan_kartlari=mekan_kartlari,
        )
        paneller = {**veri["paneller"], a.panel: {"dosya": f"{a.panel}.png", "kaynak": islem_kaynak,
                                                  "kaynak_panel": kaynak_panel, "seed": seed, "girdiler": girdiler}}
        yeni_veri = {**ks.sayfa_json_kur(kimlik=a.ad, tur=tur, seed=int(veri.get("seed") or seed),
                                         yol=str(veri.get("yol") or "flux"), yol_neden=str(veri.get("yol_neden") or ""),
                                         tarif=tarif, paneller=paneller,
                                         prop_kaynak=str(veri.get("prop_kaynak") or "kostum"), kaynak_sayfa=a.sayfa,
                                         ayiklanan=ayiklanan or veri.get("ayiklanan") or []),
                     "prop": prop}
        png = _bitir(film, yarim, kok / yeni_ad, yeni_veri)
    except (SystemExit, Exception) as exc:  # noqa: BLE001 - kaynak saglam; yarim surumun degeri yok, silinir
        shutil.rmtree(yarim, ignore_errors=True)
        _ortak.hata(f"panel duzeltilemedi ({exc}); kaynak sayfa degismedi", 3)
    _yaz_cikti(a, {**ozet, "png": _rel(film, png)}, f"yeni surum: {png} (kaynak {a.sayfa} degismedi)")


def birlestir(klasor, cikti, oku=None, yaz=None, boyutla=None) -> Path:
    """10 paneli sabit yerlesimle tek tuvale koyar: oran korunur, kirpma yok, kenar bosluklari FON (yazi basilmaz)."""
    import numpy as np
    g = None if (oku and yaz and boyutla) else _gorsel()
    oku, yaz, boyutla = oku or g.oku, yaz or g.yaz, boyutla or g.boyutla
    y = ks.yerlesim()
    tuval = np.empty((y["h"], y["w"], 3), dtype=np.uint8)
    tuval[:] = ks.FON
    for panel, (x, yy, cw, ch) in y["hucreler"].items():
        img = np.asarray(oku(Path(klasor) / f"{panel}.png"))[..., :3]
        ih, iw = img.shape[:2]
        oran = min(cw / iw, ch / ih)
        nw, nh = max(1, min(cw, round(iw * oran))), max(1, min(ch, round(ih * oran)))
        if (nw, nh) != (iw, ih):
            img = boyutla(img, nw, nh)
        ox, oy = x + (cw - nw) // 2, yy + (ch - nh) // 2
        tuval[oy:oy + nh, ox:ox + nw] = img
    yaz(tuval, cikti)
    return Path(cikti)


if __name__ == "__main__":  # pragma: no cover - tek giris gorsel.py
    sys.exit("kullanim: sinema.py gorsel sayfa|sayfa-panel ...")
