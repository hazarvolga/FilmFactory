"""Kunye tek kaynak: 08_teslim/kunye.json. kunye.txt (afis kunye blogu) ondan turetilir; AI etiketi satiri silinemez."""
import json

import pytest

import _kunye


def _veri(**ek):
    return {"baslik": "Gece Limani",
            "roller": [{"rol": "Yazan ve Yöneten", "isimler": ["Ada Kaya"]}, {"rol": "Kurgu", "isimler": ["Can Er", "Su Ak"]}],
            "ai_araclari": [{"arac": "ACE-Step 1.5", "kullanim": "film müziği"}], **ek}


def test_dogrula_temizler_ve_ai_etiketini_ekler():
    v = _kunye.dogrula(_veri(roller=[{"rol": "  Kurgu ", "isimler": [" Can Er ", ""]}]))
    assert v["roller"] == [{"rol": "Kurgu", "isimler": ["Can Er"]}]
    assert v["ai_etiketi"] == _kunye.AI_ETIKETI


@pytest.mark.parametrize("bozuk,parca", [
    ({"roller": "x"}, "roller"),
    ({"roller": [{"rol": "", "isimler": ["A"]}]}, "rol"),
    ({"roller": [{"rol": "Kurgu", "isimler": "A"}]}, "isimler"),
    ({"ai_araclari": [{"arac": "", "kullanim": "x"}]}, "arac"),
    ({"ai_etiketi": "Yapay zekâ yok"}, "AI etiketi"),
    ({"baslik": "x" * 201}, "baslik"),
])
def test_dogrula_hatalari(bozuk, parca):
    with pytest.raises(ValueError, match=parca):
        _kunye.dogrula(_veri(**bozuk))


def test_ai_etiketi_ayniysa_kabul():
    assert _kunye.dogrula(_veri(ai_etiketi=_kunye.AI_ETIKETI))["ai_etiketi"] == _kunye.AI_ETIKETI


def test_yaz_json_ve_turetilmis_txt(tmp_path):
    _kunye.yaz(tmp_path, _veri())
    kayit = json.loads((tmp_path / "08_teslim" / "kunye.json").read_text(encoding="utf-8"))
    assert kayit["ai_etiketi"] == _kunye.AI_ETIKETI and kayit["baslik"] == "Gece Limani"
    txt = (tmp_path / "08_teslim" / "kunye.txt").read_text(encoding="utf-8")
    assert txt.splitlines() == ["Gece Limani", "YAZAN VE YÖNETEN Ada Kaya", "KURGU Can Er, Su Ak"]


def test_jenerik_metni_ai_satiri_sonda():
    metin = _kunye.jenerik_metni(_kunye.dogrula(_veri()))
    satirlar = metin.splitlines()
    assert satirlar[0] == "GECE LİMANİ"  # Turkce buyuk harf: i -> İ
    assert "KURGU" in satirlar and "Can Er" in satirlar and "Su Ak" in satirlar
    assert "YAPAY ZEKÂ ARAÇLARI" in satirlar and "ACE-Step 1.5: film müziği" in satirlar
    assert satirlar[-1] == _kunye.AI_ETIKETI


def test_oku_json_yoksa_eski_kunye_txt_den_gocer(tmp_path):
    (tmp_path / "08_teslim").mkdir()
    (tmp_path / "08_teslim" / "kunye.txt").write_text(
        "{{BASLIK}}\nYAZAN VE YÖNETEN [İSİM]\nGÖRÜNTÜ YÖNETMENİ Ali Veli\nMÜZİK [İSİM] (ACE-Step ile bestelenmiştir)\n", encoding="utf-8")
    v = _kunye.oku(tmp_path)
    assert v["baslik"] == ""
    assert v["roller"][0] == {"rol": "YAZAN VE YÖNETEN", "isimler": []}
    assert v["roller"][1] == {"rol": "GÖRÜNTÜ YÖNETMENİ", "isimler": ["Ali Veli"]}
    assert v["roller"][2]["rol"] == "MÜZİK"
    assert v["ai_etiketi"] == _kunye.AI_ETIKETI and v["kaynak"] == "kunye.txt"


def test_oku_hic_kayit_yoksa_bos_iskelet(tmp_path):
    v = _kunye.oku(tmp_path)
    assert v["roller"] == [] and v["ai_araclari"] == [] and v["ai_etiketi"] == _kunye.AI_ETIKETI and v["kaynak"] is None


def test_bitir_credits_film_ile_kunyeden_metin(tmp_path):
    import types

    import finish
    _kunye.yaz(tmp_path, _veri())
    metin = finish.credits_metni(types.SimpleNamespace(film=str(tmp_path), file=None))
    assert metin.splitlines()[-1] == _kunye.AI_ETIKETI and "Ada Kaya" in metin


def test_bitir_credits_kunye_yoksa_ya_da_kaynaksiz_durur(tmp_path):
    import types

    import finish
    with pytest.raises(SystemExit):
        finish.credits_metni(types.SimpleNamespace(film=str(tmp_path), file=None))
    with pytest.raises(SystemExit):
        finish.credits_metni(types.SimpleNamespace(film=None, file=None))


def test_eksik_isim_listesi(tmp_path):
    v = _kunye.dogrula(_veri(roller=[{"rol": "Kurgu", "isimler": []}]))
    assert _kunye.eksikler(v) == ["Kurgu"]



def _bozuk_yaz(film, metin):
    (film / "08_teslim").mkdir(parents=True, exist_ok=True)
    (film / "08_teslim" / "kunye.json").write_text(metin, encoding="utf-8")


@pytest.mark.parametrize("metin,parca", [
    ("{bozuk", "okunamadi"),
    (json.dumps({"roller": [], "ai_etiketi": "baska etiket"}), "AI etiketi"),
    (json.dumps(["liste"]), "nesne"),
])
def test_oku_bozuk_ya_da_etiketi_degismis_dosyada_turkce_hata(tmp_path, metin, parca):
    _bozuk_yaz(tmp_path, metin)
    with pytest.raises(_kunye.KunyeBozuk) as e:
        _kunye.oku(tmp_path)
    assert parca in str(e.value) and "kunye.json" in str(e.value)


def test_bitir_credits_bozuk_kunyede_anlasilir_hata_sifirdan_farkli(tmp_path):
    import types

    import finish
    _bozuk_yaz(tmp_path, "{bozuk")
    with pytest.raises(SystemExit) as e:
        finish.credits_metni(types.SimpleNamespace(film=str(tmp_path), file=None))
    assert e.value.code not in (0, None) and "kunye.json" in str(e.value.code)
