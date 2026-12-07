#!/usr/bin/env python3
"""sinema-studyo kuyruk: GPU islerini gece sirayla calistirir, sabaha rapor birakir.

  kuyruk.py ekle [--tahmin 30] [--ad "..."] [--bellek-devri] -- <sinema.py komutu ve argumanlari>
        ornek: kuyruk.py ekle --tahmin 45 -- cekim Filmler/kisa --katman kilit --secilenler
  kuyruk.py liste
  kuyruk.py sil --id 3 | kuyruk.py temizle            (temizle: tamamlanan/hatali isleri listeden atar)
  kuyruk.py calistir [--bitis 08:00] [--hata-durdur] [--dry-run]
        isler sirayla; her isten once DUR dosyasi ve bitis saati kontrol edilir (tahmini bitise sigmayan is atlanir).
        macOS'ta uyku 'caffeinate -i' ile engellenir; bitince bildirim gonderilir.
  kuyruk.py rapor                                      son sabah raporu

Kuyruk: ~/.config/sinema-studyo/kuyruk.json, loglar: ~/.config/sinema-studyo/kuyruk_log/
Durdurmak icin: touch ~/.config/sinema-studyo/DUR (calisan is biter, sonraki baslamaz).
Kural: kuyruga yalniz kullanicinin onayladigi GPU isleri eklenir (SKILL.md, calisma kurali 1).
"""
import argparse
import datetime
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bulut_kip  # noqa: E402
import _ortak  # noqa: E402
import _surec_agaci  # noqa: E402
from _ortak import hata  # noqa: E402

KL = Path(os.environ.get("SINEMA_KUYRUK") or (Path.home() / ".config" / "sinema-studyo"))
Q = KL / "kuyruk.json"
LOG = KL / "kuyruk_log"
DUR = KL / "DUR"


def oku():
    return _ortak.json_oku(Q, {"isler": []})


def yaz(q):
    _ortak.json_yaz(Q, q)


def k_ekle(a):
    if not a.komut:
        hata("komut yok: kuyruk.py ekle --tahmin 30 -- <sinema komutu>")
    kom = a.komut[1:] if a.komut[0] == "--" else a.komut
    if _bulut_kip.yerel_kuyruk_komutu(kom):
        _bulut_kip.yerel_yol_engelle(f"yerel iş ({kom[0]}) kuyruğu")  # zorunlu kipte yerel is kuyruga hic girmez
    if getattr(a, "bellek_devri", False):
        if not kom or kom[0] != "cekim":
            hata("--bellek-devri yalniz cekim islerinde gecerli (kuyruk.py ekle --bellek-devri -- cekim <film> ...)")
        kom = kom if "--bellek-devri" in kom else [*kom, "--bellek-devri"]
    q = oku()
    nid = max([i["id"] for i in q["isler"]] or [0]) + 1
    q["isler"].append({"id": nid, "ad": a.ad or " ".join(kom[:3]), "komut": kom, "tahmin_dk": a.tahmin,
                       "durum": "bekliyor", "eklenme": datetime.datetime.now().isoformat(timespec="seconds")})
    yaz(q)
    print(f"#{nid} eklendi: sinema.py {' '.join(kom)} (~{a.tahmin} dk)")


def k_liste(a):
    q = oku()
    top = sum(i["tahmin_dk"] for i in q["isler"] if i["durum"] == "bekliyor")
    for i in q["isler"]:
        sure = f"{i.get('sure_dk', '-')}" if i.get("sure_dk") is not None else "-"
        print(f"#{i['id']:<3} {i['durum']:9} tahmin {i['tahmin_dk']:>4} dk  gercek {sure:>5} dk  {i['ad']}")
    print(f"\nBekleyen toplam: ~{top} dk ({top / 60:.1f} saat) [tahmin]")


def k_sil(a):
    q = oku()
    q["isler"] = [i for i in q["isler"] if i["id"] != a.id]
    yaz(q)
    print(f"#{a.id} silindi")


def k_temizle(a):
    q = oku()
    q["isler"] = [i for i in q["isler"] if i["durum"] in ("bekliyor", "calisiyor")]
    yaz(q)
    print("tamamlanan ve hatali isler temizlendi")


def bitis_zamani(s):
    if not s:
        return None
    h, m = (int(x) for x in s.split(":"))
    simdi = datetime.datetime.now()
    b = simdi.replace(hour=h, minute=m, second=0, microsecond=0)
    return b if b > simdi else b + datetime.timedelta(days=1)


def bildir(baslik, metin):
    if shutil.which("osascript"):
        subprocess.run(["osascript", "-e", f'display notification "{metin}" with title "{baslik}"'], capture_output=True)


def _is_guncelle(is_id, **alanlar):
    """Kuyruk calisirken baska yerden eklenen isleri ezmeden yalniz ilgili is kaydini gunceller."""
    def _degistir(eski):
        isler = list((eski or {}).get("isler") or [])
        for idx, item in enumerate(isler):
            if item.get("id") == is_id:
                isler[idx] = {**item, **alanlar}
                break
        return {**(eski or {}), "isler": isler}
    return _ortak.json_guncelle(Q, _degistir, {"isler": []})


def k_calistir(a):
    q = oku()
    bekleyen = [i for i in q["isler"] if i["durum"] == "bekliyor"]
    if not bekleyen:
        print("kuyruk bos")
        return
    if any(_bulut_kip.yerel_kuyruk_komutu(i.get("komut")) for i in bekleyen):
        _bulut_kip.yerel_yol_engelle("yerel iş kuyruğu")  # dry-run dahil: durum/log/DUR degismeden once
    bitis = bitis_zamani(a.bitis)
    LOG.mkdir(parents=True, exist_ok=True)
    kafein = ["caffeinate", "-i"] if shutil.which("caffeinate") else []
    basla = datetime.datetime.now()
    aktif = {"proc": None, "is": None, "iptal": False}

    def _sigterm(_sig, _frame):
        aktif["iptal"] = True
        p = aktif.get("proc")
        if p is not None and p.poll() is None:
            _surec_agaci.agaci_durdur(p.pid, bekle_sn=2.0)

    eski_term = signal.signal(signal.SIGTERM, _sigterm)
    try:
        for is_ in bekleyen:
            if aktif["iptal"] or DUR.exists():
                print("DUR dosyasi veya iptal sinyali alindi, kuyruk durdu.")
                break
            if _bulut_kip.yerel_kuyruk_komutu(is_.get("komut")):  # kip calisirken degismis olabilir: durum/log yazmadan once
                _bulut_kip.yerel_yol_engelle(f"yerel iş ({is_['komut'][0]}) kuyruğu")
            if bitis and datetime.datetime.now() + datetime.timedelta(minutes=is_["tahmin_dk"]) > bitis:
                if a.dry_run:  # onizleme kuyruk kaydini degistirmez: yalniz cikti
                    print(f"#{is_['id']} atlanacak (bitis saatine ({a.bitis}) sigmiyor)")
                    continue
                is_["durum"] = "atlandi"
                is_["not"] = f"bitis saatine ({a.bitis}) sigmiyor"
                _is_guncelle(is_["id"], durum="atlandi", **{"not": is_["not"]})
                print(f"#{is_['id']} atlandi (bitise sigmiyor)")
                continue
            is_komut = list(is_["komut"])
            if a.hata_durdur and is_komut and is_komut[0] == "cekim" and "--hata-durdur" not in is_komut:
                is_komut.append("--hata-durdur")
            cmd = kafein + [sys.executable, str(_ortak.SCRIPTS / "sinema.py"), *is_komut]
            print(f"#{is_['id']} basliyor: {' '.join(is_['komut'])}")
            if a.dry_run:
                print("   $ " + " ".join(cmd))
                continue
            if _bulut_kip.yerel_kuyruk_komutu(is_komut):  # en son an: durum/log acilmadan hemen once yeniden
                _bulut_kip.yerel_yol_engelle(f"yerel iş ({is_komut[0]}) kuyruğu")
            bas_zaman = datetime.datetime.now().isoformat(timespec="seconds")
            is_.update(durum="calisiyor", baslangic=bas_zaman)
            _is_guncelle(is_["id"], durum="calisiyor", baslangic=bas_zaman)
            log = LOG / f"{is_['id']:03d}.log"
            t0 = time.time()
            with open(log, "a", encoding="utf-8") as f:  # eklemeli: ayni numarayi alan yeni isin eski logu asla ezilmez
                f.write(f"\n===== calisma {bas_zaman} =====\n")
                f.flush()
                proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
                aktif["proc"], aktif["is"] = proc, is_
                rc = proc.wait()
            aktif["proc"], aktif["is"] = None, None
            if aktif["iptal"]:
                yeni = {
                    "durum": "iptal",
                    "kod": rc,
                    "sure_dk": round((time.time() - t0) / 60, 1),
                    "bitis": datetime.datetime.now().isoformat(timespec="seconds"),
                    "log": str(log),
                    "not": "İptal edildi",
                }
                is_.update(yeni)
                _is_guncelle(is_["id"], **yeni)
                print(f"   iptal ({is_['sure_dk']} dk)")
                break
            yeni = {
                "durum": "tamam" if rc == 0 else "hata",
                "kod": rc,
                "sure_dk": round((time.time() - t0) / 60, 1),
                "bitis": datetime.datetime.now().isoformat(timespec="seconds"),
                "log": str(log),
            }
            is_.update(yeni)
            _is_guncelle(is_["id"], **yeni)
            print(f"   {is_['durum']} ({is_['sure_dk']} dk)")
            if rc != 0 and a.hata_durdur:
                break
    finally:
        signal.signal(signal.SIGTERM, eski_term)
    if aktif["iptal"]:
        sys.exit(143)
    if a.dry_run:
        return
    q_son = oku()
    rapor = rapor_yaz(q_son, basla)
    tamam = sum(1 for i in q_son["isler"] if i["durum"] == "tamam")
    bildir("Sinema Stüdyo kuyruğu bitti", f"{tamam} iş tamam. Rapor: {rapor.name}")
    print(f"\nrapor: {rapor}")


def rapor_yaz(q, basla):
    sat = [f"# Sabah raporu ({datetime.date.today().isoformat()})", "",
           f"Kuyruk {basla:%H:%M}'de basladi, {datetime.datetime.now():%H:%M}'de bitti.", "",
           "| # | Is | Durum | Tahmin dk | Gercek dk | Not |", "|---|---|---|---|---|---|"]
    for i in q["isler"]:
        if i["durum"] == "bekliyor":
            continue
        son = ""
        if i["durum"] == "hata" and i.get("log") and Path(i["log"]).exists():
            son = Path(i["log"]).read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1:][0][:120] if Path(i["log"]).stat().st_size else ""
        sat.append(f"| {i['id']} | `{' '.join(i['komut'])[:70]}` | {i['durum']} | {i['tahmin_dk']} | {i.get('sure_dk', '-')} | {i.get('not', son)} |")
    sapma = [(i["sure_dk"] / i["tahmin_dk"]) for i in q["isler"] if i.get("sure_dk") and i["tahmin_dk"]]
    if sapma:
        sat += ["", f"Gercek/tahmin orani ortalamasi: {sum(sapma) / len(sapma):.2f} (SKILL.md GPU butcesi tablosunu buna gore guncelle) [olculdu]"]
    sat += ["", "Siradaki: hatali islerin logunu oku, uretilen take/cue'larin paftalarini ve qc.md'lerini yonetmene goster."]
    p = KL / f"sabah-raporu-{datetime.date.today():%Y%m%d}.md"
    p.write_text("\n".join(sat) + "\n", encoding="utf-8")
    return p


def k_rapor(a):
    r = sorted(KL.glob("sabah-raporu-*.md"))
    if not r:
        print("rapor yok")
        return
    print(r[-1].read_text(encoding="utf-8"))


def main_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="alt", required=True)
    p = alt.add_parser("ekle"); p.add_argument("--tahmin", type=float, default=10); p.add_argument("--ad")
    p.add_argument("--bellek-devri", action="store_true",
                   help="cekim oncesi MLX modellerini bosalt, bitince geri yukle (cekim --bellek-devri)")
    p.add_argument("komut", nargs=argparse.REMAINDER)
    alt.add_parser("liste")
    p = alt.add_parser("sil"); p.add_argument("--id", type=int, required=True)
    alt.add_parser("temizle")
    p = alt.add_parser("calistir"); p.add_argument("--bitis"); p.add_argument("--hata-durdur", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    alt.add_parser("rapor")
    a = ap.parse_args(argv)
    {"ekle": k_ekle, "liste": k_liste, "sil": k_sil, "temizle": k_temizle, "calistir": k_calistir, "rapor": k_rapor}[a.alt](a)



def main():
    main_args()


if __name__ == "__main__":
    main()
