# KOZAL / TRALT kimlik eşleştirmesi — 8 Kasım 2026

## Resmî kanıt ve tarih

Borsa İstanbul'un **12 Kasım 2025 tarihli, 41008 sayılı duyurusu**, ilk sayfada
Koza Altın İşletmeleri A.Ş. / Türk Altın İşletmeleri A.Ş. için işlem kodunun
**24 Kasım 2025'ten itibaren KOZAL'dan TRALT'a** değişeceğini belirtir.
[Resmî PDF](https://www.borsaistanbul.com/files/duyuru-41008-TR.pdf).

21 Kasım 2025 saat 09:31:07 tarihli [KAP bildirimi](https://www.kap.org.tr/tr/Bildirim/1518695)
de aynı pay kodu geçiş tarihini açıkça teyit eder. Bu bildirim varantlarla ilgili
olsa da dayanak payın kod değişikliğini ayrıca belirtir; eşleştirmenin asıl
dayanağı Borsa İstanbul'un doğrudan pay piyasası duyurusudur. Duyuru belge tarihi
ile KAP yayımlanma zamanı ayrıdır; finansal veriye bir yayımlanma zamanı atanmaz.

PDF yerel olarak `outputs/datastore_ticker_evidence/duyuru-41008-TR.pdf` altında
korunur. SHA-256:
`365c3b5db7f6c8cf4b1e92134a73a578a7d2118c88ad5d80a381277544c5ec1b`.

## Uygulanan kural

Sabit yatırım evrenindeki şirket kimliği **KOZAL** olarak kalır. DataStore'da
24 Kasım 2025 ve sonrasında bildirilen TRALT kayıtları bu kimliğe bağlanır.
Kaynak `instrument_code`, şirket adı, ham alanlar ve sayısal değerler korunur.
Daha eski TRALT tarihleri bu kuralla eşlenmez; başka şirket kodları için varsayım
yapılmaz. Kuralda geçişin uygulanacağı tarih, teyit zamanı, resmî kaynak URL'leri
ve kanıt dosyasının hash'i bulunur.

- Politika: `config/datastore_ticker_history.toml`, sürüm 1.0.0.
- Okuyucu: `src/providers/datastore_identity.py`.
- Eşleştirme evren filtresinden önce uygulanır; böylece TRALT satırı KOZAL
  adayının verisi olarak içeri alınır.
- Yalnız eşlenen kayıtlara `identity_mapping_json` eklenir. Eski kodlu kayıtların
  daha önce kaydedilmiş içerikleri değişmez.
- Aynı şirket/tarih için iki kaynak kodunun birlikte tutulmasına izin verilmez.
- Kanıt dosyası eşleştirme sırasında hash ile kontrol edilir. Kaynak dosyalar
  ve kimlik kanıtı yerel arşivdir; Git'te kaynak URL/hash ve kod bulunur.

Gerçek günlük dosyalarda son eski kod **21 Kasım 2025 KOZAL.E**, ilk yeni kod
**24 Kasım 2025 TRALT.E** olarak bulundu. Tarih sınırı resmî duyuruyla eşleşir.

## PostgreSQL sonucu

| Gösterge | Önce | Sonra |
|---|---:|---:|
| Aylık değerleme kaydı | 379 | **390** |
| Günlük fiyat kaydı | 7.329 | **7.560** |
| KOZAL aylık kaydı | 2 | **13** |
| KOZAL günlük kaydı | 21 | **252** |

**11 aylık ve 231 günlük kayıt eklendi.** Önceden mevcut 23 KOZAL kaydı
çoğaltılmadı. Yeni kaynak kimliği gerekmedi; bunlar daha önce arşivlenmiş
dosyaların kod filtresi yüzünden alınmamış satırlarıdır.

Eylül 2025–Eylül 2026'nın **13 aylık tarihinin her birinde 30 şirket**;
23 Ekim 2025–23 Ekim 2026 arasındaki **252 gözlenen günlük tarihin her birinde
30 şirket** bulunur. Bu, kayıt/şirket kapsamıdır; her finansal alanın dolu veya
fiyatların şirket işlemleriyle düzeltilmiş olduğu anlamına gelmez. Resmi işlem
takvimine karşı bağımsız tamlık kontrolünün yerine geçmez.

Önceden kaydedilmiş 379 aylık ve 7.329 günlük kaydın içerikleri veritabanından
geri okunarak korunmuş olduğu kontrol edildi. KOZAL'ın tüm 265 kayıt içeriği ve
sayısal alanı kaynak okuyucusunun sonuçlarıyla birebir karşılaştırıldı. Şirket/tarih
anahtarında yinelenen kayıt yok; Haziran 2025 örneği geri eklenmedi. Finansal
kalite skorları, ağırlıkları, KAP verisi ve şirket sicili değiştirilmedi.

Kayıtlar `SOURCE_REPORTED`, fiyat düzeltme türü `UNKNOWN` olarak kalır; bilinmeyen
finansal yayımlanma/kullanılabilirlik zamanları NULL'dır. Doğrulanmış kimlik
eşleştirmesi finansal tutarlara veya fiyat düzeltmelerine doğrulama onayı yaymaz.

## Kontroller ve güncel yerel veri seti

**265 test ve 170 alt test geçti.** Yeni testler geçiş gününü, eski/yeni kod
sınırını, ham kodun korunmasını, evren filtresinden önce eşlemeyi, bozuk/eksik
kanıtı, çakışan kuralları ve aynı şirket/günde iki kodun reddini kapsar.

Güncel birleşik veri seti: `outputs/datastore_identity_complete_20261108`.
Aylık/günlük CSV'ler, bütün ham kaynak kopyaları, kimlik kanıtı/politika kopyası,
`manifest.json`, `coverage_summary.json` ve `database_receipt.json` bu klasördedir.
Önceki aktarım klasörleri tarihsel görüntüler olarak korunur; bu yeni klasör
kimlik eşleştirmesi tamamlanmış güncel görüntüdür.
