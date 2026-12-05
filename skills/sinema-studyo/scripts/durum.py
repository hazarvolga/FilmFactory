#!/usr/bin/env python3
"""sinema-studyo durum: film klasorunu tarar, STATE.md'deki otomatik bolumu gunceller.

  durum.py <film>            ozet tabloyu yazdirir ve STATE.md'ye isler
  durum.py <film> --yazma    yalniz yazdirir

Elle yazilan bolumler (acik kararlar, siradaki adim) korunur; yalniz
<!-- otomatik:baslangic --> ... <!-- otomatik:bitis --> arasi yeniden yazilir.
"""
import argparse
import datetime
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gramer  # noqa: E402
import hikaye  # noqa: E402
import _kapi  # noqa: E402
import _ortak  # noqa: E402
import _prompt_zengin  # noqa: E402
import _senaryo  # noqa: E402

BAS, SON = "<!-- otomatik:baslangic -->", "<!-- otomatik:bitis -->"
SERBEST = (7,)   # Muzik: Music-First islerde previzden once biter; erken bitmesi cekimi/kurguyu ATLANDI yapmaz
ADIM = {
    0: "00_brief/brief.md zorunlu alanlarini yonetmenle doldur; bolgeyi shotlist.json territory'ye yaz",
    1: "01_bible: logline ve karakter bible'ini yonetmenle doldur",
    2: "gorsel karakter / gorsel mekan ile referanslari uret, 'gorsel onayla' ile continuity.json'a kilitle",
    3: "02_senaryo: beat sheet ve sahne dokumunu yaz",
    4: "her plan icin 'niyet yaz' ve 'onay ver --kapi niyet'; sonra shotlist + keyframe'ler, her kare icin 'onay ver --kapi keyframe', "
       "'storyboard tahta', 'onay ver --kapi storyboard'",
    5: "'cekim <film> --dry-run' ile sure tahmini goster, onayla cek; paftalara bakip take-log.csv'de SECILDI isaretle",
    6: "05_kurgu/edit.json'u kur, 'kurgu <film>' ile rough MP4 + FCPXML/EDL",
    7: "'besteci spot|tempo', temayi onaylat ('onay ver --kapi tema'), 'besteci uret|qc|sec|birlestir'",
    8: "'cekim --katman kilit --secilenler', sonra 'kurgu <film> --surum master --upscale-eksik'",
    9: "'miks', 'bitir qc <master> --master --target-lufs -14', 'lisans <film>'",
    10: "'arsiv paketle <film>' ve 'arsiv dogrula'; dagitim surumleri icin 'dublaj', 'sosyal', 'afis'",
}


def dolu(p, min_satir=3):
    if not p.exists():
        return False
    satir = [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip() and not x.strip().endswith(":")]
    return len(satir) >= min_satir


def tara(film):
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    cont = _ortak.json_oku(film / "continuity.json", {})
    log = _ortak.take_log(film)
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {"klipler": []})
    cs = _ortak.json_oku(film / "06_ses" / "cue_sheet.json", {"cues": []})
    shots = sl.get("shots", [])
    bolgeler = _ortak.bolge_listesi(sl.get("territory"))
    secili = {r["shot"] for r in log if r.get("karar", "").upper() == "SECILDI"}
    gpu = sum(float(r.get("sure_sn") or 0) for r in log) / 3600
    kf = list((film / "03_previz" / "keyframes").glob("*.png"))
    sb = list((film / "03_previz").glob("storyboard_p*.png"))
    sb_elle = [x for x in (film / "03_previz").glob("storyboard*.png") if not x.name.startswith("storyboard_p")]
    k4 = list((film / "08_teslim" / "4k").glob("*.mp4"))
    rapor = film / "08_teslim" / "LICENSE_REPORT.md"
    ed_dosya = film / "05_kurgu" / "edit.json"
    # kurgu rapordan SONRA degistiyse rapor eski filmi anlatir: asama tamam sayilmaz
    rapor_guncel = rapor.exists() and not (ed_dosya.exists() and ed_dosya.stat().st_mtime > rapor.stat().st_mtime)
    cues = cs.get("cues", [])
    secili_cue = sum(1 for c in cues if c.get("secili"))
    arsiv = [x for x in (film / "09_arsiv").glob("*") if x.is_dir() or x.suffix == ".zip"]
    sb_onay = _kapi.storyboard_sorunu(film) if _kapi.zorunlu_mu(film) else ""
    niyet_yeni = _kapi.zorunlu_mu(film, en_az=_kapi.NIYET_SURUM)
    niyet_h3 = _kapi.niyet_durumlari(film)                       # kapi: yalniz H3 planlari
    niyet_ok = sum(1 for d in niyet_h3.values() if d == "ok")
    niyet_istege = _kapi.niyet_istege_bagli_durumlari(film)      # Blender/kod planlari: istege bagli, kapiyi etkilemez
    niyet_istege_ok = sum(1 for d in niyet_istege.values() if d == "ok")
    niyet_sorun = _kapi.niyet_sorunu(film) if niyet_yeni else ""
    # Hikaye zinciri (anlatim -> sinopsis -> senaryo) kullanildiysa Senaryo asamasi onayli senaryodur; kullanilmadiysa eski olcut.
    hk = hikaye.durum_hesapla(film) if ((film / "02_senaryo" / "hikaye.json").exists() or (film / "02_senaryo" / "senaryo.json").exists()) else None
    hk_ok = bool(hk) and hk["senaryo"]["durum"] == "onayli"
    hk_kanit = (f"sinopsis {hk['sinopsis']['durum']}, senaryo {hk['senaryo']['durum']} ({hk['senaryo']['detayli']}/{hk['senaryo']['sahne']} sahne)"
                if hk else "")
    uretilen = [x for x in shots if not _senaryo.sablon_plan_mi(x)]     # film_baslat'in bos ornek plani uretilmis plan degildir (F5)
    # Plan listesi / tam senaryo girdisinde planlar yonetmenin metninden gelir (sinopsis atlanir): yalniz plan sayisi uyari sebebi degildir.
    hk_dogrudan = bool(hk) and str(hk["sinopsis"]["durum"]).startswith("atlandi")
    hk_uyari = (f"hikaye zinciri atlandi: senaryo {hk['senaryo']['durum']} ama {len(kf)} keyframe / {len(uretilen)} plan uretilmis"
                if hk and not hk_ok and (kf or (uretilen and not hk_dogrudan)) else "")
    # Hikaye zinciri (anlatim/sinopsis) kullanildiysa logline ve karakter bible'in yerini tutar; Mimari bible dosyalarini beklemez.
    hk_zincir_var = bool(hk) and hk["sinopsis"]["durum"] != "yok"
    asamalar = [
        ("0 Brief", not _kapi.brief_sorunu(film) and bool(bolgeler),
         f"{_ortak.brief_dolu_satir(film / '00_brief' / 'brief.md')} icerikli satir, bolge: {', '.join(bolgeler) or 'YOK'}"),
        ("1 Mimari", hk_zincir_var or all(dolu(film / "01_bible" / f) for f in ("01-concept-logline.md", "04-character-bible.md")),
         "hikaye zinciri (anlatim/sinopsis) bible yerine kullaniliyor" if hk_zincir_var else ""),
        ("2 Gorunum ve ses dunyasi", bool(cont.get("characters") or cont.get("locations")), f"{len(cont.get('characters', {}))} karakter, "
         f"{len(cont.get('locations', {}))} mekan kilidi"),
        ("3 Senaryo", hk_ok if hk else (any(dolu(p) for p in (film / "02_senaryo").glob("*")) if (film / "02_senaryo").exists() else False), hk_kanit),
        ("4 Previz", bool(shots) and bool(sb) and not sb_onay and not niyet_sorun,
         f"{len(shots)} plan, {len(kf)} keyframe, {len(sb)} tahta sayfasi"
         + (f", niyet {niyet_ok}/{len(niyet_h3)} onaylı" if niyet_yeni and niyet_h3 else "")
         + (f", {niyet_istege_ok}/{len(niyet_istege)} Blender/kod plan niyeti onaylı (istege bagli)" if niyet_yeni and niyet_istege else "")
         + (f"; {sb_onay}" if sb and sb_onay else "")
         + (f" (+{len(sb_elle)} hat disi storyboard" + ("" if sb else "; 'storyboard tahta' ile yeniden uret") + ")"
            if sb_elle else "")),
        ("5 Cekim", bool(shots) and all(s["id"] in secili for s in shots),
         f"{len(log)} take, {len(secili)}/{len(shots)} plan SECILDI"),
        ("6 Kurgu", bool(ed.get("klipler")), f"{len(ed.get('klipler', []))} klip, {len(ed.get('ses', []))} ses seridi"),
        ("7 Muzik", bool(cues) and secili_cue == len(cues), f"{secili_cue}/{len(cues)} cue secili"),
        ("8 Kilit + 4K", bool(k4) and len(k4) >= len(ed.get("klipler", [])) > 0, f"{len(k4)} 4K master"),
        ("9 Ses/Renk/Teslim", rapor_guncel, f"lisans raporu {'guncel' if rapor_guncel else ('eski (kurgu rapordan sonra degisti)' if rapor.exists() else 'yok')}"),
        ("10 Dagitim/Arsiv", bool(arsiv), f"{len(arsiv)} arsiv paketi"),
    ]
    h3 = any(x.get("engine", _ortak.varsayilan_motor()) == "h3" for x in shots)
    lisans = {"bolge": ", ".join(bolgeler) or "(belirlenmedi)", "h3_kabul": sl.get("h3_lisans_kabul") is True,
              "h3_engel": _ortak.h3_bolge_sorunu(sl) if h3 else "",
              "red_secim": _kapi.red_secim_sorunu(log), "atlamalar": _kapi.onay_oku(film)["atlamalar"],
              "zorunlu": _kapi.zorunlu_mu(film),
              "gramer": _gramer.film_uyarilari(film, stres=_kapi.zorunlu_mu(film)), "hikaye": hk_uyari,
              "senaryo_uyarilari": ((hk.get("senaryo") or {}).get("uyarilar") or []) if hk else []}
    return asamalar, gpu, lisans


def durum_etiketleri(asamalar, serbest=()):
    """Her asamaya tamam / SIRADAKI / ATLANDI / bekliyor etiketi verir.
    Sonraki bir asama tamamken eksik kalan asama 'ATLANDI' (kapi ihlali) olarak isaretlenir;
    SIRADAKI, son tamamlanan asamadan sonraki ilk eksik asamadir. 'serbest' indeksli asamalarin
    erken bitmesi oncekileri ATLANDI yapmaz (Music-First islerde muzik)."""
    tamam = [ok for _, ok, _ in asamalar]
    son_tamam = max((i for i, ok in enumerate(tamam) if ok and i not in serbest), default=-1)
    siradaki = next((i for i in range(son_tamam + 1, len(tamam)) if not tamam[i]), None)
    etiket = []
    for i, ok in enumerate(tamam):
        if ok:
            etiket.append("tamam")
        elif i < son_tamam:
            etiket.append("ATLANDI")
        elif i == siradaki:
            etiket.append("SIRADAKI")
        else:
            etiket.append("bekliyor")
    return etiket


def siradaki_adim(asamalar, etiket):
    """STATE.md 'Siradaki tek adim' onerisi: once atlanmis kapi, yoksa SIRADAKI asama."""
    for aranan, onek in (("ATLANDI", "geriye donuk tamamla: "), ("SIRADAKI", "")):
        i = next((i for i, e in enumerate(etiket) if e == aranan), None)
        if i is not None:
            return f"{asamalar[i][0]}: {onek}{ADIM.get(i, '')}"
    return "tum asamalar tamam"


def asama_listesi(film):
    """Asama tablosunu canli hesaplar, hicbir dosya yazmaz (GUI durum ucu icin).
    Donus: [{"key": "0 Brief", "status": "tamam|SIRADAKI|ATLANDI|bekliyor", "evidence": "..."}]"""
    asamalar, _gpu, _lisans = tara(film)
    etiket = durum_etiketleri(asamalar, serbest=SERBEST)
    return [{"key": ad, "status": e, "evidence": kanit} for (ad, _, kanit), e in zip(asamalar, etiket)]


def blok_olustur(film):
    """STATE.md otomatik durum blogunu hesaplar (hicbir dosya yazmaz)."""
    film = Path(film)
    asamalar, gpu, lisans = tara(film)
    etiket = durum_etiketleri(asamalar, serbest=SERBEST)
    satir = [BAS, f"_Otomatik durum ({datetime.datetime.now():%Y-%m-%d %H:%M}, durum.py)_", "",
             f"- Gosterim bolgesi: {lisans['bolge']} | H3 lisans kabulu: {'evet' if lisans['h3_kabul'] else 'hayir'}"
             + (f" | **H3 KAPISI: {lisans['h3_engel']}**" if lisans["h3_engel"] else ""), "",
             "| Asama | Durum | Kanit |", "|---|---|---|"]
    for (ad, _, kanit), e in zip(asamalar, etiket):
        satir.append(f"| {ad} | {e} | {kanit} |")
    atlanan = [ad for (ad, _, _), e in zip(asamalar, etiket) if e == "ATLANDI"]
    if atlanan:
        satir += ["", f"- **UYARI: kapisi atlanmis asamalar:** {', '.join(atlanan)} (SKILL.md: sira atlanmaz; geriye donuk tamamla)"]
    if lisans["red_secim"]:
        satir += ["", f"- **UYARI: {lisans['red_secim']}**"]
    if lisans["hikaye"]:
        satir += ["", f"- **UYARI: {lisans['hikaye']}** (engellemez; hikaye.py durum <film>)"]
    for u in lisans.get("senaryo_uyarilari") or []:
        satir += ["", f"- **UYARI (senaryo):** {u} (engellemez; hikaye.py baglanti <film>)"]
    pz_uyari = _prompt_zengin.bayat_uyarisi(film)
    if pz_uyari:
        satir += ["", f"- **UYARI: {pz_uyari}** (engellemez; sinema.py prompt durum <film>)"]
    for x in lisans["atlamalar"]:
        satir += ["", f"- **KAPI ATLANDI ({x['kapi']}, {x['zaman']}):** {x['gerekce']}"]
    if not lisans["zorunlu"]:
        satir += ["", "- Not: 2.4.0 oncesi film; onay kapilari yalniz uyarir, engellemez."]
    if lisans["gramer"]:
        satir += ["", f"- {len(lisans['gramer'])} yaratici gramer uyarisi (engellemez; ayrinti: `sinema.py onay liste <film>`)"]
    satir += ["", f"- **Siradaki tek adim:** {siradaki_adim(asamalar, etiket)}",
              "", f"- Toplam olculen GPU suresi (take-log): {gpu:.2f} saat", SON]
    return "\n".join(satir)


def guncelle(film, yaz=True):
    """STATE.md otomatik durum bolumunu yeniden hesaplar; yaz=True ise elle yazilan bolumleri koruyarak atomik yazar."""
    film = Path(film)
    blok = blok_olustur(film)
    st = film / "STATE.md"
    if not yaz:
        return blok, st
    metin = st.read_text(encoding="utf-8") if st.exists() else f"# STATE: {film.name}\n"
    if BAS in metin and SON in metin:
        metin = metin[:metin.index(BAS)] + blok + metin[metin.index(SON) + len(SON):]
    else:
        metin = metin.rstrip() + "\n\n## Otomatik durum\n\n" + blok + "\n"
    st.parent.mkdir(parents=True, exist_ok=True)
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=st.parent, delete=False, encoding="utf-8") as f:
            tmp_yol = f.name
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_yol, st)
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise
    return blok, st


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--yazma", action="store_true")
    a = ap.parse_args()
    film = _ortak.film_yolu(a.film)
    blok, st = guncelle(film, yaz=not a.yazma)
    print(blok)
    if not a.yazma:
        print(f"\nSTATE.md guncellendi: {st}")


if __name__ == "__main__":
    main()
