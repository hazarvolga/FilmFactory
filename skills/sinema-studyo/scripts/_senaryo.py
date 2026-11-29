"""Senaryo halkasi (hikaye.py): sahneler, kayitli kimliklerle sinirli uretim, baglanti denetimi, mevcut filmden ice aktarma.

Veri: 02_senaryo/senaryo.json. Sahne mekan/saat/karakter/nesne alanlari yalniz continuity.json kimlikleridir; kayitta
olmayan bir sey 'yeni_oneriler'e gider (modelin ayri ogeleri birbirine karistirmasini yapi ile engeller)."""
import http.client
import json
import re

import _ortak
import _tarif
import _yorumcu

KIMLIK_GRUPLARI = {"karakterler": "characters", "mekan": "locations", "saat": "time_of_day", "nesneler": "objects"}
TUR_ETIKET = {"karakterler": "karakter", "mekan": "mekan", "saat": "saat", "nesneler": "nesne"}
MAX_SAHNE = 24
PIK = re.compile(r"^\s*\d+\.\s*`?(sc\d+_sh\w+?)`?\s*(?:\([^)]*\))?\s*[·\-]\s*([^:]+?)\s*:\s*(.+)$")

SISTEM_LISTE = """Sen bir film yapimcisinin yazi asistanisin. Onayli sinopsisten SAHNE LISTESI cikar.
Her sahne tek bir hikaye ani: kisa Turkce baslik ve tek cumlelik ozet. Yalniz sinopsis ve anlatimda olanlardan; yeni olay uydurma.
Sirayi hikaye akisina gore ver. Sahne sayisi anlatimdaki ana anlara uysun (en fazla 24). Sadece JSON dondur."""
SISTEM_SAHNE = """Sen bir film yapimcisinin yazi asistanisin. Verilen SAHNE icin senaryo ayrintisini yaz (Turkce).
Kurallar: yalniz sinopsis ve anlatimda olanlardan yaz; yeni olay uydurma. `olay` yalniz BU sahnede olanlari anlatir: onceki
sahnelerde anlatilan cumleleri (ozellikle acilis cumlesini) tekrar etme. mekan, saat, karakterler ve nesneler yalniz
verilen kayitli kimliklerden secilir. Kayitta olmayan bir yer, kisi ya da nesne gerekiyorsa onu alanlara degil
'yeni_oneriler'e yaz (tur, ad, neden). Replik yoksa bos birak. Ses notlari kisa: ortam, muzik, efekt.
sure_sn YALNIZ bu tek sahnenin suresi olsun (saniye; tum filmin toplam suresini tek sahneye yazma). Sadece JSON dondur."""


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
    donusum = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["from_id", "to_id"],
                                          "properties": {"from_id": {"type": "string", "enum": ids["karakterler"] or ["_yok"]},
                                                         "to_id": {"type": "string", "enum": ids["karakterler"] or ["_yok"]}}}}
    props = {"slugline": {"type": "string"}, "mekan": {"type": "string", "enum": ids["mekan"] or ["_yok"]},
             "saat": {"type": "string", "enum": ids["saat"] or ["_yok"]}, "karakterler": enum_dizi("karakterler"),
             "nesneler": enum_dizi("nesneler"), "olay": {"type": "string"}, "replik": replik, "ses": ses,
             "sure_sn": {"type": "number"}, "yeni_oneriler": yeni, "form_transition": donusum}
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def _model(govde_mesajlar, sema, ad, gonder, max_tokens):
    govde = {"model": _yorumcu._model(), "temperature": 0, "max_tokens": max_tokens, "messages": govde_mesajlar,
             "response_format": {"type": "json_schema", "json_schema": {"name": ad, "strict": True, "schema": sema}}}
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g, timeout=_yorumcu.ZAMAN_ASIMI_SN))
    try:
        return json.loads(gonder(govde)["choices"][0]["message"]["content"]), govde["model"]
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError) as e:
        if isinstance(e, (OSError, http.client.HTTPException)):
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
    gecisler = []
    for ft in s.get("form_transition") or []:
        if not isinstance(ft, dict):
            continue
        f_id, t_id = str(ft.get("from_id") or "").strip(), str(ft.get("to_id") or "").strip()
        if f_id in ids["karakterler"] and t_id in ids["karakterler"] and f_id != t_id:
            gecisler.append({"from_id": f_id, "to_id": t_id})
    if gecisler:
        s["form_transition"] = gecisler
    elif "form_transition" in s:
        s["form_transition"] = []
    s["yeni_oneriler"] = yeni
    s.setdefault("replik", [])
    s.setdefault("ses", {"ortam": "", "muzik": "", "efekt": ""})
    return s


def sahne_listesi_uret(sinopsis, anlatim, bilinen, gonder=None):
    """Anlatimda en az iki numarali pik satiri varsa liste BIREBIR onlardan kurulur (model kisaltip baslik uydurmasin);
    yoksa model yazar. Donus: (liste, model); satirlardan kurulduysa model 'anlatim'."""
    pik = pik_satirlari(anlatim)
    if len(pik) >= 2:
        return [{"baslik": baslik, "ozet": aciklama} for baslik, aciklama in pik.values()][:MAX_SAHNE], "anlatim"
    mesaj = f"SINOPSIS:\n{sinopsis.strip()}\n\nANLATIM:\n{anlatim.strip()[:12000]}" + (f"\n\nKAYITLI OGELER:\n{bilinen}" if bilinen else "")
    d, model = _model([{"role": "system", "content": SISTEM_LISTE}, {"role": "user", "content": mesaj}], _sema_liste(), "sahne_listesi",
                      gonder, 1500)
    liste = [x for x in (d.get("sahneler") or []) if isinstance(x, dict) and str(x.get("baslik", "")).strip()][:MAX_SAHNE]
    if not liste:
        _ortak.hata("model sahne listesi uretemedi; tekrar deneyin", 4)
    return liste, model


def sahne_detay_uret(sahne, tum, sinopsis, anlatim, ids, bilinen, gonder=None):
    ozetler = "\n".join(f"{x['no']}. {x['baslik']}: {x.get('ozet', '')}" for x in tum)
    onceki = next((x for x in reversed(tum) if x.get("no", 0) < sahne["no"] and str(x.get("olay") or "").strip()), None)
    onceki_blok = f"\nONCEKI SAHNE OLAYI (tekrar etme): {str(onceki['olay']).strip()[:400]}\n" if onceki else ""
    # Sinopsis doluysa 8000 karakterlik ham anlatimi her sahnede tekrarlama; yalniz kisa not/eksik varsa kisa ozet ekle.
    anlatim_temiz = anlatim.strip()
    anlatim_blok = f"\nANLATIM (kisa):\n{anlatim_temiz[:2500]}\n" if (anlatim_temiz and anlatim_temiz != sinopsis.strip()) else ""
    kimlik_blok = (f"KAYITLI KIMLIKLER:\nmekan: {ids['mekan']} | saat: {ids['saat']} | "
                   f"karakterler: {ids['karakterler']} | nesneler: {ids['nesneler']}\n"
                   + (f"TARIFLER:\n{bilinen}\n" if bilinen else ""))
    mesaj = (f"SINOPSIS:\n{sinopsis.strip()}\n{anlatim_blok}\nTUM SAHNELER (akis):\n{ozetler}\n{onceki_blok}\n"
             f"{kimlik_blok}\nYAZILACAK SAHNE {sahne['no']}: {sahne['baslik']} - {sahne.get('ozet', '')}")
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


SURE_SATIR = re.compile(r"(?i)^\s*-\s*s[uü]re\s+hedefi\s*:\s*(.+)$")


def brief_hedef_sure(film):
    """00_brief/brief.md icindeki 'Süre hedefi' satirini saniyeye cevirir; yoksa None."""
    p = film / "00_brief" / "brief.md"
    if not p.exists():
        return None
    for satir in p.read_text(encoding="utf-8").splitlines():
        m = SURE_SATIR.match(satir)
        if not m:
            continue
        deger = m.group(1).strip().lower()
        if not deger:
            return None
        mmss = re.search(r"(\d+)\s*:\s*(\d{1,2})", deger)
        if mmss:
            sn = int(mmss.group(1)) * 60 + int(mmss.group(2))
            return float(sn) if sn > 0 else None
        aralik = re.search(r"(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*(dk|dakika|min|sn|saniye|sec|s)?\b", deger)
        if aralik:
            a = float(aralik.group(1).replace(",", "."))
            b = float(aralik.group(2).replace(",", "."))
            carpan = 60.0 if (aralik.group(3) or "") in ("dk", "dakika", "min") else 1.0
            return round(((a + b) / 2.0) * carpan, 2) if (a + b) > 0 else None
        dk = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:dk|dakika|min)\b", deger)
        sn_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:sn|saniye|sec|s)\b", deger)
        if dk or sn_m:
            toplam = (float(dk.group(1).replace(",", ".")) * 60.0 if dk else 0.0) + (
                float(sn_m.group(1).replace(",", ".")) if sn_m else 0.0
            )
            return round(toplam, 2) if toplam > 0 else None
        tek = re.search(r"(\d+(?:[.,]\d+)?)", deger)
        if tek:
            v = float(tek.group(1).replace(",", "."))
            return v if v > 0 else None
    return None


def _sure(s):
    try:
        v = float(s.get("sure_sn") or 0)
    except (TypeError, ValueError):
        v = 0.0
    return v if v > 0 else 2.33


def _sahne_sureleri(film, sahneler, hedef_sahneler=None, mevcut_sure=0.0):
    """Sahne surelerini {sahne_id: sn} olarak hesaplar. Brief'te sure hedefi varsa sismeyi (ornegin tek sahneye
    tum filmin suresinin yazilmasi) duzeltir ve hedef butceye orantili dagitir."""
    hedef_liste = list(sahneler if hedef_sahneler is None else hedef_sahneler)
    if not hedef_liste:
        return {}
    toplam_sahne = len(sahneler)
    hedef = brief_hedef_sure(film)
    if not hedef or hedef <= 0:
        return {s["id"]: round(_sure(s), 2) for s in hedef_liste}

    ham = []
    for s in hedef_liste:
        try:
            v = float(s.get("sure_sn") or 0)
        except (TypeError, ValueError):
            v = 0.0
        # Cok sahneli filmde tek sahne toplam hedefin %60'ini veya fazlasini aliyorsa (model toplam sureyi yazdiysa) gecersiz say.
        if toplam_sahne >= 2 and v >= hedef * 0.6:
            v = 0.0
        ham.append(v if v > 0 else 0.0)

    esit = max(1.0, hedef / max(toplam_sahne, 1))
    kalan = hedef - max(0.0, float(mevcut_sure or 0.0))
    # Eksik (0) sahneleri sabit 2.33 yerine hedefe uygun bir tabanla doldur.
    agirlik = [v if v > 0 else round(esit, 2) for v in ham]
    toplam_agirlik = sum(agirlik)
    # Mevcut + yeni toplam Brief hedefini %15'ten fazla asmiyorsa ve hic eksik/sisme duzeltmesi gerekmiyorsa koru.
    if all(v > 0 for v in ham) and (mevcut_sure + toplam_agirlik) <= hedef * 1.15:
        return {s["id"]: round(v, 2) for s, v in zip(hedef_liste, agirlik)}

    # Kalan butceyi agirliklara gore dagit; mevcut cekimler butceyi zaten doldurduysa makul bir alt sinir kullan.
    taban_min = min(1.5, esit)
    butce = kalan if kalan >= len(hedef_liste) * taban_min else min(hedef, len(hedef_liste) * min(esit, 4.0))
    olcek = butce / toplam_agirlik if toplam_agirlik > 0 else 1.0
    if mevcut_sure + toplam_agirlik <= hedef * 1.15 and olcek >= 1.0:
        sonuc = [round(v, 2) for v in agirlik]
    else:
        sonuc = [round(max(taban_min, v * olcek), 2) for v in agirlik]
        # Yuvarlama farkini son sahnede hedef butceye yaklastir (alt siniri bozmadan).
        fark = round(butce - sum(sonuc), 2)
        if sonuc and sonuc[-1] + fark >= taban_min:
            sonuc[-1] = round(sonuc[-1] + fark, 2)
    return {s["id"]: d for s, d in zip(hedef_liste, sonuc)}


# Plan iskeletine varsayilan kapsama (2026-11-27 kalyon denemesi: bos size/angle/move dort ayni onden kadraj verdi).
# Sira klasik kapsama: kurulum genisi -> orta -> yakin -> cok genis; ardisik iki plan ayni olcekte olmaz. Yonetmen degistirir.
KAPSAMA = (
    ("Wide shot", "high angle establishing view", "slow push-in"),
    ("Medium shot", "low angle three-quarter side view", "tracking shot, truck alongside the subject"),
    ("Close-up detail shot", "dramatic low angle", "subtle handheld drift"),
    ("Extreme wide shot", "rear three-quarter high angle", "slow dolly out"),
)


def varsayilan_kapsama(sira):
    """sira (0'dan) -> {size, angle, move}; dongusel, ardisik iki plan ayni olcekte degil (fallback)."""
    size, angle, move = KAPSAMA[sira % len(KAPSAMA)]
    return {"size": size, "angle": angle, "move": move}


_DONUSUM_RE = re.compile(r"\b(d[oö]n[uü][sş][uü]m|d[oö]n[uü][sş][uü]r|d[oö]n[uü][sş]t[uü]|transform|turns?\s+into|becomes?\s+a|evrim|metamorfoz)\w*", re.I)
_TAKIP_RE = re.compile(r"\b(kovala|ko[sş]|ka[cç]|takip|pe[sş]inden|chase|run|flee|pursu)\w*", re.I)
_YAKIN_RE = re.compile(r"\b(yak[iı]n|y[uü]z[uü]|g[oö]z[uü]|bak[iı][sş]|f[iı]s[iı]lt|elini|pen[cç]e|di[sş]|close|face|eye|whisper|detail)\w*", re.I)
_DARBE_RE = re.compile(r"\b(sald[iı]r|vuru[sş]|vurur|[cç]arp|patla|at[iı]l|s[iı][cç]ra|yakala|impact|strike|pounce|attack|slam)\w*", re.I)
_SESSIZ_RE = re.compile(r"\b(sessiz|yaln[iı]z|uzakla[sş]|bo[sş]|son|silence|empty|still|alone|depart)\w*", re.I)


def sahne_kapsama(sahne, sira=0, toplam=1, onceki_size=""):
    """Sahne iceriginden (aksiyon, replik, donusum, konum) anlamli {size, angle, move} secer; kor sira%4 yapmaz."""
    metin = " ".join(str(sahne.get(k) or "") for k in ("baslik", "ozet", "olay"))
    replik_var = bool(sahne.get("replik"))
    karakterler = sahne.get("karakterler") or []
    donusum = bool(sahne.get("form_transition") or _DONUSUM_RE.search(metin))
    if donusum:
        size, angle, move = "Medium close-up", "low angle", "slow push-in"
    elif _DARBE_RE.search(metin):
        size, angle, move = "Close-up", "low angle", "locked-off static frame"
    elif _TAKIP_RE.search(metin):
        size, angle, move = "Medium shot", "eye level", "tracking shot, truck alongside the subject"
    elif replik_var or _YAKIN_RE.search(metin):
        size, angle, move = "Close-up", "eye level", "slow push-in"
    elif sira == 0 and toplam > 1:
        size, angle, move = "Wide shot", "eye level", "slow push-in"
    elif (sira == toplam - 1 and toplam > 1) or (_SESSIZ_RE.search(metin) and not karakterler):
        size, angle, move = "Wide shot", "high angle", "locked-off static frame"
    else:
        return varsayilan_kapsama(sira)
    if onceki_size and size == onceki_size:
        alt_size, alt_angle, _ = KAPSAMA[(sira + 1) % len(KAPSAMA)]
        size = alt_size if alt_size != onceki_size else ("Medium shot" if size in ("Wide shot", "Close-up") else "Medium close-up")
        if angle == "eye level":
            angle = alt_angle
    return {"size": size, "angle": angle, "move": move}


def _donusum_ayir(sahne, cont):
    """Sahnedeki karakter donusumunu (form_transition) cozer -> (form_transition, start_characters, end_characters)."""
    karakterler = list(sahne.get("karakterler") or [])
    gecisler = [dict(ft) for ft in (sahne.get("form_transition") or [])
                if isinstance(ft, dict) and ft.get("from_id") and ft.get("to_id") and ft["from_id"] != ft["to_id"]]
    if not gecisler and len(karakterler) >= 2:
        metin = " ".join(str(sahne.get(k) or "") for k in ("baslik", "ozet", "olay"))
        if _DONUSUM_RE.search(metin):
            kayitlar = (cont or {}).get("characters") or {}
            yaratiklar = [c for c in karakterler if isinstance(kayitlar.get(c), dict) and kayitlar[c].get("tur") == "yaratik"]
            normal = [c for c in karakterler if c not in yaratiklar]
            if len(yaratiklar) == 1 and normal:
                gecisler = [{"from_id": normal[0], "to_id": yaratiklar[0]}]
    if not gecisler:
        return [], karakterler, []
    hedefler = {ft["to_id"] for ft in gecisler}
    kaynaklar = {ft["from_id"] for ft in gecisler}
    baslangic = [c for c in karakterler if c not in hedefler] or karakterler[:1]
    bitis = [c for c in karakterler if c not in kaynaklar] or [ft["to_id"] for ft in gecisler]
    return gecisler, baslangic, bitis


_SABLON_AMAC = frozenset({"establish the place and the scale", "establish the place and scale"})


def sablon_plan_mi(shot):
    """film_baslat.py'nin biraktigi dokunulmamis sc01_sh01 sablon planiysa True."""
    if not isinstance(shot, dict):
        return False
    if shot.get("keyframe") or shot.get("niyet"):
        return False
    if shot.get("characters") or shot.get("location") or shot.get("time") or shot.get("props"):
        return False
    amac = str(shot.get("purpose") or "").strip().lower()
    if amac in _SABLON_AMAC:
        return True
    return (
        not str(shot.get("start_state") or "").strip()
        and not str(shot.get("action") or "").strip()
        and str(shot.get("size") or "").strip() == "Extreme wide shot"
    )


def plan_taslagi(film):
    """Plani olmayan sahneler icin plan iskeleti (kimlikler, sahne-temelli kamera, sure, audio_tr; dokunulmamis sablon plani dislanir)."""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    mevcut_shots = [p for p in (sl.get("shots") or []) if not sablon_plan_mi(p)]
    var = {p.get("id") for p in mevcut_shots}
    sahne_no_ile = {str(p.get("scene")) for p in mevcut_shots}
    sahneler = yukle(film).get("sahneler") or []
    plansiz = [s for s in sahneler if not (s.get("planlar") or str(s.get("no")) in sahne_no_ile)]
    mevcut_sure = 0.0
    for p in mevcut_shots:
        try:
            mevcut_sure += max(0.0, float(p.get("duration_s") or 0))
        except (TypeError, ValueError):
            pass
    sureler = _sahne_sureleri(film, sahneler, hedef_sahneler=plansiz, mevcut_sure=mevcut_sure)
    out = []
    onceki_size = str(mevcut_shots[-1].get("size") or "") if mevcut_shots else ""
    toplam_plan = len(mevcut_shots) + len(plansiz)
    for s in plansiz:
        try:
            perde = int(s.get("perde") or 1)
        except (TypeError, ValueError):
            perde = 1
        n = 1
        while f"sc{perde:02d}_sh{n:02d}" in var | {o["id"] for o in out}:
            n += 1
        ses = s.get("ses") or {}
        kamera = sahne_kapsama(s, len(mevcut_shots) + len(out), toplam_plan, onceki_size=onceki_size)
        onceki_size = kamera["size"]
        gecisler, bas_kar, bit_kar = _donusum_ayir(s, cont)
        plan = {
            **kamera, "kamera_kaynak": "taslak",
            "id": f"sc{perde:02d}_sh{n:02d}", "scene": s["no"], "priority": "ESSENTIAL", "engine": _ortak.varsayilan_motor(),
            "purpose": f"{int(s['no']):02d}. {s.get('baslik', '')}", "characters": bas_kar,
            "location": s.get("mekan") or "", "time": s.get("saat") or "", "props": list(s.get("nesneler") or []),
            "duration_s": sureler[s["id"]], "audio": "",
            "audio_tr": ", ".join(v for v in (ses.get("ortam"), ses.get("efekt")) if v),
            "notes_tr": s.get("olay") or s.get("ozet") or "", "sahne_id": s["id"], "taslak": True,
        }
        if str(s.get("slugline") or "").strip():
            plan["slugline"] = str(s["slugline"]).strip()
        if s.get("replik"):
            plan["dialogue"] = list(s["replik"])
        mood = str(s.get("mood") or ses.get("muzik") or "").strip()
        if mood:
            plan["mood"] = mood
        if gecisler:
            plan["form_transition"] = gecisler
            plan["start_characters"] = bas_kar
            plan["end_characters"] = bit_kar
        kart = _tarif.varsayilan_niyet_karti(plan, sahne=s, cont=cont)
        plan = {**_tarif.plana_uygula(plan, kart), "niyet": kart}
        out.append(plan)
    return out


def plan_taslagi_yaz(film, planlar):
    """Plan iskeletlerini shotlist'e ekler (dokunulmamis sablon plani temizler, shotlist.json.bak alir) ve sahnelerin 'planlar' alanini gunceller."""
    yol_sl = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(yol_sl, {"shots": []}) or {"shots": []}
    import shutil
    if yol_sl.exists():
        shutil.copy2(yol_sl, yol_sl.with_name("shotlist.json.bak"))
    kalan = [p for p in (sl.get("shots") or []) if not sablon_plan_mi(p)]
    sl["shots"] = kalan + [{k: v for k, v in p.items() if k != "sahne_id"} for p in planlar]
    _ortak.json_yaz(yol_sl, sl)
    veri = yukle(film)
    by = {p["sahne_id"]: p["id"] for p in planlar}
    veri["sahneler"] = [{**s, "planlar": list(s.get("planlar") or []) + [by[s["id"]]]} if s["id"] in by else s for s in veri.get("sahneler") or []]
    kaydet(film, veri)


def ses_taslagi(film):
    """Sahne notlarindan ses plani (ortam, efekt, zaman) ve muzik cue taslagi. Mevcut cue_sheet'e dokunmaz."""
    sahneler = yukle(film).get("sahneler") or []
    sureler = _sahne_sureleri(film, sahneler)
    t, ses, cues = 0.0, [], []
    for s in sahneler:
        d = sureler[s["id"]]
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
