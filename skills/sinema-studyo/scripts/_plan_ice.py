"""Yapilandirilmis plan listesinden (00_brief/anlatim.md) dogrudan plan + sahne kurar; dil modeli yok, metin aynen kalir.

Satir: '12. sc03_sh01b (Revize · Uzun 3.75 sn) · Baslik: aciklama'. Yonetmenin satiri plana `kaynak_satir` olarak
AYNEN yazilir. Dolu plana (icerik, keyframe, niyet, take) asla dokunulmaz; yalniz bos sablon plani degistirilir.
Hicbir onay yazmaz: sahneler `taslak` kalir, onayi yonetmen verir.
"""
import re

import _ortak
import _senaryo

SATIR = re.compile(r"^\s*(\d+)\.\s*`?(sc(\d+)_sh\w+?)`?\s*(?:\(([^)]*)\))?\s*[·\-]\s*([^:]+?)\s*:\s*(.+)$")
SURE = re.compile(r"(?i)(\d+(?:[.,]\d+)?)\s*sn\b")
VARSAYILAN_SURE_SN = 4.0
KAYNAK = "plan_listesi"


def satirlari_ayir(anlatim):
    """Anlatimdaki plan satirlari -> [{no, id, perde, ek, baslik, aciklama, sure_sn, satir}] ve tekrar eden kimlikler."""
    out, gorulen, tekrar = [], set(), []
    for ham in str(anlatim or "").splitlines():
        m = SATIR.match(ham)
        if not m:
            continue
        pid = m.group(2)
        if pid in gorulen:
            tekrar.append(pid)
            continue
        gorulen.add(pid)
        ek = (m.group(4) or "").strip()
        sure = SURE.search(ek)
        out.append({"no": int(m.group(1)), "id": pid, "perde": int(m.group(3)), "ek": ek, "baslik": m.group(5).strip(),
                    "aciklama": m.group(6).strip(), "sure_sn": float(sure.group(1).replace(",", ".")) if sure else 0.0,
                    "satir": ham.strip()})
    return out, tekrar


def _plan(s, sira, toplam, onceki_size):
    kapsama = _senaryo.sahne_kapsama({"baslik": s["baslik"], "ozet": s["aciklama"], "olay": s["aciklama"]}, sira, toplam, onceki_size)
    plan = {
        **kapsama, "kamera_kaynak": "taslak", "id": s["id"], "scene": s["perde"], "priority": "ESSENTIAL",
        "engine": _ortak.varsayilan_motor(), "purpose": f"{s['no']:02d}. {s['baslik']}", "characters": [], "location": "",
        "time": "", "props": [], "duration_s": s["sure_sn"] or VARSAYILAN_SURE_SN, "audio": "", "action": s["aciklama"],
        "notes_tr": s["aciklama"], "taslak": True, "kaynak": KAYNAK, "kaynak_satir": s["satir"],
    }
    if s["ek"]:
        plan["continuity_note"] = s["ek"]
    return plan


def _sahne(s, i):
    return {
        "id": f"s{i:02d}", "no": i, "perde": s["perde"], "baslik": s["baslik"], "ozet": s["aciklama"], "slugline": "",
        "mekan": "", "saat": "", "karakterler": [], "nesneler": [], "olay": s["aciklama"], "replik": [],
        "ses": {"ortam": "", "muzik": "", "efekt": ""}, "sure_sn": s["sure_sn"], "planlar": [s["id"]], "detay": True, "zenginlestirildi": False,
        "kaynak": KAYNAK, "kaynak_satir": s["satir"], "yeni_oneriler": [],
    }


def siniflandir(shots, satirlar, cekilen):
    """-> (yeni plan listesi, degisecek sablon kimlikleri, atlanan [{id, neden}]); dolu plana dokunmaz."""
    var = {p.get("id"): p for p in shots if isinstance(p, dict)}
    yazilacak, degisecek, atlanan = [], set(), []
    onceki = ""
    for i, s in enumerate(satirlar):
        p = var.get(s["id"])
        if p is None or (_senaryo.sablon_plan_mi(p) and s["id"] not in cekilen and not p.get("kaynak_satir")):
            plan = _plan(s, i, len(satirlar), onceki)
            onceki = plan["size"]
            yazilacak.append(plan)
            if p is not None:
                degisecek.add(s["id"])
        elif p.get("kaynak_satir") == s["satir"]:
            atlanan.append({"id": s["id"], "neden": "zaten aktarilmis (ayni satir)"})
        elif p.get("kaynak_satir"):
            atlanan.append({"id": s["id"], "neden": "anlatim satiri degisti; plan korundu (elle guncelleyin)"})
        else:
            atlanan.append({"id": s["id"], "neden": "dolu plan (icerik, keyframe, niyet ya da take var); dokunulmadi"})
    return yazilacak, degisecek, atlanan


def sahne_gerekli(sahneler, satirlar):
    """-> (yazilmali, engel): sahneler zaten ayni listeden kurulduysa yazilmaz; baska sahneler varsa engel."""
    if not sahneler:
        return True, ""
    ayni = [s.get("kaynak_satir") for s in sahneler] == [s["satir"] for s in satirlar] and all(s.get("kaynak") == KAYNAK for s in sahneler)
    if ayni:
        return False, ""
    return True, "senaryoda baska sahneler var; ezmek icin --yeniden (eskisi yedeklenir)"


def hazirla(film, anlatim, yeniden=False):
    """Salt okunur onizleme: ne yazilacak, ne atlanacak."""
    satirlar, tekrar = satirlari_ayir(anlatim)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    cekilen = {r.get("shot") for r in _ortak.take_log(film)}
    yazilacak, degisecek, atlanan = siniflandir(sl.get("shots") or [], satirlar, cekilen)
    atlanan += [{"id": t, "neden": "anlatimda tekrar eden kimlik; ilk satir kullanildi"} for t in tekrar]
    sahneler = _senaryo.yukle(film).get("sahneler") or []
    sahne_yaz, engel = sahne_gerekli(sahneler, satirlar)
    if engel and yeniden:
        engel = ""
    return {"satirlar": satirlar, "yazilacak": yazilacak, "degisecek": sorted(degisecek), "atlanan": atlanan,
            "sahne_yaz": sahne_yaz, "engel": engel}


def uygula(film, anlatim, yeniden=False, state_guncelle=True):
    """Kilit altinda yazar (zaman damgali yedekle); -> {planlar, sahneler, atlanan, yedek}. Onay yazmaz."""
    h = hazirla(film, anlatim, yeniden)
    satirlar = h["satirlar"]
    yol_sl, yol_sn = film / "03_previz" / "shotlist.json", _senaryo.yol(film)
    yedek = ""
    cekilen = {r.get("shot") for r in _ortak.take_log(film)}
    sonuc = {"planlar": [], "atlanan": h["atlanan"]}
    if h["yazilacak"]:
        y = _senaryo.yedekle_v1(yol_sl)
        yedek = str(y) if y else ""

        def plan_yaz(sl):
            shots = sl.get("shots") or []
            yeni, degisecek, atlanan = siniflandir(shots, satirlar, cekilen)
            kalan = [p for p in shots if not (isinstance(p, dict) and p.get("id") in degisecek)]
            sonuc["planlar"] = [p["id"] for p in yeni]
            sonuc["atlanan"] = atlanan + [a for a in h["atlanan"] if "tekrar" in a["neden"]]
            return {**sl, "shots": kalan + yeni}

        _ortak.json_guncelle(yol_sl, plan_yaz, {"shots": []})
    sahne_say = 0
    if h["sahne_yaz"]:
        _senaryo.yedekle_v1(yol_sn)
        yeni_sahne = [_sahne(s, i) for i, s in enumerate(satirlar, 1)]

        def sahne_yaz(veri):
            return {**veri, "schema_version": veri.get("schema_version") or _senaryo.SCHEMA_VERSION, "sahneler": yeni_sahne,
                    "yeni_oneriler": _senaryo.yeni_oneri_topla(yeni_sahne)}

        _ortak.json_guncelle(yol_sn, sahne_yaz, {})
        sahne_say = len(yeni_sahne)
    if state_guncelle and (sonuc["planlar"] or sahne_say):
        import durum
        durum.guncelle(film)
    return {**sonuc, "sahneler": sahne_say, "yedek": yedek}
