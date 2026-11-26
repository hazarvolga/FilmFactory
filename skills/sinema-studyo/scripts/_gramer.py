#!/usr/bin/env python3
"""sinema-studyo yaratici gramer uyarilari (2.5.0).

Kapilardan (_kapi.py) farki: buradaki hicbir kontrol komut durdurmaz. Guvenlik, lisans ve maliyet
engeller; yaratici gramer yalniz uyarir ve yonetmen gerekceyle susturabilir. Her fonksiyon uyari
metinlerinin listesini doner (bos liste = sorun yok).

  olcek merdiveni   ayni sahnede ardisik planlar en az 2 kademe farkli olmali (plan: olcek_kabul)
  coverage          cok karakterli sahnede tepki/yakin plan; bos beat alani (plan: coverage_kabul)
  izlenmemis secim  take oynatilip izlenmeden SECILDI yapilmis (take-log: izlendi)
  stres testi       karakter/mekan referansi 2 farkli kosulda denenmeden kilitlenmis
  deger degisimi    sahne dokumunde giris/cikis degeri bos veya ayni
  ses baglantisi    kartin ses_olayi'ni tasiyan mix katmani yok veya kilit anla oturmuyor (2.6)
  karmasiklik       tek planda birden fazla kamera hareketi (plan: karmasiklik_kabul) (2.6)

Kurallar kullanicinin cinema-make bilgi kutuphanesinden uyarlandi (CREDITS.md).
"""
import re
from pathlib import Path

import _ortak
import _tarif

MIN_KADEME_FARKI = 2
MIN_STRES = 2
MERDIVEN_DISI = re.compile(r"insert|over[- ]the[- ]shoulder|\bots\b|two[- ]shot|three[- ]shot|\b2[- ]?shot\b")
# Sira onemli: 'medium close' once, 'close' sonra; 'extreme wide' once, 'wide' sonra.
MERDIVEN = [
    (1, r"extreme close|\becu\b|\bxcu\b"),
    (3, r"medium close|\bmcu\b"),
    (2, r"close[- ]?up|\bcu\b|\bclose\b"),
    (5, r"medium long|medium wide|cowboy|american|\bmls\b|\bmws\b"),
    (4, r"medium|\bms\b"),
    (6, r"full shot|full body|\bfs\b"),
    (8, r"extreme wide|extreme long|\bews\b|\bels\b"),
    (7, r"wide|long shot|\bws\b|\bls\b"),
]
YAKIN_COVERAGE = {"reaction", "close-up", "closeup", "close up"}


# ---------------------------------------------------------------- C1 olcek merdiveni
def olcek_kademesi(size):
    """'size' metnini 8 kademeli merdivene cevirir (1 ECU ... 8 EWS). Merdiven disi veya taninmayan: None."""
    metin = str(size or "").strip().lower()
    if not metin or MERDIVEN_DISI.search(metin):
        return None
    return next((kademe for kademe, desen in MERDIVEN if re.search(desen, metin)), None)


def olcek_uyarilari(shots):
    uyari, onceki = [], None
    for s in shots:
        kademe = olcek_kademesi(s.get("size"))
        if kademe is None:
            continue                      # insert / OTS / taninmayan: zinciri bozmaz, tahmin edilmez
        if (onceki and onceki[0].get("scene") == s.get("scene") and abs(onceki[1] - kademe) < MIN_KADEME_FARKI
                and not str(s.get("olcek_kabul") or "").strip()):
            uyari.append(f"olcek: {onceki[0]['id']} ({onceki[0].get('size')}) -> {s['id']} ({s.get('size')}) "
                         f"{abs(onceki[1] - kademe)} kademe; en az {MIN_KADEME_FARKI} olmali, kesme sicrar "
                         "(bilincliyse plana olcek_kabul yaz)")
        onceki = (s, kademe)
    return uyari


# ---------------------------------------------------------------- C2 coverage
def coverage_uyarilari(shots):
    if not any("coverage" in s for s in shots):
        return []                         # alanlari tasimayan eski shotlist
    uyari = []
    bos_beat = [s["id"] for s in shots if not str(s.get("beat") or "").strip()]
    if bos_beat:
        uyari.append(f"coverage: beat alani bos, plan hangi dramatik ani kapsiyor belli degil: {', '.join(bos_beat)}")
    for sahne in sorted({s.get("scene") for s in shots}, key=str):
        grup = [s for s in shots if s.get("scene") == sahne]
        if any(str(s.get("coverage_kabul") or "").strip() for s in grup):
            continue
        karakter = {c for s in grup for c in s.get("characters") or []}
        yakin = any(str(s.get("coverage") or "").strip().lower() in YAKIN_COVERAGE for s in grup)
        if len(karakter) >= 2 and not yakin:
            uyari.append(f"coverage: sahne {sahne} {len(karakter)} karakterli ama tepki veya yakin plan yok; kurguda "
                         "kesecek yer kalmaz (bilincliyse bir plana coverage_kabul yaz)")
    return uyari


# ---------------------------------------------------------------- C3 izlenmemis secim
def izlenmemis_secim_uyarilari(log):
    kotu = sorted({f"{r.get('shot', '?')} ({r.get('take', '?')})" for r in log
                   if r.get("karar", "").upper() == "SECILDI" and "izlendi" in r and not (r.get("izlendi") or "").strip()})
    if not kotu:
        return []
    return [f"izlenmeden SECILDI: {', '.join(kotu)}; pafta kareleri hareket, dudak, fizik ve sureklilik kabulu degildir "
            "(oynat, take-log.csv 'izlendi' sutununa 'evet' yaz)"]


# ---------------------------------------------------------------- C4 stres testi
def stres_uyarilari(cont):
    uyari = []
    for alan, ad in (("characters", "karakter"), ("locations", "mekan")):
        for isim, kayit in sorted((cont.get(alan) or {}).items()):
            if isinstance(kayit, dict) and kayit.get("ref") and len(kayit.get("stres") or []) < MIN_STRES:
                uyari.append(f"stres testi: {ad} '{isim}' {len(kayit.get('stres') or [])} kosulda denenmis; kilitlemeden "
                             f"once en az {MIN_STRES} farkli poz/isik karesi uret ('gorsel onayla ... --stres <kare> <kare>')")
    return uyari


# ---------------------------------------------------------------- C5 deger degisimi
def _alan(blok, etiket):
    m = re.search(rf"^[-*\s]*\**{etiket}\**\s*:\**[ \t]*(.*)$", blok, re.I | re.M)
    return m.group(1).strip().strip("*").strip() if m else ""


def deger_degisimi_uyarilari(metin):
    """Sahne dokumundeki (07-scene-breakdown.md) her 'Scene number' blogunda giris/cikis degeri dolu ve farkli mi?"""
    uyari = []
    for blok in re.split(r"(?=^[-*\s]*\**Scene number)", metin, flags=re.I | re.M):
        no = _alan(blok, "Scene number")
        if not no:
            continue                      # bos sablon blogu
        giris, cikis = _alan(blok, "Entering value"), _alan(blok, "Exiting value")
        if not giris or not cikis:
            uyari.append(f"senaryo: sahne {no} giris/cikis degeri bos; sahnenin neyi degistirdigi yazili degil")
        elif giris.lower() == cikis.lower():
            uyari.append(f"senaryo: sahne {no} ayni degerle ('{giris}') baslayip bitiyor; deger degismeyen sahne kesilebilir")
    return uyari


# ---------------------------------------------------------------- 2.6 ses baglantisi
def _ilk_klip_baslangici(film, shot_id):
    """(plan_basi_sn, klip_giris_sn, fps) ya da None: edit.json yok veya plan kurguda degil."""
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {})
    if not ed.get("klipler"):
        return None
    kesim, fps = _ortak.kesmeler(film, ed)
    basi = next((b for b, _, s in kesim if s == shot_id), None)
    klip = next((k for k in ed["klipler"] if k.get("shot") == shot_id), None)
    if basi is None or klip is None:
        return None
    return basi, int(klip.get("giris", 0)) / fps, fps


def _beklenen_an(film, shot, niyet):
    """Asil anin kurgu cizgisindeki saniyesi (jcut payi dusulmus); hesaplanamazsa None."""
    an = niyet.get("an")
    if not an:
        return None
    konum = _ilk_klip_baslangici(film, shot.get("id"))
    if konum is None:
        return None
    basi, giris, fps = konum
    tur = niyet.get("plan_turu")
    jcut = _tarif.tarif(tur).get("jcut_kare", 0) if _tarif.tur_var_mi(tur) else 0
    return basi + float(an["sn"]) - giris - jcut / fps, fps


def ses_olayi_uyarilari(film):
    film = Path(film)
    mix_yolu = film / "06_ses" / "mix" / "mix.json"
    if not mix_yolu.exists():
        return []                         # ses asamasi baslamadi: mix olmadan uyari yok
    katmanlar = _ortak.json_oku(mix_yolu, {}).get("katmanlar") or []
    shots = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}).get("shots", [])
    uyari = []
    for shot in shots:
        niyet = shot.get("niyet") or {}
        olay = str(niyet.get("ses_olayi") or "").strip()
        if not olay or niyet.get("ses_kaynagi") == "klip":
            continue
        asil = next((k for k in katmanlar if k.get("shot") == shot.get("id") and k.get("olay") == "asil_an"), None)
        if asil is None:
            uyari.append(f"ses: {shot.get('id')} plani '{olay}' sesini tasiyor ama mix.json'da bu plan icin "
                         "olay='asil_an' katmani yok (ses klibin kendisindeyse karta ses_kaynagi='klip' yaz)")
            continue
        beklenen = _beklenen_an(film, shot, niyet)
        if beklenen is None:
            continue
        sn, fps = beklenen
        at = float(asil.get("at", 0))
        if abs(at - sn) > 2 / fps:
            uyari.append(f"ses: {shot.get('id')} '{olay}' katmani {at:.2f} sn'de, asil an icin beklenen {sn:.2f} sn "
                         f"(fark {abs(at - sn) * fps:.1f} kare; sapma 2 kareyi asmamali)")
    return uyari


# ---------------------------------------------------------------- 2.6 karmasiklik butcesi
def _hareket_gruplari(metin):
    """Metinde gecen kamera hareketi gruplari; kok kelime basinda baslamali ('pan' 'expanding' icinde sayilmaz)."""
    metin = str(metin or "").lower()
    bilesik = [b for b in _tarif.BILESIK_HAREKETLER if b in metin]
    for b in bilesik:                     # 'dolly zoom' tek harekettir; kokleri ayrica sayilmaz
        metin = metin.replace(b, " ")
    return ([tuple(bilesik)] if bilesik else []) + [
        g for g in _tarif.KAMERA_HAREKETLERI if any(re.search(rf"\b{re.escape(kok)}", metin) for kok in g)]


def karmasiklik_uyarilari(shots):
    uyari = []
    for s in shots:
        if str(s.get("karmasiklik_kabul") or "").strip():
            continue
        gruplar = _hareket_gruplari(s.get("move"))
        if len(gruplar) > 1:
            gecen = ", ".join(g[0] for g in gruplar)
            uyari.append(f"karmasiklik: {s.get('id')} planinda birden fazla kamera hareketi var ({gecen}); tek plan, "
                         "tek kamera hareketi (bilincliyse plana karmasiklik_kabul yaz)")
    return uyari


# ---------------------------------------------------------------- film geneli
def film_uyarilari(film, stres=True):
    """Bir filmin tum gramer uyarilari. stres=False: 2.5.0 oncesi filmde stres testi sorulmaz."""
    film = Path(film)
    shots = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}).get("shots", [])
    dokum = film / "02_senaryo" / "07-scene-breakdown.md"
    uyari = olcek_uyarilari(shots) + coverage_uyarilari(shots)
    uyari += ses_olayi_uyarilari(film) + karmasiklik_uyarilari(shots)
    uyari += izlenmemis_secim_uyarilari(_ortak.take_log(film))
    if stres:
        uyari += stres_uyarilari(_ortak.json_oku(film / "continuity.json", {}))
    uyari += deger_degisimi_uyarilari(dokum.read_text(encoding="utf-8")) if dokum.exists() else []
    return uyari


def yazdir(uyarilar):
    if not uyarilar:
        return
    print(f"\nUYARI (yaratici gramer, engellemez): {len(uyarilar)}")
    for u in uyarilar:
        print(f"  - {u}")
