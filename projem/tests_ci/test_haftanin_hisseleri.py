"""Sitede yalnızca yükseliş beklenen hisseler görünür; tam liste e-postada kalır."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK / "projem"))

from utils.weekly_picks import MAX_PICKS, weekly_picks  # noqa: E402

tanim = importlib.util.spec_from_file_location("canli_site", KOK / "pages" / "canli_site.py")
canli_site = importlib.util.module_from_spec(tanim)
tanim.loader.exec_module(canli_site)


def test_yalnizca_yukselis_beklenenler():
    assert weekly_picks({"A": .01, "B": -.02, "C": .03, "D": 0.0, "E": None}, panel=False) == ["C", "A"]
    assert weekly_picks({"A": -.01, "B": -.02}, panel=False) == []


def test_panelde_hepsi_artida_olsa_da_ilk_sekiz():
    tahmin = {f"H{i}": (i + 1) / 1000 for i in range(30)}
    secilen = weekly_picks(tahmin, panel=True)
    assert len(secilen) == MAX_PICKS == canli_site.ILK_SIRA and secilen[0] == "H29"
    assert len(weekly_picks(tahmin, panel=False)) == 30


def test_portfoydeki_hisse_listeden_dusmez():
    tahmin = {f"H{i}": (i + 1) / 1000 for i in range(30)}
    assert weekly_picks(tahmin, True, ["H3", "YOK"])[-1] == "H3"


# --- Süresi dolan haftanın sonucu (1 Ocak 2027 tatili örneği) ---------------
def seri(gunler, fiyatlar, zaman):
    return {"gun": gunler, "kapanis": fiyatlar, "duzeltilmis": fiyatlar, "zaman": zaman}


GUN = ["2026-12-25", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04"]


def hafta(zaman, n=6):
    fiyat = {"AKBNK": seri(GUN[:n], [100., 101, 102, 103, 104, 110][:n], zaman),
             "XU030": seri(GUN[:n], [1000., 1001, 1002, 1003, 1004, 1050][:n], zaman)}
    tahmin = [{"ticker": "AKBNK.IS", "gun": "2026-12-26", "gerceklesen_getiri": None}]
    portfoy = [{"gun": "2026-12-26", "portfoy_agirliklari": json.dumps({"AKBNK.IS": 1.0}),
                "portfoy_gerceklesen_getiri": None, "benchmark_getiri": None}]
    t, p = canli_site.bekleyenleri_tamamla(tahmin, portfoy, fiyat)
    return t[0]["gerceklesen_getiri"], p[0]["portfoy_gerceklesen_getiri"], p[0]["benchmark_getiri"]


@pytest.fixture
def genel_kural(monkeypatch):
    """Erken sonuçlanan hafta listesi boşken: tatilde sonraki işlem günü beklenir."""
    monkeypatch.setattr(canli_site.tarihler, "EARLY_CLOSE", {})


def test_bu_hafta_persembe_kapanisiyla_sonuclanir():
    """Enes'in kararı: 1 Ocak tatil olduğu için 25 Aralık haftası 31 Aralık'ta, 4 günlük biter."""
    assert hafta("2026-12-31T16:13+03:00", 5) == (None, None, None)
    for zaman, n in (("2026-12-31T18:09+03:00", 5), ("2027-01-04T18:09+03:00", 6)):
        hisse, portfoy, endeks = hafta(zaman, n)
        assert round(hisse, 9) == round(portfoy, 9) == .04 and round(endeks, 9) == .004


def test_haftanin_gun_sayisi():
    assert canli_site.gun_sayisi("2026-12-25", "2026-12-31") == 4
    assert canli_site.gun_sayisi("2026-12-31", "2027-01-08") == 5
    assert canli_site.gun_sayisi("2026-12-25", "2027-01-04") == 5


def test_tatilde_ve_seans_surerken_sonuc_beklenir(genel_kural):
    assert hafta("2026-12-31T18:09+03:00", 5) == (None, None, None)
    assert hafta("2027-01-04T11:13+03:00") == (None, None, None)


def test_kapanistan_sonra_sonuc_yazilir(genel_kural):
    hisse, portfoy, endeks = hafta("2027-01-04T18:09+03:00")
    assert round(hisse, 9) == round(portfoy, 9) == .1 and round(endeks, 9) == .05


def test_yazilmis_sonuc_degismez():
    fiyat = {"AKBNK": seri(GUN, [100., 101, 102, 103, 104, 110], "2027-01-04T18:09+03:00")}
    t, _ = canli_site.bekleyenleri_tamamla([{"ticker": "AKBNK.IS", "gun": "2026-12-26", "gerceklesen_getiri": .02}], [], fiyat)
    assert t[0]["gerceklesen_getiri"] == .02
