"""Botun depoya yazdığı karne kayıtları (pages/karne_kaydi.py)."""
import csv
import importlib.util
from datetime import date, timedelta
from pathlib import Path

import pytest

YOL = Path(__file__).resolve().parents[2] / "pages" / "karne_kaydi.py"
tanim = importlib.util.spec_from_file_location("karne_kaydi", YOL)
karne = importlib.util.module_from_spec(tanim)
tanim.loader.exec_module(karne)

TATILLER = {"2027-01-01"}


def seri(son, artis):
    """25 Aralık 2026'da 100 olan, her işlem gününde `artis` kadar büyüyen fiyat serisi."""
    gun, gunler = date(2026, 12, 25), []
    while gun.isoformat() <= son:
        if gun.weekday() < 5 and gun.isoformat() not in TATILLER:
            gunler.append(gun.isoformat())
        gun += timedelta(days=1)
    degerler = [100 + artis * i for i in range(len(gunler))]
    return {"gun": gunler, "kapanis": degerler, "duzeltilmis": degerler, "zaman": f"{son}T18:09+03:00"}


def veri(son="2026-12-31", saat="18:47", tahmin_gunu="2026-12-26", baslangic="2026-12-25", hedef="2027-01-04", haftalar=()):
    hisse = lambda k, t, w: {"k": k, "ad": k.title(), "tahmin": t, "olasilik": None if t is None else .6, "agirlik": w}  # noqa: E731
    eski = {"gun": "2026-10-25", "portfoy": -.0473, "endeks": -.0328, "dogru": 7, "n": 30, "pay": {"AAA": 1.0}}
    return {"uretildi": f"{son}T{saat}+03:00", "fiyat_zamani": f"{son}T18:09+03:00" if saat > "18:09" else f"{son}T{saat}+03:00",
            "hafta": {"tahmin_gunu": tahmin_gunu, "baslangic": baslangic, "hedef": hedef, "son_fiyat_gunu": son},
            "hisseler": [hisse("AAA", .01, .75), hisse("BBB", .02, .25), hisse("CCC", None, 0.0)],
            "haftalar": [eski, *haftalar], "fiyatlar": {"XU030": seri(son, 1), "AAA": seri(son, 2), "BBB": seri(son, -2)}}


def satirlar(klasor, dosya):
    with (klasor / dosya).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_ilk_kayit_gunleri_ve_yalnizca_yukselenleri_yazar(tmp_path):
    mesaj = karne.kaydet(veri(), tmp_path)
    assert mesaj.startswith("Karne kayıtları başladı: 1 sonuçlanan hafta")
    gunler = satirlar(tmp_path, "gunluk.csv")
    assert [s["tarih"] for s in gunler] == ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"]
    assert (gunler[-1]["portfoy_yuzde"], gunler[-1]["bist30_yuzde"], gunler[-1]["fark_puan"]) == ("4.00", "4.00", "0.00")
    assert [s["hisse"] for s in satirlar(tmp_path, "tahminler.csv")] == ["BBB", "AAA"]
    assert all("CCC" not in d.read_text(encoding="utf-8") for d in tmp_path.iterdir())


def test_yeni_bir_sey_yoksa_dosyalara_dokunulmaz(tmp_path):
    karne.kaydet(veri(), tmp_path)
    once = {d.name: d.read_bytes() for d in tmp_path.iterdir()}
    assert karne.kaydet(veri(saat="22:23"), tmp_path) is None
    assert {d.name: d.read_bytes() for d in tmp_path.iterdir()} == once


def test_borsa_acikken_kayit_yapilmaz(tmp_path):
    assert karne.kaydet(veri(saat="14:13"), tmp_path) is None
    assert list(tmp_path.iterdir()) == []


def test_yazilan_gun_sonradan_degismez_kacan_gun_tamamlanir(tmp_path):
    karne.kaydet(veri(son="2026-12-29"), tmp_path)
    once = satirlar(tmp_path, "gunluk.csv")
    yeni = veri(son="2026-12-31")
    yeni["fiyatlar"]["AAA"] = seri("2026-12-31", 5)                  # geçmiş fiyat sonradan düzeltilirse
    mesaj = karne.kaydet(yeni, tmp_path)
    assert mesaj.startswith("Karne: 31 Aralık kapanışı") and "30 Aralık kapanışı" in mesaj
    assert satirlar(tmp_path, "gunluk.csv")[:2] == once and len(satirlar(tmp_path, "gunluk.csv")) == 4


def test_fiyati_eksik_hisse_varsa_o_gun_beklenir(tmp_path):
    eksik = veri()
    eksik["fiyatlar"]["BBB"] = seri("2026-12-30", -2)
    karne.kaydet(eksik, tmp_path)
    assert satirlar(tmp_path, "gunluk.csv")[-1]["tarih"] == "2026-12-30"
    assert karne.kaydet(veri(), tmp_path).startswith("Karne: 31 Aralık kapanışı")


def test_erken_sonuclanan_hafta_persembede_biter(tmp_path):
    """Enes'in kararı: 25 Aralık haftası 31 Aralık kapanışıyla, 4 günlük sonuçlanır."""
    biten = {"gun": "2026-12-26", "portfoy": .04, "endeks": .04, "dogru": 20, "n": 30, "pay": {"AAA": .75, "BBB": .25}}
    karne.kaydet(veri(son="2027-01-04", haftalar=[biten], tahmin_gunu="2027-01-02", baslangic="2026-12-31", hedef="2027-01-08"), tmp_path)
    gunler = [(s["tahmin_tarihi"], s["tarih"]) for s in satirlar(tmp_path, "gunluk.csv")]
    assert ("2026-12-26", "2027-01-04") not in gunler and ("2027-01-02", "2027-01-04") in gunler
    metin = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert metin.count("31 Aralık 2026 kapanışıyla sonuçlandı") == 1 and "26 Aralık 2026 tahmini, son günü tatile denk geldiği için" in metin


def test_tatilde_ust_uste_binen_iki_hafta_da_kaydedilir(tmp_path, monkeypatch):
    """1 Ocak tatil: eski haftanın sonucu 4 Ocak'ta belli olur, yeni tahmin ise ondan önce yapılır."""
    monkeypatch.setattr(karne.site.tarihler, "EARLY_CLOSE", {})
    karne.kaydet(veri(), tmp_path)
    yeni = dict(tahmin_gunu="2027-01-02", baslangic="2026-12-31", hedef="2027-01-08")
    mesaj = karne.kaydet(veri(**yeni), tmp_path)
    assert mesaj == "Haftalık tahmin: 31 Aralık kapanışından sonra, 2 hissede yükseliş bekleniyor\n"
    assert "ilk kapanışı bekleniyor" in (tmp_path / "README.md").read_text(encoding="utf-8")
    biten = {"gun": "2026-12-26", "portfoy": .05, "endeks": .05, "dogru": 20, "n": 30, "pay": {"AAA": .75, "BBB": .25}}
    mesaj = karne.kaydet(veri(son="2027-01-04", haftalar=[biten], **yeni), tmp_path)
    assert mesaj.startswith("Karne: 26 Aralık tahmini sonuçlandı, portföy +%5,0, BIST 30 +%5,0")
    gunler = [(s["tahmin_tarihi"], s["tarih"], s["gun"]) for s in satirlar(tmp_path, "gunluk.csv")]
    assert gunler[-2:] == [("2026-12-26", "2027-01-04", "5"), ("2027-01-02", "2027-01-04", "1")]
    assert karne.kaydet(veri(son="2027-01-04", haftalar=[biten], **yeni), tmp_path) is None


@pytest.mark.parametrize("deger, metin", [(.063, "+%6,3"), (-.0473, "−%4,7"), (0, "%0,0"), (-.0001, "%0,0"), (None, "-"), ("2.10", "+%2,1")])
def test_yuzde_yazimi(deger, metin):
    assert karne.yuzde(deger) == metin
