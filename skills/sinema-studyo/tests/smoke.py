#!/usr/bin/env python3
"""sinema-studyo duman testi: GPU ve model gerektirmez. Gecici bir film kurar, tum betikleri
--dry-run veya sentetik medya ile calistirir. Kullanim: python3 tests/smoke.py [--sakla]"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
S = KOK / "scripts" / "sinema.py"
tmp = Path(tempfile.mkdtemp(prefix="sinema_smoke_"))
env = dict(os.environ, SINEMA_FILMLER=str(tmp), SINEMA_CONFIG=str(tmp / "yok.json"), MLX_SERVE_URL="http://127.0.0.1:9")
sonuc = []


def kos(ad, *args, beklenen=(0,), sessiz=True):
    r = subprocess.run([sys.executable, str(S), *map(str, args)], capture_output=True, text=True, env=env)
    ok = r.returncode in beklenen
    sonuc.append((ad, ok))
    print(f"{'OK ' if ok else 'HATA'}  {ad}  (kod {r.returncode})")
    if not ok or not sessiz:
        print((r.stdout + r.stderr)[-1500:])
    return r


def kontrol(ad, ok):
    sonuc.append((ad, bool(ok)))
    print(f"{'OK ' if ok else 'HATA'}  {ad}")


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


film = tmp / "test-film"
kos("doctor", "doctor", beklenen=(0, 1))
kos("baslat", "baslat", "test-film", "--baslik", "Test Film")
sl = json.loads((film / "03_previz/shotlist.json").read_text())
sl["territory"] = ["TR"]; sl["h3_lisans_kabul"] = True
base = sl["shots"][0]
sl["shots"] = []
for i, (sc, d) in enumerate([(1, 2.5), (1, 3.0), (2, 4.0)], 1):
    s = dict(base, id=f"sc0{sc}_sh0{i}", scene=sc, duration_s=d, action="a slow walk", location="", characters=[])
    sl["shots"].append(s)
sl["shots"].append(dict(base, id="sc02_sh04", scene=2, duration_s=2, engine="ltx-mlx", action="wind in trees", characters=[], location=""))
(film / "03_previz/shotlist.json").write_text(json.dumps(sl, indent=1))
kos("cekim dry-run", "cekim", film, "--dry-run")
# kapilar: bos brief gercek cekimi durdurur (cikis 3); bolge metni ulke ulke okunur
kos("brief kapisi (bos brief)", "cekim", film, beklenen=(3,))
sys.path.insert(0, str(KOK / "scripts"))
import _ortak  # noqa: E402
sonuc.append(("bolge metni 'TR, DE' yakalanir", "DE" in _ortak.h3_bolge_sorunu({"territory": "TR, DE", "h3_lisans_kabul": True})))
sonuc.append(("bolge TR gecer", _ortak.h3_bolge_sorunu({"territory": ["TR"], "h3_lisans_kabul": True}) == ""))
for ad, ok in sonuc[-2:]:
    print(f"{'OK ' if ok else 'HATA'}  {ad}")
(film / "00_brief/brief.md").write_text("# Brief\n\n- Amac: test\n- Sure: 10 sn\n- Platform: YouTube 16:9\n"
                                         "- Bolge: TR\n- Ton: sakin\n- Muzik: ACE-Step\n", encoding="utf-8")
# 2.4.0: yeni filmde brief zorunlu alanlari (GPU butcesi eksik) ve hat surumu
kos("brief kapisi (GPU butcesi yok)", "cekim", film, beklenen=(3,))
with open(film / "00_brief/brief.md", "a", encoding="utf-8") as f:
    f.write("- GPU butcesi: 2 saat\n")
sonuc.append(("baslat hat surumu yazar", json.loads((film / "onaylar.json").read_text())["hat_surumu"] == _ortak.SURUM))
print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  baslat hat surumu yazar")
kos("motor liste", "motor", "liste")
kos("motor dry-run", "motor", film, "--motor", "ltx-mlx", "--dry-run")
# sahte take'ler
takes = film / "04_cekim/takes"; takes.mkdir(parents=True, exist_ok=True)
log = ["zaman,shot,katman,genislik,yukseklik,kare,seed,prompt_hash,baslangic_karesi,sure_sn,kapi,gurultu,orta_akis,take,karar,not"]
for s in sl["shots"][:3]:
    t = f"{s['id']}__taslak__s42__pabc1234"
    ff("-f", "lavfi", "-i", f"testsrc2=s=640x384:r=24:d={s['duration_s']}", "-f", "lavfi", "-i",
       f"sine=f=220:d={s['duration_s']}", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", takes / f"{t}.mp4")
    log.append(f"2026-01-01,{s['id']},taslak,640,384,{int(s['duration_s']*24)},42,abc1234,,60,GECTI,1,0.2,{t},SECILDI,")
(film / "04_cekim/take-log.csv").write_text("\n".join(log) + "\n")
kf = film / "03_previz/keyframes"; kf.mkdir(parents=True, exist_ok=True)
ff("-f", "lavfi", "-i", "testsrc2=s=1344x768", "-frames:v", "1", kf / "sc01_sh01__taslak__s42.png")
kos("storyboard tahta", "storyboard", "tahta", film)
kos("storyboard animatic", "storyboard", "animatic", film)
# 2.6 niyet kartlari: model yok, kartlar dosyadan (--kart); sc02_sh03 kesilemez darbe, digerleri duragan/takip
sys.path.insert(0, str(KOK / "tests"))
from yardimci import DARBE, DURAGAN  # noqa: E402
KARTLAR = {"sc01_sh01": ("duragan", DURAGAN), "sc01_sh02": ("takip", {**DURAGAN, "plan_turu": "takip"}),
           "sc02_sh03": ("darbe", DARBE), "sc02_sh04": ("duragan", DURAGAN)}
for sid, (tur, alanlar) in KARTLAR.items():
    kart_dosyasi = tmp / f"kart_{sid}.json"
    kart_dosyasi.write_text(json.dumps(alanlar, ensure_ascii=False))
    kos(f"niyet yaz {sid} ({tur})", "niyet", "yaz", film, sid, f"{sid} icin yonetmenin cumlesi", "--kart", kart_dosyasi)
kos("niyet goster", "niyet", "goster", film, sessiz=False)
sl = json.loads((film / "03_previz/shotlist.json").read_text())      # niyet yaz plan alanlarini degistirdi
sonuc_kart = {x["id"]: x.get("niyet") for x in sl["shots"]}
kontrol("niyet karti yazildi (4 plan)", all(sonuc_kart.get(i) for i in KARTLAR))
# kapilar: onaysiz niyet ve bitis karesi yok; gercek cekim her durumda kapali bir kapida durur (cikis 3)
r = kos("cekim dry-run (niyet ve bitis karesi gosterilir)", "cekim", film, "--dry-run")
kontrol("NIYET KAPISI dry-run'da gorunur", "NIYET KAPISI" in r.stderr)
kontrol("BITIS KARESI KAPISI dry-run'da gorunur", "BITIS KARESI KAPISI" in r.stderr)
r = kos("cekim dry-run --adim 8 (ayri take adi)", "cekim", film, "--dry-run", "--adim", 8)
kontrol("8 adimli take adi __a8 ile biter, denenmedi notu var", "__a8:" in r.stdout and "[denenmedi]" in r.stdout)
kos("cekim --adim 4 kilit katmanda reddedilir", "cekim", film, "--dry-run", "--katman", "kilit", "--adim", 4, beklenen=(2,))
kos("niyet/storyboard kapisi (gercek cekim)", "cekim", film, beklenen=(3,))
kos("onay niyet (soz yok)", "onay", "ver", film, "--kapi", "niyet", "--shot", "sc01_sh01", beklenen=(2,))
kos("onay storyboard (niyet onaysiz)", "onay", "ver", film, "--kapi", "storyboard", "--not", "evet", beklenen=(2,))
for sid in KARTLAR:
    kos(f"onay niyet {sid}", "onay", "ver", film, "--kapi", "niyet", "--shot", sid, "--not", "kart dogru")
# bitis karesi: darbe iki kareli tur; end_keyframe uretilip yazilir (goz denetiminden once)
ff("-f", "lavfi", "-i", "testsrc2=s=1344x768", "-frames:v", "1", kf / "sc02_sh03__bitis__s42.png")
sl["shots"][0]["keyframe"] = "03_previz/keyframes/sc01_sh01__taslak__s42.png"
for x in sl["shots"]:
    if x["id"] == "sc02_sh03":
        x["end_keyframe"] = "03_previz/keyframes/sc02_sh03__bitis__s42.png"
(film / "03_previz/shotlist.json").write_text(json.dumps(sl, indent=1))
r = kos("cekim dry-run (bitis karesi var)", "cekim", film, "--dry-run")
kontrol("BITIS KARESI KAPISI kapandi", "BITIS KARESI KAPISI" not in r.stderr and "NIYET KAPISI" not in r.stderr)
# 2.4.0 kapilari: onaysiz tahta gercek cekimi durdurur; keyframe denetimi olmadan tahta onaylanmaz
kos("storyboard kapisi (onay yok)", "cekim", film, beklenen=(3,))
kos("onay storyboard (keyframe denetimsiz)", "onay", "ver", film, "--kapi", "storyboard", "--not", "evet", beklenen=(2,))
kos("onay keyframe (kusurlu)", "onay", "ver", film, "--kapi", "keyframe", "--shot", "sc01_sh01",
    "--bakis", "ok", "--anatomi", "kusur", "--fizik", "ok", beklenen=(2,))
kos("onay keyframe", "onay", "ver", film, "--kapi", "keyframe", "--shot", "sc01_sh01", "--bakis", "ok", "--anatomi", "ok", "--fizik", "ok")
kos("onay keyframe (bitis karesi)", "onay", "ver", film, "--kapi", "keyframe", "--shot", "sc02_sh03",
    "--bakis", "ok", "--anatomi", "ok", "--fizik", "ok")
kos("onay storyboard", "onay", "ver", film, "--kapi", "storyboard", "--not", "evet budur")
kos("onay liste", "onay", "liste", film, sessiz=False)
ed = json.loads((film / "05_kurgu/edit.json").read_text())
ed["klipler"] = [{"shot": s["id"]} for s in sl["shots"][:3]]
(film / "05_kurgu/edit.json").write_text(json.dumps(ed, indent=1))
kos("kurgu dry-run", "kurgu", film, "--dry-run")
# 2.6 kesilemez an: darbe plani 4 sn, an 2.0 sn; pencere 1.0-3.0 sn klibin icinde kalmali
darbe_take = "sc02_sh03__taslak__s42__pabc1234"
kos("niyet an (darbe)", "niyet", "an", film, "sc02_sh03", "--take", darbe_take, "--kare", 48)
duz_klipler = ed["klipler"]
ed["klipler"] = [{"shot": "sc01_sh01"}, {"shot": "sc01_sh02"}, {"shot": "sc02_sh03", "giris": 0, "cikis": 24}]
(film / "05_kurgu/edit.json").write_text(json.dumps(ed, indent=1))
r = kos("kesilemez an kapisi (an kurgu disinda)", "kurgu", film, beklenen=(3,))
kontrol("KESILEMEZ AN KAPISI mesaji", "KESILEMEZ AN KAPISI" in r.stderr)
kos("kesilemez an dry-run engellemez", "kurgu", film, "--dry-run")
ed["klipler"] = [{"shot": "sc01_sh01"}, {"shot": "sc01_sh02"}, {"shot": "sc02_sh03", "giris": 0, "cikis": 96}]
(film / "05_kurgu/edit.json").write_text(json.dumps(ed, indent=1))
r = kos("kesilemez an kapisi (genisletilmis kurgu)", "kurgu", film)
kontrol("KESILEMEZ AN kapisi acildi", "KESILEMEZ AN KAPISI" not in r.stderr)
ed["klipler"] = duz_klipler
(film / "05_kurgu/edit.json").write_text(json.dumps(ed, indent=1))
kos("besteci spot", "besteci", "spot", film)
cs = json.loads((film / "06_ses/cue_sheet.json").read_text())
cs["cues"][0]["hit"].append({"t": 2.5, "oncelik": 1, "not": "darbe"})
cs["cues"][0]["vo"] = [[0.5, 2.0]]
(film / "06_ses/cue_sheet.json").write_text(json.dumps(cs, indent=1))
kos("besteci tempo", "besteci", "tempo", film, sessiz=False)
kos("besteci maket", "besteci", "maket", film, "--cue", "1M1")
kos("besteci uret dry-run", "besteci", "uret", film, "--cue", "1M1", "--dry-run", "--yapi")
kos("tema kapisi (onay yok)", "besteci", "uret", film, "--cue", "1M1", beklenen=(3,))
kos("onay tema", "onay", "ver", film, "--kapi", "tema", "--tema", "A", "--not", "tema tamam")
# sahte aday: maket + hafif gurultu
cd = film / "06_ses/muzik/cues/1M1"
ff("-i", cd / "maket.wav", "-af", "volume=0.9", cd / "aday_s42.wav")
cs = json.loads((film / "06_ses/cue_sheet.json").read_text()); cs["cues"][0]["adaylar"] = ["06_ses/muzik/cues/1M1/aday_s42.wav"]
(film / "06_ses/cue_sheet.json").write_text(json.dumps(cs, indent=1))
kos("besteci qc", "besteci", "qc", film, "--cue", "1M1", sessiz=False)
kos("besteci duzelt dry-run", "besteci", "duzelt", film, "--cue", "1M1", "--dosya", "06_ses/muzik/cues/1M1/aday_s42.wav", "--bas", "1", "--son", "2", "--dry-run")
kos("besteci sec", "besteci", "sec", film, "--cue", "1M1", "--dosya", "06_ses/muzik/cues/1M1/aday_s42.wav")
kos("besteci birlestir", "besteci", "birlestir", film)
kos("besteci durum", "besteci", "durum", film)
kos("kurgu render + ses seridi", "kurgu", film)
fx = list((film / "05_kurgu/export").glob("*.fcpxml"))
sonuc.append(("fcpxml music rolu", bool(fx) and 'audioRole="music"' in fx[0].read_text()))
print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  fcpxml music rolu")
ff("-f", "lavfi", "-i", "sine=f=440:d=2", film / "06_ses/vo/VO1.wav")
mix = {"katmanlar": [{"file": "06_ses/vo/VO1.wav", "at": 1.0, "bus": "dialogue"},
                     {"file": "06_ses/muzik/MX_tam.wav", "at": 0, "bus": "music", "fade_out": 1}]}
(film / "06_ses/mix/mix.json").write_text(json.dumps(mix))
kos("miks plan + stem", "miks", "plan", film)
sonuc.append(("DX/MX stem", (film / "06_ses/stems/DX.wav").exists() and (film / "06_ses/stems/MX.wav").exists()))
kos("ses tedavi", "ses", "tedavi", film / "06_ses/vo/VO1.wav", "--ortam", "oda", "--out-dir", film / "06_ses/vo-t")
kos("ses tts chatterbox dry", "ses", "tts", "--metin", "Merhaba dunya.", "--dil", "tr", "--out", film / "06_ses/vo/x.wav", "--dry-run")
kos("ses tts google dry", "ses", "tts", "--metin", "Merhaba.", "--saglayici", "google", "--out", film / "06_ses/vo/g.wav", "--dry-run")
kos("ses dudak dry", "ses", "dudak", takes / "sc01_sh01__taslak__s42__pabc1234.mp4", "--ses", film / "06_ses/vo/VO1.wav", "-o", tmp / "d.mp4", "--dry-run")
kos("vurus analyze", "vurus", "analyze", cd / "maket.wav", "-o", film / "05_kurgu/beats.json")
kos("vurus snap dry", "vurus", "snap", film, "--beats", film / "05_kurgu/beats.json", "--dry-run")
kos("renk make", "renk", "make", "-o", film / "07_renk/luts/main.cube", "--preset", "filmic_soft")
(film / "07_renk/grade.json").write_text(json.dumps({"default": {"lut": "07_renk/luts/main.cube", "strength": 0.8}}))
kos("renk grade dry", "renk", "grade", film, "--dry-run")
kos("bitir qc (etiketsiz klip FAIL)", "bitir", "qc", takes / "sc01_sh01__taslak__s42__pabc1234.mp4", beklenen=(2,))
rough = sorted((film / "05_kurgu/rough").glob("*.mp4"))
kos("bitir qc (kurgu ciktisi Rec.709)", "bitir", "qc", rough[-1] if rough else "yok", sessiz=False)
kos("bitir label", "bitir", "label", takes / "sc01_sh01__taslak__s42__pabc1234.mp4", "-o", tmp / "label.mp4")
kos("medya toplu dry", "medya", "toplu", film / "06_ses/sound.json", "--dry-run")
kos("lisans", "lisans", film, beklenen=(0, 2))
# --- 2.1: inceleme, dublaj, sosyal, afis, kuyruk, arsiv
kos("inceleme not", "inceleme", "not", film, "--tc", "00:00:03:12", "--metin", "muzik burada cok erken giriyor")
kos("inceleme not 2", "inceleme", "not", film, "--tc", "7.5", "--metin", "el bozuk, plan yeniden cekilmeli")
(tmp / "m.edl").write_text("TITLE: x\nFCM: NON-DROP FRAME\n\n001  001      V     C        01:00:05:00 01:00:05:01 01:00:05:00 01:00:05:01  \n |C:ResolveColorBlue |M:renk cok soguk |D:1\n")
kos("inceleme ice-aktar", "inceleme", "ice-aktar", film, tmp / "m.edl")
kos("inceleme liste", "inceleme", "liste", film)
kos("inceleme isaretci", "inceleme", "isaretci", film)
kos("inceleme kapat", "inceleme", "kapat", film, "--id", "1", "--cozum", "cue 1 olcu kaydirildi")
ed = json.loads((film / "05_kurgu/edit.json").read_text())
ed["ses"].append({"dosya": "06_ses/vo/VO1.wav", "at": 1.0, "rol": "dialogue"})
(film / "05_kurgu/edit.json").write_text(json.dumps(ed, indent=1))
kos("dublaj hazirla", "dublaj", "hazirla", film)
db = json.loads((film / "06_ses/dublaj.json").read_text())
db["satirlar"][0]["metin"] = "Her kule tek bir kararla baslar ve gece boyunca buyur."
db["satirlar"][0]["ceviri"] = {"en": "Every tower starts with a single decision."}
db["yuzler"] = [{"shot": "sc01_sh01"}]
(film / "06_ses/dublaj.json").write_text(json.dumps(db, indent=1))
kos("dublaj uret dry", "dublaj", "uret", film, "--dil", "en", "--dry-run")
dk = film / "06_ses/dublaj/en"; dk.mkdir(parents=True, exist_ok=True)
ff("-f", "lavfi", "-i", "sine=f=300:d=2.6", dk / "D_ham.wav")
sys.path.insert(0, str(KOK / "scripts")); os.environ.update(env)
import dublaj  # noqa
oran, uyg = dublaj.sigdir(dk / "D_ham.wav", 2.0, dk / "VO1.wav", "oda")
sonuc.append(("dublaj sigdir", abs(uyg - 1.25) < 0.01 and (dk / "VO1.wav").exists())); print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  dublaj sigdir (oran {oran:.2f})")
db = json.loads((film / "06_ses/dublaj.json").read_text()); db["satirlar"][0]["dublaj"] = {"en": "06_ses/dublaj/en/VO1.wav"}
(film / "06_ses/dublaj.json").write_text(json.dumps(db, indent=1))
kos("dublaj srt tr", "dublaj", "srt", film, "--dil", "tr")
kos("dublaj srt en", "dublaj", "srt", film, "--dil", "en")
kos("dublaj surum", "dublaj", "surum", film, "--dil", "en")
kos("dublaj dudak dry", "dublaj", "dudak", film, "--dil", "en", "--dry-run")
kos("kurgu en surumu", "kurgu", film, "--edit", "05_kurgu/edit_en.json")
sonuc.append(("en rough", bool(list((film / "05_kurgu/rough").glob("*_rough_en_v*.mp4"))))); print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  en rough")
rough = sorted((film / "05_kurgu/rough").glob("test-film_rough_v*.mp4"))[-1]
kos("sosyal cerceve izle", "sosyal", "cerceve", rough, "--oran", "9:16", "--film", film, "-o", tmp / "dikey.mp4")
kos("sosyal cerceve bulanik", "sosyal", "cerceve", rough, "--oran", "4:5", "--mod", "bulanik", "-o", tmp / "kare.mp4")
kos("sosyal kisa 6s", "sosyal", "kisa", film, "--sure", "6", "--oran", "9:16")
kos("sosyal guvenli", "sosyal", "guvenli", tmp / "dikey.mp4", "--platform", "tiktok", "-o", tmp / "guvenli.png")
kos("afis", "afis", "afis", film, "--baslik", "Gece", "--slogan", "Bir karar, bir sehir", "--tarih", "Yakinda", "--format", "2x3,16x9")
kos("basin kiti", "afis", "basin", film)
env["SINEMA_KUYRUK"] = str(tmp / "kuyruk")
kos("kuyruk ekle", "kuyruk", "ekle", "--tahmin", "1", "--", "durum", film)
kos("kuyruk ekle 2", "kuyruk", "ekle", "--tahmin", "600", "--", "besteci", "durum", film)
kos("kuyruk calistir", "kuyruk", "calistir", "--bitis", (__import__("datetime").datetime.now() + __import__("datetime").timedelta(minutes=30)).strftime("%H:%M"))
kos("kuyruk liste", "kuyruk", "liste", sessiz=False)
(film / "08_teslim/LICENSE_REPORT.md").unlink(missing_ok=True)
kos("teslim kapisi (lisans raporu yok)", "arsiv", "paketle", film, "--medya", "secili", beklenen=(3,))
kos("lisans (arsiv oncesi)", "lisans", film, beklenen=(0, 2))
kos("teslim kapisi (acik inceleme notu)", "arsiv", "paketle", film, "--medya", "secili", beklenen=(3,))
kos("arsiv paketle (gerekceli atlama)", "arsiv", "paketle", film, "--medya", "secili", "--zip", "--kapi-atla", "duman testi: notlar bilerek acik")
sonuc.append(("atlama onaylar.json'a yazildi", any(x["kapi"] == "TESLIM" for x in json.loads((film / "onaylar.json").read_text())["atlamalar"])))
print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  atlama onaylar.json'a yazildi")
z = sorted((film / "09_arsiv").glob("*.zip"))
kos("arsiv dogrula", "arsiv", "dogrula", z[-1] if z else "yok")
# --- 2.2: gorsel masasi (sahte motorla) ve dinamik kurgu
(tmp / "yok.json").write_text(json.dumps({"gorsel": {"t2i": "t", "edit": "e", "argv": {
    "e": ["ffmpeg", "-v", "error", "-y", "-i", "{gorsel1}", "-vf", "negate", "{cikti}"],
    "t": ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s={w}x{h}", "-frames:v", "1", "{cikti}"]}}}))
cont = json.loads((film / "continuity.json").read_text()); cont["characters"] = {"ayse": {"lock_tokens": "woman, 30s"}}
cont["locations"] = {"oda": {"lock_tokens": "security room with four monitors"}}; (film / "continuity.json").write_text(json.dumps(cont))
kos("gorsel karakter", "gorsel", "karakter", film, "--ad", "ayse", "--aday", "1")
kos("gorsel mekan", "gorsel", "mekan", film, "--ad", "oda", "--aday", "1")
kos("gorsel onayla k", "gorsel", "onayla", film, "--karakter", "ayse", "--dosya", film / "01_bible/referans/karakter/ayse__kart__s42.png")
kos("gorsel onayla m", "gorsel", "onayla", film, "--mekan", "oda", "--dosya", film / "01_bible/referans/mekan/oda__plaka__s42.png")
sl = json.loads((film / "03_previz/shotlist.json").read_text()); sl["shots"][0]["characters"] = ["ayse"]; sl["shots"][0]["location"] = "oda"
(film / "03_previz/shotlist.json").write_text(json.dumps(sl))
kos("gorsel kare (referansli)", "gorsel", "kare", film, "--shot", sl["shots"][0]["id"], "--aday", "1")
plaka = film / "01_bible/referans/mekan/oda__plaka__s42.png"
r = kos("gorsel duzelt", "gorsel", "duzelt", plaka, "--bolge", "900,100,200,150", "--talimat", "x", "-o", tmp / "d.png")
sonuc.append(("duzelt bolge disi 0", "degisen piksel: 0 " in r.stdout)); print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  duzelt bolge disi 0")
kos("gorsel detay", "gorsel", "detay", plaka, "--bolge", "100,500,120,90", "-o", tmp / "det.png")
sid = sl["shots"][0]["id"]
kos("ekran tanimla", "gorsel", "ekran", "tanimla", film, "--shot", sid, "--ad", "M1", "--koseler", "190,160,590,150,595,392,185,398")
kos("ekran icerik", "gorsel", "ekran", "icerik", film, "--shot", sid, "--ad", "M1", "--dosya", takes / "sc01_sh02__taslak__s42__pabc1234.mp4")
kos("ekran bindir resim", "gorsel", "ekran", "bindir", film, "--shot", sid, "--kaynak", plaka, "-o", tmp / "e.png")
kos("ekran bindir video", "gorsel", "ekran", "bindir", film, "--shot", sid, "--kaynak", takes / "sc01_sh01__taslak__s42__pabc1234.mp4", "-o", tmp / "e.mp4")
kos("dinamik hareket", "dinamik", "hareket", film)
kos("dinamik anlar", "dinamik", "anlar", film, "--her-klip", "4")
an = json.loads((film / "05_kurgu/anlar.json").read_text())
for v in an.values():
    for x in v["anlar"]:
        x["duygu"] = ["korku"] if x["enerji"] > 0.65 else ["merak"]
(film / "05_kurgu/anlar.json").write_text(json.dumps(an))
kos("dinamik fragman", "dinamik", "fragman", film, "--muzik", "06_ses/muzik/MX_tam.wav", "--sure", "10", "--kartlar", "BU KIS|GECE")
sonuc.append(("fragman mp4", bool(list((film / "05_kurgu/fragman").glob("*_fragman_v*.mp4"))))); print(f"{'OK ' if sonuc[-1][1] else 'HATA'}  fragman mp4")
for st_ in ("walker", "lee-smith", "schoonmaker"):
    kos(f"fragman stil {st_}", "dinamik", "fragman", film, "--muzik", "06_ses/muzik/MX_tam.wav", "--sure", "8", "--stil", st_,
        *([] if st_ == "schoonmaker" else ["--dry-run"]))
kos("dinamik ritim", "dinamik", "ritim", film, "--muzik", "06_ses/muzik/MX_tam.wav")
kos("kurgu edit_fragman", "kurgu", film, "--edit", "05_kurgu/edit_fragman.json", "--dry-run")
kos("durum", "durum", film)
kos("surum", "--version")
# 2.8 kamera hareketi katalogu (salt okunur)
r = kos("kamera goster dolly-in", "kamera", "goster", "dolly-in", "--json")
kontrol("kamera katalogu istemi verir", r.returncode == 0 and "dolly in" in json.loads(r.stdout)["istem"])
kos("kamera goster (bilinmeyen hareket)", "kamera", "goster", "uydurma", beklenen=(2,))
bas = sum(1 for _, ok in sonuc if not ok)
print(f"\n{len(sonuc) - bas}/{len(sonuc)} gecti. Gecici klasor: {tmp}")
if "--sakla" not in sys.argv and not bas:
    shutil.rmtree(tmp)
sys.exit(1 if bas else 0)
