#!/usr/bin/env python3
"""Sinema Studyo tek giris noktasi. Tum departmanlar tek komutla:

  python3 <skill>/scripts/sinema.py <komut> [argumanlar]

  doctor      kurulum ve bagimlilik kontrolu            (doctor.py)
  baslat      yeni film klasoru                         (film_baslat.py)
  durum       STATE.md'yi dosyalardan gunceller         (durum.py)
  durum-ekle  varlik durumu (asset_states) ekle/guncelle (_asset_state.py)
  onay        yonetmen onayi ve keyframe goz denetimi kaydi (onay.py)
  oto         3 durakli otonom pilot ve adim-adim rehber (oto.py)
  pilot       karar kuyrugu durum makinesi              (pilot.py)
  niyet       plan niyet karti: yonetmen cumlesi -> kart -> plan alanlari (niyet.py)
  ayar        model secimi: kurulu modelleri listele, rol bazinda sec (ayar.py)
  dna         Look DNA goruntule, kilitle, isik testi   (_look_dna.py)
  kamera      kamera hareketi katalogu: 92 hareket, istem, tuzak, H3 uyumu (kamera.py)
  hikaye      anlatim -> sinopsis (-> senaryo) zinciri, her halka onayli ve bagli (hikaye.py)
  sureklilik  mevcut kimlik tariflerini duzelt ve onizle (sureklilik.py)
  storyboard  storyboard tahtasi ve animatic            (storyboard.py)
  gorsel      karakter karti, mekan plakasi, referanstan keyframe, bolgesel duzeltme, detay, ekran bindirme (gorsel.py)
  medya       FLUX keyframe, ACE-Step, Stable Audio     (mlx_medya.py)
  prompt      H3 prompt zenginlestirme (yerel dil modeli) (prompt.py)
  cekim       MiniMax H3 cekim kuyrugu                  (cekim_kuyrugu.py)
  kod         HTML Canvas 2D (cinecode) motion graphic  (kod.py)
  motor       engines/*.json profilli diger motorlar    (motor.py)
  kare        kontakt sayfasi, son kare, dikis          (frames.py)
  kurgu       edit.json -> rough MP4 + FCPXML/EDL + 4K  (kurgu_cikar.py)
  dinamik     hareket olcumu, an havuzu, fragman, vurusa ritim kurgusu (dinamik.py)
  besteci     film muzigi: cue, tempo, tema, ACE-Step   (besteci.py)
  ses         TTS (Chatterbox/Kokoro/Google), VO tedavi, dudak senkronu (ses.py)
  vurus       BPM, olcu, vurusa kesme                   (beats.py)
  miks        mix.json, stem, LUFS, ducking             (mix.py)
  renk        .cube LUT, skoplar, plan esleme           (color.py)
  bitir       upscale, jenerik, AI etiketi, export, QC  (finish.py)
  lisans      LICENSE_REPORT.md                         (lisans_raporu.py)
  dublaj      cok dilli surum, altyazi, dudak esleme    (dublaj.py)
  sosyal      9:16 / 4:5 / 1:1 akilli cerceve, kisa kesim, guvenli alan (sosyal.py)
  afis        afis / ana gorsel, basin kiti             (afis.py)
  inceleme    zaman kodlu notlar -> departman is listesi (inceleme.py)
  kuyruk      gece GPU kuyrugu, sabah raporu            (kuyruk.py)
  bulut       7/7 bulut video/3D/ses API koprusu        (bulut_motor.py)
  unity       Unity 3B batchmode cekim & GLB koprusu    (unity_kopru.py)
  blender     Blender headless cekim koprusu (LOOK=0)   (blender_kopru.py)
  kurtarma    minimal-diff tekrar ve kurtarma planlari  (_kurtarma.py)
  pickup      kaba kurgu -> pickup kuyrugu              (_pickup.py)
  kapilar     4 uretim kapisi raporu (script/look/prod/edit) (_uretim_kapilari.py)
  arsiv       yeniden uretilebilir proje arsivi         (arsiv.py)
  teslim      teslim paketi: kopya + manifest (sha256), lisans kapisi (teslim.py)

Ornek: sinema.py besteci tempo Filmler/kisa-film --cue 1M1
"""
import os
import runpy
import sys

KOMUT = {
    "doctor": "doctor.py", "baslat": "film_baslat.py", "durum": "durum.py", "storyboard": "storyboard.py",
    "medya": "mlx_medya.py", "cekim": "cekim_kuyrugu.py", "kod": "kod.py", "motor": "motor.py", "kare": "frames.py",
    "kurgu": "kurgu_cikar.py", "besteci": "besteci.py", "ses": "ses.py", "vurus": "beats.py", "miks": "mix.py",
    "renk": "color.py", "bitir": "finish.py", "lisans": "lisans_raporu.py", "dublaj": "dublaj.py",
    "sosyal": "sosyal.py", "afis": "afis.py", "inceleme": "inceleme.py", "kuyruk": "kuyruk.py", "arsiv": "arsiv.py",
    "gorsel": "gorsel.py", "dinamik": "dinamik.py", "onay": "onay.py", "oto": "oto.py", "pilot": "pilot.py",
    "niyet": "niyet.py", "hikaye": "hikaye.py", "sureklilik": "sureklilik.py", "ayar": "ayar.py", "dna": "_look_dna.py", "kamera": "kamera.py",
    "bulut": "bulut_motor.py", "unity": "unity_kopru.py", "blender": "blender_kopru.py",
    "kurtarma": "_kurtarma.py", "pickup": "_pickup.py", "kapilar": "_uretim_kapilari.py", "durum-ekle": "_asset_state.py",
    "goc": "_goc.py", "sosyal-merkez": "_sosyal_merkez.py", "prompt": "prompt.py", "teslim": "teslim.py",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "yardim"):
        print(__doc__)
        return
    k = sys.argv[1]
    if k in ("--version", "surum"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _ortak
        print(f"sinema-studyo {_ortak.SURUM}")
        return
    if k not in KOMUT:
        print(f"bilinmeyen komut: {k}\n{__doc__}", file=sys.stderr)
        sys.exit(1)
    hedef = os.path.join(os.path.dirname(os.path.abspath(__file__)), KOMUT[k])
    sys.argv = [hedef] + sys.argv[2:]
    sys.path.insert(0, os.path.dirname(hedef))
    runpy.run_path(hedef, run_name="__main__")


if __name__ == "__main__":
    main()
