# BIST DataStore dosyalarının içeri alınması

Bu hat yerel kaynak dosyalarını normalleştirilmiş CSV ve kaynak manifestine
aktarır. Kaynak dosyaların değişmemiş kopyalarını çıktıda saklar. İsteğe bağlı
`--database` ile PostgreSQL'e de kaydeder. Finansal kalite skorları ve doğrulanmış
piyasa verisi sicilleri korunur.

## Desteklenen örnek biçimleri

- Aylık değerleme: `oranYYYYMM.xlsx` veya bir XLSX ve isteğe bağlı `readme.txt` içeren
  `degoran_M_YYYYMM.zip`. 2025'in eski `Bin TL` düzeni ile 2026'nın 13 sütunlu,
  pay kodlu, tam TL düzeni ayrı başlık kontrolleriyle okunur. Eski `.xls` ve henüz örneği
  incelenmemiş değerleme CSV biçimleri desteklenmiş sayılmaz; açık hata verir.
- Günlük fiyat: `PP_GUNSONUFIYATHACIM.M.YYYYMM.csv` veya tek CSV içeren ZIP.
  Noktalı ondalık sayı, noktalı virgül ayraç, Türkçe başlık ve varsa ikinci
  İngilizce başlık desteklenir. UTF-8/BOM ve CP1254 okunabilir.
- Klasörler verildiğinde yalnız ilgili ürünün ad kalıbına uyan dosyalar seçilir.
  ZIP'ler dışarı açılmaz; veri üyesi bellekte okunur, açıklama dosyası kaynak
  arşivinde korunur. Birden fazla veri üyesi reddedilir. Kaynak boyutu sınırlıdır.
  Gerçekte dolu olmasına rağmen boyutu `A1:A1` bildiren 2026 Excel dosyalarında
  gerçek hücreler okunur; dosyanın kendisi değiştirilmez.

## Örnek dosyalarla çalıştırma

Proje sanal ortamındaki bağımlılıkları `requirements.txt` ile kurun.
Excel okumak için `openpyxl` gereklidir; yeni Excel dosyası yazılmaz.

```powershell
.\.venv\Scripts\python.exe -m scripts.import_datastore `
  --valuations outputs/datastore_sample_202506/oran202506.xlsx `
  --prices "C:\Users\HALİL\Downloads\PP_GUNSONUFIYATHACIM.M.202610.csv" `
  --output outputs/datastore_import_sample_v2
```

Orijinal ZIP mevcutsa `--valuations` doğrudan ZIP yolunu kabul eder. İlk ZIP
Downloads altında artık bulunmadığından örnek denemede önceden çıkarılmış,
SHA-256 özeti kayıtlı, değişmemiş Haziran 2025 XLSX kopyası kullanıldı.

## Diğer aylar geldiğinde

Dosyaları ürün bazında iki klasörde tutmak yeterlidir. Komutu proje kökünden
çalıştırın; klasör yollarını kendi konumlarınıza göre değiştirin:

```powershell
.\.venv\Scripts\python.exe -m scripts.import_datastore `
  --valuations "C:\Users\HALİL\Downloads\bist_degerleme" `
  --prices "C:\Users\HALİL\Downloads\bist_gunluk" `
  --price-start 2025-10-23 --price-end 2026-10-23 `
  --valuation-start 2025-09-01 --valuation-end 2026-09-30 `
  --output outputs/datastore_full_v1
```

Fiyat tarih sınırları dahilidir; varsayılanlar mevcut araştırmanın bu iki
tarihidir. Aylık değerlemeler kaynak tarihleriyle saklanır; ayrı ve isteğe bağlı
`--valuation-start` / `--valuation-end` sınırlarıyla filtrelenir. Fiyat tarih aralığı
aylık değerlere uygulanmaz, ay sonu ayın 23'üne taşınmaz. Yeni çıktı klasörü kullanmak zorunludur;
önceki veri setinin üzerine yazılmaz. Her çalıştırma verilen dosyaların birleşik
bir görüntüsünü oluşturur; eski çıktıya sessiz ekleme yapmaz.

Varsayılan evren sektör kataloğundaki sabit 30 yatırım şirketidir; onaylı beş
emsal otomatik yatırım evrenine alınmaz. Araştırma için `--tickers AEFES ASELS`
veya tüm uygun kaynak kayıtları için `--all-securities` kullanılabilir.

## Çıktılar ve anlamları

| Dosya | İçerik |
|---|---|
| `monthly_valuations.csv` | Tarih, pay kodu, şirket adı, tam TL piyasa değeri/kâr/temettü/özkaynak, kaynak F/K–PD/DD–TV ve eksik alanlar |
| `datastore_daily_prices.csv` | Günlük açılış/yüksek/düşük/kapanış, önceki kapanış, işlem hacmi/miktarı, kaynak şirket işlemi ve durdurma kodları |
| `manifest.json` | Şema sürümü, aktarım zamanı, kaynak hashleri, filtreler, dosya ve gözlenen gün bazında evren kapsamı |
| `sources/` | Hash ile adlandırılmış, değişmemiş orijinal dosya kopyaları |

Her kayıtta `source_id`, `source_row` ve `raw_fields_json` vardır; manifest bu
kimliği kaynak dosyasına ve XLSX sayfasına/ZIP üyesine bağlar. Manifestteki
`imported_at` tarihsel yayımlanma zamanı değildir. Eski `Bin TL` dosyalarının
parasal alanları 1000 ile çarpılarak tam TRY'ye çevrilir. Yeni 2026 pay tablosu
tam TRY'dir; yeniden 1000 ile çarpılmaz. F/K ve PD/DD çarpan, TV yüzde puanı
olarak korunur. `source_unit_multiplier` kaynağın birimini anlatır; normalleşmiş
`*_try` alanlarına tekrar uygulanmaz.

`VY`/`---`/boş ve hesaplanamayan `HY` değerler boş sayısal alan olarak yazılır;
orijinal işaretleri ve bu anlam farkı ayrıca saklanır. Gerçek sıfır ve negatif kâr korunur.
Günlük fiyatlarda eksik/sıfır/negatif veya tutarsız OHLC ve negatif işlem miktarı
kalite bayrağı üretir; veri uydurulmaz. Bu bayraklar işlem fiyatı seçerken ayrıca
ele alınmalıdır. Aylık kaynak oranları yeniden hesaplanıp kaynağın üzerine yazılmaz.

Günlük fiyatlarda yalnız `.E` ve `MSPOTEQT` kayıtları seçilir; `.AOF`, varant,
rüçhan vb. başka kayıtlar fiyat satırıyla birleştirilmez. Orijinal dosyada korunurlar.
Yalnız tarihli resmî kanıtla tanımlanmış kod eşleştirmeleri uygulanır.
`config/datastore_ticker_history.toml` kuralına göre 24 Kasım 2025'ten itibaren
TRALT, sabit yatırım evreninin KOZAL şirket kimliğine bağlanır. Kaynak
`instrument_code` ve ham alanlar korunur; eşleştirilen kayıtlar ayrıca
`identity_mapping_json` taşır. Daha eski TRALT tarihleri bu kuralla eşlenmez.
Kapsam, dosyada gözlenen tarihlere göredir; henüz resmi işlem
takvimiyle tamlık onayı değildir.

Tüm kayıtlar `SOURCE_REPORTED`, fiyat düzeltme türü `UNKNOWN` durumundadır.

12 Kasım takip incelemesinde mevcut 7.560 günlük OHLC kaydının türü, resmî
bülten tanımları ve kaynak hash'leriyle ayrı bir katmanda `RAW_TRADED` olarak
onaylandı. Orijinal `UNKNOWN` alanı değiştirilmedi. Bu onay tarihsel yayımlanma
saatini veya başka bir dosyayı kapsamaz.
[Fiyat ve temettü politikası raporu](archive/reports/portfolio_price_dividend_policy_2026-11-12.md).
`published_at` ve `available_at` bilinmiyorsa boştur; finansal rapor dönemi ve
solo/konsolide kapsamı tahmin edilmez. Düzeltilmiş fiyat sütunu yaratılmaz.
Bu nedenle çıktı mevcut `DailyPriceBar` dosya biçimi gibi davranmaz ve mevcut
doğrulama kapısını aşmaz. İşlem motoruna bağlama ve tarihli kullanılabilirlik
kanıtı ayrı adımdır. Kaynaktaki şirket işlemi kodu tek başına temettü tutarı,
bölünme katsayısı veya bunların tanımı değildir.

Aynı dosyanın aynı içerikli kopyası bir kez alınır. Farklı içerikli dosyalarda
aynı tarih/pay anahtarı varsa işlem durur; ilk/son dosyayı sessizce seçmez.
Hatalı başlık, belirsiz birim, sonlu olmayan sayı, tutarsız paket ayı ve arşiv
üyeleri açık hata üretir. Kaynak okuma ile çıktı yazımı arasında değişirse
yayınlama durur; tamamlanmamış çıktı klasörü yayımlanmaz.

## Örnek sonuç ve doğrulama

Haziran 2025 değerleme örneği: 30 yatırım kodunun tamamı, 30 kayıt.
Ekim 2026 günlük örneği: kaynakta 21 tarih; 23 Ekim sınırına kadar 17 gözlenen
günde 29 kod, 493 kayıt. KOZAL eksik; korunan 493 fiyat kaydında OHLC/işlem
miktarı kalite bayrağı yok. Bu kontrol fiyat düzeltme türünü veya şirket
işlemlerini doğrulamış değildir.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_datastore_import.py -q
```

8 Kasım 2026 kontrolü: yeni aktarım testleri dahil tüm projede **253 test ve
168 alt test geçti**. Tam kontrol, geçici dosyalar için proje içindeki yeni bir
klasörü `--basetemp` ile kullanarak çalıştırıldı.

## PostgreSQL kaydı

Önce yeni tabloları ekleyin:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Ardından yukarıdaki aktarım komutuna `--database` ekleyin. Bağlantı mevcut
`DATABASE_URL` ayarından okunur; parola komuta veya kaynak dosyalarına yazılmaz.

Üç ayrı tablo kullanılır:

- `finance.datastore_sources`: kaynak dosyasının SHA-256 kimliği ve kaynak bilgileri.
- `finance.datastore_monthly_valuations`: tarihli değerlemeler ve sorgulanabilir sayısal alanlar.
- `finance.datastore_daily_prices`: tarihli fiyat/hacim alanları ve düzeltme durumu.

Her fiyat/değerleme kaydı kaynak tablosuna bağlıdır. Finansal tutarlar PostgreSQL
`NUMERIC` türünde, ek bilgiler JSON olarak saklanır. Bilinmeyen yayımlanma ve
kullanılabilirlik tarihleri SQL NULL kalır. `SOURCE_REPORTED` durumu korunur.
Kod eşleştirmesi nedeniyle şirket veya yatırım evreni otomatik değiştirilmez.

Aynı kaynak, tarih ve işlem kodu tekrar verilirse aynı kayıt çoğaltılmaz.
İlk aktarım dar bir tarih/şirket filtresiyle yapılmışsa daha geniş bir aktarım
aynı kaynağın kalan kayıtlarını ekleyebilir. Mevcut anahtardaki içerik farklıysa
üzerine yazmak yerine hata verilir. Farklı kaynak hashleri tarihsel sürümler
olarak ayrı tutulur; otomatik son sürüm seçimi yapılmaz.

Veritabanı yazımı tek transaction'dır: hata olduğunda bu aktarımın veritabanı
değişiklikleri geri alınır. Önceden oluşturulan yerel CSV çıktıları saklanır.
Yeni tabloları oluşturan migration ayrı işlemdir. Bu kaynak tablolarına kayıt,
veriyi otomatik olarak finansal kalite skoru veya getiri motoruna bağlamaz.

8 Kasım 2026: migration `d91e34b0c8a2` yerel PostgreSQL'e uygulandı. Örneklerden
30 aylık değerleme ve 493 günlük fiyat kaydı, iki kaynak kimliğiyle kaydedildi.
523 kaydın sayısal alanları veritabanından geri okunarak kaynak okuyucusunun
Decimal değerleriyle birebir karşılaştırıldı. Aynı aktarım tekrarlandığında
yeni kayıt sayısı sıfır oldu. Bu kontrol kaynak doğrulama statüsünü değiştirmez.
Veritabanı testleri dahil **257 test ve 168 alt test geçti**.

Sonraki masaüstü toplu aktarımında Haziran örneği kaldırıldı. Kod eşleştirmesinden
önce kapsam 379 aylık ve 7.329 günlük kayıttı; 13 aylık dosya aralığı
tamamlanmıştı. Ayrıntılar
[8 Kasım toplu aktarım raporunda](archive/reports/datastore_desktop_import_2026-11-08.md).
Yeni biçim uyarlamaları dahil 259 test ve 170 alt test geçti.

KOZAL/TRALT tarihli eşleştirmesiyle güncel toplam **390 aylık ve 7.560 günlük**
kayıttır. Her ay ve her gözlenen işlem tarihinde sabit 30 şirket de bulunur.
265 test ve 170 alt test geçti. [Kimlik eşleştirme raporu](archive/reports/datastore_kozal_identity_2026-11-08.md).

Kimlik politikası, resmî Borsa İstanbul PDF'sinin `outputs/datastore_ticker_evidence/`
altındaki kopyasını kullanıldığı anda SHA-256 ile kontrol eder. Bu arşiv Git dışında
olduğundan yeni bilgisayarda yapılandırmadaki URL'den aynı dosya geri konmalıdır.
Kanıt eksik veya değişmişse eşleştirme durur; başka kod için varsayım üretilmez.
Politika sürümü ve özeti manifestte, kullanılan kural ve kanıt her eşleştirilmiş
kayıtta yer alır. İki işlem kodu aynı şirket/tarih anahtarına düşerse çift kayıt
oluşturmak yerine hata verilir. Eski kodlu kayıtların içerikleri değiştirilmez.
