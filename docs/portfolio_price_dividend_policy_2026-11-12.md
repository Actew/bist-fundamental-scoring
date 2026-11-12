# Fiyat türü doğrulaması ve portföy temettü politikası

**12 Kasım 2026 — Fiyat türü engeli kapandı; temettü politikası sürüm 1.0.0 belirlendi.**

Mevcut sabit 30 şirketin, 23 Ekim 2025–23 Ekim 2026 aralığındaki **7.560 günlük
DataStore OHLC kaydı işlem gününün ham fiyatlarıdır (`RAW_TRADED`)**.
Temettüye, bölünmeye veya bedelsize göre geçmişe doğru yeniden ölçeklenmiş
toplam getiri serisi olarak kullanılmayacak. Portföyün ana nakit senaryosu
KAP'ta işlem gören pay grubu için bildirilen **net temettü**; brüt tutar ayrı
karşılaştırma senaryosudur.

Bu çalışma fiyat türünü ve muhasebe sözleşmesini tamamlar. Henüz portföyün
adetlerini, emirlerini veya gerçek strateji getirisini hesaplamaz.

## Fiyat türünü neye göre doğruladık?

1. Borsa İstanbul'un teknik belgeler sayfasındaki **Pay Piyasası Veri Bildirim
   ve Kabul Formatları v1.14 (29.04.2024), bölüm 2.1.4, sayfa 8–10** incelendi.
   Açılış o günün ilk işlem fiyatı, kapanış o günün son işlem fiyatıdır. Önceki
   kapanış rapor gününden önceki son kapanıştır. Bu tanımlar geçmişe düzeltilmiş
   yatırım getirisi fiyatlarını tanımlamaz.
2. Mevcut DataStore aylık paketlerinin 14 günlük-fiyat kaynak dosyası ve
   7.560 satırlık aktarımı hash ile sabitlendi. Başlık düzeninin sürümler
   arasındaki eklenmiş/değişmiş alanları korunarak OHLC alanları eşleştirildi.
3. Ardışık seanslarda karşılaştırılabilen **7.529 önceki kapanış bağlantısının
   tamamı eşleşti**. Şirket başına ilk satırda önceki saklanan satır olmadığı
   için 30 satır karşılaştırma dışında. KOZAL 24.11.2025 önceki kapanışı kaynakta
   boş: bu mevcut eksiklik uydurularak tamamlanmadı.
4. **31 şirket işlemi işaretinin tamamında** olay gününün önceki kapanışı,
   önceki seansın saklanan kapanışına eşit. Kaynağı doğrulanmış yedi temettü
   bu kümede ayrıca brüt tutarlarıyla incelendi.
5. BIMAS bedelsiz işaretinde 13.05.2026 kapanışı **813 TL**, 14.05.2026 açılışı
   **411,50 TL**, kapanışı **414 TL**, önceki kapanış alanı yine **813 TL**.
   Kaynakta olay öncesi geçmiş fiyatın geriye doğru bölünmediği görülüyor.

Tanımları sağlayan resmî kaynaklar ile bu gözlemleri birlikte değerlendirerek
ham işlem fiyatı sonucuna ulaştık. Günlük fiyatın ne kadar düştüğüne bakarak
tek başına temettü/bölünme tutarı tahmin etmedik; piyasa hareketiyle teorik
fiyatı birbirine eşitlemedik.

### Borsanın teorik fiyat düzeltmesiyle ayrım

Borsa İstanbul'un **28.08.2025 revizyon 02** ve **06.04.2026 revizyon 03**
prosedürlerinin 6.1 bölümlerinde nakit temettü sonrası teorik fiyatın önceki
kapanıştan brüt tutarın çıkarılmasıyla bulunduğu açıklanır. Bu, eski günlerin
OHLC kayıtlarının değiştirilmesi demek değildir.

Örnek: FROTO 02.12.2025 kapanış **98,20 TL**, 03.12.2025 brüt temettü
**6,05 TL**. Nakit-only, yuvarlanmamış teorik karşılaştırma **92,15 TL**;
gerçek 03.12 açılışı **93,80 TL** ve kapanışı **90,20 TL**. Bültenin önceki
kapanışı hâlâ **98,20 TL**. Getiri hesabında gerçek kapanışlara ek olarak
temettü hakkı izlenir; teorik fiyat gerçek işlem yerine konmaz.

## Seçilen politika

| Karar | Uygulama ve gerekçe |
|---|---|
| Ana senaryo | `NET`: KAP'taki işlem gören pay grubunun net tutarı; kaynak yuvarlaması korunur. |
| Karşılaştırma | `GROSS`: Aynı fiyat, adet ve tarihlerle brüt tutar; ana sonuca eklenmez. |
| Vergi kapsamı | KAP'ın net tablosu bir araştırma profili varsayımıdır. Kullanıcıya özel muafiyet, iade veya yıllık vergi hesaplanmaz; sabit stopajdan yeniden net üretilmez. |
| Fiyat | Kaynakla incelenmiş ham OHLC. Düzeltilmiş veya bilinmeyen seriyle ayrıca temettü/pay çarpanı uygulanamaz. |
| Adet | 1 TL nominal işlem birimi. Hukuki pay adediyle otomatik çarpılmaz. |
| Hak kazanma | Temettüsüz işlem gününün açılışından önce elde bulunan adet. O gün yeni alınan paya aynı temettü yazılmaz. |
| Alacak | Hak kullanım tarihinde NAV'a eklenir. Sonradan satış alacağı silmez. |
| Nakit | KAP ödeme tarihi gün sonunda alacaktan nakde geçer; ödeme öncesi harcanamaz. |
| Yeniden yatırım | Otomatik temettü alımı yok. Ödeme tarihinden **sonraki** ilk planlı yeniden dengelemede kullanılabilir; ödeme saati bilinmediği için aynı gün açılışına yetiştiği varsayılmaz. |
| Eksik olay | Etkilenen elde tutma aralığının getirisi engellenir. Eksik temettü sıfır kabul edilmez. |
| Ölçüm | NAV = eldeki payların ham fiyatla değeri + nakit + henüz ödenmemiş temettü alacağı. |

Brüt karşılaştırma stratejinin kaynak stopajı öncesi davranışını göstermeye,
net ana senaryo ise KAP'ın ilan ettiği nakit tutarını temel alan simülasyona
yarar. Kişiye göre gerçekleşecek vergi sonucunun garantisi değildir.

### Neden alacak ve nakit ayrı?

100 adet, olay öncesi fiyat 100 TL, olay sonrası varsayımsal fiyat 90 TL,
brüt temettü 10 TL, bildirilen net temettü 8,50 TL örneğinde:

- Brüt senaryo NAV: `100 × 90 + 100 × 10 = 10.000 TL`.
- Net senaryo NAV: `100 × 90 + 100 × 8,50 = 9.850 TL`.
- Ödeme gününde alacak nakde dönüşür; NAV'a ikinci kez temettü eklenmez.
- Temettü düzeltilmiş fiyatla ayrıca nakit eklemek aynı getiriyi iki kez
  sayabilir; bu birleşim kodda reddedilir.

Bu örnek test içindir; gerçek yedi olayın portföy tutarları değildir.

## Programa ne bağlandı?

- `config/price_basis_reviews.json`: mevcut veri seti, 14 günlük kaynak,
  resmî belgelerin kimlikleri ve hash'leri, inceleme kapsamı.
- `src/providers/datastore.py`: inceleme sicilini yükleyip kaynak, belge,
  manifest veya CSV değişmişse onayı reddeden doğrulama katmanı.
- `config/portfolio_policy.toml`: ana/net, karşılaştırma/brüt ve zamanlama
  kuralları; sürüm 1.0.0.
- `src/services/portfolio_policy.py`: kaynak netini/brütünü seçer, karma fiyat
  bazını engeller; tek temettü hakkının günlük alacak/nakit bakiyesini verir.
  Bu bakiye kümülatiftir, her gün tekrar nakit hareketi olarak toplanamaz.
- `scripts.audit_market_data`: doğrulanmış fiyat türünü ve seçilmiş net tutarı
  mevcut olay listesine bağlar. 7 temettünün `cash_per_quoted_unit` alanı artık
  net tutarla dolu; brüt tutar ayrıca korunuyor.

Veri değişikliği yerine açıklayıcı doğrulama katmanı uygulandı: ham CSV ve
PostgreSQL'deki `price_adjustment=UNKNOWN` alanı korunur. Denetimin
`effective_adjustment_statuses` alanı **RAW_TRADED: 7.560** gösterir. Bu ayrım
kaynak gözlemini sonradan yapılan inceleme kararından ayırır.

İnceleme **borsapy ikincil serisini**, yeni indirilecek farklı dosyaları,
rasyo motorundaki diğer doğrulama kapılarını veya geçmişte hangi saatte veri
bilindiğini otomatik onaylamaz. Eski dosyanın içeriği değişirse tekrar inceleme
gerekir. Arşiv belgeleri `outputs/` altında tutulduğundan farklı kurulumda da
bu kanıt dosyaları taşınmalıdır; yalnız kodun Git'ten alınması yeterli olmaz.

## Denetim sonucu ve kalan işler

| Gösterge | Sonuç |
|---|---:|
| Şirket / günlük kayıt | 30 / 7.560 |
| Ham OHLC anlamı doğrulanan kayıt | 7.560 |
| Kaynak dosyası / aktarım satır farkı | 0 |
| PostgreSQL / kaynak CSV satır farkı | 0 |
| Seçili yedi olayda eksik tutar/ödeme tarihi | 0 |
| Net ana politika bağlanan olay | 7 |
| Tam evrende diğer açık olay | 24 |
| İncelenecek ayrı sermaye olayı | 3 |
| Test / alt test | 372 / 185 |

**Fiyat türü engeli kaldırıldı.** `returns_ready=false` korunuyor: henüz
portföy/getiri motoru, olay kapsamının tamamlığı, sinyallerin tarihsel kaynak
kullanılabilirliği ve son sinyalin dönem sonu uygulaması tamamlanmadı. Mevcut
araştırma skorları, ağırlıkları ve seçimleri değişmedi. Son sinyalin ilk işlem
günü olan 26.10.2026 mevcut fiyat aralığının dışında; fiyat uydurulmadı.

27 yeni test; ham/düzeltilmiş seri karışmasını, kaynak ve belge değişikliğini,
net tutarın yeniden vergi hesabıyla değiştirilmemesini, geçersiz adetleri,
hak–alacak–ödeme zamanlamasını ve ödeme gününde NAV'ın ikinci kez artmamasını
kontrol eder. Tam test takımı: **372 test ve 185 alt test geçti**.

## Çıktılar ve yeniden üretim

- Kaynak belgeler ve SHA-256: `outputs/price_basis_review_20261112/source_evidence.json`.
- 31 olayın fiyat bağlantısı: `outputs/price_basis_review_20261112/event_price_basis_checks.csv`.
- 7.529 kapanış bağlantısı özeti: `outputs/price_basis_review_20261112/price_diagnostics.json`.
- Güncel piyasa/politika denetimi: `outputs/portfolio_policy_review_20261112/summary.json`.
- Satır bazında fiyat türü: aynı klasörde `price_basis.csv`.
- Seçili yedi net temettü: aynı klasörde `selected_holding_events.csv`.

```powershell
.\.venv\Scripts\python.exe -m scripts.audit_market_data --portfolio-readiness --with-database --output outputs/portfolio_policy_review_20261112
.\.venv\Scripts\python.exe -m pytest -q
```

Önceki inceleme klasörleri karşılaştırma için korunmuştur; PostgreSQL yalnız
okunmuştur. Bu çalışma GitHub'a henüz gönderilmemiştir.

## Resmî dayanaklar

- [Borsa İstanbul teknik belge listesi](https://www.borsaistanbul.com/teknik-kaynaklar/teknik-dokumanlar).
- [Pay Piyasası Veri Bildirim ve Kabul Formatları v1.14](https://www.borsaistanbul.com/files/pay-piyasasi-veri-bildirim-ve-kabul-formatlari.pdf), bölüm 2.1.4, sayfa 8–10.
- [Teorik fiyat prosedürü, 2025 revizyonu](https://www.borsaistanbul.com/files/Ek-ozsermaye-hallerinde-paylar%C4%B1n-teorik-referans-fiyatlar%C4%B1n%C4%B1n-belirlenmesi-prosed%C3%BCr%C3%BC.pdf), bölüm 6.1, sayfa 5.
- [Teorik fiyat prosedürü, 2026 revizyonu](https://www.borsaistanbul.com/files/teorik-fiyatlarin-belirlenmesi-03-04-2026.pdf), bölüm 6.1, sayfa 6.
- [Temettülerin yedi KAP bildirimi ve kaynak tutarları](cash_dividend_review_2026-11-12.md).
