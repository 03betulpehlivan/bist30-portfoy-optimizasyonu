"""Canli site (GitHub Pages): yayinlanan gercek tahminleri guncel fiyatlarla birlestirir.

    python pages/canli_site.py --veri market-data           # -> _site/
    (istege bagli) --rapor weekly-report                    # projem/weekly_mail.py'nin urettigi PDF/Excel de siteye konur

Cikti: index.html + stil/js, veri.json (sayfanin butun sayilari) ve gecmis.json (portfoy robotunun 2018'den beri
fiyatlari; yalnizca robot acilinca indirilir). Sunucu gerekmez: veriyi GitHub Actions hazirlar, hesap tarayicida yapilir.

- Tahminler: 'tahmin-verisi' dalindaki tahmin_verisi.db + durum.json (salt okunur acilir, ozeti dogrulanir).
- Fiyatlar: Yahoo Finance (anahtar gerekmez). Alinamayan hissede yayindaki sitenin son verisi kullanilir.
- Kurallar uygulamayla aynidir: getiri = projem/performance_tracker.py, risk puani = projem/crash_predictor.py,
  makro gorunum = projem/macro_features.py, piyasa rejimi = projem/technical_indicators.py,
  halka arz = projem/ipo_predictor.py (dogrudan o dosya calistirilir).
Yalnizca standart kutuphane kullanir; projem/ altindaki koda ve veritabanina dokunmaz.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import shutil
import sqlite3
import statistics
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KAYNAK = ROOT / "pages" / "site"
CANLI = "https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/"
ILK_SIRA = 8                                     # portfoye girebilecek hisse sayisi (PANEL_MAX_TICKERS)
KAPANIS = "18:00"
ISTANBUL = timezone(timedelta(hours=3))
UFUK = 5
SERI_GUN = 126
PIYASA = {"XU030": "XU030.IS", "USDTRY": "TRY=X", "XU100": "XU100.IS", "BRENT": "BZ=F"}
# Tarihi her yil ayni olan tam gun tatiller (dini bayramlar her yil degisir; onlarda fiyat verisi belirleyicidir)
TATIL = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}

AD = {
    "AEFES": ("Anadolu Efes", "İçecek"), "AKBNK": ("Akbank", "Banka"), "ASELS": ("Aselsan", "Savunma"),
    "ASTOR": ("Astor Enerji", "Enerji ekipmanı"), "BIMAS": ("BİM", "Market"), "DSTKF": ("Destek Faktoring", "Finans"),
    "EKGYO": ("Emlak Konut", "Gayrimenkul"), "ENKAI": ("Enka İnşaat", "İnşaat"), "EREGL": ("Ereğli Demir Çelik", "Demir çelik"),
    "FROTO": ("Ford Otosan", "Otomotiv"), "GARAN": ("Garanti BBVA", "Banka"), "GUBRF": ("Gübre Fabrikaları", "Gübre"),
    "ISCTR": ("İş Bankası", "Banka"), "KCHOL": ("Koç Holding", "Holding"), "TRALT": ("Türk Altın İşletmeleri", "Madencilik"),
    "KRDMD": ("Kardemir", "Demir çelik"), "MGROS": ("Migros", "Market"), "PETKM": ("Petkim", "Petrokimya"),
    "PGSUS": ("Pegasus", "Hava yolu"), "SAHOL": ("Sabancı Holding", "Holding"), "SASA": ("Sasa Polyester", "Kimya"),
    "SISE": ("Şişecam", "Cam"), "TAVHL": ("TAV Havalimanları", "Havalimanı"), "TCELL": ("Turkcell", "Telekom"),
    "THYAO": ("Türk Hava Yolları", "Hava yolu"), "TOASO": ("Tofaş", "Otomotiv"), "TTKOM": ("Türk Telekom", "Telekom"),
    "TUPRS": ("Tüpraş", "Petrol"), "ULKER": ("Ülker", "Gıda"), "YKBNK": ("Yapı Kredi", "Banka"),
}


def _modul(ad, yol):
    tanim = importlib.util.spec_from_file_location(ad, ROOT / "projem" / yol)
    modul = importlib.util.module_from_spec(tanim)
    tanim.loader.exec_module(modul)
    return modul


haftanin_hisseleri = _modul("weekly_picks", "utils/weekly_picks.py").weekly_picks
tarihler = _modul("dates", "utils/dates.py")
is_gunu_ekle = tarihler.add_business_days        # sonuc gunu uygulamayla ayni yerden gelir


class SiteHatasi(RuntimeError):
    """Site uretilmez; yayindaki surum oldugu gibi kalir."""


def hisse_listesi():
    agac = ast.parse((ROOT / "projem" / "config.py").read_text(encoding="utf-8-sig"))
    liste = next(ast.literal_eval(n.value) for n in agac.body if isinstance(n, ast.Assign)
                 and any(getattr(t, "id", "") == "BIST30_TICKERS" for t in n.targets))
    return [t.removesuffix(".IS") for t in liste]


# ---------------------------------------------------------------- fiyatlar

def _indir(url, deneme=3):
    for n in range(deneme):
        try:
            istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(istek, timeout=20) as yanit:
                return json.load(yanit)
        except (OSError, ValueError):
            if n == deneme - 1:
                raise
            time.sleep(2 * (n + 1))


def _yahoo(sembol, sorgu):
    alan = "query1" if "1d" in sorgu else "query2"
    veri = _indir(f"https://{alan}.finance.yahoo.com/v8/finance/chart/{sembol}?{sorgu}")
    return veri["chart"]["result"][0]


def fiyat_serisi(sembol, sorgu="range=1y&interval=1d"):
    """{'gun': [...], 'kapanis': [...], 'duzeltilmis': [...], 'zaman': iso} (en eski -> en yeni)."""
    j = _yahoo(sembol, sorgu)
    fark = j["meta"].get("gmtoffset", 10800)
    gunu = lambda t: datetime.fromtimestamp(t + fark, timezone.utc).date().isoformat()
    ham = j["indicators"]["quote"][0]["close"]
    duz = (j["indicators"].get("adjclose") or [{}])[0].get("adjclose") or ham
    satir, bos = {}, []
    for t, k, d in zip(j["timestamp"], ham, duz):
        if k and k > 0:
            satir[gunu(t)] = (float(k), float(d or k))
        else:
            bos.append(gunu(t))
    # Gunluk veride kapanisi bos gelen yakin gunler saatlik verinin son degeriyle tamamlanir
    sinir = (datetime.now(ISTANBUL).date() - timedelta(days=25)).isoformat()
    bos = [g for g in bos if g > sinir and g not in satir]
    if bos:
        try:
            s = _yahoo(sembol, "range=1mo&interval=60m")
            for t, k in zip(s["timestamp"], s["indicators"]["quote"][0]["close"]):
                if k and gunu(t) in bos:
                    satir[gunu(t)] = (float(k), float(k))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    gunler = sorted(satir)
    if len(gunler) < 30:
        raise ValueError("fiyat serisi cok kisa")
    zaman = datetime.fromtimestamp(j["meta"]["regularMarketTime"], ISTANBUL).isoformat(timespec="minutes")
    return {"gun": gunler, "kapanis": [satir[g][0] for g in gunler], "duzeltilmis": [satir[g][1] for g in gunler],
            "zaman": zaman}


def fiyatlari_topla(hisseler):
    semboller = {h: h + ".IS" for h in hisseler} | PIYASA
    tumu = f"period1=1514764800&period2={int(time.time()) + 86400}&interval=1d"      # 2018'den bugune (robot icin)

    def al(cift):
        ad, sembol = cift
        try:
            return ad, fiyat_serisi(sembol, tumu if ad in hisseler else "range=1y&interval=1d")
        except (OSError, ValueError, KeyError, TypeError, IndexError) as hata:
            print(f"[!] {ad} fiyati alinamadi: {type(hata).__name__}", file=sys.stderr)
            return ad, None
    with ThreadPoolExecutor(6) as havuz:
        return dict(havuz.map(al, semboller.items()))


# ---------------------------------------------------------------- tarih ve getiri kurallari

def islem_gunu(gun):
    while gun.weekday() > 4 or (gun.month, gun.day) in TATIL:
        gun += timedelta(days=1)
    return gun


def gun_sayisi(bas, hedef):
    """Haftanin islem gunu sayisi: normalde 5, erken sonuclanan haftada daha az."""
    bas, hedef = date.fromisoformat(bas), date.fromisoformat(hedef)
    gunler = (bas + timedelta(days=i) for i in range(1, (hedef - bas).days + 1))
    return min(UFUK, sum(g == islem_gunu(g) for g in gunler))


def getiri(seri, tahmin_gunu, hedef):
    """Tahmin gununden bugune (ya da hedefe) getiri: (getiri, baslangic gunu, son gun, bitti mi)."""
    oncesi = [i for i, g in enumerate(seri["gun"]) if g <= tahmin_gunu]
    if not oncesi:
        return None
    bas = oncesi[-1]
    sonrasi = [i for i, g in enumerate(seri["gun"]) if g >= hedef]
    son = sonrasi[0] if sonrasi else len(seri["gun"]) - 1
    # Hedef gun seans surerken bitmis sayilmaz; kapanis fiyati beklenir
    bitti = bool(sonrasi) and (son < len(seri["gun"]) - 1 or seri["zaman"][:10] > seri["gun"][son] or seri["zaman"][11:16] >= KAPANIS)
    return seri["duzeltilmis"][son] / seri["duzeltilmis"][bas] - 1, seri["gun"][bas], seri["gun"][son], bitti


def bekleyenleri_tamamla(tahmin, portfoy, fiyat):
    """Suresi dolmus ama sonucu henuz veritabanina yazilmamis haftalari sitedeki fiyatlarla tamamlar.

    Kural uygulamayla aynidir (performance_tracker.py). Ornek: hedef gun tatilse sonuc sonraki islem gununde belli olur,
    veritabanina ise ancak bir sonraki cuma yazilir; karne o gunu beklemesin. Veritabani degismez."""
    def sonuc(kod, gun):
        seri = fiyat.get(kod)
        g = getiri(seri, gun, is_gunu_ekle(date.fromisoformat(gun), UFUK).isoformat()) if seri else None
        return g[0] if g and g[3] else None
    tahmin = [dict(s) for s in tahmin]
    portfoy = [dict(s) for s in portfoy]
    for s in tahmin:
        if s["gerceklesen_getiri"] is None:
            s["gerceklesen_getiri"] = sonuc(s["ticker"].removesuffix(".IS"), s["gun"])
    for p in portfoy:
        if p["portfoy_gerceklesen_getiri"] is None or p["benchmark_getiri"] is None:
            pay = {k.removesuffix(".IS"): w for k, w in json.loads(p["portfoy_agirliklari"] or "{}").items() if w}
            parca, endeks = {k: sonuc(k, p["gun"]) for k in pay}, sonuc("XU030", p["gun"])
            if pay and endeks is not None and None not in parca.values():
                p["portfoy_gerceklesen_getiri"] = sum(w * parca[k] for k, w in pay.items()) / sum(pay.values())
                p["benchmark_getiri"] = endeks
    return tahmin, portfoy


# ---------------------------------------------------------------- tahminler

def veritabani(klasor):
    db, durum = klasor / "tahmin_verisi.db", json.loads((klasor / "durum.json").read_text(encoding="utf-8"))
    if hashlib.sha256(db.read_bytes()).hexdigest() != durum["db_sha256"]:
        raise SiteHatasi("tahmin_verisi.db ozeti durum.json ile uyusmuyor")
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con, durum


def tekil_haftalar(satirlar):
    """Ayni haftada birden cok kez tahmin yapildiysa yalnizca son gunun tahminlerini birakir."""
    hafta = lambda s: is_gunu_ekle(date.fromisoformat(s["gun"]), UFUK).isocalendar()[:2]
    son_gun, son = {}, {}
    for s in satirlar:
        son_gun[hafta(s)] = max(son_gun.get(hafta(s), ""), s["gun"])
    for s in sorted(satirlar, key=lambda s: s["tahmin_tarihi"]):
        if s["gun"] == son_gun[hafta(s)]:            # ayni gun tekrarlandiysa en yenisi kalir
            son[s["gun"], s["ticker"] if "ticker" in s.keys() else ""] = s
    return list(son.values())


def dogru_mu(f, a):
    return f * a > 0 or f == a == 0


def portfoy_sonucu(kayit, biten):
    """Kayitli portfoy getirisi; ayni haftanin hisse sonuclariyla 1 puandan fazla celisiyorsa hisselerden hesaplanan."""
    kayitli, sonuc = kayit["portfoy_gerceklesen_getiri"], {s["ticker"]: s["gerceklesen_getiri"] for s in biten}
    agirlik = {k: w for k, w in json.loads(kayit["portfoy_agirliklari"] or "{}").items() if w}
    if not agirlik or any(k not in sonuc for k in agirlik):
        return kayitli                               # hisselerden biri eksikse karsilastirma yapilamaz
    hesap = sum(w * sonuc[k] for k, w in agirlik.items())
    if abs(hesap - kayitli) <= .01:
        return kayitli
    print(f"[!] {kayit['gun']} portfoy kaydi hisse sonuclariyla celisiyor: {kayitli:+.4f} yerine {hesap:+.4f}", file=sys.stderr)
    return hesap


def yuvarla(x, n=5):
    return None if x is None else round(float(x), n)


def onceki_veri(dosya="veri.json"):
    try:
        return _indir(CANLI + dosya, 1)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- robotun fiyat gecmisi ve piyasa gorunumu

def gecmis_tablosu(hisseler, fiyat, onceki):
    """Ortak takvim + her hissenin ilk gunu ve duzeltilmis kapanislari (bos gunler onceki degerle dolu)."""
    seri = {}
    for h in hisseler:
        v = fiyat[h]
        if len(v["gun"]) <= SERI_GUN and h in onceki.get("fiyat", {}):           # bugun alinamadi: yayindaki gecmis
            i = onceki["bas"][h]
            seri[h] = dict(zip(onceki["gun"][i:], onceki["fiyat"][h]))
        else:
            seri[h] = dict(zip(v["gun"], v["duzeltilmis"]))
    gunler = sorted(set().union(*seri.values()))
    tablo = {"gun": gunler, "bas": {}, "fiyat": {}}
    for h, v in seri.items():
        i, son, dizi = gunler.index(min(v)), None, []
        for g in gunler[i:]:
            son = v.get(g, son)
            dizi.append(float(f"{son:.6g}"))
        tablo["bas"][h], tablo["fiyat"][h] = i, dizi
    return tablo


def piyasa_rejimi(tablo, n=60):
    """technical_indicators.detect_market_regime ile ayni kural (30 hissenin ortalama fiyati, son 60 gun)."""
    satir = [sum(v[-k] for v in tablo["fiyat"].values()) / len(tablo["fiyat"]) for k in range(n, 0, -1)]
    getiri60 = satir[-1] / satir[0] - 1
    trend = (sum(satir[-20:]) / 20) / (sum(satir[-50:]) / 50) - 1
    if getiri60 > .10 and trend > .02:
        return {"rejim": "bull", "guven": round(min(.5 + abs(getiri60), 1), 4), "getiri60": round(getiri60, 4)}
    if getiri60 < -.10 and trend < -.02:
        return {"rejim": "bear", "guven": round(min(.5 + abs(getiri60), 1), 4), "getiri60": round(getiri60, 4)}
    return {"rejim": "sideways", "guven": round(max(.5, min(1 - abs(getiri60) * 2, 1)), 4), "getiri60": round(getiri60, 4)}


def degisim(x, n=1):
    return [b / a - 1 for a, b in zip(x[:-n], x[n:])]


def risk_puani(xu100):
    """crash_predictor.get_crash_probability ile ayni kural (BIST 100; 5-95 arasi puan)."""
    x = xu100["kapanis"][-SERI_GUN:]
    fark = [b - a for a, b in zip(x[:-1], x[1:])][-14:]
    kazanc, kayip = sum(f for f in fark if f > 0), -sum(f for f in fark if f < 0)
    rsi = 100 - 100 / (1 + kazanc / kayip) if kayip else 100.0
    uzaklik = (x[-1] / (sum(x[-20:]) / 20) - 1) * 100
    oynaklik = statistics.stdev(degisim(x)[-10:]) * math.sqrt(252) * 100
    puan = 20 + (40 if rsi > 75 else 20 if rsi > 65 else -20 if rsi < 35 else 0) \
        + (30 if uzaklik > 8 else -15 if uzaklik < -5 else 0) + (30 if oynaklik > 35 else 15 if oynaklik > 25 else 0)
    return {"puan": max(5, min(95, puan)), "rsi": round(rsi, 1), "uzaklik": round(uzaklik, 1), "oynaklik": round(oynaklik, 1)}


def makro_gorunum(fiyat):
    """macro_features.get_macro_dashboard ile ayni kural (politika faizi haric; o icin anahtar gerekir)."""
    sinir = (datetime.now(ISTANBUL).date() - timedelta(days=120)).isoformat()
    ham = {k: dict(zip(fiyat[k]["gun"], fiyat[k]["kapanis"])) for k in ("USDTRY", "XU100", "BRENT") if fiyat.get(k)}
    gunler = sorted(g for g in set().union(*ham.values()) if g >= sinir)

    def dolu(ad):                                    # ortak takvimde bos gunler onceki degerle dolar
        son, d = None, []
        for g in gunler:
            son = ham[ad].get(g, son)
            d += [son] if son else []
        return d
    sonuc, stres = {}, 0.0
    if "USDTRY" in ham and len(usd := dolu("USDTRY")) >= 21:
        vol, ay = statistics.stdev(degisim(usd)[-10:]) * math.sqrt(252), usd[-1] / usd[-21] - 1
        sonuc |= {"dolar_ay": round(ay, 4)}
        stres += (.50 if vol >= .35 else .25 if vol >= .20 else 0) + (.35 if ay >= .08 else .15 if ay >= .04 else 0)
    trend = None
    if "XU100" in ham and len(xu := dolu("XU100")) >= 21:
        trend = xu[-1] / (sum(xu[-20:]) / 20) - 1
        sonuc |= {"borsa_trend": round(trend, 4), "borsa_ay": round(xu[-1] / xu[-21] - 1, 4)}
        stres += .30 if trend <= -.03 else .15 if trend <= -.01 else 0
    if "BRENT" in ham and len(b := dolu("BRENT")) >= 21:
        sonuc |= {"petrol": round(b[-1], 2), "petrol_ay": round(b[-1] / b[-21] - 1, 4)}
    stres = min(stres, 1.0)
    return sonuc | {"stres": round(stres, 2), "seviye": "Yüksek" if stres >= .5 else "Orta" if stres >= .25 else "Düşük",
                    "durum": "Dikkatli olun" if stres >= .5 else "İyi görünüm" if (trend or 0) > .01
                    else "Zayıf seyir" if (trend or 0) < -.01 else "Normal seyir"}


# ---------------------------------------------------------------- halka arz

def halka_arz():
    """projem/ipo_predictor.py'nin verisi ve tahminleri + borsaya girenlerin fiyatlardan sayilan gercek tavan gunu."""
    ipo = _modul("ipo_predictor", "ipo_predictor.py")
    tarih = lambda ad: json.loads((ROOT / "projem" / "data" / ad).read_text(encoding="utf-8")).get("son_guncelleme")
    liste = []
    for a in ipo.load_upcoming_ipos():
        t, ek = ipo.predict_ipo_performance(ipo_id=a["id"]), a["extra"]
        kayit = {"k": a["id"], "ad": a["name"], "durum": ipo.STATUS_LABELS.get(a["status"], ""), "gun": a["expected_trade_date"],
                 "buyukluk": a["size_mln"], "kurumsal": a["inst_ratio"], "iskonto": a["discount"], "sektor": a["sector"],
                 "fiyat": ek.get("halka_arz_fiyati_tl"), "talep": [ek.get("talep_toplama_baslangic"), ek.get("talep_toplama_bitis")],
                 "tahmin": [t["min_days"], t["max_days"], t["expected_days_avg"]] if t.get("success") else None}
        try:
            j = _yahoo(a["id"] + ".IS", "range=2y&interval=1d")
            k = [(x, float(c)) for x, c in zip(j["timestamp"], j["indicators"]["quote"][0]["close"]) if c]
            onceki, tavan = kayit["fiyat"], 0
            for _, c in k:
                if not onceki or c / onceki < 1.094:             # gunluk tavan %10; kurus yuvarlamasi icin pay
                    break
                onceki, tavan = c, tavan + 1
            if onceki:
                kayit["sonuc"] = {"ilk": datetime.fromtimestamp(k[0][0] + 10800, timezone.utc).date().isoformat(), "tavan": tavan,
                                  "ilk_getiri": yuvarla(k[0][1] / kayit["fiyat"] - 1), "fiyat": round(k[-1][1], 2),
                                  "getiri": yuvarla(k[-1][1] / kayit["fiyat"] - 1)}
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass                                                 # henuz borsada degil
        liste.append(kayit)
    test = ipo.get_ipo_model_dashboard()
    return {"liste": liste, "guncelleme": tarih("upcoming_ipos.json"), "sektorler": list(ipo.VALID_SECTORS),
            "gecmis": [{"k": g["ticker"], "ad": g["name"], "gun": g["first_trade_date"] or g["ipo_date"], "buyukluk": g["size_mln"],
                        "kurumsal": g["inst_ratio"], "iskonto": g["discount"], "sektor": g["sector"],
                        "tavan": g["actual_ceiling_days"]} for g in ipo.load_ipo_history()],
            "test": {"n": test["test_edilen"], "sapma": test["ortalama_hata_gun"], "aralik": test["aralik_isabet_yuzde"],
                     "bir_gun": test["bir_gun_icinde_yuzde"]}}


def panel_mi(satir):
    """Tahmin, hisseleri birbirine gore siralayan modelle mi uretildi? (projem/forecasting/panel_ranker.py)"""
    return "Panel" in (satir["model_tipi"] or "")


def veri_uret(klasor):
    hisseler = hisse_listesi()
    con, durum = veritabani(klasor)
    bugunku = durum["weekly_forecast_date"]
    tahmin = tekil_haftalar(con.execute(
        "SELECT *, date(tahmin_tarihi) gun FROM tahminler WHERE tahmin_horizon=? AND tahmini_getiri IS NOT NULL", (UFUK,)).fetchall())
    portfoy = tekil_haftalar(con.execute(
        "SELECT *, date(tahmin_tarihi) gun FROM portfoy_performans WHERE tahmin_horizon=?", (UFUK,)).fetchall())
    vade = con.execute("SELECT * FROM beklenen_getiriler").fetchall()
    yz5 = [s[0].removesuffix(".IS") for s in con.execute(   # yarismadaki yapay zeka: portfolio_vs_ai_scorer.py kurali
        "SELECT ticker FROM beklenen_getiriler WHERE horizon_ay=12 ORDER BY tahmini_yillik_getiri DESC LIMIT 5")]
    con.close()

    hafta = {s["ticker"].removesuffix(".IS"): s for s in tahmin if s["gun"] == bugunku}
    p = next((s for s in reversed(portfoy) if s["gun"] == bugunku), None)
    eksik = [h for h in hisseler if h not in hafta]
    if p is None or len(eksik) > 3:
        raise SiteHatasi(f"haftalik tahmin eksik (portfoy: {p is not None}, eksik hisse: {eksik})")
    agirlik = {k.removesuffix(".IS"): v for k, v in json.loads(p["portfoy_agirliklari"]).items()}
    if not .98 < sum(agirlik.values()) < 1.02:
        raise SiteHatasi("portfoy agirliklarinin toplami 1 degil")

    fiyat = fiyatlari_topla(hisseler)
    alinamayan = [h for h, v in fiyat.items() if v is None]
    if alinamayan:
        eski = (onceki_veri() or {}).get("fiyatlar", {})
        for h in alinamayan:
            fiyat[h] = eski.get(h)
    if any(fiyat.get(h) is None for h in [*hisseler, "XU030"]):
        raise SiteHatasi("fiyat verisi eksik; yayindaki site oldugu gibi kalir")

    tahmin, portfoy = bekleyenleri_tamamla(tahmin, portfoy, fiyat)
    panel = any(panel_mi(s) for s in hafta.values())
    beklenti = {h: s["tahmini_getiri"] for h, s in hafta.items()}
    secilen = set(haftanin_hisseleri(beklenti, panel, [h for h, w in agirlik.items() if w > .0005]))

    eski_gecmis = (onceki_veri("gecmis.json") or {}) if alinamayan else {}
    tablo = gecmis_tablosu(hisseler, fiyat, eski_gecmis)
    try:
        arz = halka_arz()
    except Exception as hata:                        # halka arz bolumu sitenin geri kalanini durdurmaz
        print(f"[!] halka arz verisi hazirlanamadi: {type(hata).__name__}: {hata}", file=sys.stderr)
        arz = (onceki_veri() or {}).get("arz")

    hedef = islem_gunu(is_gunu_ekle(date.fromisoformat(bugunku), UFUK)).isoformat()
    ham_hedef = is_gunu_ekle(date.fromisoformat(bugunku), UFUK).isoformat()
    simdi = {h: getiri(fiyat[h], bugunku, ham_hedef) for h in [*hisseler, "XU030"]}
    endeks = simdi["XU030"]
    gecen = len([g for g in fiyat["XU030"]["gun"] if endeks[1] < g <= endeks[2]])
    toplam = gun_sayisi(endeks[1], hedef)

    kartlar = []
    for h in hisseler:
        t, s = hafta.get(h) if h in secilen else None, fiyat[h]     # digerlerinin bu haftaki tahmini siteye yazilmaz
        gecmis = [x for x in tahmin if x["ticker"] == h + ".IS" and x["gerceklesen_getiri"] is not None]
        kartlar.append({
            "k": h, "ad": AD.get(h, (h, ""))[0], "sektor": AD.get(h, (h, ""))[1],
            "fiyat": round(s["kapanis"][-1], 2), "gunluk": yuvarla(s["kapanis"][-1] / s["kapanis"][-2] - 1),
            "tahmin": yuvarla(t["tahmini_getiri"]) if t else None, "olasilik": yuvarla(t["yukselis_olasiligi"], 4) if t else None,
            "arima": yuvarla(t["bl_tahmini_getiri"] if t["bl_tahmini_getiri"] is not None else t["arima_tahmini_getiri"]) if t else None,
            "lstm": yuvarla(t["lstm_tahmini_getiri"]) if t else None,
            "simdi": yuvarla(simdi[h][0]) if simdi[h] else None, "agirlik": yuvarla(agirlik.get(h, 0), 4),
            "vade": {str(v["horizon_ay"]): [yuvarla(v["tahmini_donem_getiri"], 6), yuvarla(v["tahmini_yillik_risk"], 6)]
                     for v in vade if v["ticker"] == h + ".IS"},
            "gecmis": [[x["gun"], yuvarla(x["tahmini_getiri"], 4), yuvarla(x["gerceklesen_getiri"], 4)] for x in gecmis],
        })

    haftalar = []
    pg = {s["gun"]: s for s in portfoy}
    for g in sorted({s["gun"] for s in tahmin} | set(pg)):
        biten = [s for s in tahmin if s["gun"] == g and s["gerceklesen_getiri"] is not None]
        port = pg.get(g)
        bitti = port is not None and port["portfoy_gerceklesen_getiri"] is not None and port["benchmark_getiri"] is not None
        if not biten and not bitti:
            continue
        ilk = sorted(biten, key=lambda s: s["tahmini_getiri"], reverse=True)[:ILK_SIRA]
        haftalar.append({
            "gun": g, "n": len(biten), "panel": any(panel_mi(s) for s in biten),
            "yukselen": sum(s["gerceklesen_getiri"] > 0 for s in biten),
            "ilk": yuvarla(sum(s["gerceklesen_getiri"] for s in ilk) / len(ilk)) if len(biten) >= 2 * ILK_SIRA else None,
            "ort": yuvarla(sum(s["gerceklesen_getiri"] for s in biten) / len(biten)) if biten else None,
            "dogru": sum(dogru_mu(s["tahmini_getiri"], s["gerceklesen_getiri"]) for s in biten),
            "hata": yuvarla(sum(abs(s["tahmini_getiri"] - s["gerceklesen_getiri"]) for s in biten) / len(biten)) if biten else None,
            "sifir": yuvarla(sum(abs(s["gerceklesen_getiri"]) for s in biten) / len(biten)) if biten else None,
            "portfoy": yuvarla(portfoy_sonucu(port, biten)) if bitti else None,
            "endeks": yuvarla(port["benchmark_getiri"]) if bitti else None,
            "pay": {k.removesuffix(".IS"): round(w, 3) for k, w in json.loads(port["portfoy_agirliklari"]).items() if w > .0005}
            if port is not None else {},
        })

    zaman = max(fiyat[h]["zaman"] for h in hisseler)
    dolar = fiyat.get("USDTRY")
    return tablo, {
        "surum": 2, "uretildi": datetime.now(ISTANBUL).isoformat(timespec="minutes"), "fiyat_zamani": zaman,
        "eksik_fiyat": alinamayan,
        "endeks": {"fiyat": round(fiyat["XU030"]["kapanis"][-1], 1),
                   "gunluk": yuvarla(fiyat["XU030"]["kapanis"][-1] / fiyat["XU030"]["kapanis"][-2] - 1)},
        "dolar": {"fiyat": round(dolar["kapanis"][-1], 2),
                  "gunluk": yuvarla(dolar["kapanis"][-1] / dolar["kapanis"][-2] - 1)} if dolar else None,
        "hafta": {
            "tahmin_gunu": bugunku, "panel": panel, "incelenen": len(hafta), "baslangic": endeks[1], "son_fiyat_gunu": endeks[2], "hedef": hedef,
            "gecen_gun": min(gecen, toplam), "toplam_gun": toplam, "bitti": endeks[3],
            "portfoy_tahmin": yuvarla(p["portfoy_tahmini_getiri"]), "portfoy_olasilik": yuvarla(p["yukselis_olasiligi"], 4),
            "var95": yuvarla(p["var_95"]), "portfoy_simdi": yuvarla(sum(w * simdi[h][0] for h, w in agirlik.items() if simdi.get(h))),
            "endeks_simdi": yuvarla(endeks[0]),
        },
        "hisseler": kartlar, "haftalar": haftalar, "yz5": yz5, "arz": arz,
        "piyasa": {"risk": risk_puani(fiyat["XU100"]) if fiyat.get("XU100") else None, "makro": makro_gorunum(fiyat),
                   "rejim": piyasa_rejimi(tablo)},
        "uzun_vade_guncelleme": (durum.get("monthly_updated_at") or "")[:10] or None,
        "kosu": durum.get("run_url"),
        # Grafikler ve bir sonraki calismada yedek icin (son SERI_GUN islem gunu)
        "fiyatlar": {h: {k: ([round(x, 3) for x in v[k][-SERI_GUN:]] if k != "gun" else v[k][-SERI_GUN:]) if k != "zaman" else v[k]
                         for k in v} for h, v in fiyat.items() if v and h != "BRENT"},
    }


def rapor_ekle(klasor, cikti, gun):
    """Haftalik PDF/Excel raporunu siteye kopyalar; {'pdf': adres, 'xlsx': adres} doner (olmayan dosya atlanir)."""
    sonuc = {}
    for uzanti, imza in (("pdf", b"%PDF"), ("xlsx", b"PK")):
        dosya = Path(klasor) / f"BIST30.{uzanti}" if klasor else None
        if dosya is None or not dosya.is_file() or not dosya.read_bytes().startswith(imza):
            continue
        ad = f"rapor/BIST30-haftalik-rapor-{date.fromisoformat(gun):%d-%m-%Y}.{uzanti}"
        (Path(cikti) / "rapor").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(dosya, Path(cikti) / ad)
        sonuc[uzanti] = ad
    return sonuc


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--veri", default="market-data", help="tahmin-verisi dalinin klasoru")
    a.add_argument("--cikti", default=str(ROOT / "_site"))
    a.add_argument("--rapor", help="BIST30.pdf ve BIST30.xlsx dosyalarinin klasoru (yoksa indirme dugmeleri gorunmez)")
    s = a.parse_args()
    (gecmis, veri), cikti = veri_uret(Path(s.veri)), Path(s.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    veri["rapor"] = rapor_ekle(s.rapor, cikti, veri["hafta"]["tahmin_gunu"])
    (cikti / "gecmis.json").write_text(json.dumps(gecmis, separators=(",", ":")), encoding="utf-8")
    (cikti / "veri.json").write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sayfa = (KAYNAK / "index.html").read_text(encoding="utf-8")
    for ad in ("stil.css", "hesap.js", "uygulama.js", "araclar.js"):           # icerik degisince adres de degisir; eski dosya onbellekte kalmaz
        ozet = hashlib.sha256((KAYNAK / ad).read_bytes()).hexdigest()[:10]
        sayfa = sayfa.replace(f'"{ad}"', f'"{ad}?v={ozet}"')
        shutil.copyfile(KAYNAK / ad, cikti / ad)
    for ad in ("paylas.jpg", "simge.png", "karacacode-acik.svg", "karacacode-koyu.svg"):   # baglanti onizlemesi, telefon simgesi, firma logosu
        shutil.copyfile(KAYNAK / ad, cikti / ad)
    (cikti / "index.html").write_text(sayfa, encoding="utf-8")
    h = veri["hafta"]
    print(f"[+] Site hazir: {len(veri['hisseler'])} hisse, {len(veri['haftalar'])} sonuclanan hafta, "
          f"tahmin {h['tahmin_gunu']}, fiyat {veri['fiyat_zamani']}, alinamayan fiyat {veri['eksik_fiyat'] or 'yok'}, "
          f"rapor {', '.join(veri['rapor']) or 'yok'}")


if __name__ == "__main__":
    try:
        main()
    except SiteHatasi as hata:
        sys.exit(f"HATA: {hata}")
