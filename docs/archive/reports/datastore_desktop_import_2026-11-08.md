# Masaüstü DataStore dosyalarının aktarımı — 8 Kasım 2026

Bu rapor kimlik eşleştirmesinden önceki aktarımı kaydeder. Sonraki KOZAL/TRALT
çalışmasıyla güncel toplam 390 aylık ve 7.560 günlük kayıttır;
[güncel rapor](datastore_kozal_identity_2026-11-08.md).

Kullanıcının `Desktop/GÜNLÜK_KAPANIŞ_FİYAT` ve `Desktop/ŞİRKEY_AYLIKLARI`
klasörleri incelendi. Eksik iki ay sonradan Downloads klasöründen tamamlandı.
Dosyalar taşınmadı veya değiştirilmedi. Değişmemiş kaynak
kopyaları ve dosya hashleri `outputs/datastore_desktop_20261108` altında saklandı.
Bu yerel kaynak arşivi Git deposuna dahil değildir.

## Veritabanındaki sonuç

| Veri | Eklenen | Önceden mevcut olup korunan | Son toplam |
|---|---:|---:|---:|
| Aylık değerlemeler | 379 | 0 | 379 |
| Günlük fiyatlar | 6.836 | 493 | 7.329 |

Günlük kayıtlar **23 Ekim 2025–23 Ekim 2026** arasında 252 gözlenen işlem
tarihini kapsar. Günlük ürünün Ekim 2025–Ekim 2026 paketlerinin tamamı klasörde
mevcuttu. Eylül 2025 günlük dosyasının kayıtları fiyat tarih filtresi dışında
kaldı. Bu sayım resmi borsa takvimiyle bağımsız tamlık onayı değildir.

Ekim 2026 dosyasının SHA-256 özeti mevcut kaynağın özetiyle birebir eşleşti:
`ae7842a2674f78758074c970d55532059a236d0010c5a6bfb441dfa5c273cb78`.
Mevcut 493 günlük kayıt yeniden oluşturulmadı veya değiştirilmedi.

## Aylık değerleme kapsamı

| Kaynak tarihi | Kayıt |
|---|---:|
| 30.09.2025 | 30 |
| 31.10.2025 | 30 |
| 30.11.2025 | 29 |
| 31.12.2025 | 29 |
| 31.01.2026 | 29 |
| 28.02.2026 | 29 |
| 31.03.2026 | 29 |
| 30.04.2026 | 29 |
| 31.05.2026 | 29 |
| 30.06.2026 | 29 |
| 31.07.2026 | 29 |
| 31.08.2026 | 29 |
| 30.09.2026 | 29 |

İlk aktarımda bulunmayan `degoran_M_202510.zip` ve `degoran_M_202606.zip`
kullanıcının daha sonra paylaştığı Downloads kopyalarından eklendi. Ekim 2025'ten
30, Haziran 2026'dan 29 olmak üzere **59 yeni aylık kayıt** kaydedildi.
Gerekli Eylül 2025–Eylül 2026 aralığında **13 ayın tamamı artık mevcut**.
Ağustos 2025 dosyası incelendi, tarih filtresi nedeniyle değerleme tablosuna
alınmadı. Eksik aylar önceki ay verisiyle veya gelecek dosyayla doldurulmadı.

Sabit 30 yatırım şirketi korunur. KOZAL eski koduyla eşleşmeyen dönemlerde
eksik olarak raporlanır; TRALT koduna tarihli kimlik kanıtı olmadan otomatik
eşleme yapılmadı. Gün bazındaki eksikler kaynak manifestinde bulunur. Kaynakta
diğer şirketlerin bulunması yatırım veya emsal evrenini genişletmedi.

## Kaynak biçimi için gereken uyarlamalar

- 2025 düzenindeki parasal alanlar `Bin TL`'den tam TRY'ye dönüştürüldü.
- 2026'nın 13 sütunlu pay tablosunda tutarlar zaten tam TRY; tekrar 1000 ile
  çarpılmadı. Ocak 2026 özkaynak tutarları AEFES, AKBNK, GARAN, BIMAS ve MGROS'un
  o tarihte yayımlanmış KAP kalemleriyle birebir eşleşti. Kanıtın detayları
  yerel `valuation_unit_checks.json` dosyasındadır. Bu birim kontrolü, bütün
  finansal alanların muhasebe kapsamının doğrulandığı anlamına gelmez.
- Ocak 2026'daki virgüllü binlik ayraçlar ile sonraki sayısal Excel hücreleri
  ayrı ve açık kurallarla okundu. `HY` hesaplanamayan değer olarak korundu;
  `VY` ve sıfırla birleştirilmedi.
- Bir XLSX yanında `readme.txt` bulunan ZIP'ler desteklendi; açıklama dosyası
  orijinal arşivde ve hash sicilinde korundu.
- Gerçekte dolu iken boyutu `A1:A1` bildirilen Excel dosyalarında gerçek hücreler
  okundu; kaynak Excel'e yazılmadı.

## Haziran 2025 örneğinin kaldırılması

Kullanıcının açık talebiyle yalnız **30 Haziran 2025**, kaynak kimliği
`03359d81b685a14e4a2201d2d7a5c9c2992f4f52b0c4863d9d1e290e7c31ee3c`
olan **30 aylık değerleme kaydı** yeni aktarımın geri okuma kontrolünden sonra
veritabanından silindi. Silinen kayıtların yedeği yerel arşivde
`removed_june_2025_backup.json` adıyla tutuldu. Kaynak kimliği/sicili ve orijinal
dosya kopyaları izlenebilirlik için korundu. Diğer finansal/KAP tablolarına
silme veya güncelleme uygulanmadı.

## Kontroller

**259 test ve 170 alt test geçti.** Yeni tarih filtresi, tam TRY düzeni,
metin/sayısal tarih hücreleri, hatalı Excel boyutu, açıklama içeren ZIP ve
gruplandırılmış sayılar test edildi.

İlk aktarımda veritabanından 320 aylık ve 7.329 günlük kaydın tüm sayısal alanları ve kaynak
kayıt içerikleri geri okunarak aktarılan değerlerle birebir karşılaştırıldı.
Şirket/tarih anahtarında yinelenen kayıt sayısı sıfır. Korunan fiyatlarda
tanımlı OHLC/işlem miktarı kalite bayrakları yok. Kayıtların statüsü
`SOURCE_REPORTED`, düzeltme türü `UNKNOWN`; bilinmeyen yayımlanma ve
kullanılabilirlik tarihleri NULL olarak kaldı. Kontrol bu statüleri yükseltmez.

Yerel sonuçlar: `manifest.json`, `coverage_summary.json`, `database_receipt.json`,
normalleştirilmiş CSV'ler, kaynak kopyaları, birim kontrolü ve silme yedeği.
Mevcut finansal kalite stratejisinin ağırlıkları, skorları ve seçimleri değişmedi.

Eksik iki ayın ek aktarımı `outputs/datastore_missing_months_20261108` altında
ayrı kaynak arşivi ve manifestle tutulur. Yeni 59 kaydın bütün sayısal alanları
ve kayıt içerikleri PostgreSQL'den geri okunarak birebir karşılaştırıldı.
13 aylık **379 kaydın birleşik çıktısı** bu klasörde `all_monthly_valuations.csv`
olarak bulunur. Günlük toplam 7.329 olarak korundu, aylık şirket/tarih anahtarında
yinelenen kayıt bulunmadı ve Haziran 2025 örneği geri eklenmedi.
