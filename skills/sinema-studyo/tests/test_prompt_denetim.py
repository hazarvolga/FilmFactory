"""Zengin prompt oz-denetimi (_prompt_denetim) ve CAPP referanslarindan beslenen istem kurallari."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_denetim as pd  # noqa: E402

IYI = {
    "kadraj": "Close-up pushing slowly into an extreme close-up, straight-on eye-level framing, 85mm anamorphic lens, f/2.0.",
    "subject_action": "Only a pair of sharp human eyes is visible in the dark slit. The eyes hold a knowing stare into the lens.",
    "environment": "Rough oak crate planks and tarred sailcloth form a narrow dark slit while dust motes drift slowly.",
    "camera_motion": "Slow steady push-in toward the slit, one continuous take, zero shake.",
    "end_state": "The eyes fill the gap and narrow slightly while the camera holds still at the slit.",
    "lighting_atmosphere": "A faint warm 2000K lantern sliver grazes the wood edges and leaves the gap in deep black.",
    "image_quality": "Photorealistic live-action footage with crisp tactile textures and deep clean blacks.",
    "avoid": "no glowing eyes, no monster face, no modern boxes",
}


def _kurallar(hatalar):
    return {h["kural"] for h in hatalar}


def test_iyi_metin_denetimden_gecer():
    assert pd.oz_denetim(IYI) == []


def test_bos_bolum_duser():
    assert "bos_bolum" in _kurallar(pd.oz_denetim({**IYI, "environment": "  "}))


def test_birden_fazla_eylem_duser():
    coklu = "He walks across the room, then opens the drawer, then finally runs outside."
    assert "tek_eylem" in _kurallar(pd.oz_denetim({**IYI, "subject_action": coklu}))


def test_celisen_kamera_duser():
    assert "kamera_celiski" in _kurallar(pd.oz_denetim({**IYI, "camera_motion": "Static locked-off camera with a slow push-in."}))
    uc = "Push-in, then pan left, tilt up and crane over the hold."
    assert "kamera_celiski" in _kurallar(pd.oz_denetim({**IYI, "camera_motion": uc}))
    assert pd.oz_denetim({**IYI, "camera_motion": "Slow push-in, no pan, no tilt, zero shake."}) == []


def test_bitis_durumu_zorunlu():
    assert "bitis_durumu" in _kurallar(pd.oz_denetim({**IYI, "end_state": "Holds."}))


def test_anahtar_kelime_corbasi_duser():
    corba = "cinematic, epic, 8k, moody, dark, gritty, detailed, sharp, dramatic"
    assert "kelime_corbasi" in _kurallar(pd.oz_denetim({**IYI, "lighting_atmosphere": corba}))
    assert pd.oz_denetim({**IYI, "avoid": "no text, no logo, no blur, no cgi, no gore, no smoke, no fog"}) == []


def test_geri_bildirim_ingilizce_ve_triage_iceriyor():
    hatalar = pd.oz_denetim({**IYI, "camera_motion": "Static camera with a push-in."})
    metin = pd.geri_bildirim(hatalar)
    assert "Self-check failed" in metin and "Camera failure" in metin


def test_istem_kurallari_capp_referanslarindan_gelir():
    k = pd.capp_kurallari()
    assert "One-action rule" in k and "dominant physical change" in k
    assert "Prompt architecture" in k and "keyword soup" in k
    assert "Start and end states" in k and "Continuity lock paragraph" in k and "AI Video Prompt Card" in k


# ---------------------------------------------------------------- gercek model yanlis pozitifleri (Modal Qwen denemesi)

def test_baslangic_durumunu_eyleme_baglayan_tek_then_serbest():
    for tek in ("The eyes rest half-closed in the dark slit, then they open and lock onto the lens with a knowing stare.",
                "The watcher is still, then his eyes narrow slowly."):
        assert pd.oz_denetim({**IYI, "subject_action": tek}) == [], tek


def test_iki_siralama_baglaci_ya_da_iki_then_duser():
    for coklu in ("He stands still, then turns to the door, then runs outside.",
                  "The eyes open, then lock onto the lens and finally narrow.",
                  "The figure waits. Then he turns. After that he leaves."):
        assert "tek_eylem" in _kurallar(pd.oz_denetim({**IYI, "subject_action": coklu})), coklu


def test_ozne_hareketi_ve_gemi_terimleri_kamera_ailesi_sayilmaz():
    for kamera in ("Slow push-in while the hidden figure stays static in the slit.",
                   "Slow push-in; the ship's boom creaks overhead and the crane rope sways.",
                   "Slow push-in as the watcher pulls back slightly and tilts his head into shadow.",
                   "Rock-steady push-in on a smooth glide toward the slit, zero shake.",
                   "A slow push-in toward the static crate wall.",
                   "The watcher is still, the camera creeps closer."):
        assert pd.oz_denetim({**IYI, "camera_motion": kamera}) == [], kamera
    assert "kamera_celiski" in _kurallar(pd.oz_denetim({**IYI, "camera_motion": "Static camera with a slow push-in."}))
    assert "kamera_celiski" in _kurallar(pd.oz_denetim({**IYI, "camera_motion": "Locked-off camera, then a crane up."}))


def test_sifat_dizisi_kelime_corbasi_sayilmaz():
    sifat = ("Only a pair of sharp, deep-set, unnervingly intense human eyes, the faint bridge of a weathered nose, "
             "and subtle dark creases around the eyelids are barely discernible, still, quiet, watchful.")
    assert pd.oz_denetim({**IYI, "subject_action": sifat}) == []


def test_hazarin_gemini_promptu_oz_denetimden_gecer():
    """Olcut: Hazar'in Gemini ile yazdigi AMAT promptu iyi kabul edilir. Bitis durumu Gemini'de kamera bolumunun
    icindedir; ayri alan olmadigi icin oradaki 'narrowing' cumlesi end_state olarak alinir."""
    import re
    import _prompt_zengin as pz
    metin = (Path(__file__).resolve().parent / "fixtures" / "gemini_amat_prompt.md").read_text(encoding="utf-8")
    b = pz.bolumlere_ayir(metin)
    assert {"kadraj", "subject_action", "environment", "lighting_atmosphere", "camera_motion", "image_quality",
            "avoid"} <= set(b)
    b["end_state"] = next(c for c in re.split(r"(?<=\.)\s+", b["camera_motion"]) if "narrowing" in c)
    assert pd.oz_denetim(b) == []
