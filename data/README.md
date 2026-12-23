# Veri dosyaları

## city_prices.csv — ekibin fiyat tablosu

Ekipten gelen dosya, **değiştirilmeden** kullanılır. 108 şehir.

| Sütun | Anlamı | Birim |
|---|---|---|
| `city` | Şehir adı; modüller arası ortak anahtar (location_service ile aynı) | — |
| `currency` | Bu satırdaki fiyatların para birimi | ISO 4217 |
| `accommodation_per_room_night` | Bir gecelik oda fiyatı | yerel para |
| `food_per_person_day` | Kişi başı günlük yemek | yerel para |
| `transport_per_person_day` | Kişi başı günlük şehir içi ulaşım | yerel para |
| `activities_per_person_day` | Kişi başı günlük aktivite | yerel para |

Not: Lüksemburg'da toplu taşıma ücretsiz olduğu için `transport_per_person_day` 0'dır.

Uygulama bu fiyatları **orta seviye** kabul eder. Kullanıcı başka seviye seçerse
`cost_service.py` içindeki katsayılar uygulanır (varsayım, ekip değiştirebilir):

| Seviye | Konaklama | Yemek |
|---|---|---|
| Ekonomik / Uygun | ×0,65 | ×0,70 |
| Orta (tablo) | ×1,0 | ×1,0 |
| Konforlu / İyi | ×1,6 | ×1,7 |

**Kaynak ve kontrol tarihi** (ekip dolduracak):

| Şehir / grup | Kaynak | Tarih |
|---|---|---|
| | | |

## city_extras.csv — arayüz için ek bilgiler

| Sütun | Anlamı |
|---|---|
| `city` | city_prices.csv ile aynı ad |
| `name_tr` | Arayüzde gösterilen Türkçe ad |
| `default_ticket_eur` | Kişi başı gidiş-dönüş bilet için **kaba tahmin** (İstanbul çıkışlı, EUR). Yalnızca 10 şehirde dolu; boş olanlarda kullanıcı fiyatı kendisi girer. Kaynaklı değildir. |

Ülke kodları ayrı tutulmaz; `budgettrail/services/location_service.py` içindeki
`CITY_COUNTRY_CODES` tablosundan alınır.

## Döviz kurları

`exchange_service.py` önce Frankfurter v2'yi (birden çok merkez bankası), olmazsa
v1'i (yalnızca ECB) dener. Canlı kaynakta olmayan para birimleri için aynı dosyadaki
`FALLBACK_EUR_RATES` tablosundaki **yaklaşık** kurlar kullanılır ve arayüz bunu
bildirir. Bu tablo kaynaklı değildir; teslimden önce doğrulanmalıdır.
