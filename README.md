# BudgetTrail — Akıllı Seyahat ve Şehir Öneri Sistemi

COMP303 dönem projesi. Aday şehirleri bütçe, tarih ve hava beklentisine göre
puanlar, sıralar ve "neden bu şehir?" sorusunu açıklar.

## Kurulum ve çalıştırma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` kendiliğinden açılır (açılmazsa adresi elle yazın).
Komutu proje klasörünün içinden çalıştırın; yazı tipleri `.streamlit/config.toml` içindeki statik dosya ayarıyla yüklenir. İnternet yoksa ya da sunumda
API'lere güvenmek istemiyorsanız kenar çubuğundaki **Demo modu**'nu açın.

```bash
python -m pytest -q                # tüm testler (uygulama + hava modülü)
python -m unittest discover -s tests -v   # hava modülünün kendi testleri de bu komutla çalışır
python benchmark.py --simulate     # sıralı vs paralel çekim kıyası (internetsiz)
python benchmark.py                # aynı kıyas, gerçek API'lerle
```

## Dosya yapısı

| Dosya | Sorumluluk |
|---|---|
| `app.py` | Streamlit arayüzü ve kullanıcı girdileri |
| `models.py` | `City`, `Trip`, `CostBreakdown`, `WeatherReport`, `CityResult` veri sınıfları |
| `api_client.py` | Ortak HTTP istemcisi: zaman aşımı, yeniden deneme, hata yönetimi |
| `budgettrail/services/location_service.py` | Şehir → koordinat (Open-Meteo Geocoding), ülke koduyla doğru şehri seçer, önbellekli |
| `budgettrail/services/weather_service.py` | Günlük hava: yakın tarihler Forecast, geçmiş Archive, 16 günden uzak tarihler son 3 yılın iklim ortalaması |
| `budgettrail/services/weather_scoring.py` | Hava puanı S_w ve T/R/W bileşenleri, veri kapsamı ve eksik bileşen yönetimi |
| `exchange_service.py` | Frankfurter kur dönüşümü (v2 → v1 → yaklaşık sabit kur) |
| `cost_service.py` | Bileşen bazlı bütçe hesabı (`data/city_prices.csv` + `data/city_extras.csv`) |
| `data/city_prices.csv` | Ekibin fiyat tablosu (108 şehir, değiştirilmeden) |
| `data/city_extras.csv` | Türkçe şehir adları ve varsayılan bilet tahminleri |
| `scoring_engine.py` | Hava puanını `weather_scoring` ile hesaplatır; min-max maliyet puanı ve ağırlıklı sıralama |
| `recommendation_service.py` | Kural tabanlı açıklama metinleri |
| `trip_planner.py` | Uçtan uca veri hattı, şehirleri `ThreadPoolExecutor` ile paralel çeker |
| `database.py` | SQLite: `trips`, `destinations`, `trip_costs`, `weather_results`, `recommendations` |
| `theme.py`, `ui_components.py`, `charts.py` | Görsel kimlik (fildişi, gece mavisi, altın), HTML bileşenleri, Plotly grafikleri |
| `insights.py` | Sonuçları anlatıya çevirir: karar özeti, ağırlık duyarlılığı, bütçe ve hava yorumları |
| `fonts_css.py`, `static/fonts/` | Projeyle gelen yazı tipleri (Fraunces, Manrope, JetBrains Mono; SIL OFL). İnternet olmadan da aynı görünüm |
| `demo_data.py` | Çevrimdışı demo hava verisi |
| `benchmark.py` | Threading performans kıyası |
| `tests/test_core.py` | Uygulama katmanı testleri |
| `tests/test_weather_module.py` | Hava modülü testleri (internetsiz, sahte HTTP yanıtlarıyla) |

## Ekibin karar vermesi gereken noktalar

Bunlar kodda varsayılan olarak seçildi; değiştirmek için ilgili sabit veya fonksiyon yeterli.

- **Fiyat verisinin kaynağı** (`data/city_prices.csv`): ekibin tablosu; kaynak ve tarih `data/README.md`'ye yazılmalı.
- **Fiyat seviyeleri**: tablodaki fiyat "orta" kabul edilir; ekonomik/konforlu seçenekler katsayıyla türetilir (`cost_service.py`).
- **Yaklaşık kurlar** (`exchange_service.FALLBACK_EUR_RATES`): canlı kuru bulunmayan para birimleri için; doğrulanmalı.
- **Bilet fiyatı**: 10 şehir dışında varsayılan yok; girilmezse arayüz uyarır ve maliyet bilet hariç hesaplanır.
- **Bütçeyi aşan şehirler** (`scoring_engine.rank`): elenmiyor, sıralamanın sonuna alınıp uyarıyla gösteriliyor.
- **Hava alt puanları** (`budgettrail/services/weather_scoring.py`, `WeatherPreferences`): T için gündüz en yüksek sıcaklık, aralıktan 10 °C uzakta 0; R = 100 − yağış olasılığı (olasılık yoksa yağış miktarından); W 20 km/s'ye kadar 100, 50 km/s'de 0.
- **Hava verisi eksik şehirler**: seyahat günlerinin yarısından azında veri varsa hava puanı hesaplanmaz; şehir sıralamaya alınmaz ve arayüzde nedeni gösterilir (eksik veri 0 sayılmaz).
- **Oda sayısı**: odada en fazla 2 kişi (`Trip.rooms`).

## Bilinen açık nokta

`tests/test_weather_module.py` içindeki `test_integrates_with_teammates_scoring_and_repository`
testi, bu projede olmayan `budgettrail.repositories.result_repository`,
`budgettrail.services.scoring_service` ve `generate_recommendations` modüllerini bekliyor.
Bu modüller ekibin diğer üyelerinden geldiğinde test geçmelidir; o zamana kadar bu tek test başarısız olur.
