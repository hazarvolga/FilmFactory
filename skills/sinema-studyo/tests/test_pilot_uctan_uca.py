"""Task 7: Karar kuyrugu uctan uca dogrulama (GPU'suz, gercek _adim_durumu.hesapla uzerinde).

1. yurut -> karar_ver sinopsis -> yurut -> karar_ver master_teslim -> yurut:
   tam iki karar_bekliyor (sinopsis, master_teslim), son durum bitti, gecmiste yonetmen kaynakli tam iki kayit.
2. P1: geri_sar keyframes sonrasi yurut gercek omurgada keyframes kararinda durur,
   secim sonrasi yeniden master_teslim'e kadar ilerler.
"""
import csv
import json
from pathlib import Path

import pytest

import _dogrulayici
import _kapi
import _look_dna
import _pilot_kayit
import _uretim_kapilari
import hikaye
import mix
import oto
import pilot

BRIEF = """# Brief: Test 001

- Amac (bu film ne ise yarayacak): karar kuyrugu uctan uca test
- Sure hedefi: 12 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- Ton: sakin, belgesel
- Muzik yonu: minimal piyano
- GPU bütçesi (en fazla kaç saat üretim): 4 saat
"""


def _onay_yaz(film, alan, anahtar, kayit):
    veri = _kapi.onay_oku(film)
    onaylar = dict(veri["onaylar"])
    onaylar[alan] = kayit if anahtar is None else {**onaylar.get(alan, {}), anahtar: kayit}
    (film / "onaylar.json").write_text(json.dumps({**veri, "onaylar": onaylar}, ensure_ascii=False, indent=2),
                                       encoding="utf-8")


def _hikaye_durum_yaz(film, bolum, **alanlar):
    yol = film / "02_senaryo" / "hikaye.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    veri = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    veri[bolum] = {**(veri.get(bolum) or {}), **alanlar}
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


class SahteUreticiRunner:
    """Tum sinema.py komutlarini GPU'suz basarili sayar ve gercek omurganin okuyacagi dosyalari yazar."""

    def __init__(self, film):
        self.film = Path(film)
        self.komutlar = []

    def __call__(self, komut, args):
        a = [str(x) for x in args]
        self.komutlar.append((komut, a))
        f = self.film
        alt = a[0] if a else ""

        if komut == "hikaye":
            return self._hikaye(f, alt, a)
        if komut == "dna":
            return self._dna(f)
        if komut == "gorsel":
            return self._gorsel(f, alt, a)
        if komut == "niyet":
            return self._niyet(f)
        if komut == "onay":
            return self._onay(f, a)
        if komut == "storyboard":
            return self._storyboard(f, alt)
        if komut == "ses":
            return self._ses(f)
        if komut == "cekim":
            return self._cekim(f)
        if komut == "besteci":
            return self._besteci(f)
        if komut == "miks":
            return self._miks(f)
        if komut == "kurgu":
            return self._kurgu(f, a)
        if komut == "bitir":
            return 0, "{}", ""
        if komut == "lisans":
            return self._lisans(f)
        return 0, "{}", ""

    def _hikaye(self, f, alt, a):
        if alt == "sinopsis":
            (f / "02_senaryo").mkdir(parents=True, exist_ok=True)
            (f / "02_senaryo" / "sinopsis.md").write_text("Sisli limanda tek bir gemi kalkar.", encoding="utf-8")
            return 0, "", ""
        if alt == "onayla":
            hedef = a[2] if len(a) > 2 else ""
            not_ = a[a.index("--not") + 1] if "--not" in a else "ok"
            kaynak = a[a.index("--kaynak") + 1] if "--kaynak" in a else "yonetmen"
            onay = {"not": not_, "zaman": "2026-12-03T10:00:00", "kaynak": kaynak}
            if hedef == "sinopsis":
                _, sin_p, _ = hikaye.yollar(f)
                hikaye._yaz_durum(f, hikaye._oku(sin_p), "onayli", onay=onay)
            elif hedef == "senaryo":
                hikaye._senaryo_durum_yaz(f, "onayli", ust=hikaye.ozet(hikaye._oku(hikaye.yollar(f)[1])), onay=onay)
            return 0, "", ""
        if alt == "sahneler":
            sahneler = [{"id": "sc01", "baslik": "Liman", "ozet": "Gemi kalkar", "mekan": "liman",
                         "saat": "sabah", "karakterler": ["kaptan"], "nesneler": []}]
            (f / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler}), encoding="utf-8")
            return 0, "", ""
        if alt == "senaryo":
            sahneler = [{"id": "sc01", "baslik": "Liman", "aksiyon": "Kaptan gemiye biner.",
                         "mekan": "liman", "saat": "sabah", "karakterler": ["kaptan"], "nesneler": [],
                         "diyalog": [], "detay": True}]  # gercek `hikaye senaryo` yazilan sahneyi detay=True isaretler
            (f / "02_senaryo" / "senaryo.json").write_text(
                json.dumps({"gecis": 2, "sahneler": sahneler}, ensure_ascii=False), encoding="utf-8",
            )
            return 0, "", ""
        if alt == "sureklilik":
            cont = {
                "characters": {"kaptan": {"tr": "Kaptan", "description": "Yasli denizci"}},
                "locations": {"liman": {"tr": "Liman", "description": "Tas iskele"}},
                "objects": {},
                "time_of_day": {"sabah": {"tr": "Sabah", "description": "Soguk sisli sabah"}},
            }
            (f / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
            return 0, "", ""
        if alt == "baglanti":
            return 0, json.dumps({"sorunlar": [], "temiz": True}), ""
        if alt == "plan-taslagi":
            sl = json.loads((f / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
            sl["shots"] = [{
                "id": "sc01_sh01", "scene": "sc01", "engine": "h3", "duration_s": 4.0,
                "size": "Wide shot", "angle": "Eye level", "move": "Static",
                "action": "Kaptan iskelede yurur", "purpose": "Acilis",
            }]
            (f / "03_previz" / "shotlist.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
            return 0, "", ""
        if alt == "ses-taslagi":
            return self._ses(f)
        return 0, "{}", ""

    def _dna(self, f):
        dna = _look_dna.sablon()
        dna["yonetmen_dili"]["kamera_mizaci"] = "sakin sabit kadraj"
        dna["isik_profili"]["sicaklik_tanim"] = "soguk sabah sisi"
        _look_dna.kaydet(f, dna)
        return 0, "", ""

    def _gorsel(self, f, alt, a):
        if alt in ("karakter", "mekan", "nesne", "isik"):
            kid = a[a.index("--ad") + 1] if "--ad" in a else alt
            aday_dir = f / "01_referans" / "adaylar"
            aday_dir.mkdir(parents=True, exist_ok=True)
            aday = aday_dir / f"{kid}_01.png"
            aday.write_bytes(b"png")
            return 0, f"aday: {aday}\n", ""
        if alt == "sayfa":   # karakter sayfasi bu sahte hatta yok: pilot tek goruntulu yola duser (sayfa yolu test_pilot_karakter_sayfasi'nda)
            return 3, "", "sayfa uretimi sahte hatta yok"
        if alt == "onayla":
            cont = json.loads((f / "continuity.json").read_text(encoding="utf-8"))
            ref_dir = f / "01_referans"
            ref_dir.mkdir(parents=True, exist_ok=True)
            for grp in ("characters", "locations", "objects", "time_of_day"):
                for kid, obj in (cont.get(grp) or {}).items():
                    rel = f"01_referans/{kid}.png"
                    (f / rel).write_bytes(b"png")
                    obj["ref"] = rel
            (f / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
            return 0, "", ""
        # keyframe uretimi
        kf_dir = f / "03_previz" / "keyframes"
        kf_dir.mkdir(parents=True, exist_ok=True)
        for ad in ("sc01_sh01__s1.png", "sc01_sh01__s2.png"):
            (kf_dir / ad).write_bytes(b"png")
        sl = json.loads((f / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
        for s in sl.get("shots") or []:
            s["keyframe"] = "03_previz/keyframes/sc01_sh01__s1.png"
            s["keyframe_kaynak"] = "otomatik"
        (f / "03_previz" / "shotlist.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
        return 0, "", ""

    def _niyet(self, f):
        sl = json.loads((f / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
        for s in sl.get("shots") or []:
            s["niyet"] = {"plan_turu": "duragan", "asil_an": "Kaptan denize bakar", "kaynak": "otomatik"}
        (f / "03_previz" / "shotlist.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
        return 0, "", ""

    def _onay(self, f, a):
        kapi = a[a.index("--kapi") + 1] if "--kapi" in a else ""
        kaynak = a[a.index("--kaynak") + 1] if "--kaynak" in a else "yonetmen"
        not_ = a[a.index("--not") + 1] if "--not" in a else "ok"
        if kapi == "niyet":
            sid = a[a.index("--shot") + 1]
            import _niyet
            sl = json.loads((f / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
            shot = next(s for s in sl["shots"] if s["id"] == sid)
            _onay_yaz(f, "niyet", sid, {"ozet": _niyet.icerik_ozeti(shot["niyet"]), "kaynak": kaynak, "not": not_})
        elif kapi == "storyboard":
            tahta = _kapi.storyboard_dosyalari(f)
            _onay_yaz(f, "storyboard", None, {"ozet": _kapi.dosya_ozeti(tahta), "kaynak": kaynak, "not": not_})
        return 0, "", ""

    def _storyboard(self, f, alt):
        if alt == "tahta":
            (f / "03_previz" / "storyboard_p1.png").write_bytes(b"png")
        elif alt == "animatic":
            d = f / "03_previz" / "animatic"
            d.mkdir(parents=True, exist_ok=True)
            (d / "animatic-v1.mp4").write_bytes(b"mp4")
        return 0, "", ""

    def _ses(self, f):
        (f / "06_ses").mkdir(parents=True, exist_ok=True)
        (f / "06_ses" / "cue_sheet.json").write_text(
            json.dumps({"fps": 24, "cues": [{"id": "1M1", "giris": 0, "cikis": 4, "tema": "A", "adaylar": []}]}),
            encoding="utf-8",
        )
        return 0, "", ""

    def _cekim(self, f):
        takes = f / "04_cekim" / "takes"
        takes.mkdir(parents=True, exist_ok=True)
        (takes / "sc01_sh01_t1.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4(4.0))
        p = f / "04_cekim" / "take-log.csv"
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["take", "shot", "katman", "kapi", "karar", "izlendi", "not"])
            w.writeheader()
            w.writerow({"take": "sc01_sh01_t1", "shot": "sc01_sh01", "katman": "orta",
                        "kapi": "GECTI", "karar": "SECILDI", "izlendi": "evet", "not": ""})
        return 0, "", ""

    def _besteci(self, f):
        muz = f / "06_ses" / "muzik"
        muz.mkdir(parents=True, exist_ok=True)
        (muz / "1M1_v1.wav").write_bytes(b"wav")
        (f / "06_ses" / "cue_sheet.json").write_text(
            json.dumps({"fps": 24, "cues": [{"id": "1M1", "giris": 0, "cikis": 4, "tema": "A",
                                             "secili": "06_ses/muzik/1M1_v1.wav"}]}),
            encoding="utf-8",
        )
        return 0, "", ""

    def _miks(self, f):
        sfx = f / "06_ses" / "sfx"
        sfx.mkdir(parents=True, exist_ok=True)
        (sfx / "amb_01.wav").write_bytes(b"wav")
        (f / "06_ses" / "sound.json").write_text(
            json.dumps({"items": [{"kaynak": "otomatik", "rol": "ambience", "out": "06_ses/sfx/amb_01.wav"}]}),
            encoding="utf-8",
        )
        m = f / "06_ses" / "mix"
        m.mkdir(parents=True, exist_ok=True)
        (m / "mix.json").write_text(json.dumps({"lufs": -14.0}), encoding="utf-8")
        (m / "master.wav").write_bytes(b"wav")
        return 0, "", ""

    def _kurgu(self, f, a):
        if "--surum" in a and a[a.index("--surum") + 1] == "master":
            cikti = Path(a[a.index("--cikti") + 1]) if "--cikti" in a else (
                f / "08_teslim" / "masters" / f"{f.name}_1080p_optical_LOOK0.mp4"
            )
            cikti.parent.mkdir(parents=True, exist_ok=True)
            cikti.write_bytes(b"mp4")
            return 0, "", ""
        (f / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
        (f / "05_kurgu" / "edit.json").write_text(
            json.dumps({"fps": 24, "klipler": [{"shot": "sc01_sh01", "in": 0.0, "out": 4.0}]}),
            encoding="utf-8",
        )
        (f / "05_kurgu" / "rough" / "rough.mp4").write_bytes(b"mp4")
        return 0, "", ""

    def _lisans(self, f):
        (f / "08_teslim").mkdir(parents=True, exist_ok=True)
        (f / "08_teslim" / "LICENSE_REPORT.md").write_text("# License Report\nOK\n", encoding="utf-8")
        (f / "08_teslim" / "rights.json").write_text(json.dumps({"music": [], "stock": []}), encoding="utf-8")
        return 0, "", ""


@pytest.fixture
def iskelet(tmp_path, monkeypatch):
    f = tmp_path / "test-001"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (f / d).mkdir(parents=True)
    (f / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    (f / "00_brief" / "anlatim.md").write_text("Sisli bir sabahta eski bir gemi limandan ayrilir.", encoding="utf-8")
    (f / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": "16:9", "territory": ["TR"], "h3_lisans_kabul": True, "shots": []}),
        encoding="utf-8",
    )
    (f / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}),
                                       encoding="utf-8")
    (f / "onaylar.json").write_text(
        json.dumps({"kip": "otomatik", "omurga_kapi": "engelle", "onaylar": {}}),
        encoding="utf-8",
    )

    # Yalniz gercek video/ses olcum araclari ve yerel LLM ag cagrilari yerine GPU'suz sabitler
    monkeypatch.setattr(_dogrulayici, "kare_olc", lambda v: {"ort": 120.0, "std": 35.0})
    monkeypatch.setattr(_dogrulayici, "lufs_olc", lambda v: -14.0)
    monkeypatch.setattr(_dogrulayici, "sure_olc", lambda v: 4.0)
    monkeypatch.setattr(mix, "kayitli_lufs", lambda v: -14.0)
    monkeypatch.setattr(_uretim_kapilari, "_master_sorunu", lambda v: None)
    monkeypatch.setattr(_kapi, "teslim_sorunlari", lambda film: [])
    monkeypatch.setattr(oto, "_zenginlestir_kimlik", lambda *a, **k: None)
    monkeypatch.setattr(oto, "_tur_kapisi", lambda film, k, aday, *a, **kw: (aday, True))

    def sahte_baslat(film, durak=1, calistir=None, katman=None, boyut="1920x1080", **_):
        r = calistir
        if durak == 2:
            r("cekim", [str(film), "--katman", katman or "orta"])
            r("kurgu", [str(film)])
            r("besteci", ["uret", str(film)])
            r("miks", [str(film)])
            return 0, {"uyarilar": []}
        if durak == 3:
            r("kurgu", [str(film), "--surum", "master", "--boyut", boyut])
            r("lisans", [str(film)])
            return 0, {"uyarilar": []}
        return 0, {"uyarilar": []}

    monkeypatch.setattr(oto, "baslat", sahte_baslat)
    monkeypatch.setattr(oto, "_durak2_plan", lambda f, k, a, *x, **y: ([], 10.0))
    return f


def test_uctan_uca_otomatik_kip_iki_durak_ve_bitti(iskelet):
    runner = SahteUreticiRunner(iskelet)
    duraklar = []

    # 1. Ilk yurut: sinopsis taslaginda durmali
    r1 = pilot.yurut(iskelet, calistir=runner)
    assert r1["pilot"]["durum"] == "karar_bekliyor", r1["pilot"]
    assert r1["pilot"]["karar"] == "sinopsis"
    duraklar.append(r1["pilot"]["karar"])

    # 2. Yonetmen sinopsisi onaylar -> yurut master_teslim'e kadar durmadan gider
    pilot.olay_isle(iskelet, "karar_ver", {"karar": "sinopsis", "not": "Uygun, devam"}, calistir=runner)
    r2 = pilot.yurut(iskelet, calistir=runner)
    assert r2["pilot"]["durum"] == "karar_bekliyor", r2["pilot"]
    assert r2["pilot"]["karar"] == "master_teslim"
    duraklar.append(r2["pilot"]["karar"])

    # 3. Yonetmen teslim formatini secer -> teslim calisir -> yurut bitti
    pilot.olay_isle(
        iskelet,
        "karar_ver",
        {"karar": "master_teslim", "codec": "hevc10", "boyut": "3840x2160"},
        calistir=runner,
    )
    r3 = pilot.yurut(iskelet, calistir=runner)
    assert r3["pilot"]["durum"] == "bitti", r3["pilot"]
    assert duraklar == ["sinopsis", "master_teslim"]

    yonetmen_kayitlari = [g for g in r3["pilot"]["gecmis"] if g["kaynak"] == "yonetmen"]
    assert len(yonetmen_kayitlari) == 2
    assert [g["adim"] for g in yonetmen_kayitlari] == ["sinopsis", "k3"]


def test_uctan_uca_p1_geri_sar_keyframes_durur_ve_master_teslime_doner(iskelet):
    runner = SahteUreticiRunner(iskelet)

    # Once master_teslim'e kadar gel
    r1 = pilot.yurut(iskelet, calistir=runner)
    assert r1["pilot"]["karar"] == "sinopsis"
    pilot.olay_isle(iskelet, "karar_ver", {"karar": "sinopsis", "not": "Uygun"}, calistir=runner)
    r2 = pilot.yurut(iskelet, calistir=runner)
    assert r2["pilot"]["karar"] == "master_teslim"

    # P1: geri_sar keyframes -> gercek omurgada keyframes gecti olsa bile sor'da oldugu icin durmali
    pilot.olay_isle(iskelet, "geri_sar", {"adim": "keyframes"}, calistir=runner)
    r3 = pilot.yurut(iskelet, calistir=runner)
    assert r3["pilot"]["durum"] == "karar_bekliyor", r3["pilot"]
    assert r3["pilot"]["adim"] == "keyframes"
    assert r3["pilot"]["karar"] == "keyframes"

    # Yonetmen keyframe secer -> pilot yeniden master_teslim'e kadar ilerler
    pilot.olay_isle(
        iskelet,
        "karar_ver",
        {"karar": "keyframes", "aday": "03_previz/keyframes/sc01_sh01__s2.png"},
        calistir=runner,
    )
    assert "keyframes" not in _pilot_kayit.oku(iskelet)["sor"]
    r4 = pilot.yurut(iskelet, calistir=runner)
    assert r4["pilot"]["durum"] == "karar_bekliyor", r4["pilot"]
    assert r4["pilot"]["karar"] == "master_teslim"


def test_uctan_uca_geri_sar_sinopsis_eski_metni_bak_olarak_saklar(iskelet):
    runner = SahteUreticiRunner(iskelet)
    r1 = pilot.yurut(iskelet, calistir=runner)
    assert r1["pilot"]["karar"] == "sinopsis"
    pilot.olay_isle(iskelet, "karar_ver", {"karar": "sinopsis", "not": "Uygun"}, calistir=runner)
    r2 = pilot.yurut(iskelet, calistir=runner)
    assert r2["pilot"]["karar"] == "master_teslim"
    sin_p = iskelet / "02_senaryo" / "sinopsis.md"
    eski = sin_p.read_text(encoding="utf-8")

    pilot.olay_isle(iskelet, "geri_sar", {"adim": "sinopsis"}, calistir=runner)

    assert not sin_p.exists()
    assert (iskelet / "02_senaryo" / "sinopsis.md.bak").read_text(encoding="utf-8") == eski
    hikaye_js = json.loads((iskelet / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    assert "sinopsis" not in hikaye_js
