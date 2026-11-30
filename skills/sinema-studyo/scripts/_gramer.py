#!/usr/bin/env python3
"""sinema-studyo yaratici gramer uyarilari (3.0.0).

Kapilardan (_kapi.py) farki: buradaki hicbir kontrol komut durdurmaz. Guvenlik, lisans ve maliyet
engeller; yaratici gramer yalniz uyarir ve yonetmen gerekceyle susturabilir. Her fonksiyon uyari
metinlerinin listesini doner (bos liste = sorun yok).

  olcek merdiveni   ayni sahnede ardisik planlar en az 2 kademe farkli olmali + 3+ monotonluk (plan: olcek_kabul)
  coverage          cok karakterli sahnede tepki/yakin plan; bos beat alani (plan: coverage_kabul)
  izlenmemis secim  take oynatilip izlenmeden SECILDI yapilmis (take-log: izlendi)
  stres testi       karakter/mekan referansi 2 farkli kosulda denenmeden kilitlenmis
  deger degisimi    sahne dokumunde giris/cikis degeri bos veya ayni
  ses baglantisi    kartin ses_olayi'ni tasiyan mix katmani yok veya kilit anla oturmuyor (2.6)
  karmasiklik       tek planda birden fazla kamera hareketi (plan: karmasiklik_kabul) (2.6)
  motivasyon        statik olmayan kamera hareketinde camera_motivation bos (plan: motivasyon_kabul) (3.0)
  eksen_180         ayni sahnede ekran yonu (L2R<->R2L) veya bakis yonu kirilimi (plan: eksen_kabul) (3.0)
  sahne_derinligi   detayli sahnede deger_degisimi / mizansen / blocking / chion_ses alanlari bos (B14)
  dramaturji paketi secili paketin senaryo uyarilari (ek_dramaturji_uyarilari, B16)
  z_ekseni          genis planlarda (MLS/FS/WS/EWS) z_layers bos / flat staging (plan: z_kabul) (3.0)

Kurallar kullanicinin cinema-make bilgi kutuphanesinden uyarlandi (CREDITS.md).
"""
import re
from pathlib import Path

import _dramaturji_yuvasi
import _ortak
import _tarif

MIN_KADEME_FARKI = 2
MIN_STRES = 2
MONOTON_ESIK = 3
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
STATIK_HAREKET = re.compile(
    r"^(?:static|locked(?:[- ]?off)?|lock[- ]?off|fixed|still|tripod|sabit|kilitli|hareketsiz|none|yok|-)"
    r"(?:[\s/,.;:-]+(?:static|locked(?:[- ]?off)?|lock[- ]?off|fixed|still|tripod|sabit|kilitli|hareketsiz|none|yok|-))*$",
    re.I,
)
EKRAN_YONU_ZIT = {("L2R", "R2L"), ("R2L", "L2R")}
BAKIS_YONU_NORM = {
    "left": "left",
    "offscreen_left": "left",
    "right": "right",
    "offscreen_right": "right",
}


def _shots_al(sl):
    """shotlist sozlugu ({'shots': [...]}) veya dogrudan plan listesini dondurur."""
    if isinstance(sl, dict):
        return sl.get("shots") or []
    return list(sl or [])


# ---------------------------------------------------------------- C1 olcek merdiveni
def olcek_kademesi(size):
    """'size' metnini 8 kademeli merdivene cevirir (1 ECU ... 8 EWS). Merdiven disi veya taninmayan: None."""
    metin = str(size or "").strip().lower()
    if not metin or MERDIVEN_DISI.search(metin):
        return None
    return next((kademe for kademe, desen in MERDIVEN if re.search(desen, metin)), None)


def olcek_grubu(kademe):
    """8 kademeli olcegi 3 ana gruba ayirir: 'yakin' (1-3), 'orta' (4-5), 'genis' (6-8)."""
    if kademe is None:
        return None
    if kademe <= 3:
        return "yakin"
    if kademe <= 5:
        return "orta"
    return "genis"


def _monoton_uyari_ekle(uyari, sahne, grup, seri):
    if len(seri) >= MONOTON_ESIK and not any(str(x.get("olcek_kabul") or "").strip() for x in seri):
        ids = ", ".join(str(x.get("id", "?")) for x in seri)
        uyari.append(
            f"olcek: sahne {sahne} arka arkaya {len(seri)} plan ayni '{grup}' olcek grubunda ({ids}); "
            "gorsel monotonluk riski (bilincliyse plana olcek_kabul yaz)"
        )


def olcek_uyarilari(shots):
    shots = _shots_al(shots)
    uyari, onceki = [], None
    monoton_sahne, monoton_grup, monoton_seri = None, None, []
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
        sahne, grup = s.get("scene"), olcek_grubu(kademe)
        if sahne == monoton_sahne and grup == monoton_grup:
            monoton_seri.append(s)
        else:
            _monoton_uyari_ekle(uyari, monoton_sahne, monoton_grup, monoton_seri)
            monoton_sahne, monoton_grup, monoton_seri = sahne, grup, [s]
    _monoton_uyari_ekle(uyari, monoton_sahne, monoton_grup, monoton_seri)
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


# ---------------------------------------------------------------- B14 sahne derinligi
DERINLIK_ALANLARI = {
    "deger_degisimi": ("giris", "cikis", "kutuplasma"),
    "mizansen": ("alan_derinligi", "isik_kontrasti", "kompozisyon_notu"),
    "blocking": ("ozne_hareketi", "kamera_iliskisi", "eksen_180"),
    "chion_ses": ("diegetik", "non_diegetik", "akuzmatik", "synchresis_ani", "eklenen_deger"),
}


def sahne_derinlik_eksikleri(sahne):
    """Detayli sahnenin bos derinlik alanlari ('grup.alan' listesi). Detaysiz sahne denetlenmez."""
    if not isinstance(sahne, dict) or not sahne.get("detay"):
        return []
    eksik = []
    for grup, alanlar in DERINLIK_ALANLARI.items():
        blok = sahne.get(grup) if isinstance(sahne.get(grup), dict) else {}
        eksik += [f"{grup}.{a}" for a in alanlar if not str(blok.get(a) or "").strip()]
    return eksik


def sahne_derinligi_uyarilari(film):
    """senaryo.json'daki detayli sahneler icin SAHNE_DERINLIGI_BOS uyarilari (yalniz uyari, engellemez)."""
    veri = _ortak.json_oku(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    uyari = []
    for s in veri.get("sahneler") or []:
        eksik = sahne_derinlik_eksikleri(s)
        if eksik:
            uyari.append(f"SAHNE_DERINLIGI_BOS: sahne {s.get('no', s.get('id', '?'))} bos alanlar: {', '.join(eksik)}; "
                         "sahne derinligi (deger degisimi, mizansen, blocking, ses) yazili degil")
    return uyari


def ek_dramaturji_uyarilari(senaryo_veri):
    """Secili dramaturji paketlerinin (B16) senaryo uyarilari; paket secili degilse [] (yan etki yok)."""
    kimlikler = _dramaturji_yuvasi.secili(senaryo_veri if isinstance(senaryo_veri, dict) else {})
    return _dramaturji_yuvasi.denetle(kimlikler, senaryo_veri) if kimlikler else []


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


# ---------------------------------------------------------------- 3.0 kamera motivasyonu
def _statik_hareket_mi(move):
    metin = str(move or "").strip()
    return not metin or bool(STATIK_HAREKET.match(metin))


def motivasyon_uyarilari(sl):
    """Statik olmayan kamera hareketinde camera_motivation bos ise uyari verir (plan: motivasyon_kabul)."""
    uyari = []
    for s in _shots_al(sl):
        if str(s.get("motivasyon_kabul") or "").strip():
            continue
        move = str(s.get("move") or "").strip()
        if _statik_hareket_mi(move):
            continue
        if not str(s.get("camera_motivation") or "").strip():
            uyari.append(
                f"motivasyon: {s.get('id')} planinda '{move}' hareketi var ama camera_motivation bos; "
                "motivasyonsuz kamera hareketi, gerekce yaz veya sabit tut (bilincliyse plana motivasyon_kabul yaz)"
            )
    return uyari


# ---------------------------------------------------------------- 3.0 180 derece aksi ve eyeline
def _ayni_tek_karakter_mi(onceki, simdiki):
    c1 = {str(c).strip().lower() for c in (onceki.get("characters") or []) if str(c).strip()}
    c2 = {str(c).strip().lower() for c in (simdiki.get("characters") or []) if str(c).strip()}
    if len(c1) == 1 and c1 == c2:
        cov2 = str(simdiki.get("coverage") or "").strip().lower()
        return cov2 not in {"reaction", "reverse"}
    return False


def eksen_180_uyarilari(sl):
    """Ayni sahnede ters ekran yonu (L2R<->R2L) veya ayni tarafa bakan eyeline ciftlerini uyarir (plan: eksen_kabul)."""
    uyari, onceki = [], None
    for s in _shots_al(sl):
        if onceki is not None and onceki.get("scene") == s.get("scene"):
            if not str(s.get("eksen_kabul") or "").strip():
                prev_sd = str(onceki.get("screen_direction") or "").strip().upper()
                sd = str(s.get("screen_direction") or "").strip().upper()
                if (prev_sd, sd) in EKRAN_YONU_ZIT:
                    uyari.append(
                        f"eksen_180: {onceki.get('id')} ({prev_sd}) -> {s.get('id')} ({sd}) ekran yonu tersine "
                        "donuyor; 180 derece aksi kirilabilir (bilincliyse plana eksen_kabul yaz)"
                    )
                prev_el_raw = str(onceki.get("eyeline_dir") or "").strip().lower()
                el_raw = str(s.get("eyeline_dir") or "").strip().lower()
                prev_el = BAKIS_YONU_NORM.get(prev_el_raw)
                el = BAKIS_YONU_NORM.get(el_raw)
                if prev_el and prev_el == el and not _ayni_tek_karakter_mi(onceki, s):
                    uyari.append(
                        f"eksen_180: {onceki.get('id')} ({prev_el_raw}) -> {s.get('id')} ({el_raw}) bakis yonu "
                        f"ayni tarafa ({el}); karsilikli bakis/180 derece aksi kirilabilir "
                        "(bilincliyse plana eksen_kabul yaz)"
                    )
        onceki = s
    return uyari


# ---------------------------------------------------------------- 3.0 Z-ekseni derinligi
def _z_katmanlari_dolu_mu(z_layers):
    if isinstance(z_layers, dict):
        return any(str(v or "").strip() for v in z_layers.values())
    if isinstance(z_layers, (list, tuple)):
        return any(str(v or "").strip() for v in z_layers)
    return bool(str(z_layers or "").strip())


def z_ekseni_uyarilari(sl):
    """Genis planlarda (MLS/FS/WS/EWS) z_layers bos ise flat-staging uyarisi verir (plan: z_kabul)."""
    uyari = []
    for s in _shots_al(sl):
        if str(s.get("z_kabul") or "").strip():
            continue
        kademe = olcek_kademesi(s.get("size"))
        if kademe is None or kademe < 5:
            continue
        if not _z_katmanlari_dolu_mu(s.get("z_layers")):
            uyari.append(
                f"z_ekseni: {s.get('id')} ({s.get('size')}) genis planinda z_layers bos; "
                "duz duvar (flat staging) riski - on/orta/arka plan katmanlarini tanimla "
                "(bilincliyse plana z_kabul yaz)"
            )
    return uyari


# ---------------------------------------------------------------- film geneli
def film_uyarilari(film, stres=True):
    """Bir filmin tum gramer uyarilari. stres=False: 2.5.0 oncesi filmde stres testi sorulmaz."""
    film = Path(film)
    shots = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}).get("shots", [])
    dokum = film / "02_senaryo" / "07-scene-breakdown.md"
    uyari = olcek_uyarilari(shots) + coverage_uyarilari(shots)
    if any("camera_motivation" in s for s in shots):
        uyari += motivasyon_uyarilari(shots)
    uyari += eksen_180_uyarilari(shots)
    if any("z_layers" in s for s in shots):
        uyari += z_ekseni_uyarilari(shots)
    uyari += ses_olayi_uyarilari(film) + karmasiklik_uyarilari(shots)
    uyari += sahne_derinligi_uyarilari(film)
    uyari += izlenmemis_secim_uyarilari(_ortak.take_log(film))
    if stres:
        uyari += stres_uyarilari(_ortak.json_oku(film / "continuity.json", {}))
    uyari += deger_degisimi_uyarilari(dokum.read_text(encoding="utf-8")) if dokum.exists() else []
    return uyari


def denetle_v3(film, stres=True):
    """v3 yapilandirilmis gramer denetimi: [{'kod': ..., 'mesaj': ...}] doner.

    `film` bir proje klasoru (Path/str) veya dogrudan shotlist (dict/list) olabilir.
    """
    bulgular = []
    if isinstance(film, (dict, list)):
        shots = _shots_al(film)
        gruplar = [
            ("olcek", olcek_uyarilari(shots)),
            ("coverage", coverage_uyarilari(shots)),
            ("motivasyon", motivasyon_uyarilari(shots)),
            ("eksen_180", eksen_180_uyarilari(shots)),
            ("z_ekseni", z_ekseni_uyarilari(shots)),
            ("karmasiklik", karmasiklik_uyarilari(shots)),
        ]
    else:
        film = Path(film)
        shots = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}).get("shots", [])
        dokum = film / "02_senaryo" / "07-scene-breakdown.md"
        gruplar = [
            ("olcek", olcek_uyarilari(shots)),
            ("coverage", coverage_uyarilari(shots)),
            ("motivasyon", motivasyon_uyarilari(shots)),
            ("eksen_180", eksen_180_uyarilari(shots)),
            ("z_ekseni", z_ekseni_uyarilari(shots)),
            ("ses", ses_olayi_uyarilari(film)),
            ("karmasiklik", karmasiklik_uyarilari(shots)),
            ("izlenmemis_secim", izlenmemis_secim_uyarilari(_ortak.take_log(film))),
        ]
        if stres:
            gruplar.append(("stres", stres_uyarilari(_ortak.json_oku(film / "continuity.json", {}))))
        gruplar.append(("sahne_derinligi", sahne_derinligi_uyarilari(film)))
        if dokum.exists():
            gruplar.append(("deger_degisimi", deger_degisimi_uyarilari(dokum.read_text(encoding="utf-8"))))
    for kod, liste in gruplar:
        for mesaj in liste:
            bulgular.append({"kod": kod, "mesaj": mesaj})
    return bulgular


def yazdir(uyarilar):
    if not uyarilar:
        return
    print(f"\nUYARI (yaratici gramer, engellemez): {len(uyarilar)}")
    for u in uyarilar:
        print(f"  - {u}")
