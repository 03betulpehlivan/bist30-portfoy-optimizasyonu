"""Canlı sitedeki PDF/Excel indirme düğmelerinin dosyaları (pages/canli_site.py)."""
import importlib.util
from pathlib import Path

YOL = Path(__file__).resolve().parents[2] / "pages" / "canli_site.py"
tanim = importlib.util.spec_from_file_location("canli_site", YOL)
canli_site = importlib.util.module_from_spec(tanim)
tanim.loader.exec_module(canli_site)


def test_rapor_yoksa_dugme_de_yok(tmp_path):
    assert canli_site.rapor_ekle(None, tmp_path, "2027-01-01") == {}
    assert canli_site.rapor_ekle(tmp_path / "olmayan", tmp_path, "2027-01-01") == {}


def test_raporlar_tarihli_adla_kopyalanir(tmp_path):
    kaynak, site = tmp_path / "rapor-kaynak", tmp_path / "site"
    kaynak.mkdir()
    (kaynak / "BIST30.pdf").write_bytes(b"%PDF-1.4 deneme")
    (kaynak / "BIST30.xlsx").write_bytes(b"PK deneme")
    (kaynak / "body.html").write_text("siteye gitmemeli", encoding="utf-8")
    sonuc = canli_site.rapor_ekle(kaynak, site, "2027-01-01")
    assert sonuc == {"pdf": "rapor/BIST30-haftalik-rapor-01-01-2027.pdf",
                     "xlsx": "rapor/BIST30-haftalik-rapor-01-01-2027.xlsx"}
    assert (site / sonuc["pdf"]).read_bytes() == b"%PDF-1.4 deneme"
    assert sorted(p.name for p in (site / "rapor").iterdir()) == sorted(Path(a).name for a in sonuc.values())


def test_bozuk_dosya_siteye_konmaz(tmp_path):
    (tmp_path / "BIST30.pdf").write_bytes(b"")
    (tmp_path / "BIST30.xlsx").write_bytes(b"<html>hata</html>")
    assert canli_site.rapor_ekle(tmp_path, tmp_path / "site", "2027-01-01") == {}


def test_sayfanin_gosterdigi_dosyalar_siteye_kopyalanir():
    """Bağlantı paylaşılınca çıkan görsel ve ikonlar: dosya depoda olmalı, site kurulurken de kopyalanmalı."""
    sayfa = (canli_site.KAYNAK / "index.html").read_text(encoding="utf-8")
    kurucu = YOL.read_text(encoding="utf-8")
    for ad in ("stil.css", "hesap.js", "uygulama.js", "araclar.js", "paylas.jpg", "simge.png", "karacacode-acik.svg", "karacacode-koyu.svg"):
        assert ad in sayfa and f'"{ad}"' in kurucu and (canli_site.KAYNAK / ad).stat().st_size > 0, ad
