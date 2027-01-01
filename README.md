<div align="center">

<img src="docs/gorseller/logo.svg" width="72" alt="PortföyOptim logosu">

# PortföyOptim

BIST 30 hisseleri için her hafta yenilenen yapay zekâ tahminleri,<br>
portföy önerisi ve herkese açık başarı karnesi.

**[Canlı siteyi aç](https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/)** · [Nasıl tahmin ediyor?](#nasıl-tahmin-ediyor) · [Kurulum](#kurulum) · [Teknik belge](docs/TEKNIK.md)

[![tests](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/tests.yml)
[![CI/CD](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/ci-cd.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/ci-cd.yml)
[![GitHub Pages](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/pages.yml/badge.svg?branch=master)](https://github.com/EnesKaraca44/bist30-portfoy-optimizasyonu/actions/workflows/pages.yml)

<a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/"><img src="docs/gorseller/ana-sayfa.webp" alt="Ana sayfa: haftanın yükseliş beklenen hisseleri ve önerilen portföyün endeksle karşılaştırması"></a>

</div>

## Neler var?

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/tahminler"><img src="docs/gorseller/hisse-tahminleri.webp" alt="Hisse Tahminleri sayfası"></a>
      <br><b>Hisse Tahminleri</b><br>
      Bu hafta yükselmesi beklenen hisseler, grafikleri ve 1-12 aylık beklentiler.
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

```mermaid
flowchart LR
    A["Hisse fiyatları, dolar,<br/>petrol, BIST 100"] --> B["İstatistik<br/>ARIMA + Black-Litterman"]
    A --> C["Derin öğrenme<br/>LSTM"]
    D["~125 BIST hissesinin<br/>2010'dan beri fiyatları"] --> E["Sıralama modeli"]
    B --> F["30 hissenin<br/>sıralaması"]
    C --> F
    E --> F
    F --> G["İlk 8 hisse"]
    G --> H["Portföy dağılımı"]
    H --> I["5 iş günü sonra<br/>karne"]
```

Bir haftada borsanın yönünü güvenilir biçimde bilmek mümkün değil. Bu yüzden sistem, hangi hissenin diğerlerinden iyi gideceğini bulmaya çalışır. Son sıralamanın %70'i sıralama modelinden, %30'u diğer iki yöntemden gelir.

## Ne kadar başarılı?

| Ölçüm | Sonuç |
|---|---|
| **Önerilen portföy**<br>Canlı, 22 hafta | 14 haftada BIST 30 endeksini geçti. 100 TL portföyde 99,4 TL, endekste 96,3 TL oldu. |
| **Tek tek hisselerin yönü**<br>Canlı, 635 tahmin | 316'sı doğru, yani yaklaşık yarısı. |
| **Sıralama modeli**<br>2024-2026 verisiyle test, 149 hafta | En beğendiği 8 hisse, 30 hissenin ortalamasını haftada ortalama 0,21 puan geçti. |

Canlı sonuçlar 1 Ocak 2027 tarihli ve sıralama modelinden önceki yönteme ait; güncel hali [karnede](https://eneskaraca44.github.io/bist30-portfoy-optimizasyonu/#/karne). Alım satım masrafı hiçbirine dahil değil. Sıralama modelinin farkı küçük ve tek başına kesin kanıt sayılmaz. Ölçümlerin ayrıntısı [teknik belgede](docs/TEKNIK.md#backtest-sonuçları).

## Kendi kendine çalışır

Sunucu gerekmez, bütün işler GitHub Actions üzerinde döner.

| Ne zaman | Ne olur |
|---|---|
| Borsa açıkken yarım saatte bir | Fiyatlar çekilir, site yenilenir |
| Her cuma 19.30 | Yeni haftanın tahminleri yapılır, süresi dolanlar karneye yazılır, rapor e-postayla gider |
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

## Proje yapısı

```
├── projem/             Flask uygulaması ve modeller
│   ├── forecasting/    ARIMA, Black-Litterman, GARCH, sıralama modeli
│   ├── portfolio/      Portföy optimizasyonu
│   ├── routes/         Sayfalar ve API
│   └── scripts/        Bakım ve ölçüm araçları
├── pages/              Canlı site
├── lstm_models/        Eğitilmiş LSTM modelleri
├── docs/               Teknik belge ve görseller
└── .github/workflows/  Otomatik işler
```

**Kullanılanlar:** Python, Flask, SQLite, TensorFlow/Keras, scikit-learn, statsmodels, pmdarima, Docker, GitHub Actions

## Belgeler

| Belge | İçeriği |
|---|---|
| [Teknik belge](docs/TEKNIK.md) | Mimari, modeller, API, veritabanı, ayarlar, testler |
| [Dağıtım](projem/DEPLOY.md) | Sunucuya kurulum, yedekleme, ortam değişkenleri |
| [GitHub Actions](projem/GITHUB_ACTIONS.md) | Otomatik işlerin kurulumu ve sorun giderme |
| [Haftalık tahmin rehberi](projem/haftalik_tahmin_rehberi.md) | Haftalık tahminin adımları |

---

Bu proje bir bitirme tezi çalışmasıdır ve akademik kullanım içindir. Tahminler ve portföyler **yatırım tavsiyesi değildir**; geçmiş sonuçlar gelecek için güvence vermez.

Geliştiren: [Enes Karaca](https://github.com/EnesKaraca44)
