# PostgreSQL bağlantılı rasyo motoru

8 Kasım 2026. Rasyo kataloğu **1.3.0 / 13 rasyo**, sektör profilleri 1.1.0.

## Ne eklendi?

- `DIVIDEND_YIELD`: kaynakta bildirilen net nakit temettü / aynı kaynak
  kesitinin piyasa değeri. Diğer `percent` rasyoları gibi ondalık oran saklanır:
  `0.025 = %2,5`. DataStore'un `TV (%)` alanı karşılaştırılırken 100'e bölünür;
  kaynaktaki sayı ayrıca değişmeden gösterilir.
- `src/providers/database_ratios.py`: PostgreSQL'deki KAP tablolarını mevcut
  `FinancialReportData` modeline dönüştürür; DataStore aylık/günlük kayıtlarını
  okur. Tarih, sürüm, kapsam, para birimi, birim ve karşılaştırmalı dönemleri korur.
- `src/services/database_ratios.py`: mevcut `RawRatioEngine` formüllerini
  kullanır; yeni bir paralel formül motoru oluşturmaz.
- `scripts/calculate_database_ratios.py`: tek komutla sonuç ve kontrol dosyaları.

Finansal kalite stratejisinin dokuz rasyosu ve ağırlıkları korunur. Temettü
verimi bu stratejiye otomatik ağırlık olarak eklenmez. Hesaplama PostgreSQL'i
salt okunur kullanır; kaynak tutarlar veya önceki skor dosyaları güncellenmez.

## İki kullanım biçimi

Varsayılan `historical`, yalnız tarihsel kullanılabilirliği ve gerekli girdileri
onaylı hesaplara sayısal sonuç verir. DataStore kesitlerinin yayımlanma zamanı
ve finansal kapsamı henüz tamamlanmadığından bunlara dayanan değerlemeler
`UNVERIFIED_INPUT` kalır. Aktarım zamanı yayımlanma zamanı değildir.

`research`, aylık kaynak kesitindeki piyasa değeri, kâr, özkaynak ve temettüyü
birlikte kullanarak F/K, PD/DD ve temettü verimini yeniden hesaplar. Sayısal
sonuçlar **RESEARCH_ONLY** durumundadır. Aynı satırdaki kaynak oranlarıyla
karşılaştırılabilir; mevcut skor motoru yalnız `OK` aldığı için bu araştırma
değerleri puanlamaya giremez. Eksik veya geçersiz girdiler yine ayrı durumdur.

KAP oranları her iki biçimde de mevcut ölçüm, kapsam ve tarih kurallarından
geçer. DataStore tutarları KAP'ın finansal kalite girdilerinin üzerine yazılmaz.
Özellikle ISCTR satırı kaynak pay sınıfı değerlemesidir; banka toplamı diye
KAP konsolide özkaynağıyla birleştirilmez. FD/FAVÖK için aylık piyasa değeriyle
farklı kapsamlı KAP borç/FAVÖK verileri otomatik karıştırılmaz.

Yalnız `snapshot_date/session_date <= as_of` kaynakları seçilir. Açıkça bilinen
gelecek `published_at/available_at` kayıtları her iki modda dışlanır. Ay sonu
aynı ayın 23'üne taşınmaz. Aynı şirket ve son tarihte birden fazla kaynak
sürümü varsa otomatik son indirilen seçimi yerine açık hata üretilir.

Günlük kapanış, önceki kapanış ve kod/tarih bilgileri bağlam tablosuna gelir.
Önceki kaynak kapanışına göre fiyat değişimi ayrıca tanı amacıyla hesaplanır;
bu temettülü toplam getiri değildir. Günlük fiyat tek başına doğrulanmış pay
adedi veya düzeltme türü üretmediği için buradan piyasa değeri uydurulmaz.

## Çalıştırma

Örnek kaynak karşılaştırması:

```powershell
.\.venv\Scripts\python.exe -m scripts.calculate_database_ratios `
  --as-of 2026-10-23T23:59:59+03:00 --mode research `
  --output outputs/database_ratios_example
```

Beş şirketin tarihsel kullanım kontrolü:

```powershell
.\.venv\Scripts\python.exe -m scripts.calculate_database_ratios `
  --as-of 2026-10-23T23:59:59+03:00 --mode historical `
  --tickers AEFES AKBNK BIMAS ISCTR KOZAL `
  --output outputs/database_ratios_historical_example
```

İsteğe bağlı `--valuation-date YYYY-MM-DD` belirli bir eski aylık kesiti seçer;
gelecek tarih kabul edilmez. Çıktı klasörü yeni olmalıdır. Sonuçlar:

- `raw_ratios.csv`: 13 rasyonun değeri, birimi, durumu, girdileri ve kaynakları.
- `source_comparisons.csv`: kaynak kesit tarihi, bildirilen oran, sonuç birimine
  dönüştürülmüş referans, yeniden hesaplanan oran, fark ve tolerans.
- `data_context.csv`: aylık kesit ile günlük fiyatın ayrı tarih/kod/kaynakları.
- `summary.json`: mod, durum/kontrol sayıları ve finansal kalem eşleştirme hash'i.

## Gerçek kaynak kontrolü

23 Ekim 2026 kesitinde DataStore karşılaştırmaları **30 Eylül 2026** dosyasına
aittir. Örnekler, yalnız gösterim için yuvarlanmıştır:

| Şirket | F/K | PD/DD | Net temettü verimi |
|---|---:|---:|---:|
| AKBNK | 5,2177 | 1,0728 | %2,7933 |
| BIMAS | 17,9321 | 2,4941 | %1,4217 |
| KOZAL / kaynak TRALT | 27,1994 | 2,6932 | %0,9508 |

Karşılaştırma toleransı, sonuç biriminde `1e-8 + abs(referans) * 1e-10`;
hesap ve kaynak tutarlar yuvarlanmaz. Bu iç aritmetik uyum kontrolüdür,
muhasebe kapsamı, şirket işlemleri veya tarihsel bilinirlik onayı değildir.
Temettü kaynağının tutarı önerilen/kararlaştırılan ödemeleri de kapsayabilir;
son 12 ayda fiilen ödenmiş nakit olay serisi sayılmaz.

## Eski KAP kalem kodlarının uyumu

Kontrolde PostgreSQL'de bazı kalemlerin eski `RAW_*` kodlarıyla durduğu görüldü.
Veriler okunurken mevcut `FinancialItemMapper`, saklanan orijinal kalem adlarına
yeniden uygulanır. Sayı, eksik hücre, kaynak, dönem ve rapor sürümü değişmez;
veritabanına yazılmaz. Aynı ada ait tekrarlar, orijinal eklenme sırası ve `__2`
gibi kodlarla korunur. Güncel eşleştirme dosyasının SHA-256 özeti sonuçta yer alır.

AKBNK ve BIMAS'ın 42 raporu mevcut yerel KAP okuyucusuyla karşılaştırıldı;
bu normalizasyon sonrası girdi değeri/karşılaştırmalı tutar farkı kalmadı.
Güncel raporlama bu bağlantıyı kullanır; ilk deneme çıktıları tarihsel tanı
dosyaları olarak korunmuştur.

Güncel örnek çıktısı: `outputs/database_ratios_final_20261108`.
Tarihsel mod kontrolü: `outputs/database_ratios_historical_20261108`.

## Tamamlanan doğrulama

30 şirket × 13 rasyo = **390 sonuç** üretildi. Durumlar: 195 `OK`,
86 `RESEARCH_ONLY`, 42 `UNVERIFIED_INPUT`, 54 `NOT_APPLICABLE`, 1 `MISSING_INPUT`
ve 12 `INVALID_DENOMINATOR`. Eksik ve geçersiz sonuçlara sayısal değer yazılmadı.

90 DataStore karşılaştırmasının **86 sayısal sonucu tolerans içinde eşleşti**;
sayısal uyuşmazlık yok. Diğer dört kayıt EKGYO, PETKM, PGSUS ve SASA'nın pozitif
olmayan kâr nedeniyle hesaplanmayan F/K'larıdır. Kaynakta da bunlar sayısal değildir.

AKBNK ve BIMAS için dokuz finansal kalite oranının **18 sonuç/durum karşılaştırması**
yerel KAP dosyalarından mevcut motorla üretilen referansla birebir eşleşti.
Beş şirketin tarihsel mod kontrolünde 15 DataStore değerlemesi `UNVERIFIED_INPUT`
kaldı; araştırma sonuçları onaylı tarihsel girdiye dönüştürülmedi.

Veritabanından 488 finansal rapor okundu. Eski etiketli 699 kalem mevcut eşleştirme
dosyasıyla okuma sırasında normalleştirildi; depolanan rakamlar ve raporlar
değiştirilmedi. **273 test ve 176 alt test geçti.** Temettünün sıfır/eksik/negatif
durumları, tarih sınırları, çakışan kaynak sürümleri, yüzde birimi, araştırma
sonuçlarının skor dışında kalması ve eski kalemlerin sayısal değerlerini koruması
ayrıca test edildi.

Yerel `validation_receipt.json` ve `financial_adapter_checks.json` sonuç
klasöründeki gerçek kaynak kontrollerini kaydeder. İlk tanı denemeleri yerine
yukarıda belirtilen `database_ratios_final_20261108` klasörü kullanılmalıdır.
