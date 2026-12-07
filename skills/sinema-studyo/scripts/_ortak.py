#!/usr/bin/env python3
"""sinema-studyo ortak yardimcilari: yol cozumu, ayarlar, take-log, edit.json.

Tum betikler bu modulu kullanir; boylece paket hangi ajan klasorune kurulursa kurulsun
(Claude Code, Antigravity, Codex, OpenCode) ayni sekilde calisir.

Yol oncelik sirasi (ilk bulunan kazanir):
  film koku   : $SINEMA_FILMLER > config.film_kok > $FILMFACTORY_ROOT/Filmler > ./Filmler
  VideoTurko  : $VT_ROOT > config.videoturko > $FILMFACTORY_ROOT/vendor/videoturko > ~/videoturko
  MLX-Serve   : $MLX_SERVE_URL > config.mlx_serve_url > http://127.0.0.1:11234
Ayar dosyasi: $SINEMA_CONFIG > ~/.config/sinema-studyo/config.json (yoksa varsayilanlar).
"""
import contextlib
import csv
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL_DIR / "scripts"
TEMPLATES = SKILL_DIR / "templates"
ENGINES = SKILL_DIR / "engines"
SURUM = "2.9.0"

for _p in ("/opt/homebrew/bin", "/usr/local/bin"):
    if os.path.isdir(_p) and _p not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = _p + os.pathsep + os.environ.get("PATH", "")

VARSAYILAN = {
    "film_kok": None,
    "videoturko": None,
    "mlx_serve_url": "http://127.0.0.1:11234",
    "niyet_modeli": "mlx-community/gemma-4-e4b-it-4bit",
    "hikaye_modeli": None,    # Hikaye yazimi (sinopsis, senaryo, sahne ayrintisi, sureklilik); bossa niyet_modeli
    "kod_modeli": "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit",   # Code ile Uret serbest sahne modulu
    "prompt_modeli": None,    # H3 prompt zenginlestirme (sinema.py prompt); bos: kod_modeli (Qwen), sunucuda yoksa ilk hazir sohbet modeli
    # Rol bazli model secimi (GUI "Modeller"): {"image": id, "music": id, "sound": id, "speech": id}. Bos = ilk hazir model.
    "modeller": {},
    "video_motoru": "h3",     # shotlist'te "engine" alani olmayan planlar icin varsayilan video motoru profili
    "tts": {"varsayilan": "chatterbox", "ingilizce": "kokoro",
            "chatterbox_model": "mlx-community/chatterbox-fp16",
            "google_ses": "tr-TR-Chirp3-HD-Achernar"},
    "musetalk_root": None,
    "realesrgan": "realesrgan-ncnn-vulkan",
    "kaynak_arama": False,    # True: pilot Durak 1 gercek kaynagi Wikimedia Commons'ta arar (AG GEREKTIRIR); varsayilan cevrimdisi
    "referans_duraklat": True,   # pilot Durak 1: referans onizlemelerinden sonra yonetmen gozden gecirene kadar durur (false: tam otomatik)
    "karakter_sayfasi_pilot": True,   # pilot karakter referansi 10 panelli karakter sayfasi (gorsel sayfa); false: tek goruntulu aday
    "h3_mlx_rss_gb_max": 4,   # H3 cekimi oncesi MLX-Serve'in tutabilecegi en fazla bellek (GB), _kapi.mlx_bellek_sorunu
    "h3_bos_ram_gb_min": 24,  # H3 cekimi oncesi en az bos RAM (GB), _kapi.bos_ram_sorunu; GUI H3_MIN_FREE_GB ile ayni
    "bulut_kip": "kapali",    # "zorunlu": yerel model yollari acik hatayla durur (_bulut_kip); "kapali": yerel ana hat
    "bulut_dusunme": "low",   # Google (Gemini) metin rolleri reasoning_effort: minimal|low|medium|high
}


# Film klasoru yol sabitleri ve haklar semasi (tek kaynak: kapilar, lisans raporu, Poly Haven kaydi).
CONTINUITY_DOSYA = "continuity.json"                      # film kokunde
MIX_YOLU = ("06_ses", "mix", "mix.json")                  # mix.py plan girdisi
TESLIM_DIZINI = "08_teslim"                               # masters/, 4k/, sosyal/ ... rglob ile taranir
TESLIM_VIDEO_UZANTILARI = (".mp4", ".mov")
HAKLAR_YOLU = (TESLIM_DIZINI, "rights.json")
HAKLAR_ALANLARI = ("music", "people", "brands", "fonts", "stock", "other_models")
HAKLAR_STOK_ALANI = "stock"                               # Poly Haven vb. CC0/stok varliklari buraya yazilir
HAKLAR_STOK_KAYNAK_POLYHAVEN = "Poly Haven"


# MiniMax H3 Community License V.4: model ve ciktilari AB (27 uye), Birlesik Krallik, Guney Kore ve ABD'de
# kullanilamaz. Kuresel / belirsiz hedefler de yasakli sayilir. Tek kaynak: cekim, lisans, afis ve durum bunu kullanir.
H3_YASAKLI_BOLGE = frozenset({
    "EU", "AB", "EUROPE", "AVRUPA", "UK", "GB", "KR", "US", "USA", "ABD",
    "GLOBAL", "WORLD", "WW", "DUNYA", "DÜNYA", "INTERNATIONAL", "ULUSLARARASI",
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "EL", "HU", "IE", "IT",
    "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
})


def bolge_listesi(territory):
    """shotlist 'territory' alanini (liste veya 'TR, DE' gibi metin) buyuk harfli koda listesine cevirir."""
    import re
    if territory is None:
        return []
    if isinstance(territory, str):
        parca = re.split(r"[,;/\s]+", territory)
    elif isinstance(territory, (list, tuple, set)):
        parca = [str(x) for x in territory]
    else:
        parca = [str(territory)]
    return [x.strip().upper() for x in parca if x and x.strip()]


def h3_bolge_sorunu(sl):
    """MiniMax H3 bolge + lisans kapisi. Sorun yoksa '' doner, varsa Turkce gerekce."""
    bolgeler = bolge_listesi(sl.get("territory"))
    if not bolgeler:
        return "gosterim bolgesi (territory) bos: belirsiz bolgede H3 kullanilmaz"
    yasak = sorted(set(bolgeler) & H3_YASAKLI_BOLGE)
    if yasak:
        return f"gosterim bolgesi lisans disi ulke/bolge iceriyor: {', '.join(yasak)}"
    if sl.get("h3_lisans_kabul") is not True:
        return "h3_lisans_kabul true degil: MiniMax H3 lisansini kullanici kabul etmeli (references/lisans.md)"
    return ""


def h3_yalniz_lisans_eksik(sl):
    """Bolge gecerli, yalniz h3_lisans_kabul eksik mi (Faz 1.5a: kapi ilk H3 cekiminden once durdurur)."""
    sorun = h3_bolge_sorunu(sl)
    return bool(sorun) and sorun.startswith("h3_lisans_kabul")


BRIEF_MIN_ALAN = 5   # dolu sayilmasi icin brief.md'de gereken en az icerikli satir
# F7 Temel Bilgiler satirlari: varsayilanli ya da secmeli alanlar; zorunlu alan ve "icerikli satir" sayimina GIRMEZ
# (eski ve yeni sablonda kapi sayimi ayni kalir). Etiketler kucuk harf, Turkce karaktersiz.
BRIEF_SAYIM_DISI = ("tur", "yayin hedefi", "tahmini plan sayisi")
_TR_ASCII = str.maketrans("çğıöşüâîÇĞİÖŞÜÂÎ", "cgiosuaiCGIOSUAI")


def brief_etiket_sade(satir):
    """'- **Yayin hedefi (secmeli):** x' -> 'yayin hedefi' (kucuk harf, Turkce karaktersiz, parantez ve isaretsiz)."""
    etiket = str(satir).lstrip("-* \t").split(":", 1)[0]
    return re.sub(r"\s+", " ", etiket.split("(")[0].replace("*", "").translate(_TR_ASCII).lower()).strip()


def brief_dolu_satir(yol):
    """brief.md'deki icerikli satir sayisi: bos sablon alanlari ('- Izleyici:' / '- Bolge: (aciklama)') ve basliklar sayilmaz."""
    p = Path(yol)
    if not p.exists():
        return 0
    say = 0
    for satir in p.read_text(encoding="utf-8").splitlines():
        x = satir.strip()
        if not x or x.startswith("#") or x.startswith(">") or x.endswith(":") or x.endswith(":**"):
            continue
        if "{{" in x:
            continue
        if ":" in x and brief_etiket_sade(x) in BRIEF_SAYIM_DISI:
            continue
        deger = x.split(":", 1)[1].strip().strip("*").strip() if ":" in x else x
        if not deger or (deger.startswith("(") and deger.endswith(")")):   # bos alan veya sablon aciklamasi
            continue
        say += 1
    return say


def brief_sorunu(film):
    """Asama 0 kapisi (SKILL.md: brief asla atlanmaz). Sorun yoksa '' doner."""
    yol = Path(film) / "00_brief" / "brief.md"
    n = brief_dolu_satir(yol)
    if n < BRIEF_MIN_ALAN:
        return (f"brief doldurulmamis ({yol}: {n} icerikli satir, en az {BRIEF_MIN_ALAN}); amac, sure, platform, "
                "bolge, ton ve muzik yonu onaylanmadan cekim yapilmaz")
    return ""


# Rec.709 cikis standardi (references/ogrenilenler.md 11): H3 ham klipleri yuvj420p / bt470bg gelir; piksel
# donusumu yapilmadan bt709 etiketlenirse QuickTime sahte HDR / asiri kontrast gosterir.
REC709_DONUSUM = "out_range=tv:out_color_matrix=bt709"
REC709_ETIKET = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
HEVC_VUI = ["-x265-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited"]


def rec709_h264(crf=16, preset="medium"):
    """8-bit H.264 yuv420p + Rec.709 etiketleri (taslak, sosyal, fragman onizleme)."""
    return ["-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p", *REC709_ETIKET]


def rec709_hevc10(crf=13, preset="medium"):
    """10-bit HEVC hvc1 + VUI + Rec.709 etiketleri (4K master, LOOK=0)."""
    return ["-c:v", "libx265", "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
            *HEVC_VUI, *REC709_ETIKET]


def rec709_prores_hw():
    """Apple Silicon donanimsal ProRes 422 HQ (10-bit 4:2:2 p210le, LOOK=0 DaVinci Resolve master)."""
    return ["-c:v", "prores_videotoolbox", "-profile:v", "hq", "-pix_fmt", "p210le", *REC709_ETIKET]


# Keyframe kare boyutlari (16'nin kati; mlx_medya kilit katmaniyla ayni). 21:9 = 2.39:1 Cinemascope (32'nin kati: 1344x576).
KARE_BOYUT = {"16:9": (1344, 768), "9:16": (768, 1344), "21:9": (1344, 576), "2.39:1": (1344, 576),
              "1:1": (1024, 1024), "4:5": (896, 1120), "4:3": (1024, 768),
              "1.85:1": (1344, 720)}


def kare_boyutu(aspect):
    a = str(aspect or "16:9").strip()
    if a not in KARE_BOYUT:
        hata(f"bilinmeyen en-boy orani: {a} (desteklenen: {', '.join(KARE_BOYUT)})")
    return KARE_BOYUT[a]


def hata(msg, kod=1):
    print("HATA: " + msg, file=sys.stderr)
    sys.exit(kod)


# ---------------------------------------------------------------- continuity.json kayitlari
# Karakter/mekan/saat kaydi iki bicimde olabilir: duz metin (eski filmler, arayuz formu) ya da sozluk
# {"description" | "lock_tokens": metin, "ref": yol, "stres": [...]} (gorsel karakter|mekan|onayla). Hepsi bunlarla okunur.
def sureklilik_tarifi(kayit):
    if isinstance(kayit, str):
        return kayit
    if isinstance(kayit, dict):
        return str(kayit.get("description") or kayit.get("lock_tokens") or kayit.get("tarif") or "")
    return ""


def donem(cont):
    """Filmin donem/dunya anahtari (continuity.json `donem`, Ingilizce); yoksa ''. Her gorsel istemine ayni sekilde girer."""
    return str((cont or {}).get("donem") or "").strip().rstrip(".")


def donem_mekan(cont):
    """Mekan/nesne istemleri icin donem: kostum/kiyafet sozcukleri cikarilir. 'period-accurate costumes' bos plakaya onlarca
    kostumlu insan cizdirdi (amat-v2 Galata, 29.11.2026); karakter ve keyframe tam `donem`i kullanir."""
    d = re.sub(r"\b(?:period[- ](?:accurate|appropriate)\s+)?(?:costumes?|clothing|clothes|outfits|garments)\b,?\s*", "", donem(cont),
               flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", d).strip(" ,")


def donem_eki(cont):
    """Istem sonuna eklenen cumle: 'Period: ...'; donemsiz (eski) filmde bos."""
    d = donem(cont)
    return f"Period: {d}." if d else ""


def sureklilik_ref(kayit):
    return kayit.get("ref") if isinstance(kayit, dict) else None


def sureklilik_sozluk(kayit):
    """Kaydi sozluk bicimine cevirir (yeni sozluk; girdi degismez)."""
    if isinstance(kayit, dict):
        return dict(kayit)
    return {"description": kayit} if isinstance(kayit, str) and kayit else {}


def ayarlar():
    yol = os.environ.get("SINEMA_CONFIG") or str(Path.home() / ".config" / "sinema-studyo" / "config.json")
    a = json.loads(json.dumps(VARSAYILAN))
    p = Path(yol).expanduser()
    if p.exists():
        try:
            kul = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            hata(f"ayar dosyasi bozuk ({p}): {e}")
        for k, v in kul.items():
            if isinstance(v, dict) and isinstance(a.get(k), dict):
                a[k].update(v)
            else:
                a[k] = v
    a["_dosya"] = str(p)
    return a


def varsayilan_motor():
    """Plan 'engine' alani bossa kullanilan video motoru profili (config video_motoru; varsayilan h3)."""
    return str(ayarlar().get("video_motoru") or "h3")


def ff_root():
    v = os.environ.get("FILMFACTORY_ROOT")
    return Path(v).expanduser() if v else None


def film_kok():
    if os.environ.get("SINEMA_FILMLER"):
        return Path(os.environ["SINEMA_FILMLER"]).expanduser()
    c = ayarlar().get("film_kok")
    if c:
        return Path(c).expanduser()
    if ff_root():
        return ff_root() / "Filmler"
    return Path.cwd() / "Filmler"


def vt_root():
    if os.environ.get("VT_ROOT"):
        return Path(os.environ["VT_ROOT"]).expanduser()
    c = ayarlar().get("videoturko")
    if c:
        return Path(c).expanduser()
    if ff_root():
        return ff_root() / "vendor" / "videoturko"
    return Path.home() / "videoturko"


def mlx_url():
    return (os.environ.get("MLX_SERVE_URL") or ayarlar().get("mlx_serve_url") or VARSAYILAN["mlx_serve_url"]).rstrip("/")


def arac(ad):
    """PATH'te arac var mi? (ffmpeg, ffprobe, realesrgan-ncnn-vulkan ...)"""
    return shutil.which(ad)


def film_yolu(arg):
    p = Path(arg).expanduser()
    if not p.exists() and not p.is_absolute():
        aday = film_kok() / arg
        if aday.exists():
            p = aday
    return p.resolve()


def json_oku(yol, varsayilan=None):
    p = Path(yol)
    if not p.exists():
        if varsayilan is not None:
            return json.loads(json.dumps(varsayilan))
        hata(f"dosya yok: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        hata(f"JSON bozuk ({p}): {e}")


LOG_SUTUN = [
    "zaman", "shot", "katman", "genislik", "yukseklik", "kare", "seed", "prompt_hash",
    "baslangic_karesi", "sure_sn", "kapi", "gurultu", "orta_akis", "take", "karar", "not",
    "hata_sinifi", "izlendi", "gecis_farki",
]


@contextlib.contextmanager
def dosya_kilidi(yol):
    """<dosya>.lock uzerinde flock (GUI editors/_io.py ile ayni sozlesme); tekrar girilemez (reentrant degil)."""
    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)
    kilit_yolu = p.with_name(f"{p.name}.lock")
    with kilit_yolu.open("a+", encoding="utf-8") as kf:
        fcntl.flock(kf.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(kf.fileno(), fcntl.LOCK_UN)


def json_guncelle(yol, fn, varsayilan=None):
    """Kilit altinda oku-degistir-yaz. fn(veri) yeni deger donerse o yazilir, None donerse veri yerinde
    degistirilmis sayilir. Yazilan veriyi doner."""
    p = Path(yol)
    with dosya_kilidi(p):
        veri = json_oku(p, {} if varsayilan is None else varsayilan)
        sonuc = fn(veri)
        if sonuc is not None:
            veri = sonuc
        json_yaz(p, veri)
        return veri


def sinirli_calistir(cmd, zaman_asimi_s, etiket="alt surec"):
    """subprocess.run(capture_output, text) + zaman asimi. Asilirsa surec oldurulur ve anlasilir RuntimeError atilir."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=zaman_asimi_s, check=False)
    except subprocess.TimeoutExpired as e:
        kismi = e.stderr or e.stdout or ""
        if isinstance(kismi, bytes):
            kismi = kismi.decode("utf-8", "replace")
        raise RuntimeError(
            f"{etiket} zaman asimina ugradi ({zaman_asimi_s:g} sn) ve durduruldu; "
            f"sureyi BLENDER_ZAMAN_ASIMI_S ile artirabilirsiniz. Son cikti: {str(kismi)[-300:]}"
        ) from e
    except OSError as e:
        raise RuntimeError(f"{etiket} baslatilamadi: {e}") from e


def zaman_asimi_oku(ad, varsayilan):
    """Ortam degiskeninden saniye cinsinden pozitif zaman asimi okur; gecersizse varsayilan."""
    try:
        v = float(os.environ.get(ad, ""))
        return v if v > 0 else float(varsayilan)
    except ValueError:
        return float(varsayilan)


def json_yaz(yol, veri):
    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(veri, ensure_ascii=False, indent=2) + "\n"
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=p.parent, delete=False, encoding="utf-8") as f:
            tmp_yol = f.name
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_yol, p)
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def take_log(film):
    """Gercek take satirlari. kapi=ONIZLEME (blockout/previz render'i) take degildir: okuyucular saymaz."""
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if str(r.get("kapi") or "").strip().upper() != "ONIZLEME"]


def take_log_yaz(film, satir):
    """04_cekim/take-log.csv'ye atomik ve 18 sutunlu (LOG_SUTUN) satir ekler.
    Mevcut 8 sutunlu eski basliklari veri kaybetmeden 18 sutuna genisletir; ozel sutunlari korur."""
    p = Path(film) / "04_cekim" / "take-log.csv"
    with dosya_kilidi(p):
        _take_log_yaz_kilitli(p, satir)


def _take_log_yaz_kilitli(p, satir):
    p.parent.mkdir(parents=True, exist_ok=True)
    mevcut = []
    eski_baslik = []
    if p.exists():
        with open(p, "r", newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            eski_baslik = list(r.fieldnames or [])
            mevcut = list(r)
    sutun = list(LOG_SUTUN)
    for col in eski_baslik:
        if col and col not in sutun:
            sutun.append(col)
    satir_temiz = {k: ("" if satir.get(k) is None else satir.get(k, "")) for k in sutun}
    satirlar = [
        {k: ("" if row.get(k) is None else row.get(k, "")) for k in sutun}
        for row in mevcut
    ]
    satirlar.append(satir_temiz)
    csv_atomik_yaz(p, sutun, satirlar)


def csv_atomik_yaz(p, sutun, satirlar):
    """CSV'yi gecici dosya + os.replace ile atomik yazar (kilit cagiranindir). Sutunda olmayan anahtar yazilmaz."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=p.parent, delete=False, encoding="utf-8", newline="") as f:
            tmp_yol = f.name
            w = csv.DictWriter(f, fieldnames=sutun, extrasaction="ignore")
            w.writeheader()
            w.writerows(satirlar)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_yol, p)
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def secili_take(log, shot, katman=None):
    r = [x for x in log if x.get("shot") == shot and x.get("karar", "").upper() == "SECILDI"
         and (katman is None or x.get("katman") == katman)]
    return r[-1]["take"] if r else None


def edit_oku(film):
    return json_oku(Path(film) / "05_kurgu" / "edit.json")


def ffprobe_kare(video):
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(video)], capture_output=True, text=True)
    s = r.stdout.strip()
    return int(s) if s.isdigit() else 0


def ffprobe_sure(dosya):
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=nw=1:nk=1", str(dosya)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def kesmeler(film, ed=None):
    """edit.json -> [(baslangic_sn, bitis_sn, shot)] zaman cizelgesi. Klip uzunlugu bilinmiyorsa
    shotlist duration_s kullanilir (taslak plan icin). dissolve/fade gecis bindirmesini rough_cmd ile ayni hesaplar."""
    film = Path(film)
    ed = ed or edit_oku(film)
    fps = int(ed.get("fps", 24))
    log = take_log(film)
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    sure_plan = {s["id"]: float(s.get("duration_s") or 0) for s in sl.get("shots", [])}
    t, out = 0.0, []
    for i, k in enumerate(ed.get("klipler", [])):
        if "cikis" in k:
            n = int(k["cikis"]) - int(k.get("giris", 0))
        else:
            take = Path(k["take"]).stem if k.get("take") else secili_take(log, k["shot"])
            v = film / (k["take"] if k.get("take") else f"04_cekim/takes/{take}.mp4") if take else None
            n = ffprobe_kare(v) - int(k.get("giris", 0)) if v and v.exists() else round(sure_plan.get(k["shot"], 0) * fps)
        d = n / fps
        if i > 0:
            g_tur = k.get("gecis")
            g_sn = float(k.get("gecis_sn") or 0.0) if g_tur in ("dissolve", "fade") else 0.0
            g_sn = min(g_sn, max(0.0, min(t, d) * 0.4))
            bas = max(0.0, t - g_sn) if g_sn >= 1.0 / fps else t
        else:
            bas = t
        son = bas + d
        out.append((round(bas, 4), round(son, 4), k["shot"]))
        t = son
    return out, fps


def haklar_ekle(film, alan, kayit):
    """08_teslim/rights.json icindeki listeye (music, people, ...) ayni 'file' yoksa kayit ekler."""
    p = Path(film) / "08_teslim" / "rights.json"
    r = json_oku(p, {"music": [], "people": [], "brands": [], "fonts": [], "stock": [], "other_models": []})
    liste = r.setdefault(alan, [])
    anahtar = kayit.get("file")
    ayni = (lambda x: x.get("file") == anahtar) if anahtar else (lambda x: x == kayit)
    if not any(ayni(x) for x in liste):
        liste.append(kayit)
        json_yaz(p, r)


def tc_sn(tc, fps=24):
    """'00:01:02:12' veya '62.5' -> saniye"""
    s = str(tc).strip()
    if ":" not in s:
        return float(s)
    p = [int(x) for x in s.replace(";", ":").split(":")]
    while len(p) < 4:
        p.insert(0, 0)
    h, m, sec, f = p[-4:]
    return h * 3600 + m * 60 + sec + f / fps


def sn_tc(sn, fps=24):
    kare = int(round(sn * fps))
    s, f = divmod(kare, fps)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def shot_bul(film, sn, ed=None):
    """Zaman cizelgesindeki saniyeye denk gelen (shot, plan_ici_sn)."""
    kes, _ = kesmeler(film, ed)
    for bas, son, shot in kes:
        if bas <= sn < son:
            return shot, round(sn - bas, 3)
    return (kes[-1][2], round(sn - kes[-1][0], 3)) if kes else (None, None)


def cue_bul_sn(film, sn):
    cs = json_oku(Path(film) / "06_ses" / "cue_sheet.json", {"cues": []})
    for c in cs.get("cues", []):
        if c["giris"] <= sn < c["cikis"]:
            return c["id"], round(sn - c["giris"], 3)
    return None, None


def font(tur="govde"):
    a = ayarlar()
    aday = [a.get("font_baslik")] if tur == "baslik" and a.get("font_baslik") else []
    aday += [a.get("font"), "/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
             "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if tur == "baslik" else
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    return next((x for x in aday if x and Path(x).exists()), None)


def film_meta(film):
    """Baslik, sure, bolge, motorlar: basin kiti, arsiv ve rapor araclari icin."""
    film = Path(film)
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    ed = json_oku(film / "05_kurgu" / "edit.json", {"klipler": []})
    kes, fps = kesmeler(film, ed) if ed.get("klipler") else ([], int(ed.get("fps", 24)))
    return {"baslik": ed.get("baslik") or film.name, "slug": film.name, "fps": fps,
            "sure_sn": round(kes[-1][1], 2) if kes else 0, "cozunurluk": ed.get("cozunurluk", [1920, 1080]),
            "bolge": bolge_listesi(sl.get("territory")), "motorlar": sorted({s.get("engine", varsayilan_motor()) for s in sl.get("shots", [])}),
            "plan_sayisi": len(sl.get("shots", []))}


def kimlik_belirtecleri(metin):
    """Kimlik/ad metnini kucuk harfli sozcuk kumesine cevirir (alt cizgi bosluk sayilir)."""
    import re
    return frozenset(t for t in re.split(r"[^0-9a-zçğıöşü]+", str(metin or "").replace("_", " ").casefold()) if t)


def ayni_varlik(a_id, b_id):
    """Iki sureklilik kimligi ayni varligi mi anlatiyor? Birinin sozcukleri otekinde tamamen varsa evet
    (amat ~ amat_kalyonu). Kalyon denemesi K8/K12/K20."""
    a, b = kimlik_belirtecleri(a_id), kimlik_belirtecleri(b_id)
    return bool(a and b) and (a <= b or b <= a)


def tekil_kimlikler(idler):
    """Ayni varligin tekrar kayitlarini atar; daha ayrintili (cok sozcuklu) kimligi ilk gorundugu sirada tutar."""
    sonuc = []
    for k in idler or []:
        es = next((i for i, v in enumerate(sonuc) if ayni_varlik(v, k)), None)
        if es is None:
            sonuc.append(k)
        elif len(kimlik_belirtecleri(k)) > len(kimlik_belirtecleri(sonuc[es])):
            sonuc[es] = k
    return sonuc


TASIT_ADLARI = frozenset({"galleon", "ship", "boat", "vessel", "frigate", "caravel", "schooner", "galley", "warship",
                          "sailboat", "yacht", "kalyon", "gemi", "sandal", "kayik"})


def nesne_cekirdek_adi(kayit):
    """Nesne tarifinin ilk cumleciginin son sozcugu: 'Three-masted galleon, oak hull' -> 'galleon'."""
    import re
    ilk = re.split(r"[,.;:]", sureklilik_tarifi(kayit) or "")[0]
    sozcukler = re.findall(r"[0-9A-Za-zÇĞİÖŞÜçğıöşü-]+", ilk)
    return sozcukler[-1].casefold() if sozcukler else ""


def mekan_disi_nesneler(cont, mekan_tarifi):
    """Mekan plakasina girmemesi gereken hikaye nesneleri (K10): mekanin kendi tarifinde gecenler haric.
    Tasit varsa genel gemi sozcukleri de eklenir (goruntu modeli denize kendiliginden gemi koyar)."""
    mekan = kimlik_belirtecleri(mekan_tarifi)
    adlar = []
    for kayit in ((cont or {}).get("objects") or {}).values():
        ad = nesne_cekirdek_adi(kayit)
        if ad and ad not in mekan and ad not in adlar:
            adlar.append(ad)
    if any(a in TASIT_ADLARI for a in adlar):
        adlar += [g for g in ("ship", "boat", "vessel", "sails") if g not in adlar and g not in mekan]
    return adlar
