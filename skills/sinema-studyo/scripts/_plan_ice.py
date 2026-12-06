"""Yapilandirilmis plan listesinden (00_brief/anlatim.md) dogrudan plan + sahne kurar; dil modeli yok, metin aynen kalir.

Satir: '12. sc03_sh01b (Revize · Uzun 3.75 sn) · Baslik: aciklama'. Yonetmenin satiri plana `kaynak_satir` olarak
AYNEN yazilir. Dolu plana (icerik, keyframe, niyet, take) asla dokunulmaz; yalniz bos sablon plani degistirilir.
Hicbir onay yazmaz: sahneler `taslak` kalir, onayi yonetmen verir.
"""
import re

import _ortak
import _senaryo

SATIR = re.compile(
    r"^\s*(\d+)[.)]\s*(?:`|\*\*)?(sc(\d+)_sh\w+?)(?:`|\*\*)?\s*(?:\(([^)]*)\))?\s*[·\-–\u2014|]\s*([^:]+?)\s*:\s*(.+)$"
)
SATIR_ZAMAN_KIMLIK = re.compile(
    r"^\s*(?:\[\s*(\d{1,2}:\d{2})(?:\s*[-–\u2014]\s*(\d{1,2}:\d{2}))?\s*\]|"
    r"(\d{1,2}:\d{2})(?:\s*[-–\u2014]\s*(\d{1,2}:\d{2}))?)\s*[-–\u2014·|:]?\s*"
    r"(?:`|\*\*)?(sc(\d+)_sh\w+?)(?:`|\*\*)?\s*(?:\(([^)]*)\))?\s*[·\-–\u2014|]\s*([^:]+?)\s*:\s*(.+)$"
)
PERDE_BASLIK = re.compile(r"^\s*(?:perde\s+(\d+)|final\b)", re.IGNORECASE)
SLUGLINE_HARIC = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:(?:INT|EXT|IC|İÇ|DIS|DIŞ|I/E)\.|(?:INT|EXT)\./(?:EXT|INT)\.|SAHNE\s+\d+)",
    re.IGNORECASE,
)
SURE = re.compile(r"(?i)(\d+(?:[.,]\d+)?)\s*sn\b")
VARSAYILAN_SURE_SN = 4.0
KAYNAK = "plan_listesi"
ESIK_SERBEST_PIK = 3

# Plan satiri metninden kural tabanli temel ses notlari (ortam + olay/efekt).
# Muzik bos birakilir ki bc08a03 perde basina yedek cue davranisi korunsun.
_ORTAM_KURALLARI = (
    (re.compile(r"f[iı]rt[iı]na|[sş]im[sş]ek|g[oö]k\s*g[uü]r", re.IGNORECASE), "fırtına rüzgârı ve gök gürültüsü"),
    (re.compile(r"dalga|deniz|k[oö]p[uü]k|k[iı]y[iı]|kayal[iı]k|akdeniz|hali[cç]", re.IGNORECASE), "deniz dalgaları ve kıyı uğultusu"),
    (re.compile(r"ya[gğ]mur|[iı]slak\s+(?:ta[sş]|sokak|zemin|halat|basamak)", re.IGNORECASE), "yağmur ve ıslak zemin ortamı"),
    (re.compile(r"r[iı]ht[iı]m|tersane|liman|iskele", re.IGNORECASE), "liman suyu ve ahşap rıhtım gıcırtısı"),
    (re.compile(r"g[uü]verte|kalyon|gemi|ambar|kamara|pruva|direk", re.IGNORECASE), "ahşap gemi gövdesi gıcırtısı"),
    (re.compile(r"alev|yanan|yang[iı]n|kor\b", re.IGNORECASE), "çıtırdayan alevler ve dumanlı ortam"),
    (re.compile(r"r[uü]zg[aâ]r", re.IGNORECASE), "rüzgâr uğultusu"),
    (re.compile(r"sis(?:li|e|ten|in)?\b|alacakaranl[iı]k", re.IGNORECASE), "sessiz sisli açık hava ortamı"),
    (re.compile(r"sokak|kule|kasaba|pencere|fener\s+odas|merdiven", re.IGNORECASE), "gece mekan sessizliği ve hafif rüzgâr"),
    (re.compile(r"gece|karanl[iı]k|dolunay|lo[sş]|mum|gaz\s+lamba", re.IGNORECASE), "loş gece sessizliği"),
    (re.compile(r"sabah|g[uü]ne[sş]", re.IGNORECASE), "sabah açık hava ortamı"),
)
_EFEKT_KURALLARI = (
    (re.compile(r"[cç]eki[cç]|[cç]ivi|[cç]ak[iı]lma|darbe", re.IGNORECASE), "çekiç darbeleri ve çivi çakılması"),
    (re.compile(r"kap[iı]|g[iı]c[iı]rda|kapanma", re.IGNORECASE), "ağır kapı gıcırtısı ve kapanma"),
    (re.compile(r"ad[iı]m|y[uü]r[uü]y[uü][sş]|t[iı]rman|[cç][iı]k[iı][sş]|s[uü]z[uü]len", re.IGNORECASE), "zeminde ayak sesleri"),
    (re.compile(r"sayfa|kitap|defter|par[sş][oö]men|harita", re.IGNORECASE), "parşömen ve sayfa çevirme sesi"),
    (re.compile(r"kum\s+saati|kum(?:un|u)?\s+(?:taneleri|ak[iı][sş]|d[oö]k[uü]l)", re.IGNORECASE), "ince kum dökülme sesi"),
    (re.compile(r"fitil|top(?:lar|u)?\b", re.IGNORECASE), "yanan fitil cızırtısı"),
    (re.compile(r"fare|ko[sş]an|ka[cç][iı][sş]", re.IGNORECASE), "hızlı koşuşma ve tırmalama sesleri"),
    (re.compile(r"boru(?:su|yu|sunu)?\b", re.IGNORECASE), "derin pirinç boru sesi"),
    (re.compile(r"zil(?:i|in|ler)?\b|[cç][iı]nlama", re.IGNORECASE), "uzaktan metal zil çınlaması"),
    (re.compile(r"gong\b", re.IGNORECASE), "derin bas gong sönümlenmesi"),
    (re.compile(r"[cç]arp[iı][sş]ma|h[uü]cum|[cç]arpan", re.IGNORECASE), "sert çarpışma ve dalga patlaması"),
    (re.compile(r"zincir|halat(?:[iı]n)?\s+(?:geril|savrul|boyunca)", re.IGNORECASE), "gerilen zincir ve halat sesi"),
    (re.compile(r"[sş]im[sş]ek", re.IGNORECASE), "yakın şimşek çakması"),
    (re.compile(r"barometre|mercek|cam\s+boru", re.IGNORECASE), "hafif cam ve mekanizma tıkırtısı"),
)


def ses_notu_cikar(baslik, aciklama):
    """Plan satirindaki somut ipuclarindan temel ortam ve olay/efekt ses notu cikarir (muzik bos kalir)."""
    metin = f"{baslik or ''} {aciklama or ''}".strip()
    if not metin:
        return {"ortam": "", "muzik": "", "efekt": ""}
    ortamlar = []
    for desen, etiket in _ORTAM_KURALLARI:
        if desen.search(metin) and etiket not in ortamlar:
            ortamlar.append(etiket)
            if len(ortamlar) >= 2:
                break
    efektler = []
    for desen, etiket in _EFEKT_KURALLARI:
        if desen.search(metin) and etiket not in efektler:
            efektler.append(etiket)
            if len(efektler) >= 2:
                break
    return {
        "ortam": ", ".join(ortamlar),
        "muzik": "",
        "efekt": ", ".join(efektler),
    }


def _mmss_sn(metin):
    if not metin or ":" not in metin:
        return None
    dk, sn = metin.split(":", 1)
    return int(dk) * 60 + int(sn)


def _zaman_farki(bas, bit):
    a, b = _mmss_sn(bas), _mmss_sn(bit)
    if a is not None and b is not None and b > a:
        return float(b - a)
    return 0.0


def _baslik_aciklama_ayir(govde, varsayilan_baslik):
    temiz = str(govde or "").strip()
    m = re.match(r"^(?:\*\*|`)?([^:.\n]{2,80}?)(?:\*\*|`)?\s*:\s*(.+)$", temiz)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return varsayilan_baslik, temiz


def satirlari_ayir(anlatim):
    """Anlatimdaki plan satirlari -> [{no, id, perde, ek, baslik, aciklama, sure_sn, satir}] ve tekrar eden kimlikler."""
    out, gorulen, tekrar = [], set(), []
    satir_listesi = str(anlatim or "").splitlines()
    for sira, ham in enumerate(satir_listesi, 1):
        m = SATIR.match(ham)
        if m:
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
            continue
        mz = SATIR_ZAMAN_KIMLIK.match(ham)
        if mz:
            pid = mz.group(5)
            if pid in gorulen:
                tekrar.append(pid)
                continue
            gorulen.add(pid)
            ek = (mz.group(7) or "").strip()
            sure = SURE.search(ek)
            zaman_sn = _zaman_farki(mz.group(1) or mz.group(3), mz.group(2) or mz.group(4))
            sure_sn = float(sure.group(1).replace(",", ".")) if sure else zaman_sn
            out.append({"no": len(out) + 1, "id": pid, "perde": int(mz.group(6)), "ek": ek, "baslik": mz.group(8).strip(),
                        "aciklama": mz.group(9).strip(), "sure_sn": sure_sn, "satir": ham.strip()})
    if out:
        return out, tekrar

    # Kimliksiz zaman damgali veya numarali pik satirlari (>= 3 satirsa plan listesi olarak ayristir).
    serbest = []
    perde = 1
    perde_sayac = {}
    for ham in satir_listesi:
        if SLUGLINE_HARIC.match(ham):
            continue
        mp = PERDE_BASLIK.match(ham)
        if mp:
            perde = int(mp.group(1)) if mp.group(1) else (perde + 1)
            continue
        mz = _senaryo.PIK_ZAMAN.match(ham)
        if mz:
            bas, bit = mz.group(1) or mz.group(3), mz.group(2) or mz.group(4)
            govde = mz.group(5).strip()
            perde_sayac[perde] = perde_sayac.get(perde, 0) + 1
            no = len(serbest) + 1
            pid = f"sc{perde:02d}_sh{perde_sayac[perde]:02d}"
            baslik, aciklama = _baslik_aciklama_ayir(govde, f"Plan {no}")
            sure = SURE.search(govde)
            sure_sn = float(sure.group(1).replace(",", ".")) if sure else _zaman_farki(bas, bit)
            ek = f"{bas}-{bit}" if bit else (bas or "")
            serbest.append({"no": no, "id": pid, "perde": perde, "ek": ek, "baslik": baslik,
                            "aciklama": aciklama, "sure_sn": sure_sn, "satir": ham.strip()})
            continue
        mn = _senaryo.PIK_NUMARA.match(ham)
        if mn:
            perde_sayac[perde] = perde_sayac.get(perde, 0) + 1
            no = int(mn.group(1))
            pid = f"sc{perde:02d}_sh{perde_sayac[perde]:02d}"
            baslik = mn.group(2).strip()
            aciklama = mn.group(3).strip()
            sure = SURE.search(f"{baslik} {aciklama}")
            sure_sn = float(sure.group(1).replace(",", ".")) if sure else 0.0
            serbest.append({"no": no, "id": pid, "perde": perde, "ek": "", "baslik": baslik,
                            "aciklama": aciklama, "sure_sn": sure_sn, "satir": ham.strip()})
    if len(serbest) >= ESIK_SERBEST_PIK:
        return serbest, tekrar
    return [], tekrar


def _plan(s, sira, toplam, onceki_size):
    kapsama = _senaryo.sahne_kapsama({"baslik": s["baslik"], "ozet": s["aciklama"], "olay": s["aciklama"]}, sira, toplam, onceki_size)
    ses = ses_notu_cikar(s["baslik"], s["aciklama"])
    audio_tr = ", ".join(v for v in (ses["ortam"], ses["efekt"]) if v)
    plan = {
        **kapsama, "kamera_kaynak": "taslak", "id": s["id"], "scene": s["perde"], "priority": "ESSENTIAL",
        "engine": _ortak.varsayilan_motor(), "purpose": f"{s['no']:02d}. {s['baslik']}", "characters": [], "location": "",
        "time": "", "props": [], "duration_s": s["sure_sn"] or VARSAYILAN_SURE_SN, "audio": "", "action": s["aciklama"],
        "notes_tr": s["aciklama"], "taslak": True, "kaynak": KAYNAK, "kaynak_satir": s["satir"],
    }
    if audio_tr:
        plan["audio_tr"] = audio_tr
    if s["ek"]:
        plan["continuity_note"] = s["ek"]
    return plan


def _sahne(s, i):
    ses = ses_notu_cikar(s["baslik"], s["aciklama"])
    return {
        "id": f"s{i:02d}", "no": i, "perde": s["perde"], "baslik": s["baslik"], "ozet": s["aciklama"], "slugline": "",
        "mekan": "", "saat": "", "karakterler": [], "nesneler": [], "olay": s["aciklama"], "replik": [],
        "ses": ses, "sure_sn": s["sure_sn"], "planlar": [s["id"]], "detay": True, "zenginlestirildi": False,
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
            return {**veri, "schema_version": veri.get("schema_version") or _senaryo.SCHEMA_VERSION,
                    "model": veri.get("model") or KAYNAK, "sahneler": yeni_sahne,
                    "yeni_oneriler": _senaryo.yeni_oneri_topla(yeni_sahne)}

        _ortak.json_guncelle(yol_sn, sahne_yaz, {})
        sahne_say = len(yeni_sahne)
    if state_guncelle and (sonuc["planlar"] or sahne_say):
        import durum
        durum.guncelle(film)
    return {**sonuc, "sahneler": sahne_say, "yedek": yedek}
