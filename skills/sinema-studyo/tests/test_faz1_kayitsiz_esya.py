"""Faz 1.5f (Gece Limani): brief ve sureklilikte olmayan esyalar (cadir, tente, tabela, pano, eldeki esya) keyframe'e
siziyordu. Keyframe istemine (FLUX) ve H3 Avoid'ine kayit disi esya yasagi eklenir; kayitli nesneler haric tutulur."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kayitsiz_esya as ke  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
import gorsel  # noqa: E402

BOS = {"locations": {"liman": {"description": "empty snowy fishing harbour"}},
       "objects": {"tekne": {"description": "small fishing boat with a single lamp"}}}


def test_kayit_yoksa_tum_yasaklar_gelir():
    assert ke.yasak_maddeleri(BOS) == ["no props in hands unless listed", "no tents", "no canopies", "no signs",
                                       "no boards"]


def test_kayitli_nesne_ve_mekan_tarifi_yasaktan_cikar():
    cont = {"locations": {"pazar": {"description": "market square under canvas canopies"}},
            "objects": {"tabela": {"description": "wooden harbour sign"}}}
    maddeler = ke.yasak_maddeleri(cont)
    assert "no signs" not in maddeler and "no canopies" not in maddeler
    assert "no tents" in maddeler and "no props in hands unless listed" in maddeler


def test_kayit_kimligi_de_sayilir():
    assert "no tents" not in ke.yasak_maddeleri({"objects": {"tent": {"description": "old canvas shelter"}}})


def test_yasak_cumlesi():
    assert ke.yasak_cumlesi(BOS) == "No props in hands unless listed; no tents, no canopies, no signs, no boards"
    assert ke.yasak_cumlesi(None).startswith("No props in hands")


def test_h3_avoid_yasaklari_ekler(tmp_path):
    shot = {"id": "a", "location": "liman", "props": ["tekne"]}
    girdi = pz.girdi_kur(tmp_path, shot, cont=BOS, sl={"shots": [shot]})
    metin = pz._avoid("no modern boats", girdi)
    assert "no tents" in metin and "no props in hands unless listed" in metin and "no watermark" in metin
    assert "kayitsiz_esya" not in girdi            # girdi imzasi degismez, var olan zengin kayitlar bayat olmaz


def test_h3_avoid_plandaki_kayitli_nesneyi_yasaklamaz():
    girdi = {"kacinilacaklar": [], "kimlikler": {"location": None,
                                                 "objects": [{"id": "tabela", "tarif": "wooden harbour sign"}]}}
    metin = pz._avoid("no modern boats", girdi)
    assert "no signs" not in metin and "no tents" in metin


def test_h3_avoid_eski_girdiyle_calisir():
    assert pz._avoid("no modern boats", {"kacinilacaklar": []}).startswith("no modern boats")


def test_keyframe_istemi_yasagi_tasir(tmp_path, monkeypatch):
    from yardimci import _film
    film = _film(tmp_path, shots=["sc01_sh01"])
    plan = {"id": "sc01_sh01", "size": "Wide shot", "start_state": "an empty quay under falling snow"}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    istemler = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **k: istemler.append(prompt))
    a = gorsel.argparse.Namespace(film=str(film), shot="sc01_sh01", aday=1, seed=7, mod="foto", dry_run=True,
                                  hangi="baslangic")
    gorsel.k_kare(a)
    assert istemler and all("No props in hands unless listed" in p and "no tents" in p for p in istemler)
