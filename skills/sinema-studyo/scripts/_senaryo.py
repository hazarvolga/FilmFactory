"""Senaryo halkasi (hikaye.py): sahneler, kayitli kimliklerle sinirli uretim, baglanti denetimi, mevcut filmden ice aktarma.

Veri: 02_senaryo/senaryo.json. Sahne mekan/saat/karakter/nesne alanlari yalniz continuity.json kimlikleridir; kayitta
olmayan bir sey 'yeni_oneriler'e gider (modelin ayri ogeleri birbirine karistirmasini yapi ile engeller)."""
import json
import re

import _ortak
import _yorumcu

KIMLIK_GRUPLARI = {"karakterler": "characters", "mekan": "locations", "saat": "time_of_day", "nesneler": "objects"}
TUR_ETIKET = {"karakterler": "karakter", "mekan": "mekan", "saat": "saat", "nesneler": "nesne"}
MAX_SAHNE = 24
PIK = re.compile(r"^\s*\d+\.\s*`?(sc\d+_sh\w+?)`?\s*(?:\([^)]*\))?\s*[·\-]\s*([^:]+?)\s*:\s*(.+)$")

SISTEM_LISTE = """Sen bir film yapimcisinin yazi asistanisin. Onayli sinopsisten SAHNE LISTESI cikar.
Her sahne tek bir hikaye ani: kisa Turkce baslik ve tek cumlelik ozet. Yalniz sinopsis ve anlatimda olanlardan; yeni olay uydurma.
Sirayi hikaye akisina gore ver. Sahne sayisi anlatimdaki ana anlara uysun (en fazla 24). Sadece JSON dondur."""
SISTEM_SAHNE = """Sen bir film yapimcisinin yazi asistanisin. Verilen SAHNE icin senaryo ayrintisini yaz (Turkce).
Kurallar: yalniz sinopsis ve anlatimda olanlardan yaz; yeni olay uydurma. mekan, saat, karakterler ve nesneler yalniz
verilen kayitli kimliklerden secilir. Kayitta olmayan bir yer, kisi ya da nesne gerekiyorsa onu alanlara degil
'yeni_oneriler'e yaz (tur, ad, neden). Replik yoksa bos birak. Ses notlari kisa: ortam, muzik, efekt. Sadece JSON dondur."""


def yol(film):
    return film / "02_senaryo" / "senaryo.json"


def kimlikler(film):
    c = _ortak.json_oku(film / "continuity.json", {}) or {}
    return {g: list((c.get(src) or {}).keys()) for g, src in KIMLIK_GRUPLARI.items()}, c


def yukle(film):
    return _ortak.json_oku(yol(film), {}) or {}


def kaydet(film, veri):
    _ortak.json_yaz(yol(film), veri)


def _sema_liste():
    return {"type": "object", "additionalProperties": False, "required": ["sahneler"], "properties": {"sahneler": {
        "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["baslik", "ozet"],
                                   "properties": {"baslik": {"type": "string"}, "ozet": {"type": "string"}}}}}}


def _sema_sahne(ids):
    def enum_dizi(g):
        return {"type": "array", "items": {"type": "string", "enum": ids[g] or ["_yok"]}}
    ses = {"type": "object", "additionalProperties": False, "required": ["ortam", "muzik", "efekt"],
           "properties": {k: {"type": "string"} for k in ("ortam", "muzik", "efekt")}}
    replik = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["kim", "soz"],
                                         "properties": {"kim": {"type": "string"}, "soz": {"type": "string"}}}}
    yeni = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["tur", "ad", "neden"],
                                       "properties": {"tur": {"type": "string", "enum": list(TUR_ETIKET.values())},
                                                      "ad": {"type": "string"}, "neden": {"type": "string"}}}}
    props = {"slugline": {"type": "string"}, "mekan": {"type": "string", "enum": ids["mekan"] or ["_yok"]},
             "saat": {"type": "string", "enum": ids["saat"] or ["_yok"]}, "karakterler": enum_dizi("karakterler"),
             "nesneler": enum_dizi("nesneler"), "olay": {"type": "string"}, "replik": replik, "ses": ses,
             "sure_sn": {"type": "number"}, "yeni_oneriler": yeni}
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def _model(govde_mesajlar, sema, ad, gonder, max_tokens):
    govde = {"model": _yorumcu._model(), "temperature": 0, "max_tokens": max_tokens, "messages": govde_mesajlar,
             "response_format": {"type": "json_schema", "json_schema": {"name": ad, "strict": True, "schema": sema}}}
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        return json.loads(gonder(govde)["choices"][0]["message"]["content"]), govde["model"]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        if isinstance(e, OSError):
            _ortak.hata("yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir); hicbir dosyaya dokunulmadi", 3)
        _ortak.hata("dil modelinin yaniti okunamadi; tekrar deneyin", 4)


def temizle_sahne(ham, ids):
    """Modelin sahnesini dogrular: bilinmeyen kimlikler alanlardan cikar, 'yeni_oneriler'e gecer (sema bozulsa da korur)."""
    s = dict(ham or {})
    yeni = [dict(y) for y in (s.get("yeni_oneriler") or []) if isinstance(y, dict) and y.get("ad")]
    for g, tur in TUR_ETIKET.items():
        deger = s.get(g)
        liste = deger if isinstance(deger, list) else ([deger] if deger else [])
        iyi = [x for x in liste if x in ids[g]]
        for x in liste:
            if x not in iyi and x != "_yok":
                yeni.append({"tur": tur, "ad": str(x), "neden": "kayitli degil"})
        s[g] = iyi if g in ("karakterler", "nesneler") else (iyi[0] if iyi else "")
    s["yeni_oneriler"] = yeni
    s.setdefault("replik", [])
    s.setdefault("ses", {"ortam": "", "muzik": "", "efekt": ""})
    return s


def sahne_listesi_uret(sinopsis, anlatim, bilinen, gonder=None):
    mesaj = f"SINOPSIS:\n{sinopsis.strip()}\n\nANLATIM:\n{anlatim.strip()[:12000]}" + (f"\n\nKAYITLI OGELER:\n{bilinen}" if bilinen else "")
    d, model = _model([{"role": "system", "content": SISTEM_LISTE}, {"role": "user", "content": mesaj}], _sema_liste(), "sahne_listesi",
                      gonder, 1500)
    liste = [x for x in (d.get("sahneler") or []) if isinstance(x, dict) and str(x.get("baslik", "")).strip()][:MAX_SAHNE]
    if not liste:
        _ortak.hata("model sahne listesi uretemedi; tekrar deneyin", 4)
    return liste, model


def sahne_detay_uret(sahne, tum, sinopsis, anlatim, ids, bilinen, gonder=None):
    ozetler = "\n".join(f"{x['no']}. {x['baslik']}: {x.get('ozet', '')}" for x in tum)
    mesaj = (f"SINOPSIS:\n{sinopsis.strip()}\n\nANLATIM:\n{anlatim.strip()[:8000]}\n\nTUM SAHNELER (akis):\n{ozetler}\n\n"
             f"KAYITLI KIMLIKLER:\nmekan: {ids['mekan']}\nsaat: {ids['saat']}\nkarakterler: {ids['karakterler']}\nnesneler: {ids['nesneler']}\n"
             + (f"{bilinen}\n" if bilinen else "") + f"\nYAZILACAK SAHNE {sahne['no']}: {sahne['baslik']} - {sahne.get('ozet', '')}")
    d, model = _model([{"role": "system", "content": SISTEM_SAHNE}, {"role": "user", "content": mesaj}], _sema_sahne(ids), "sahne",
                      gonder, 1200)
    return temizle_sahne(d, ids), model


def birlestir(sahne, detay):
    return {**sahne, **{k: v for k, v in detay.items() if k != "yeni_oneriler"}, "detay": True}


def yeni_oneri_topla(sahneler, ek=None):
    """Sahnelerdeki 'yeni_oneriler' + kayitsiz kimlikler -> tek liste (ad+tur tekil, hangi sahnelerde)."""
    toplam = {}
    for s in sahneler:
        for y in s.get("yeni_oneriler") or []:
            k = (y.get("tur"), str(y.get("ad", "")).strip().lower())
            e = toplam.setdefault(k, {"tur": y.get("tur"), "ad": y.get("ad"), "neden": y.get("neden", ""), "sahneler": []})
            e["sahneler"].append(s.get("no"))
    return list(toplam.values())


def baglanti(film):
    """Kuralla (modelsiz) baglanti denetimi: sahne <-> kayit <-> plan <-> ses."""
    ids, _ = kimlikler(film)
    veri = yukle(film)
    sahneler = veri.get("sahneler") or []
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    planlar = sl.get("shots") or []
    kullanilan = {g: set() for g in ids}
    for s in sahneler:
        for g in ids:
            v = s.get(g)
            kullanilan[g].update(v if isinstance(v, list) else ([v] if v else []))
    nolar = {str(s.get("no")): s for s in sahneler}
    sahne_planlari = {s["id"]: set(s.get("planlar") or []) for s in sahneler}
    sahnesiz = []
    for p in planlar:
        bagli = [sid for sid, ps in sahne_planlari.items() if p.get("id") in ps]
        if not bagli and str(p.get("scene")) not in nolar:
            sahnesiz.append(p.get("id"))
        elif not bagli:
            sahne_planlari[nolar[str(p.get("scene"))]["id"]].add(p.get("id"))
    planli = {sid for sid, ps in sahne_planlari.items() if ps}
    return {
        "sayilar": {"sahne": len(sahneler), "plan": len(planlar), **{TUR_ETIKET[g]: len(ids[g]) for g in ids}},
        "eksik_kayit": yeni_oneri_topla(sahneler),
        "kullanilmayan": {TUR_ETIKET[g]: sorted(set(ids[g]) - kullanilan[g]) for g in ids},
        "planlar_sahnesiz": sahnesiz,
        "sahne_planisiz": [s["id"] for s in sahneler if s["id"] not in planli],
        "sahne_sessiz": [s["id"] for s in sahneler if not any((s.get("ses") or {}).values())],
        "detaysiz": [s["id"] for s in sahneler if not s.get("detay")],
    }


def pik_satirlari(anlatim):
    """Anlatimdaki '12. sc03_sh01 (Revize) · Baslik: aciklama' satirlari -> {plan_id: (baslik, aciklama)}."""
    out = {}
    for satir in anlatim.splitlines():
        m = PIK.match(satir)
        if m:
            out[m.group(1)] = (m.group(2).strip(), m.group(3).strip())
    return out


def ice_aktar(film):
    """Mevcut shotlist + continuity + anlatimdaki pik satirlarindan sahneler kurar (sifirdan yazmaz)."""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    ids, _ = kimlikler(film)
    anlatim_p = film / "00_brief" / "anlatim.md"
    pik = pik_satirlari(anlatim_p.read_text(encoding="utf-8") if anlatim_p.exists() else "")
    sahneler = []
    for i, p in enumerate(sl.get("shots") or [], 1):
        baslik, aciklama = pik.get(p.get("id"), (re.sub(r"^\d+\.\s*", "", str(p.get("purpose") or p.get("id"))), ""))
        sahneler.append({
            "id": f"s{i:02d}", "no": i, "perde": p.get("scene"), "baslik": baslik, "ozet": aciklama, "slugline": "",
            "mekan": p.get("location") or "", "saat": p.get("time") or "",
            "karakterler": [c for c in (p.get("characters") or []) if c in ids["karakterler"]],
            "nesneler": [c for c in (p.get("props") or []) if c in ids["nesneler"]],
            "olay": aciklama, "replik": [], "ses": {"ortam": str(p.get("audio") or ""), "muzik": "", "efekt": ""},
            "sure_sn": float(p.get("duration_s") or 0), "planlar": [p.get("id")], "detay": True, "kaynak": "shotlist",
            "yeni_oneriler": [],
        })
    return sahneler


def _sure(s):
    try:
        v = float(s.get("sure_sn") or 0)
    except (TypeError, ValueError):
        v = 0.0
    return v if v > 0 else 2.33


def plan_taslagi(film):
    """Plani olmayan sahneler icin plan iskeleti (yalniz kimlikler, sure, ses; Ingilizce istem alanlari 'niyet yaz' ile dolar)."""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    var = {p.get("id") for p in sl.get("shots") or []}
    sahne_no_ile = {str(p.get("scene")) for p in sl.get("shots") or []}
    out = []
    for s in yukle(film).get("sahneler") or []:
        if s.get("planlar") or str(s.get("no")) in sahne_no_ile:
            continue
        try:
            perde = int(s.get("perde") or 1)
        except (TypeError, ValueError):
            perde = 1
        n = 1
        while f"sc{perde:02d}_sh{n:02d}" in var | {o["id"] for o in out}:
            n += 1
        ses = s.get("ses") or {}
        out.append({"id": f"sc{perde:02d}_sh{n:02d}", "scene": s["no"], "priority": "ESSENTIAL", "engine": _ortak.varsayilan_motor(),
                    "purpose": f"{int(s['no']):02d}. {s.get('baslik', '')}", "characters": list(s.get("karakterler") or []),
                    "location": s.get("mekan") or "", "time": s.get("saat") or "", "props": list(s.get("nesneler") or []),
                    "duration_s": round(_sure(s), 2), "audio": ", ".join(v for v in (ses.get("ortam"), ses.get("efekt")) if v),
                    "notes_tr": s.get("olay") or s.get("ozet") or "", "sahne_id": s["id"], "taslak": True})
    return out


def plan_taslagi_yaz(film, planlar):
    """Plan iskeletlerini shotlist'e ekler (shotlist.json.bak) ve sahnelerin 'planlar' alanini gunceller."""
    yol_sl = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(yol_sl, {"shots": []}) or {"shots": []}
    import shutil
    if yol_sl.exists():
        shutil.copy2(yol_sl, yol_sl.with_name("shotlist.json.bak"))
    sl["shots"] = list(sl.get("shots") or []) + [{k: v for k, v in p.items() if k != "sahne_id"} for p in planlar]
    _ortak.json_yaz(yol_sl, sl)
    veri = yukle(film)
    by = {p["sahne_id"]: p["id"] for p in planlar}
    veri["sahneler"] = [{**s, "planlar": list(s.get("planlar") or []) + [by[s["id"]]]} if s["id"] in by else s for s in veri.get("sahneler") or []]
    kaydet(film, veri)


def ses_taslagi(film):
    """Sahne notlarindan ses plani (ortam, efekt, zaman) ve muzik cue taslagi. Mevcut cue_sheet'e dokunmaz."""
    t, ses, cues = 0.0, [], []
    for s in yukle(film).get("sahneler") or []:
        d = _sure(s)
        n = s.get("ses") or {}
        ses.append({"sahne": s["no"], "id": s["id"], "baslik": s.get("baslik", ""), "giris": round(t, 2), "cikis": round(t + d, 2),
                    "ortam": n.get("ortam", ""), "efekt": n.get("efekt", "")})
        muzik = (n.get("muzik") or "").strip()
        if muzik and (not cues or cues[-1]["gorev"].lower() != muzik.lower()):
            cues.append({"id": f"1M{len(cues) + 1}", "giris": round(t, 2), "cikis": round(t + d, 2), "sahne": s.get("baslik", ""),
                         "gorev": muzik, "sahneler": [s["id"]]})
        elif cues:
            cues[-1]["cikis"] = round(t + d, 2)
            if muzik:
                cues[-1]["sahneler"].append(s["id"])
        t += d
    return {"fps": 24, "toplam_sn": round(t, 2), "sahneler": ses, "cues": cues,
            "not": "Senaryo sahne notlarindan uretilen TASLAK; cue_sheet.json'a dokunmaz."}
