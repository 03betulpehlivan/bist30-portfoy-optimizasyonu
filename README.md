<div align="center">

<img src="docs/gorseller/logo.svg" width="72" alt="PortföyOptim logosu">

# PortföyOptim

BIST 30 hisseleri için her hafta yenilenen yapay zekâ tahminleri,<br>
portföy önerisi ve herkese açık başarı karnesi.

<a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/"><img src="docs/gorseller/dugme-site.svg" height="46" alt="Canlı siteyi aç"></a>

[Neler var?](#neler-var) · [Nasıl tahmin ediyor?](#nasıl-tahmin-ediyor) · [Ne kadar başarılı?](#ne-kadar-başarılı) · [Mimari](#mimari) · [Kurulum](#kurulum) · [Teknik belge](docs/TEKNIK.md)

[![tests](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/tests.yml)
[![CI/CD](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/ci-cd.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/ci-cd.yml)
[![GitHub Pages](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/pages.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/pages.yml)

<a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/"><img src="docs/gorseller/tanitim.webp" alt="Sitenin bilgisayarda ve telefonda görünümü: haftanın yükseliş beklenen hisseleri ve önerilen portföyün endeksle karşılaştırması"></a>

</div>

## Neler var?

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/tahminler"><img src="docs/gorseller/hisse-tahminleri.webp" alt="Hisse Tahminleri sayfası"></a>
      <br><b>Hisse Tahminleri</b><br>
      Bu hafta yükselmesi beklenen hisseler, grafikleri ve 12 aya kadar beklentiler.
    </td>
    <td width="50%" valign="top">
      <a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/karne"><img src="docs/gorseller/basari-karnesi.webp" alt="Başarı Karnesi sayfası"></a>
      <br><b>Başarı Karnesi</b><br>
      Sonuçlanan bütün haftalar, tutan ve tutmayan tahminlerle birlikte.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/robot"><img src="docs/gorseller/portfoy-robotu.webp" alt="Portföy Robotu sayfası"></a>
      <br><b>Portföy Robotu</b><br>
      Süreye, hisse sayısına ve riske göre 20.000 dağılımı deneyip parayı böler.
    </td>
    <td width="50%" valign="top">
      <a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/halka-arz"><img src="docs/gorseller/halka-arz.webp" alt="Halka Arz Tavan Analizi sayfası"></a>
      <br><b>Halka Arz Tavan Analizi</b><br>
      Yeni bir halka arzın kaç gün tavan yapabileceğini benzerlerine bakarak tahmin eder.
    </td>
  </tr>
</table>

Sitede ayrıca PDF ve Excel olarak indirilebilen **haftalık bülten** ile beş hisseyle yapay zekâya karşı oynanan bir **yarışma** var.

Depodaki **Flask uygulaması** aynı tahminlerin üzerine üyelik, kayıtlı portföyler, liderlik tablosu ve yönetici paneli ekler.

## Nasıl tahmin ediyor?

Bir haftada borsanın yönünü güvenilir biçimde bilmek mümkün değil. Bu yüzden sistem, hangi hissenin diğerlerinden iyi gideceğini bulmaya çalışır.

<p>
<picture>
  <source media="(max-width: 560px)" srcset="docs/gorseller/tahmin-akisi-dar.webp">
  <img src="docs/gorseller/tahmin-akisi.webp" alt="30 hissenin fiyatları, dolar, petrol ve BIST 100 verisi ARIMA + Black-Litterman ile LSTM modellerine girer, ikisi ortak beklentiyi verir. Yaklaşık 125 hissenin 2010'dan beri verisi sıralama modeline girer. 30 hissenin sıralaması yüzde 30 ortak beklentiden, yüzde 70 sıralama modelinden oluşur. İlk 8 hisse seçilir, portföy dağılımı yapılır, 5 iş günü sonra sonuç karneye yazılır.">
</picture>
</p>

| Model | Görevi |
|---|---|
| **Sıralama modeli**<br>Ridge, gradyan artırmalı ağaç, extra trees | Hisseleri birbirine göre sıralar. Her hafta baştan eğitilir, son sıralamanın %70'ini belirler. |
| **ARIMA + Black-Litterman** | Her hissenin haftalık getirisini tahmin eder ve piyasa dengesine göre yumuşatır. |
| **LSTM**<br>Üç katmanlı sinir ağı | Aynı getiriyi teknik göstergelerden ayrıca tahmin eder. İkisinin ortak payı %30'dur. |
| **GARCH(1,1)** | Her hissenin ne kadar dalgalandığını ölçer. |
| **Monte Carlo** | Haftalık portföy için 25.000 dağılım dener, piyasanın durumuna en uygun olanı seçer. |

Yayımlanan beklenti, endeksin uzun dönem haftalık ortalamasına hissenin sırasından gelen farkın eklenmesiyle bulunur. Sıralama modelinin verisi alınamazsa sistem kalan modellerle çalışmaya devam eder.

## Ne kadar başarılı?

| Ölçüm | Sonuç |
|---|---|
| **Önerilen portföy**<br>Canlı, 23 hafta | 14 haftada BIST 30 endeksini geçti. 100 TL portföyde 105,7 TL, endekste 102,5 TL oldu. |
| **Tek tek hisselerin yönü**<br>Canlı, 665 tahmin | 324'ü doğru, yani yaklaşık yarısı. |
| **Sıralama modeli**<br>2024-2026 verisiyle test, 149 hafta | En beğendiği 8 hisse, 30 hissenin ortalamasını haftada ortalama 0,21 puan geçti. |

> **Not:** Canlı sonuçlar 1 Ocak 2027 tarihli ve sıralama modelinden önceki yönteme ait; güncel hali [sitedeki karnede](https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/karne) ve [karne klasöründe](karne/). Alım satım masrafı hiçbirine dahil değil. Sıralama modelinin farkı küçük ve tek başına kesin kanıt sayılmaz. Ölçümlerin ayrıntısı [teknik belgede](docs/TEKNIK.md#backtest-sonuçları).

## Mimari

Site için sunucu gerekmez, bütün işler GitHub Actions üzerinde kendiliğinden döner.

<p>
<picture>
  <source media="(max-width: 560px)" srcset="docs/gorseller/mimari-dar.webp">
  <img src="docs/gorseller/mimari.webp" alt="Model işleri Yahoo Finance verisini GitHub Actions üzerinde işleyip tahmin-verisi dalına yazar. Canlı site, haftalık e-posta ve Flask uygulaması bu daldan beslenir. Canlı site güncel fiyatları doğrudan Yahoo Finance'ten alır. Üyelikler ve portföyler yalnızca Flask uygulamasına bağlıdır.">
</picture>
</p>

`tahmin-verisi` dalında yalnızca piyasa verisi bulunur. Üyelikler ve kayıtlı portföyler uygulamanın çalıştığı bilgisayardaki SQLite veritabanında kalır, GitHub'a gönderilmez.

| Ne zaman | Ne olur |
|---|---|
| Borsa açıkken yarım saatte bir | Fiyatlar çekilir, site yenilenir |
| Her borsa günü kapanıştan sonra | Günün sonucu [karne](karne/) klasörüne yazılır ve depoya kaydedilir |
| Her cuma gecesi, borsa kapandıktan sonra | Yeni haftanın tahminleri yapılır, süresi dolanlar karneye yazılır, rapor e-postayla gider |
| Ayın son cuması | 1, 3, 6 ve 12 aylık beklentiler de hesaplanır |
| Her kod değişikliğinde | 400'den fazla test çalışır |

GitHub yoğun olduğunda bu işler gecikebilir.

## Kurulum

Siteyi kullanmak için kurulum gerekmez, [canlı site](https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/) herkese açıktır. Aşağıdaki adımlar, Flask uygulamasını kendi bilgisayarında çalıştırmak isteyenler içindir. Python 3.11 gerekir.

```bash
git clone https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu.git
cd bist30-portfoy-optimizasyonu/projem
pip install -r requirements.txt
python app.py
```

Uygulama çalışırken aynı bilgisayarın tarayıcısında `http://127.0.0.1:5000` adresinden açılır. Güncel tahminler açılıştan kısa süre sonra bu depodan kendiliğinden iner, modelleri çalıştırmak gerekmez.

Docker ile, depo klasöründe:

```bash
docker compose up -d --build
```

Bu kez adres `http://localhost:8000` olur.

Testler, `projem` klasöründe:

```bash
python -m unittest discover -p "test_*.py"
```

Testler internete çıkmaz ve gerçek veritabanına dokunmaz.

## Proje yapısı

```
├── projem/             Flask uygulaması ve modeller
│   ├── forecasting/    ARIMA, Black-Litterman, GARCH, sıralama modeli
│   ├── portfolio/      Portföy optimizasyonu
│   ├── routes/         Sayfalar ve API
│   └── scripts/        Bakım ve ölçüm araçları
├── pages/              Canlı site
├── karne/              Botun yazdığı günlük ve haftalık sonuçlar
├── lstm_models/        Eğitilmiş LSTM modelleri
├── docs/               Teknik belge ve görseller
└── .github/workflows/  Otomatik işler
```

## Kullanılanlar

![Python](https://img.shields.io/badge/Python-131819?style=flat-square&logo=python&logoColor=00f5ba) ![Flask](https://img.shields.io/badge/Flask-131819?style=flat-square&logo=flask&logoColor=00f5ba) ![SQLite](https://img.shields.io/badge/SQLite-131819?style=flat-square&logo=sqlite&logoColor=00f5ba) ![TensorFlow](https://img.shields.io/badge/TensorFlow-131819?style=flat-square&logo=tensorflow&logoColor=00f5ba) ![Keras](https://img.shields.io/badge/Keras-131819?style=flat-square&logo=keras&logoColor=00f5ba) ![scikit-learn](https://img.shields.io/badge/scikit--learn-131819?style=flat-square&logo=scikitlearn&logoColor=00f5ba) ![pandas](https://img.shields.io/badge/pandas-131819?style=flat-square&logo=pandas&logoColor=00f5ba) ![NumPy](https://img.shields.io/badge/NumPy-131819?style=flat-square&logo=numpy&logoColor=00f5ba) ![SciPy](https://img.shields.io/badge/SciPy-131819?style=flat-square&logo=scipy&logoColor=00f5ba) ![Plotly](https://img.shields.io/badge/Plotly-131819?style=flat-square&logo=plotly&logoColor=00f5ba) ![Docker](https://img.shields.io/badge/Docker-131819?style=flat-square&logo=docker&logoColor=00f5ba) ![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-131819?style=flat-square&logo=githubactions&logoColor=00f5ba)

Zaman serileri için `statsmodels`, `pmdarima` ve `arch`; canlı site için ek kütüphane kullanmayan HTML, CSS ve JavaScript.

## Belgeler

| Belge | İçeriği |
|---|---|
| [Teknik belge](docs/TEKNIK.md) | Mimari, modeller, API, veritabanı, ayarlar, testler |
| [Dağıtım](projem/DEPLOY.md) | Sunucuya kurulum, yedekleme, ortam değişkenleri |
| [GitHub Actions](projem/GITHUB_ACTIONS.md) | Otomatik işlerin kurulumu ve sorun giderme |
| [Haftalık tahmin rehberi](projem/haftalik_tahmin_rehberi.md) | Haftalık tahminin adımları |

---

> **Önemli:** Bu proje bir bitirme tezi çalışmasıdır ve akademik kullanım içindir. Tahminler ve portföyler **yatırım tavsiyesi değildir**; geçmiş sonuçlar gelecek için güvence vermez.

Geliştiren: [Enes Karaca](https://github.com/EnesKaraca44)

Geliştiren: [Betül Pehlivan](https://github.com/03betulpehlivan)
