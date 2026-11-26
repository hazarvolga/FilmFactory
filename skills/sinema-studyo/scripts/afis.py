#!/usr/bin/env python3
"""sinema-studyo afis: film afisi / ana gorsel ve basin kiti.

  afis.py afis <film> --baslik "GECE" [--slogan "..."] [--gorsel kare.png | --plan sc02_sh03 | --uret "<English prompt>"]
               [--kunye 08_teslim/kunye.txt] [--format 2x3,16x9,1x1,9x16] [--tarih "Yakinda"]
        -> 08_teslim/afis/<slug>_afis_<format>.png. Baslik ustte veya altta, slogan, kunye blogu (billing block),
           MiniMax H3 kullanildiysa zorunlu AI ibaresi.
  afis.py basin <film>
        -> 08_teslim/basin_kiti/: basin_kiti.md (kunye, teknik bilgi, AI beyani, festival listesi), stills/ (secili
           planlardan 4K oncelikli kareler), afis kopyalari, altyazi dosyalari

Metinleri (sinopsis, yonetmen notu, biyografi) ajan yazar: basin_kiti.md'deki [YAZILACAK] isaretleri.
Gorsel uretim: --uret, mlx_medya.py gorsel (FLUX) ile; gercek kisi benzerligi ve marka logosu uretilmez.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _metin  # noqa: E402
import _ortak  # noqa: E402
from _ortak import hata, json_oku  # noqa: E402

FORMAT = {"2x3": (2000, 3000), "16x9": (3840, 2160), "1x1": (2160, 2160), "9x16": (2160, 3840), "4x5": (2160, 2700)}


def secili_kareler(film, en_fazla=8):
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    log = _ortak.take_log(film)
    sira = sorted(sl.get("shots", []), key=lambda s: {"HERO": 0, "ESSENTIAL": 1}.get(str(s.get("priority", "")).upper(), 2))
    out = []
    for s in sira:
        take = _ortak.secili_take(log, s["id"], "kilit") or _ortak.secili_take(log, s["id"])
        if not take:
            continue
        for aday in (film / "08_teslim" / "4k" / f"{take}.mp4", film / "04_cekim" / "takes" / f"{take}.mp4"):
            if aday.exists():
                out.append((s["id"], aday))
                break
        if len(out) >= en_fazla:
            break
    return out


def kare_al(video, cikti, oran=0.5):
    sure = _ortak.ffprobe_sure(video)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{sure * oran:.3f}", "-i", str(video), "-frames:v", "1",
                    "-q:v", "2", str(cikti)], check=True)


def serit(tmp, ad, metin, W, boy, fnt, renk="white", golge=True, satir=1.25):
    """Afis genisliginde ortali seffaf yazi seridi (drawtext gerekmez)."""
    satir_say = metin.count("\n") + 1
    h = int(boy * satir * satir_say + boy * 0.6)
    return _metin.png(metin, Path(tmp) / f"{ad}.png", W, h, boy=boy, renk=renk, hiza="center", dikey="center",
                      satir=satir, font_dosyasi=fnt, golge=golge)


def k_afis(a):
    film = _ortak.film_yolu(a.film)
    meta = _ortak.film_meta(film)
    tmp = tempfile.mkdtemp(prefix="afis_")
    if a.gorsel:
        kaynak = film / a.gorsel if not os.path.isabs(a.gorsel) else Path(a.gorsel)
    elif a.uret:
        kaynak = film / "08_teslim" / "afis" / "_kaynak.png"
        cmd = [sys.executable, str(_ortak.SCRIPTS / "mlx_medya.py"), "gorsel", "--prompt",
               a.uret + ". Film poster key art, strong single focal point, generous negative space for title, no text, no letters, no logo.",
               "--size", "1024x1536", "--out", str(kaynak), "--yeniden"] + (["--dry-run"] if a.dry_run else [])
        subprocess.run(cmd, check=not a.dry_run)
        if a.dry_run:
            return
    else:
        kareler = [x for x in secili_kareler(film) if not a.plan or x[0] == a.plan]
        if not kareler:
            hata("gorsel yok: --gorsel, --plan (SECILDI take'i olan) veya --uret ver")
        kaynak = Path(tmp) / "kare.png"
        kare_al(kareler[0][1], kaynak)
    if not kaynak.exists():
        hata(f"gorsel bulunamadi: {kaynak}")
    fb, fg = _ortak.font("baslik"), _ortak.font()
    kunye = ""
    if a.kunye and (film / a.kunye).exists():
        kunye = (film / a.kunye).read_text(encoding="utf-8").strip()
    elif (film / "08_teslim" / "kunye.txt").exists():
        kunye = (film / "08_teslim" / "kunye.txt").read_text(encoding="utf-8").strip()
    if "[" in kunye:
        print("UYARI: kunye.txt'de doldurulmamis [ISIM] var; kunye blogu afise eklenmedi.")
        kunye = ""
    ai = "h3" in meta["motorlar"] or a.ai_ibaresi
    cikti_kl = film / "08_teslim" / "afis"
    cikti_kl.mkdir(parents=True, exist_ok=True)
    yazilan = []
    for fmt in [x.strip() for x in a.format.split(",") if x.strip()]:
        if fmt not in FORMAT:
            hata(f"format: {', '.join(FORMAT)}")
        W, H = FORMAT[fmt]
        kisa = min(W, H)
        b_boy = int(kisa * (0.16 if W < H else 0.11))
        katman = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,"
                  + ",".join(f"drawbox=x=0:y=ih*{0.50 + k * 0.04:.2f}:w=iw:h=ih*{0.50 - k * 0.04:.2f}:color=black@0.13:t=fill"
                             for k in range(6))]
        yazilar = [(serit(tmp, f"b_{fmt}", a.baslik.upper(), W, b_boy, fb), "H*0.66" if a.baslik_yeri == "alt" else "H*0.07")]
        if a.slogan:
            y_s = "H*0.07" if a.baslik_yeri == "alt" else f"H*0.07+{int(b_boy * 1.3)}"
            yazilar.append((serit(tmp, f"s_{fmt}", a.slogan, W, int(kisa * 0.035), fg), y_s))
        if a.tarih:
            yazilar.append((serit(tmp, f"t_{fmt}", a.tarih.upper(), W, int(kisa * 0.04), fb), "H*0.86"))
        if kunye:
            import textwrap
            satir = "\n".join(textwrap.wrap(kunye.replace("\n", "   "), 95 if W >= H else 70))
            yazilar.append((serit(tmp, f"k_{fmt}", satir, W, int(kisa * 0.016), fg, "0xdddddd", False), "H*0.905"))
        if ai:
            yazilar.append((serit(tmp, f"ai_{fmt}", "Yapay zekâ ile üretilmiştir · AI-generated", W, int(kisa * 0.014), fg,
                                  "0xbbbbbb", False), "H-h-H*0.012"))
        girdi = ["-i", str(kaynak)]
        onceki = "b0"
        katman[0] += "[b0]"
        for k, (png, y) in enumerate(yazilar, 1):
            girdi += ["-i", str(png)]
            hedef = "o" if k == len(yazilar) else f"b{k}"
            katman.append(f"[{onceki}][{k}:v]overlay=0:{y}[{hedef}]")
            onceki = hedef
        out = cikti_kl / f"{film.name}_afis_{fmt}.png"
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", *girdi, "-filter_complex", ";".join(katman), "-map", "[o]",
                            "-frames:v", "1", str(out)],
                           capture_output=True, text=True)
        if r.returncode:
            hata("afis basarisiz: " + r.stderr[-500:])
        yazilan.append(out)
    shutil.rmtree(tmp, ignore_errors=True)
    for y in yazilan:
        print(f"afis: {y}")
    print("Gozle kontrol et: baslik yuzu/odak noktasini kapatmiyor; kucuk boyutta (telefon) okunuyor. Font lisansini rights.json -> fonts'a isle.")


def k_basin(a):
    film = _ortak.film_yolu(a.film)
    meta = _ortak.film_meta(film)
    kl = film / "08_teslim" / "basin_kiti"
    (kl / "stills").mkdir(parents=True, exist_ok=True)
    stills = []
    for shot, v in secili_kareler(film, a.still):
        out = kl / "stills" / f"{film.name}_{shot}.jpg"
        kare_al(v, out)
        stills.append(out.name)
    for p in (film / "08_teslim" / "afis").glob("*_afis_*.png") if (film / "08_teslim" / "afis").exists() else []:
        shutil.copy(p, kl / p.name)
    altyazi = sorted((film / "08_teslim" / "altyazi").glob("*.srt")) if (film / "08_teslim" / "altyazi").exists() else []
    for p in altyazi:
        shutil.copy(p, kl / p.name)
    rights = json_oku(film / "08_teslim" / "rights.json", {})
    db = json_oku(film / "06_ses" / "dublaj.json", {})
    logline = ""
    ll = film / "01_bible" / "01-concept-logline.md"
    if ll.exists():
        logline = "\n".join(x for x in ll.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#"))[:600]
    mix = sorted((film / "06_ses" / "mix").glob("mix-v*.wav"))
    modeller = sorted({m.get("name") for m in rights.get("other_models", []) if m.get("name")})
    m_dk, m_sn = divmod(int(round(meta["sure_sn"])), 60)
    md = [f"# {meta['baslik']} | Basın Kiti", "",
          "## Logline", logline or "[YAZILACAK: tek cümle]", "",
          "## Kısa sinopsis (50 kelime)", "[YAZILACAK]", "",
          "## Uzun sinopsis (250 kelime)", "[YAZILACAK]", "",
          "## Yönetmen notu", "[YAZILACAK: neden bu film, neden şimdi, AI'ı neden ve nasıl kullandı]", "",
          "## Yönetmen biyografisi", "[YAZILACAK]", "",
          "## Teknik bilgi", "",
          "| Alan | Değer |", "|---|---|",
          f"| Süre | {m_dk} dk {m_sn} sn |",
          f"| Görüntü | {meta['cozunurluk'][0]}×{meta['cozunurluk'][1]} çalışma, 4K UHD master, {meta['fps']} fps |",
          f"| Ses | Stereo, {'stem DX/MX/FX/AMB mevcut' if (film / '06_ses' / 'stems' / 'DX.wav').exists() else 'stem yok'}"
          f"{', miks ' + mix[-1].name if mix else ''} |",
          f"| Dil | {db.get('kaynak_dil', 'tr').upper()}{(' · dublaj: ' + ', '.join(x.upper() for x in db.get('diller', []))) if db.get('diller') else ''} |",
          f"| Altyazı | {', '.join(p.name for p in altyazi) or 'yok'} |",
          f"| Gösterim bölgesi | {', '.join(meta['bolge']) or '(belirtilmedi)'} |", "",
          "## Yapay zekâ beyanı", "",
          f"Bu film yapay zekâ modelleriyle üretilmiştir. Kullanılan video motorları: {', '.join(meta['motorlar'])}. "
          f"Diğer modeller: {', '.join(modeller) or '(rights.json other_models)'}. Müzik: ACE-Step ile, bu film için bestelenmiştir. "
          "Gerçek kişi benzerliği kullanılmamıştır.", "",
          "## Künye", (film / "08_teslim" / "kunye.txt").read_text(encoding="utf-8") if (film / "08_teslim" / "kunye.txt").exists()
          else "[YAZILACAK: 08_teslim/kunye.txt]", "",
          "## Görseller", *[f"- `stills/{x}`" for x in stills], *[f"- `{p.name}`" for p in sorted(kl.glob('*_afis_*.png'))], "",
          "## Festival / yayın kontrol listesi", "",
          "- [ ] Gösterim kopyası (ProRes veya H.264 yüksek bit hızı, `bitir export --preset prores_master`)",
          "- [ ] Şifreli screener bağlantısı",
          "- [ ] İngilizce altyazı (`dublaj srt --dil en`) ve diyalog listesi",
          "- [ ] Afiş 2x3 ve yatay ana görsel, en az 3 still (300 dpi eşdeğeri)",
          "- [ ] Müzik cue listesi ve lisans raporu (`08_teslim/LICENSE_REPORT.md`)",
          "- [ ] Festivalin AI içerik kuralını okudum; beyan metni başvuruda var",
          "- [ ] MiniMax H3 kullanıldıysa: festival ülkesi lisans bölgesi içinde (AB/UK/KR/US değil)",
          ]
    (kl / "basin_kiti.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"basin kiti: {kl} ({len(stills)} still). Siradaki: [YAZILACAK] bolumlerini doldur.")
    if set(meta["bolge"]) & _ortak.H3_YASAKLI_BOLGE and "h3" in meta["motorlar"]:
        print("UYARI: H3 ciktisi ve lisans disi bolge birlikte: bu bolgelerde festival gosterimi yapilamaz.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("afis"); p.add_argument("film"); p.add_argument("--baslik", required=True); p.add_argument("--slogan")
    p.add_argument("--gorsel"); p.add_argument("--plan"); p.add_argument("--uret"); p.add_argument("--kunye")
    p.add_argument("--tarih"); p.add_argument("--format", default="2x3,16x9,1x1,9x16")
    p.add_argument("--baslik-yeri", choices=["alt", "ust"], default="alt"); p.add_argument("--ai-ibaresi", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("basin"); p.add_argument("film"); p.add_argument("--still", type=int, default=8)
    a = ap.parse_args()
    {"afis": k_afis, "basin": k_basin}[a.komut](a)


if __name__ == "__main__":
    main()
