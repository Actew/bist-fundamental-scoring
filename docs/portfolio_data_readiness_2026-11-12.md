# Portföy ve getiri motoru: fiyat ve şirket işlemleri denetimi

**Takip çalışması:** Seçili yedi temettü takvimi daha sonra tamamlandı.
[KAP tutarları ve yeni denetim sonucu](cash_dividend_review_2026-11-12.md).
Aşağıdaki tablolar ilk kapsam denetiminin korunmuş başlangıç durumudur.

**Denetim:** 12 Kasım 2026. **İncelenen dönem:** 23 Ekim 2025–23 Ekim 2026.
**Sonuç:** Günlük fiyat kapsamı tamam. Temettü ve sermaye hareketlerinin
portföy etkisi tamamlanmadığı için toplam getiri hesabı henüz hazır değil.

## 1. Doğrulanan kapsam

Güncel yerel veri seti `outputs/datastore_identity_complete_20261108` kullanıldı.
Eski `outputs/market_data` fiyatları yalnız karşılaştırma için okundu. Kaynak
veri, veritabanı ve stratejiler değiştirilmedi. PostgreSQL işlemi salt okunurdu.

| Kontrol | Sonuç |
|---|---:|
| Sabit yatırım evreni | 30 şirket |
| Resmî tatil takvimine göre beklenen seans | 252 |
| Gözlenen seans | 252 |
| Günlük satır | 7.560 |
| Eksik şirket/seans | 0 |
| Mükerrer şirket/tarih anahtarı | 0 |
| Eksik, sıfır/negatif veya tutarsız OHLC | 0 |
| Negatif/sıfır hacim veya durdurma kontrolü sorunu | 0 |
| Ham kaynak hash kontrolü | 28/28 eşleşti |
| Yeniden ayrıştırılan günlük kaynaklarla farklı satır | 0 |
| PostgreSQL ile karşılaştırılan günlük satır | 7.560 |
| PostgreSQL/CSV içerik farkı | 0 |
| İkincil kaynakla karşılaştırılan kapanış | 7.560 |
| İkincil kapanış farkı (göreli tolerans 1e-8) | 0 |

Takvim Borsa İstanbul'un [2025 Pay Piyasası tatil tablosu](https://borsaistanbul.com/files/pay-piyasasi-2025-yili-tatil-tablosu.pdf)
ve [2026 Pay Piyasası tatil tablosu](https://borsaistanbul.com/files/pay-piyasasi-2026-yili-tatil-tablosu.pdf)
üzerinden bağımsız kuruldu. Yarım günler seans olarak korundu. İncelenen
dönemde 28 Ekim 2025, 19 Mart 2026 ve 26 Mayıs 2026 yarım günleri dahildir.
Bu kontrol olağan tatil takvimi kapsamındadır; özel piyasa/tek pay duruşlarının
ayrı bir olay siciliyle eksiksiz belgelendiği anlamına gelmez.

İkincil fiyat eşleşmesi veri bütünlüğü için ek kontroldür. Sağlayıcıların birbirinden
bağımsız olduğu veya fiyatların düzeltilmiş olduğu sonucunu tek başına vermez.
DataStore statüsü `SOURCE_REPORTED`, düzeltme türü `UNKNOWN` olarak korunuyor.

## 2. Hesaplamayı engelleyenler

### A. Şirket işlemi ayrıntıları

Günlük dosyalarda 30 nakit temettü ve 1 bedelsiz sermaye artırımı işareti
bulundu. Kodların anlamı resmî [DataStore format belgesinin](https://datastore.borsaistanbul.com/assets/files/DataStore_Veri_Bildirim_ve_Kabul_Formatlar%C4%B1.pdf)
3.1.12 bölümünden kontrol edildi: `06` nakit temettü, `03` bedelsiz sermaye
artırımı. Belge sürümü 1.4, tarihi 15 Haziran 2016'dır; mevcut kaynak alanlarıyla
uyumlu başvuru olarak kullanıldı, yeni bir veri onay statüsü oluşturulmadı.

31 işaretin tamamında portföye uygulanacak ayrı olay kaydı eksik:

- Temettüde fiyat birimi/pay başına brüt ve net nakit tutarı, hak kazanma ve
  ödeme tarihleri; seçilecek brüt/net politika ve nakdin portföye giriş zamanı.
- Bedelsizde pay çarpanı, geçerlilik tarihi, nominal/işlem birimi ve varsa
  küsurat uygulaması.
- Bedelli, birleşme, bölünme gibi başka türlerin bütün dönem için kapsandığını
  gösterecek olay envanteri veya açık yokluk/inceleme kaydı.

Aylık `net_cash_dividend_try` ve temettü verimi, tekil olayın pay başına ödeme
tutarı ve nakdin hesaba geçeceği tarih yerine kullanılamaz.

**BIMAS, 14 Mayıs 2026:** Önceki kapanış 813 TL, gün kapanışı 414 TL;
ham kapanış oranı yaklaşık **-%49,08**. Aynı satırda `03` işareti var.
Prototip sermaye geçmişinde de aynı tarihte 1,2 milyar TL aday sermaye kaydı
bulunuyor. Bu tutardan veya fiyat oranından otomatik pay çarpanı üretilmedi.
Lot/nakit düzeltmesi yapılmadan bu hareketin yatırım kaybı olarak raporlanması
yanlış olur. Kaynak ve hak kullanım koşulları ayrıca bağlanmalı.

### B. Fiyat düzeltme türü

7.560 satırın tamamında `price_adjustment=UNKNOWN`. BIMAS örneği geçmişe dönük
bedelsiz düzeltmesi uygulanmamış fiyat davranışı gösteriyor. Bütün serinin ham,
bölünme düzeltilmiş veya toplam getiri serisi olarak genel kabulü için kaynak
sözleşmesi ve olay bazlı uzlaştırma gerekli. Modelde şu iki yoldan biri açıkça
seçilmeli: ham fiyat + ayrı lot/nakit olayları veya tanımı doğrulanmış getiri
serisi. Aynı temettü/bedelsiz etkisi iki kez işlenmemeli.

### C. SASA'nın sermaye olaylarının portföy anlamı

Mevcut KAP/MKK sermaye zaman çizelgesinde SASA için 12 Mayıs, 9 Haziran ve
6 Temmuz 2026 tarihli üç tamamlanmış sermaye olayı bulunuyor. Günlük fiyat
dosyasında bu tarihlerde ayrı bir özsermaye hali işareti görünmüyor.
Bu durum tek başına kaynak hatası sayılmadı. Şarta bağlı veya belirli hak
sahiplerine yapılan ihraç, mevcut yatırımcının lotunu sermaye oranında otomatik
artırmaz. Bu üç olayın mevcut pay sahibine etkisi ayrı sınıflandırılmalı.

### D. Tarihsel sinyal geçerliliği

İncelenen seçimler `research_balanced_scores_20261108` çıktısından alındı.
Çıktı `research_only=true`, `historical_validated=false` diyor. Aylık değerleme
kesitinin geçmişte hangi anda erişilebilir olduğu tamamlanmış sayılmıyor.
Günlük fiyatların dolu olması finansal sinyallerin tarihsel geçerliliğini
doğrulamaz. Simülasyon geliştirilirken araştırma statüsü raporda korunmalı.

### E. Dönem sonu sınırı

13 kesitin 12'si için kesim gününden sonraki ilk seansta seçilen beş şirketin
fiyatı mevcut. **23 Ekim 2026 sinyalinin sonraki seansı 26 Ekim 2026**;
fiyat arşivi 23 Ekim'de bittiği için bu son sinyalin işlemi ve sonrası
hesaplanamaz. Bu, dönem içi eksik seans değildir. Dönem sonunu terminal
değerleme olarak tanımlamak veya son seçimin getirisini ölçmek için sonraki
veriyi sağlamak gerekir. Mevcut arşiv dışına getiri uzatılmadı.

## 3. Mevcut seçimlerde öncelikli 7 olay

Aşağıdaki liste, kayıtlı araştırma seçimlerinin sonraki ilk seansta eşit
ağırlıkla alındığı varsayımı altında olası elde tutma dönemleriyle kesişen
olaylardır. Gerçekleşmiş işlem veya hesaplanmış nakit akışı değildir.
Giriş günündeki hak kullanımı yeni alıcıya yazılmadı; çıkış günündeki olay
önceki kapanıştan taşınan pozisyonla ilişkilendirildi.

| Şirket | Olay tarihi | İlgili sinyal |
|---|---|---|
| ASELS | 25 Kasım 2025 | 23 Kasım 2025 |
| FROTO | 3 Aralık 2025 | 23 Kasım 2025 |
| FROTO | 16 Mart 2026 | 23 Şubat 2026 |
| GARAN | 7 Nisan 2026 | 23 Mart 2026 |
| TUPRS | 30 Eylül 2026 | 23 Eylül 2026 |
| KOZAL/TRALT | 6 Ekim 2026 | 23 Eylül 2026 |
| ASTOR | 15 Ekim 2026 | 23 Eylül 2026 |

Bu yedisi nakit temettüdür. İlk araştırma portföyü için kaynak tamamlama
önceliği bunlar olabilir. Diğer olaylar, strateji veya seçim değiştiğinde
hesabı etkileyebileceği için tam evren envanterinde tutulur.

## 4. Şirket bazında durum

Her şirkette **252/252 fiyat kaydı**, **0 fiyat kalite sorunu** var. Fiyat
düzeltme türü ve şirket işlemi kapsamı incelemesi bütün şirketler için açık.
İşaret görülmeyen şirkette bağımsız olarak hiç olay olmadığı onaylanmış değildir.

| Şirket | Temettü işareti | Bedelsiz işareti | Seçili elde tutmada olay |
|---|---:|---:|---:|
| AEFES | 2 | 0 | 0 |
| AKBNK | 1 | 0 | 0 |
| ASELS | 1 | 0 | 1 |
| ASTOR | 1 | 0 | 1 |
| BIMAS | 3 | 1 | 0 |
| DSTKF | 0 | 0 | 0 |
| EKGYO | 1 | 0 | 0 |
| ENKAI | 2 | 0 | 0 |
| EREGL | 1 | 0 | 0 |
| FROTO | 2 | 0 | 2 |
| GARAN | 1 | 0 | 1 |
| GUBRF | 1 | 0 | 0 |
| ISCTR | 1 | 0 | 0 |
| KCHOL | 1 | 0 | 0 |
| KOZAL | 1 | 0 | 1 |
| KRDMD | 0 | 0 | 0 |
| MGROS | 2 | 0 | 0 |
| PETKM | 0 | 0 | 0 |
| PGSUS | 0 | 0 | 0 |
| SAHOL | 1 | 0 | 0 |
| SASA | 0 | 0 | 0 |
| SISE | 1 | 0 | 0 |
| TAVHL | 2 | 0 | 0 |
| TCELL | 1 | 0 | 0 |
| THYAO | 0 | 0 | 0 |
| TOASO | 1 | 0 | 0 |
| TTKOM | 0 | 0 | 0 |
| TUPRS | 2 | 0 | 1 |
| ULKER | 1 | 0 | 0 |
| YKBNK | 0 | 0 | 0 |

## 5. Engelleyici olmayan uyarılar ve uygulama işleri

- KOZAL/TRALT geçiş günü 24 Kasım 2025'te önceki kapanış alanı boş. Günün
  OHLC'si mevcut; kod geçişi resmî kimlik siciliyle doğrulanmış. Kaynak hücre
  doldurulmadı. Gerekirse aynı şirketin önceki seans kapanışını kullanan hesap
  ayrı ve izlenebilir bir türetim olarak yapılmalı.
- Açılış fiyatı günün ilk işlem fiyatıdır. Her miktarın açılışta bu fiyattan
  gerçekleşeceği garantisi değildir. Kayma, komisyon, likidite ve nakit kuralları
  portföy motorunda ayrıca tanımlanmalı.
- Yarım günler takvimde var; saat bazlı sinyal/işlem modeli geliştirilirse
  günlük veriden seans saatleri uydurulmamalı.
- Karşılaştırma endeksi bu denetimde bağlanmadı. Endeksi geçme iddiası için
  aynı fiyat/toplam getiri esasındaki benchmark verisi ayrıca gerekli.

## 6. Eksikleri nereden tamamlayacağız?

Önce mevcut DataStore paketlerinin yanında olay dosyası olup olmadığı
incelenebilir. Resmî format belgesinin 2.1.22 bölümü
`SERMAYE_ARTIRIMI_[YYYYAAGG].csv` dosya ailesini tarif ediyor. Hak kullanım
başlangıcı, önceki/sonraki sermaye, artırım oranı ve pay başına brüt/net nakit
alanları bu belgede tanımlı. Bu ürünün hesabımızda erişilebilirliği/ücreti
bu çalışmada doğrulanmadı ve satın alma yapılmadı.

Alternatif ve teyit kaynağı KAP'ın kesinleşmiş kâr payı/hak kullanımı
bildirimleri ile gerektiğinde MKK/Borsa duyurularıdır. Teklif kararı ile
kesinleşmiş uygulama ayrılmalı; ödeme tarihi ayrıca kaydedilmeli. Başlangıç
önceliği yukarıdaki 7 temettü, BIMAS bedelsiz koşulları ve SASA olay türleridir.
Fiyat oranından temettü tutarı veya pay çarpanı tahmin edilmeyecek.

## 7. Dosyalar ve yeniden üretim

Yerel çıktılar: `outputs/portfolio_data_review_20261112/`.

- `summary.json`: kapsam, engeller, PostgreSQL ve kaynak karşılaştırması.
- `company_readiness.csv`: 30 şirketin özeti.
- `corporate_action_gaps.csv`: 31 olay işareti ve eksik uygulanabilir alanlar.
- `capital_event_review.csv`: üç SASA olayının portföy anlamı incelemesi.
- `rebalance_inputs.csv`: 13 sinyalin sonraki seans fiyat kapsamı.
- `selected_holding_event_gaps.csv`: mevcut seçimlerle kesişen 7 olay.
- `price_issues.csv`, `source_row_mismatches.csv`: boşluk/hata listeleri; bu
  çalışmada yalnız başlık içerirler çünkü kontrol edilen alanlarda hata yok.
- `source_integrity.csv`: 28 arşiv kaynağının hash kontrolü.
- `sources/`: resmî iki tatil tablosu, format belgesi ve URL/SHA-256 sicili.

Yeni bir bağımsız araştırma scripti eklenmedi; mevcut piyasa denetimi genişletildi:

```powershell
.\.venv\Scripts\python.exe -m scripts.audit_market_data --portfolio-readiness --with-database
```

`--with-database` verilmezse PostgreSQL karşılaştırması yapılmaz. Komut yalnız
okur ve denetim çıktısı yazar; fiyat/olay onay sicillerini güncellemez.
Kaynakları yeniden ayrıştırmak tarihsel kullanılabilirlik onayı değildir.

**328 test ve 185 alt test geçti.** Ek kontroller; resmî takvim aralığı,
yarım günlerin korunması, çoklu şirket işlemi kodları, eksik/uygunsuz OHLC ve
hacim/durdurma bayrakları ile giriş/çıkış günündeki hak kullanım sınırlarını
kapsar. Arşivin 28 kaynak dosyası yeniden hash kontrolünden geçti; günlük
kayıtlar kaynak okuyucusu ve kimlik siciliyle yeniden oluşturularak karşılaştırıldı.
PostgreSQL'in günlük kayıt içerikleri salt okunur işlemde arşiv CSV'siyle
eşleşti. Bu kontroller şirket işlemi tutarlarını tamamlamaz ve getiri sonucuna
doğrulama onayı vermez.
