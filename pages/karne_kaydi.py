"""Karne kaydi: her borsa gununun sonucunu ve her yeni haftalik tahmini depoya yazar (karne/ klasoru).

    python pages/canli_site.py --veri market-data --cikti _site      # sitenin verisi (_site/veri.json)
    python pages/karne_kaydi.py --site _site --mesaj mesaj.txt       # karne/ dosyalari + commit mesaji

GitHub Actions (karne-kaydi.yml) kapanistan sonra calistirir ve degisiklik varsa commit atar.

- gunluk.csv ve tahminler.csv'ye yalnizca satir eklenir; yazilmis bir kayit sonradan degismez.
- Yeni borsa gunu, yeni tahmin ya da sonuclanan hafta yoksa hicbir dosyaya dokunulmaz (bos commit olmaz).
- Seans surerken kayit yapilmaz. Kacan gunler bir sonraki calismada tamamlanir.
- Getiri kurallari siteyle aynidir (canli_site.py). Haftanin yalnizca yukselis beklenen hisseleri yazilir.
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import canli_site as site  # noqa: E402

SITE = "https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/"
GUN_SONU = "18:20"                               # kapanis 18:10; Yahoo fiyatlari biraz gecikmeli gelir
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
GUNLUK = ["tarih", "tahmin_tarihi", "gun", "portfoy_yuzde", "bist30_yuzde", "fark_puan"]
TAHMIN = ["tahmin_tarihi", "hisse", "beklenen_yuzde", "yukselis_olasiligi_yuzde", "portfoy_payi_yuzde"]
HAFTA = ["tahmin_tarihi", "portfoy_yuzde", "bist30_yuzde", "fark_puan", "dogru_yon", "hisse_sayisi"]


def tarih(gun, yil=True):
    g = date.fromisoformat(gun)
    return f"{g.day} {AYLAR[g.month - 1]}" + (f" {g.year}" if yil else "")


def sayi(x, n=2):
    return "" if x is None else f"{x * 100:.{n}f}"


def yuzde(x, n=1):
    """0.063 -> '+%6,3' (degeri yuzde olarak tutulan CSV metnini de kabul eder)."""
    if x in (None, ""):
        return "-"
    x = float(x) if isinstance(x, str) else x * 100
    metin = f"{abs(x):.{n}f}"
    return ("" if float(metin) == 0 else "+" if x > 0 else "−") + "%" + metin.replace(".", ",")


def puan(metin):
    return yuzde(metin).replace("%", "") if metin else "-"


def oku(yol):
    if not yol.is_file():
        return []
    with yol.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def yaz(yol, basliklar, satirlar):
    with yol.open("w", encoding="utf-8", newline="") as f:
        y = csv.DictWriter(f, basliklar, lineterminator="\n")
        y.writeheader()
        y.writerows(satirlar)


def seans_suruyor(veri):
    return veri["fiyat_zamani"][:10] == veri["uretildi"][:10] and veri["uretildi"][11:16] < GUN_SONU


def gun_satirlari(veri, tahmin_gunu, pay):
    """Bir haftalik tahminin kapanmis gunleri: portfoyun ve endeksin hafta basindan o gune getirisi."""
    fiyat = veri["fiyatlar"]
    endeks, pay = fiyat["XU030"], {k: w for k, w in pay.items() if w}
    hedef = site.is_gunu_ekle(date.fromisoformat(tahmin_gunu), site.UFUK).isoformat()
    bas = site.getiri(endeks, tahmin_gunu, hedef)
    if bas is None or not pay:
        return []
    satirlar = []
    for sira, g in enumerate((g for g in endeks["gun"] if bas[1] < g <= bas[2]), 1):
        if any(g not in fiyat.get(k, {"gun": []})["gun"] for k in pay):
            continue                             # fiyati eksik gun yazilmaz, sonraki calismada tamamlanir
        portfoy = sum(w * site.getiri(fiyat[k], tahmin_gunu, g)[0] for k, w in pay.items()) / sum(pay.values())
        bist = site.getiri(endeks, tahmin_gunu, g)[0]
        satirlar.append(dict(zip(GUNLUK, [g, tahmin_gunu, sira, sayi(portfoy), sayi(bist), sayi(portfoy - bist)])))
    return satirlar


def hafta_satiri(h):
    fark = None if h["portfoy"] is None else h["portfoy"] - h["endeks"]
    return dict(zip(HAFTA, [h["gun"], sayi(h["portfoy"]), sayi(h["endeks"]), sayi(fark), h["dogru"], h["n"]]))


def tablo(basliklar, satirlar):
    return "\n".join(["| " + " | ".join(basliklar) + " |", "|---" + "|---:" * (len(basliklar) - 1) + "|",
                      *("| " + " | ".join(map(str, s)) + " |" for s in satirlar)])


def sayfa(veri, gunluk, haftalar):
    h = veri["hafta"]
    bu_hafta = [s for s in gunluk if s["tahmin_tarihi"] == h["tahmin_gunu"]]
    hisseler = sorted((k for k in veri["hisseler"] if k["tahmin"] is not None), key=lambda k: -k["tahmin"])
    olculen = [s for s in haftalar if s["portfoy_yuzde"]]
    portfoy = bist = 100.0
    for x in veri["haftalar"]:                   # yuvarlanmamis getiriler: toplam, sitedeki karneyle ayni cikar
        if x["portfoy"] is not None:
            portfoy, bist = portfoy * (1 + x["portfoy"]), bist * (1 + x["endeks"])
    tl = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731
    gunler = tablo(["Kapanış", "Önerilen portföy", "BIST 30", "Fark (puan)"],
                   [[tarih(s["tarih"]), yuzde(s["portfoy_yuzde"]), yuzde(s["bist30_yuzde"]), puan(s["fark_puan"])] for s in bu_hafta])
    erken = "".join(f"\n\n{tarih(s['tahmin_tarihi'])} tahmini, son günü tatile denk geldiği için {tarih(g.isoformat())} kapanışıyla sonuçlandı."
                    for s in haftalar if (g := site.tarihler.early_close(date.fromisoformat(s["tahmin_tarihi"]))))
    return f"""# Karne kayıtları

Bu klasörü GitHub Actions yazar. Her borsa gününün kapanışından sonra o günün sonucu, her yeni haftalık tahminde de tahminin kendisi buraya eklenir. Tahminler sonuç belli olmadan kaydedilir; commit tarihleri bunu gösterir.

Son kapanış: **{tarih(h["son_fiyat_gunu"])}** · [Canlı karne]({SITE}#/karne)

## Bu haftanın tahmini

{tarih(h["baslangic"])} kapanışından sonra yapıldı. Sonuç {tarih(h["hedef"])} kapanışında belli {"oldu" if h.get("bitti") else "olur"}.

{gunler if bu_hafta else "Haftanın ilk kapanışı bekleniyor."}

{tablo(["Yükseliş beklenen hisse", "Beklenen", "Portföydeki payı"],
       [[f"{k['k']} · {k['ad']}", yuzde(k["tahmin"]), yuzde(k["agirlik"]).lstrip("+")] for k in hisseler])}

## Sonuçlanan haftalar

Önerilen portföy, ölçülen {len(olculen)} haftanın {sum(float(s["fark_puan"]) > 0 for s in olculen)} tanesinde BIST 30 endeksini geçti. Başta konan 100 TL portföyde {tl(portfoy)} TL, endekste {tl(bist)} TL oldu. Alım satım masrafı dahil değildir.

{tablo(["Tahmin tarihi", "Önerilen portföy", "BIST 30", "Fark (puan)", "Doğru yön"],
       [[tarih(s["tahmin_tarihi"]), yuzde(s["portfoy_yuzde"]), yuzde(s["bist30_yuzde"]), puan(s["fark_puan"]),
         f"{s['dogru_yon']}/{s['hisse_sayisi']}"] for s in reversed(haftalar)])}{erken}

## Dosyalar

| Dosya | İçeriği |
|---|---|
| [gunluk.csv](gunluk.csv) | Her borsa günü portföyün ve endeksin hafta başından beri getirisi |
| [tahminler.csv](tahminler.csv) | Her haftanın yükseliş beklenen hisseleri |
| [haftalar.csv](haftalar.csv) | Sonuçlanan haftalar |

Yatırım tavsiyesi değildir.
"""


def kaydet(veri, klasor):
    """Dosyalari gunceller, commit mesajini doner. Yazacak yeni bir sey yoksa None doner ve hicbir dosya degismez."""
    if seans_suruyor(veri):
        return None
    klasor, h = Path(klasor), veri["hafta"]
    gunluk, tahminler, eski_haftalar = (oku(klasor / f) for f in ("gunluk.csv", "tahminler.csv", "haftalar.csv"))
    ilk_kayit = not gunluk and not tahminler

    yeni_tahmin = []
    if h["tahmin_gunu"] not in {s["tahmin_tarihi"] for s in tahminler}:
        yeni_tahmin = [dict(zip(TAHMIN, [h["tahmin_gunu"], k["k"], sayi(k["tahmin"]), sayi(k["olasilik"], 1), sayi(k["agirlik"], 1)]))
                       for k in sorted(veri["hisseler"], key=lambda k: -(k["tahmin"] or 0)) if k["tahmin"] is not None]

    # Bu hafta + kaydi baslamis olup son gunu eksik kalan haftalar (hedef gun tatile denk gelirse iki hafta ust uste biner)
    paylar = {x["gun"]: x["pay"] for x in veri["haftalar"]} | {h["tahmin_gunu"]: {k["k"]: k["agirlik"] for k in veri["hisseler"]}}
    var = {(s["tahmin_tarihi"], s["tarih"]) for s in gunluk}
    yeni_gun = [s for g in sorted({k[0] for k in var} | {h["tahmin_gunu"]}) if g in paylar
                for s in gun_satirlari(veri, g, paylar[g]) if (g, s["tarih"]) not in var]
    haftalar = [hafta_satiri(x) for x in veri["haftalar"]]
    yeni_hafta = [s for s in haftalar if s["tahmin_tarihi"] not in {e["tahmin_tarihi"] for e in eski_haftalar}]
    if not (yeni_tahmin or yeni_gun or yeni_hafta):
        return None

    olaylar = []
    if yeni_tahmin:
        olaylar.append(f"Haftalık tahmin: {tarih(h['baslangic'], False)} kapanışından sonra, {len(yeni_tahmin)} hissede yükseliş bekleniyor")
    olaylar += [f"Karne: {tarih(s['tahmin_tarihi'], False)} tahmini sonuçlandı, portföy {yuzde(s['portfoy_yuzde'])}, BIST 30 {yuzde(s['bist30_yuzde'])}"
                for s in ([] if ilk_kayit else yeni_hafta)]
    olaylar += [f"Karne: {tarih(s['tarih'], False)} kapanışı, portföy {yuzde(s['portfoy_yuzde'])}, BIST 30 {yuzde(s['bist30_yuzde'])} ({s['gun']}. gün)"
                for s in reversed(yeni_gun)]
    if ilk_kayit:
        olaylar.insert(0, f"Karne kayıtları başladı: {len(haftalar)} sonuçlanan hafta ve bu haftanın tahmini")

    gunluk = sorted(gunluk + yeni_gun, key=lambda s: (s["tahmin_tarihi"], s["tarih"]))
    klasor.mkdir(parents=True, exist_ok=True)
    yaz(klasor / "gunluk.csv", GUNLUK, gunluk)
    yaz(klasor / "tahminler.csv", TAHMIN, tahminler + yeni_tahmin)
    yaz(klasor / "haftalar.csv", HAFTA, haftalar)
    (klasor / "README.md").write_text(sayfa(veri, gunluk, haftalar), encoding="utf-8", newline="\n")
    return olaylar[0] + ("\n\n" + "\n".join("- " + o for o in olaylar[1:]) if olaylar[1:] else "") + "\n"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--site", default=str(site.ROOT / "_site"), help="canli_site.py ciktisinin klasoru")
    a.add_argument("--klasor", default=str(site.ROOT / "karne"))
    a.add_argument("--mesaj", required=True, help="commit mesajinin yazilacagi dosya (yeni kayit yoksa olusmaz)")
    s = a.parse_args()
    veri = json.loads((Path(s.site) / "veri.json").read_text(encoding="utf-8"))
    mesaj = kaydet(veri, s.klasor)
    if mesaj is None:
        print("[=] Yeni kayit yok" + (" (borsa acik, kapanis bekleniyor)" if seans_suruyor(veri) else ""))
        return
    Path(s.mesaj).write_text(mesaj, encoding="utf-8", newline="\n")
    print("[+] " + mesaj)


if __name__ == "__main__":
    main()
