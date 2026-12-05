"""Uzun metraj (P4): kalici sekans kimligi, sekans paketi (shard), uzak sureklilik ve tamamlanma denetimi.

Sekans yeni bir veri sistemi degildir: senaryo sahnelerinin `perde` alanindan turetilir (Studio'daki Sekanslar
sekmesiyle ayni gruplama). Kimlik perde metninden kalici turer: "IIA" -> "SEQ-IIA"; perdesiz sahneler PERDESIZ.

Uzak sureklilik: continuity.json `durumlar` listesi (salt okunur; ajan yazmaz):
  {"id": "D1", "kimlik": "characters.C1", "alan": "kostum|yara|konum|...", "durum": "...", "bas": <sahne no>, "bit": <no|null>}
Ayni kimlik + ayni alanda gecerlilik araliklari cakisan iki durum celiskidir.
"""
import re
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _senaryo  # noqa: E402

PERDESIZ = "SEQ-PERDESIZ"
KIMLIK_ALANLARI = {"karakterler": "characters", "mekan": "locations", "saat": "time_of_day", "nesneler": "objects"}
SURE_TOLERANS = 0.10
KIMLIK_UZUNLUK = 36  # "SEQ-" ile birlikte 40: API'deki SEQ_ID_RE siniri
_TR_KATLA = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def sekans_kimligi(perde):
    """Perde metninden kalici kimlik: Turkce harf ASCII'ye katlanir, buyuk harf, en cok 36 karakter."""
    metin = str(perde or "").strip().translate(_TR_KATLA).upper()
    metin = re.sub(r"[^A-Z0-9]+", "-", metin).strip("-")[:KIMLIK_UZUNLUK].strip("-")
    return f"SEQ-{metin}" if metin else PERDESIZ


def _sira_anahtari(perde):
    """Studio siralamasi: sayisal parcalar sayi olarak; perdesiz en sonda."""
    if not str(perde or "").strip():
        return (1, [])
    return (0, [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.findall(r"\d+|\D+", str(perde).strip().lower())])


def _sahneler(film):
    return [s for s in (_senaryo.yukle(film).get("sahneler") or []) if isinstance(s, dict) and s.get("id")]


def _shotlar(film):
    return [s for s in (_ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
            if isinstance(s, dict) and s.get("id")]


def _sahne_planlari(sahne, shots):
    """Sahnenin planlari: `planlar` alani, yoksa shotlist `scene` == sahne no (baglanti denetimiyle ayni kural)."""
    if sahne.get("planlar"):
        return list(sahne["planlar"])
    return [p["id"] for p in shots if str(p.get("scene")) == str(sahne.get("no"))]


def _sahne_no(sahne, varsayilan):
    try:
        return int(sahne.get("no"))
    except (TypeError, ValueError):
        return varsayilan


def sekanslar(film):
    shots = _shotlar(film)
    gruplar, perdeler = {}, {}
    for i, s in enumerate(_sahneler(film), 1):
        perde = str(s.get("perde") or "").strip()
        kimlik = sekans_kimligi(perde)  # "II.A" ile "ii a" ayni kimlik: tek sekans
        perdeler.setdefault(kimlik, perde)
        gruplar.setdefault(kimlik, []).append((_sahne_no(s, i), s))
    sonuc = []
    for kimlik in sorted(gruplar, key=lambda k: _sira_anahtari(perdeler[k] if k != PERDESIZ else "")):
        perde = perdeler[kimlik]
        sahneler = [s for _, s in sorted(gruplar[kimlik], key=lambda x: x[0])]
        sonuc.append({"id": kimlik, "perde": perde, "sahneler": [s["id"] for s in sahneler],
                      "planlar": [p for s in sahneler for p in _sahne_planlari(s, shots)],
                      "sure_s": sum(float(s.get("sure_sn") or 0) for s in sahneler)})
    return sonuc


def _durumlar(cont):
    return [d for d in (cont or {}).get("durumlar") or [] if isinstance(d, dict) and d.get("kimlik")]


def _aralik(d):
    """(bas, bit) sahne no araligi; sayi olmayan deger varsa None (durum yok sayilir, uyarida gorunur)."""
    try:
        bas = float(d["bas"]) if d.get("bas") is not None else float("-inf")
        bit = float(d["bit"]) if d.get("bit") is not None else float("inf")
    except (TypeError, ValueError):
        return None
    return bas, bit


def _gecerli(d, nolar):
    aralik = _aralik(d)
    return aralik is not None and any(aralik[0] <= n <= aralik[1] for n in nolar)


def shard(film, seq_id):
    """Tek sekansin uretim baglami: sahneler, planlar, gecen kimlikler, gecerli durumlar, onceki sekansin kapanisi."""
    seq = sekanslar(film)
    sira = next((i for i, s in enumerate(seq) if s["id"] == seq_id), None)
    if sira is None:
        raise KeyError(f"sekans yok: {seq_id} (var olanlar: {', '.join(s['id'] for s in seq) or '-'})")
    hedef = seq[sira]
    sahne_map = {s["id"]: s for s in _sahneler(film)}
    shot_map = {s["id"]: s for s in _shotlar(film)}
    sahneler = [sahne_map[sid] for sid in hedef["sahneler"]]
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    kimlikler = {}
    for alan, grup in KIMLIK_ALANLARI.items():
        kayit = cont.get(grup) if isinstance(cont.get(grup), dict) else {}
        gecen = {x for s in sahneler for x in (s.get(alan) if isinstance(s.get(alan), list) else [s.get(alan)])
                 if isinstance(x, str) and x}
        kimlikler[grup] = {k: kayit[k] for k in sorted(gecen) if k in kayit}
    nolar = [_sahne_no(s, 0) for s in sahneler]
    onceki = None
    if sira > 0:
        o = seq[sira - 1]
        onceki = {"sekans": o["id"], "son_sahne": o["sahneler"][-1] if o["sahneler"] else None,
                  "son_plan": o["planlar"][-1] if o["planlar"] else None}
    return {"sekans": hedef, "sahneler": sahneler, "planlar": [shot_map[p] for p in hedef["planlar"] if p in shot_map],
            "kimlikler": kimlikler, "durumlar": [d for d in _durumlar(cont) if _gecerli(d, nolar)],
            "onceki_kapanis": onceki}


def uzak_sureklilik(film):
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    durumlar = _durumlar(cont)
    celiskiler, uyarilar = [], []
    for d in [d for d in durumlar if _aralik(d) is None]:
        uyarilar.append(f"{d.get('id')}: bas/bit sahne numarasi olmali (durum yok sayildi)")
    durumlar = [d for d in durumlar if _aralik(d) is not None]
    for d in durumlar:
        grup, _, kid = str(d["kimlik"]).partition(".")
        if not isinstance(cont.get(grup), dict) or kid not in cont[grup]:
            uyarilar.append(f"{d.get('id')}: {d['kimlik']} continuity.json'da kayitli degil")
    for i, a in enumerate(durumlar):
        for b in durumlar[i + 1:]:
            if a["kimlik"] != b["kimlik"] or (a.get("alan") or "") != (b.get("alan") or ""):
                continue
            (a0, a1), (b0, b1) = _aralik(a), _aralik(b)
            if a0 <= b1 and b0 <= a1:
                celiskiler.append(f"{a.get('id')} ve {b.get('id')}: {a['kimlik']} {a.get('alan') or ''} ayni sahnelerde "
                                  f"iki durum ({a.get('durum')!r} / {b.get('durum')!r})")
    return {"durum_sayisi": len(durumlar), "celiskiler": celiskiler, "uyarilar": uyarilar}


def _madde(mid, ad, durum, detay):
    return {"id": mid, "ad": ad, "durum": durum, "detay": detay}


def tamamlanma(film):
    """Film bitti mi: her sahnenin secili take'i, kurguda tekrar/bosluk, toplam sure ~ brief hedefi. Uyari dili."""
    film = Path(film)
    shots = _shotlar(film)
    secili = {r.get("shot") for r in _ortak.take_log(film) if (r.get("karar") or "").upper() == "SECILDI"}
    sahneler = _sahneler(film)
    eksik = [s["id"] for s in sahneler if not any(p in secili for p in _sahne_planlari(s, shots))]
    if not sahneler or not secili:  # bos film "tamam" sayilmaz: sahne ya da SECILDI kaydi yoksa olculecek bir sey yok
        detay = "Senaryoda sahne yok." if not sahneler else "SECILDI kaydi yok."
        maddeler = [_madde("sahne_take", "Her sahnenin secili take'i", "uyari", detay)]
    else:
        maddeler = [_madde("sahne_take", "Her sahnenin secili take'i", "uyari" if eksik else "ok",
                           ("Secili take'i olmayan sahne: " + ", ".join(eksik)) if eksik else "Her sahnede secili take var.")]
    edit_yolu = film / "05_kurgu" / "edit.json"
    klipler = (_ortak.json_oku(edit_yolu, {}) or {}).get("klipler") or [] if edit_yolu.exists() else []
    if not edit_yolu.exists():
        maddeler.append(_madde("kurgu", "Kurgu zaman cizelgesi", "uyari", "05_kurgu/edit.json yok."))
    elif not all(isinstance(k, dict) and k.get("shot") for k in klipler):
        pass  # Plan kimligi olmayan (kaba kurgu) klip var: tekrar/bosluk plan bazinda olculemez.
    else:
        kesimler, _ = _ortak.kesmeler(film)
        gorulen, tekrar, bosluk, son = set(), [], [], 0.0
        for bas, bit, shot in kesimler:
            if shot in gorulen and shot not in tekrar:
                tekrar.append(shot)
            gorulen.add(shot)
            if bas - son > 0.05:
                bosluk.append(f"{son:.2f}-{bas:.2f} sn")
            son = max(son, bit)
        maddeler.append(_madde("tekrar", "Klip tekrari", "uyari" if tekrar else "ok",
                               ("Kurguda tekrar eden plan: " + ", ".join(tekrar)) if tekrar else "Tekrar yok."))
        maddeler.append(_madde("bosluk", "Zaman cizelgesi boslugu", "uyari" if bosluk else "ok",
                               ("Bosluk: " + ", ".join(bosluk)) if bosluk else "Bosluk yok."))
        hedef = _senaryo.brief_hedef_sure(film)
        if hedef:
            fark = abs(son - hedef) / hedef
            maddeler.append(_madde("sure", "Toplam sure / brief hedefi", "uyari" if fark > SURE_TOLERANS else "ok",
                                   f"Kurgu {son:.1f} sn, hedef {hedef:g} sn (fark %{fark * 100:.0f}, tolerans %{SURE_TOLERANS * 100:.0f})."))
        # Brief'te hedef yoksa olculecek bir sey yok; madde eklenmez (bos hedef uyari sebebi degil).
    return {"durum": "uyari" if any(m["durum"] != "ok" for m in maddeler) else "ok", "maddeler": maddeler}
