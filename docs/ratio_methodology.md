# BIST Scoring Rasyo Metodolojisi

Sürüm: 1.3.0
Tarih: 8 Kasım 2026

Bu doküman 12 çekirdek rasyo ve eklenen net temettü veriminin kapsamını açıklar.
Katalog toplam 13 rasyo içerir. PostgreSQL bağlantısı ve araştırma/tarihsel kullanım
ayrımı [veritabanı rasyo motorunda](database_ratio_engine.md) açıklanır.
Katalog tanımları `config/` altında, yapısal doğrulama `src/ratios/catalog.py` içindedir.

## Tasarım ilkeleri

- Bütün hesaplamalar point-in-time yapılır; yalnızca hesaplama anında yayımlanmış rapor ve piyasa verisi kullanılır.
- Konsolide rapor varsa konsolide, yoksa solo rapor kullanılır. İki kapsam arasında büyüme hesaplanmaz.
- Gelir tablosu ve nakit akışı metrikleri TTM, bilanço metrikleri ilgili tarihteki bakiye olarak kullanılır.
- ROA ve ROE paydalarında cari ve on iki ay önceki bakiyenin ortalaması kullanılır.
- Eksik veri, sıfır/geçersiz payda veya ekonomik olarak anlamsız sonuç için `NULL` üretilir.
- Ham rasyolar saklanır. Winsorization, percent-rank ve Z-skor yalnızca sonraki skorlama katmanında uygulanır.
- Sektörler farklı ekonomik yapıya sahip olduğundan sıralama öncelikle sektör grubu içinde yapılır.
- `percent` birimli ham sonuçlar yüzde puanı değil ondalık oran olarak saklanır: `0.25 = %25`.
- Hesaplama katmanı hiçbir sonucu yuvarlamaz; CSV'ye `Decimal` metni kayıpsız yazılır.

## Seçilen 13 rasyo

| Kod | Rasyo | Formül özeti | Yön | Hazırlık durumu |
|---|---|---|---|---|
| `RETURN_ON_EQUITY` | ROE | TTM net kâr / ortalama özkaynak | Yüksek | Hazır |
| `RETURN_ON_ASSETS` | ROA | TTM net kâr / ortalama varlık | Yüksek | Hazır |
| `NET_PROFIT_MARGIN` | Net kâr marjı | TTM net kâr / TTM hasılat | Yüksek | Hazır |
| `REVENUE_GROWTH_YOY` | Hasılat büyümesi | Aynı raporda cari YTD / önceki yıl aynı YTD - 1 | Yüksek | Bağlandı |
| `NET_INCOME_GROWTH_YOY` | Net kâr büyümesi | Aynı raporda cari YTD / önceki yıl aynı YTD - 1 | Yüksek | Bağlandı |
| `CURRENT_RATIO` | Cari oran | Dönen varlıklar / kısa vadeli yükümlülükler | Kontrollü yüksek | Hazır |
| `DEBT_TO_EQUITY` | Finansal borç/özkaynak | Faiz taşıyan borç / özkaynak | Düşük | Hazır |
| `NET_DEBT_TO_EBITDA` | Net borç/FAVÖK | Net borç / TTM FAVÖK yaklaşımı | Düşük | Tanım notuyla hazır |
| `CFO_TO_NET_INCOME` | Nakit dönüşümü | TTM faaliyet nakit akışı / TTM net kâr | Kontrollü yüksek | Hazır |
| `PRICE_TO_EARNINGS` | F/K | Piyasa değeri / TTM net kâr | Düşük | Piyasa verisi gerekli |
| `PRICE_TO_BOOK` | PD/DD | Piyasa değeri / özkaynak | Bağlamsal düşük | Piyasa verisi gerekli |
| `EV_TO_EBITDA` | FD/FAVÖK | Firma değeri / TTM FAVÖK yaklaşımı | Düşük | Piyasa verisi gerekli |
| `DIVIDEND_YIELD` | Net temettü verimi | Kaynak net nakit temettüsü / aynı kesit piyasa değeri | Yüksek | DataStore araştırma kesiti bağlı |

## Veri kaynaklarının ayrılması

### KAP finansal tabloları

Kârlılık, bilanço, finansal borç ve nakit akışı metriklerinin resmî kaynağıdır. Mevcut veri hattı yayımlanma zamanı, konsolidasyon kapsamı, sürüm ve düzeltme durumunu saklar.

### KAP karşılaştırmalı dönem sütunları

Karşılaştırmalı sütunlar financial_items modeline bağlandı. Başlıklarda cari ve önceki yılın kümülatif başlangıç/bitiş tarihleri doğrulanır. Cari ve karşılaştırmalı değer aynı satırdan alınır; ara dönemin üç aylık sütunları kümülatif sütunların yerine kullanılmaz. Kaynak, birim, dönem, sürüm ve rapor yayımlanma zamanı korunur. Karşılaştırmalı değerin düzeltilmiş olduğu ayrıca kanıtlanmadıkça is_restated benzeri bir kesinlik üretilmez.

Katalog 1.1.0 ile iki büyüme rasyosunun tanımı açıkça değişmiştir: Q1/Q1, H1/H1, Q3/Q3 ve FY/FY karşılaştırması kullanılır. Bunlar TTM büyümesi değildir. Aynı rapordaki iki YTD sütunu önceki yıl TTM'sini kanıtlamadığı için eski raporlarla TTM büyümesi oluşturulmaz. Her sonuç period_basis, catalog_version ve SAME_FILING_YTD_YOY bayrağını taşır. Diğer rasyoların TTM tanımı korunur; bunların farklı yayımlardaki enflasyon bazlarını uyumlaştırma işi ayrıca devam eder.

### Tarihsel piyasa verisi

ISCTR için banka düzeyindeki piyasa değeri, A/B/C sermaye gruplarının ayrı ham kapanışları ile kendi nominal sermaye/fiyat birimlerinden hesaplanan değerlerin toplamıdır. Tek C fiyatı banka toplam sermayesiyle çarpılmaz. F/K ve PD/DD, bankanın ana ortaklık kârı ve özkaynağıyla bu toplamı karşılaştırır; C grubuna özgü kâr dağıtımı oranı uydurulmaz. Bütün grupların kapanışı aynı seanstan olmalıdır. Eksik, eski veya doğrulanmamış bir sınıf girdisi toplamı bloke eder. Politika `config/issuer_valuation_profiles.json`, motor `src/ratios/issuer_market.py` içindedir. Güncel veri eksikleri ve tarihçe ayrıntıları `docs/capital_timeline_and_multiclass.md` dosyasındadır.

F/K, PD/DD ve FD/FAVÖK için hesaplama anındaki fiyat ve pay adedi gerekir. Veri sağlayıcı şu kuralları sağlamalıdır:

- Point-in-time zaman damgası
- Bedelli, bedelsiz, bölünme ve birleşmelerle tutarlı pay adedi
- İşlem günü takvimi
- Sinyal ile işlem fiyatı arasında geleceği görme hatası yaratmayan uygulama kuralı

### Şirket işlemleri ve sektör sınıflandırması

Toplam getirili backtest için temettü ve sermaye işlemleri ayrıca gerekir. Tarihsel sektör sınıflandırması `company_sector_history.csv` ve `finance.company_sector_history` ile bağlanmıştır. `Company.sector` güncel grubu kolay erişim için taşır; point-in-time backtest geçerlilik aralığı bulunan tarihçe tablosunu kullanır. Ayrıntılı uygulanabilirlik matrisi `docs/sector_profiles.md` dosyasındadır.

## Sektör kuralları

### Bankalar

`CURRENT_RATIO`, `DEBT_TO_EQUITY`, `NET_DEBT_TO_EBITDA`, `CFO_TO_NET_INCOME`, `NET_PROFIT_MARGIN` ve `EV_TO_EBITDA` genel sanayi tanımlarıyla kullanılmaz. Borç ve likidite bankanın işletme modelinin parçasıdır. ROE, ROA, F/K ve özellikle PD/DD yalnızca banka emsalleri içinde kullanılabilir. Daha sonra sermaye yeterliliği, takipteki kredi, net faiz marjı ve kredi/mevduat oranı eklenmelidir.

### Banka dışı finansal hizmetler

DSTKF faktoring şirketi olarak `financial_services` profilindedir. Bankalara benzer biçimde sanayi tipi cari oran, borç/özkaynak, net borç/FAVÖK, nakit dönüşümü ve FD/FAVÖK uygulanmaz. Özkaynak/aktif, takipteki alacak, net faiz marjı ve fonlama maliyeti daha sonra eklenmelidir.

### Sigorta şirketleri

Sanayi şirketi borç, likidite ve nakit dönüşüm oranları kullanılmaz. ROE, ROA, F/K ve PD/DD sigorta emsalleri içinde değerlendirilebilir. Solvency/sermaye yeterliliği, bileşik oran ve prim büyümesi için ayrı sektör kataloğu gerekir.

### GYO'lar

F/K ve net kâr marjı gerçeğe uygun değer kazançlarından etkilenebilir; EV/FAVÖK ilk katalogda hariç tutulmuştur. NAD iskontosu ve FFO/AFFO tabanlı ölçüler sonraki sektör uzantısında eklenmelidir.

### Holdingler

Konsolide ve solo net nakit çok farklı olabilir. Mevcut veri setinde KCHOL ve SAHOL için solo rapor bulunmadığından standart borç/özkaynak, net borç/FAVÖK ve FD/FAVÖK devre dışıdır. PD/DD ve ROE dikkatle kullanılabilir; ana değerleme ölçüleri solo net nakit ve holding NAD iskontosu olacaktır.

### Havayolları

Kira yükümlülükleri net borcu önemli ölçüde etkiler. Standart Net Debt/EBITDA ve EV/EBITDA devre dışıdır. Şirketler arasında tutarlı lease-adjusted Net Debt/EBITDAR ve EV/EBITDAR tanımı kullanılacaktır. KAP toplam borçlanma satırı kira yükümlülüklerini içeriyorsa kira borcu ikinci kez eklenmez.

## Geçersizlik kuralları

- Negatif veya sıfır net kâr için F/K ve nakit dönüşüm oranı `NULL` olur.
- Negatif veya sıfır özkaynak için ROE, borç/özkaynak ve PD/DD `NULL` olur.
- Negatif veya sıfır FAVÖK için Net Borç/FAVÖK ve FD/FAVÖK `NULL` olur.
- Önceki aynı kümülatif dönem hasılatı veya net kârı sıfır/negatifse büyüme yüzdesi üretilmez. Zarardan kâra dönüş ayrı bir `TURNAROUND` bayrağıdır.
- Cari oran ve nakit dönüşümündeki aşırı yüksek değerler doğrudan üstünlük kabul edilmez; skor katmanında üst kuyruk sınırlandırılır.

## Ham rasyo motoru

Motor üç açık katmandan oluşur:

1. `src/ratios/metrics.py`, KAP raporlarını ve varsa piyasa verisini `as_of` anına göre süzer; sunum birimini gerçek para birimine çevirir ve TTM/bakiye metriklerini üretir.
2. `src/ratios/financial_ratios.py`, katalogdaki 12 formülü ayrı Python fonksiyonlarıyla hesaplar. Formül metni çalıştırılmaz ve `eval` kullanılmaz.
3. `src/services/calculate_raw_ratios.py`, sabit şirket evrenini toplu çalıştırır ve pandas ile okunabilir ayrıntılı CSV üretir.

Her sonuç şu denetim izini taşır:

- Hesaplama anı, kullanılan rapor dönemi ve yayımlanma zamanı
- Konsolide/solo kapsam
- Ham girdi değerleri, para birimleri ve her girdinin türetim yöntemi
- KAP rapor kimlikleri ve piyasa kaynak kimliği
- Sektör/profil, sonuç durumu ve uyarı bayrakları

### Sonuç durumları

| Durum | Anlam |
|---|---|
| `OK` | Formül bütün kontrollerden geçerek hesaplandı. |
| `NOT_APPLICABLE` | Rasyo şirketin sektör profiline ekonomik olarak uygulanmıyor. |
| `MISSING_INPUT` | Zorunlu metrik yok; eksik değer sıfıra çevrilmedi. |
| `INVALID_DENOMINATOR` | Payda veya formülün ekonomik geçerlilik koşulu bozuk. |
| `STALE_DATA` | Rapor veya piyasa verisi izin verilen yaş sınırını aşıyor. |
| `CURRENCY_MISMATCH` | Aynı formülde farklı para birimleri karıştırılacak. |
| `SCOPE_MISMATCH` | Sektör ya da konsolidasyon kapsamı profil kuralıyla uyuşmuyor. |

### Uyarı bayrakları

| Bayrak | Anlam |
|---|---|
| `SECTOR_CAUTION` | Rasyo açık olmakla birlikte sektör profilinde dikkatle yorumlanmalı. |
| `SECTOR_EXTENSION_PENDING` | GYO, holding veya havayolu için özel sektör metriği henüz eklenmedi. |
| `CROSS_RELEASE_TTM` | TTM değeri üç ayrı rapor yayımından türetildi. |
| `CROSS_RELEASE_AVERAGE` | Ortalama bakiye cari ve bir yıl önceki ayrı raporlardan türetildi. |
| `APPROXIMATE_EBITDA` | FAVÖK, faaliyet kârı + amortisman yaklaşımıyla hesaplandı. |
| `REPORTED_COMPARATIVE` | Büyüme girdisi aynı raporla verilen karşılaştırmalı değerden geldi. |
| `SAME_FILING_YTD_YOY` | Cari ve önceki aynı kümülatif dönem aynı gelir tablosundan karşılaştırıldı. |
| `TURNAROUND` | Önceki zarar cari kâra döndü; yanıltıcı büyüme yüzdesi üretilmedi. |

`CROSS_RELEASE_TTM` ve `CROSS_RELEASE_AVERAGE`, özellikle TMS 29 uygulanan dönemlerde satın alma gücü karşılaştırmasının ayrıca gözden geçirilmesi gerektiğini belirtir. Karşılaştırmalı KAP sütunları modele eklendiğinde aynı rapor içindeki düzeltilmiş değerler tercih edilmelidir.

### Çalıştırma

```powershell
python -m scripts.calculate_raw_ratios `
  outputs/BIST30_KAP_2025-10-23_asof_2026-10-23 `
  --as-of 2026-10-23T23:59:59+03:00 `
  --output outputs/raw_ratios.csv
```

Piyasa verisi ve karşılaştırmalı KAP sütunları verilmediyse bunlara bağlı rasyolar açıkça `MISSING_INPUT` kalır.

## Kaynaklar

- [CFA Institute Financial Ratio List](https://www.cfainstitute.org/sites/default/files/-/media/documents/support/programs/cfa/cfa_program_level_ii_financial_ratio_list.pdf)
- [CFA Institute Financial Analysis Techniques](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/financial-analysis-techniques)
- [IFRS Foundation IAS 7 Statement of Cash Flows](https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/)
- [Aswath Damodaran Financial Measures and Ratios](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/definitions.html)
- [BIS Bank Valuation and Price-to-Book Ratios](https://www.bis.org/publications/bank-valuation-and-price-to-book-ratios-pbrs)
- [EIOPA Solvency II](https://www.eiopa.europa.eu/browse/regulation-and-policy/solvency-ii_en)

## Sonraki geliştirme

Karşılaştırmalı dönemler ve aynı dönem büyüme hesabı bağlandı. Tarihsel ham fiyat/pay adedi doğrulaması bekliyor; doğrulanmamış piyasa girdileri UNVERIFIED_INPUT ile bloke edilmeye devam eder. Sonraki veri işi diğer rasyoların TTM bileşenlerini karşılaştırılabilir enflasyon temeline taşımaktır.
