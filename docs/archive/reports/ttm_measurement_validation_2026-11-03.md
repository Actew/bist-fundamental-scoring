# TTM ölçüm bazı doğrulaması ve FAVÖK uyarı aktarımı

**4 Kasım güncellemesi:** Bu belge 1.0.0 politikasının tarihsel raporudur. Ortak ölçüm bazına dönüşüm, tamamlanan KAP arşivi ve güncel 235 uygun şirket/ay sonucu için [yeni kaynak tamamlama raporuna](ttm_source_completion_2026-11-04.md) bakın.

**Tarih:** 3 Kasım 2026. **Kapsam:** Ekim 2025–Ekim 2026 arasındaki 13 aylık kesim; 30 seçim şirketi ve beş karşılaştırma şirketi.

TTM için kaynak doğrulamalı ölçüm bazı kontrolü uygulandı ve FAVÖK alt bileşenlerinin uyarı aktarımı düzeltildi. Önceki incelemede uyarısı eksik görünen **220 rasyo/ay kaydının tamamında** TTM uyarısı artık korunuyor.

Veri doğrulamasının tamamı bitmiş değildir. Mevcut arşivden **11 şirkette 29 kaynak kaydı** doğrulandı; bu kesimlerde kullanılan kaynaklar arasında 26'sı bulunuyor. **284 rapor/kapsam kaydı için kabul edilmiş ölçüm bazı kanıtı eksik.** Farklı ölçüm tarihlerinde olduğu gösterilen veya aynı bazı doğrulanamayan TTM birleşimleri artık `UNVERIFIED_INPUT` olarak engelleniyor.

Bu nedenle uygun şirket/ay sayısı **261'den 53'e** düştü. Ağırlıklar değiştirilmedi; finansal tablolar düzeltilmiş gibi yeniden yazılmadı ve tahmini enflasyon katsayısı kullanılmadı. Güncel program, doğrulanmamış birleşimlerden skor üretmeyi durduruyor. Veri kapsamı yeniden tamamlanmadan 13 ayın tamamında beş hisselik seçim üretilemiyor.

## 1. Doğrulanan sorun

Para biriminin ve ölçeğin aynı olması, satın alma gücü tarihinin aynı olduğunu göstermiyor. Örneğin KLGYO'nun 2025/6 raporu 30 Haziran 2025, önceki yıl sonu raporu 31 Aralık 2024 satın alma gücüyle sunulmuş. Bu iki tutarı yalnız “TRY/bin TL” oldukları için doğrudan birleştirmek doğrulanmış bir TTM işlemi sayılmıyor.

KLGYO'nun ilgili kaynakları: [2025/6, bildirim 1482170](https://www.kap.org.tr/tr/Bildirim/1482170) ve [2024 yıl sonu, bildirim 1397833](https://www.kap.org.tr/tr/Bildirim/1397833). 2025/6 birleşimindeki üçüncü eski dönem için kanıt eksik olsa bile, iki bileşendeki farklı satın alma gücü tarihleri uyumsuzluğu göstermeye yeterli.

Enflasyon muhasebesi uygulandığında, karşılaştırmalar dahil finansal tabloların raporlama sonundaki ölçüm birimiyle sunulması IAS 29'un temel ilkesidir. Bu ilke için [IFRS Foundation'ın resmî açıklaması](https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/) kontrol edildi. Bu rapor, bütün BIST şirketlerinin her dönemde aynı muhasebe rejimini uyguladığı varsayımını yapmıyor.

DSTKF'nin [2025/9 finansal raporu, bildirim 1514791](https://www.kap.org.tr/tr/Bildirim/1514791), PDF sayfa 11'de o dönemin tablolarında enflasyon düzeltmesi uygulanmadığını açıkça belirtiyor. Bu belge için nominal rejim kaydedildi. Bu karar diğer DSTKF dönemlerine, bankalara veya diğer finansal şirketlere otomatik yayılmadı.

## 2. Kaynak incelemesi

Yeni toplu indirme yerine mevcut KAP PDF/bildirim arşivi kullanıldı. Dönemi açıkça belirten satın alma gücü başlıkları ve mevcut döneme ilişkin açık muhasebe politikası ifadeleri tarandı. Örnek KLGYO, KOZAL ve DSTKF sayfaları görüntü olarak da kontrol edildi. Bu çalışma bütün PDF sayfalarının elle yeniden denetlenmesi değildir.

| Şirket | Kaynak doğrulamalı rapor/kapsam kaydı |
|---|---:|
| ASTOR | 7 |
| BIMAS | 5 |
| KLGYO | 5 |
| KOZAL | 5 |
| AGHOL | 1 |
| ALARK | 1 |
| DOHOL | 1 |
| DSTKF | 1 |
| MGROS | 1 |
| OZKGY | 1 |
| TOASO | 1 |
| **Toplam** | **29** |

Bu kayıtlardan 28'i tarihli satın alma gücü sunumu, biri açık nominal politika kanıtıdır. ASTOR için yalnız zaten arşivlenmiş belgeler incelendi; durdurulan tarihsel veri araması yeniden açılmadı ve önceki 19 eksik rasyo sonucu tamamlanmış sayılmadı.

Kayıtlar `config/report_measurement_reviews.toml` içinde tutuluyor. Her kayıt şirket kodu, bildirim kimliği, dönem, solo/konsolide kapsam, para birimi, birim çarpanı, yayımlanma zamanı, muhasebe rejimi, varsa satın alma gücü tarihi, kanıt sayfası ve kaynak bağlantılarını içeriyor. PDF, ana bildirim ve sayfa metni dosyalarının SHA-256 özetleri de saklanıyor.

Bir kaydın dönem/kapsam/birim/yayımlanma bilgisi raporla uyuşmazsa, kaynak dosya değişirse veya ilgili tarihli açıklama doğrulanamazsa bu kayıt kullanılamıyor. Yalnız geçmişte bir kez kontrol edilmiş olmak yeterli değil. KAP raporuna dışarıdan “nominal” etiketi verilmesi de bu kontrolü aşamıyor; resmî kaynak kaydı gerekli.

## 3. Yeni hesaplama kuralları

Kontrol hasılat, ana ortaklık net kârı, faaliyet nakdi, faaliyet kârı ve amortisman/itfa TTM metriklerinde uygulanıyor. FAVÖK de faaliyet kârı ve amortisman bağımlılıklarının durumunu devralıyor.

| Durum | Programın davranışı |
|---|---|
| Bir yıl sonu FY tutarı tek dosyadan alınıyor | TTM birleştirmesi yapılmadığı için `SINGLE_FILING_TTM` olarak korunur |
| Önceden doğrulanmış aynı dosya/özkaynak tablosu net kâr yolu | Aynı dosya yöntemi korunur; mevcut özel kaynak doğrulamaları devam eder |
| Bütün farklı dosya bileşenleri kaynakla doğrulanmış nominal rejimde; para birimi ve kapsam aynı | Birleşime izin verilir |
| Bütün bileşenler doğrulanmış, aynı satın alma gücü tarihindeki tutarlar | Birleşime izin verilir |
| Kanıtlanmış rejim/tarih uyumsuzluğu | Sayısal TTM kaldırılır; `UNVERIFIED_INPUT` ve `MEASUREMENT_BASIS_MISMATCH` |
| Bir veya daha fazla bileşende ölçüm bazı kanıtı yok | Sayısal TTM kaldırılır; `UNVERIFIED_INPUT` ve `UNVERIFIED_MEASUREMENT_BASIS` |
| Yeni/tanınmayan bir TTM hesaplama yolu | Kaynak kontrolünü atlamaz; doğrulanmamış sayılır |
| Alt faaliyet kârı veya amortisman TTM'si engellenmiş | FAVÖK de engellenir; alt uyarılar ve kaynaklar kaybolmaz |

Mevcut arşiv bu kesimlerde farklı dosyaları birleştiren hiçbir TTM'yi ortak bazda onaylamaya yetmedi. Dolayısıyla nominal ve ortak tarihli tutarlara izin veren kurallar testlerle doğrulanmış olsa da, bu veri çalıştırmasında onaylanmış yeni bir farklı-dosya TTM sonucu üretilmedi.

Tek FY dosyasından alınan tutarın korunması, raporun bütün muhasebe kalemlerinin veya bütün rasyoların ayrıca doğrulandığı anlamına gelmez; yalnız TTM oluştururken farklı dosyaların karıştırılmadığını gösterir. ROE/ROA'daki farklı dönem bilanço ortalamaları bu görevde yeniden bazlanmadı. Mevcut `CROSS_RELEASE_AVERAGE` uyarısı korunuyor; bu bakiyelerin ölçüm bazı incelemesi ayrıca gerekli.

Farklı dosyalardan gelen tutarlarda kaynakların kendi birim çarpanları uygulanmaya devam ediyor; tutarlar ana para birimine bir kez ölçekleniyor. Ortak ölçek kontrolü satın alma gücü kontrolünün yerine geçmiyor. Gelecekte yayımlanmış rapor veya enflasyon verisi kullanılmadı.

## 4. FAVÖK uyarı aktarımı

Önceki motor, `CROSS_RELEASE_TTM` bayrağını doğrudan rasyo girdilerinin baz adından çıkarıyordu. Net borç/FAVÖK'ün doğrudan girdisi “faaliyet kârı + amortisman” olduğu için alttaki TTM bağımlılığı görünmeyebiliyordu.

Artık:

- Hesaplanabilen FAVÖK'te faaliyet kârı ve amortismanın bazları/uyarıları üst rasyoya taşınıyor.
- Ölçüm kontrolü nedeniyle kaldırılan alt metriklerin uyarıları ve kaynak kimlikleri de hata kaydında korunuyor.
- Net borç/FAVÖK sonucu `UNVERIFIED_INPUT` olsa bile `CROSS_RELEASE_TTM`, `APPROXIMATE_EBITDA` ve ilgili ölçüm uyarısı görülebiliyor.
- Uyarı aktarımı kontrolü başarısız sonuçlar kadar geçerli nominal örneklerde de test edildi.

Önceki 209 seçim evreni ve 11 emsal kaydı, toplam **220 rasyo/ay satırı** tek tek yeniden kontrol edildi. Tamamında eksik uyarı giderildi. Bunlar 220 şirket veya benzersiz rapor değildir; aynı dönemin farklı aylarda kullanılması ayrı gözlemdir. Ayrıntılar `outputs/ttm_measurement_review/ttm_warning_recovery.csv` içindedir.

FAVÖK hâlâ mevcut yaklaşık tanımı kullanıyor; bu görev şirketin açıklanmış FAVÖK'üne dönüşüm veya EBITDAR düzeltmesi yapmadı. Yeni koruma, bu yaklaşık tanımı “kesin FAVÖK” olarak yeniden adlandırmıyor.

## 5. 13 aylık sonuçlar

35 şirket × 13 tarih × altı metrik için **2.730 metrik/ay kaydı** denetlendi. Altı metrik, beş temel TTM ve bunlardan türeyen FAVÖK'tür. Bazı sektörlerde kullanılmayan metrikler de envanterde yer alır; bu sayılar doğrudan skor dışlama sayısı değildir.

| Ölçüm kontrolü | Metrik/ay kaydı | Anlamı |
|---|---:|---|
| `SINGLE_FILING` | 424 | Birleştirme yerine tek dosyadan alınan tutar |
| `MISMATCH` | 147 | En az iki bileşenin farklı ölçüm bazında olduğu kaynakla gösterildi |
| `UNVERIFIED` | 1.814 | Ortak baz için yeterli kabul edilmiş kanıt yok |
| `NOT_AVAILABLE` | 345 | İlgili temel metrik zaten üretilemiyor |

147 uyumsuzluk kaydı, bağımlı FAVÖK dahil aynı birleşimi birkaç metrikte ve birkaç ayda sayabilir. Bu nedenle 147 ayrı raporun hatalı olduğu yorumu yapılamaz. `UNVERIFIED` de şirket raporunun yanlış olduğu anlamına gelmez; programın o birleşimi doğrulamak için yeterli kanıtı olmadığı anlamına gelir.

Skorlama etkisi:

| Ölçü | Önce | Güncel korumayla |
|---|---:|---:|
| Seçim şirketi | 30 | 30 |
| Karşılaştırma şirketi | 5 | 5 |
| Uygun şirket/ay | 261 | 53 |
| Dışlanan şirket/ay | 129 | 337 |
| Seçim kaydı | 65 | 15 |
| Beş aday üretilemeyen ay | 0 | 10 |

Güncel uygun şirket sayısı Şubat 2026'da 11, Mart ve Nisan 2026'da 21'er; diğer on kesimde sıfırdır. Yıl sonu FY raporlarının yayımlanmış olması, kalan üç kesimin neden farklılaştığını açıklıyor. Boş aylar eski skorla veya doğrulanmamış şirketle doldurulmadı.

Bu sonuçlar şirketlerin ekonomik kalitesinin düştüğü veya strateji getirisinin kötüleştiği anlamına gelmez. Daha önce kabul edilen veri birleşimlerinin bir kısmı artık yeterli kanıt olmadan kullanılmıyor. Mevcut veriyle sürekli aylık beş hisselik strateji üretimine hazır olduğumuzu söyleyemeyiz.

KLGYO'nun önceki borç düzeltmeleri korunuyor: dört brüt borç toplamı aynı ve borç/özkaynak için yedi sonuç OK. İncelenen 14 sonucun güncel dağılımı **7 OK, 5 UNVERIFIED_INPUT, 2 INVALID_DENOMINATOR**. Beş net borç/FAVÖK sonucu ölçüm bazı kontrolü nedeniyle engelleniyor; Mart/Nisan kesimlerindeki FY FAVÖK paydaları ise negatif olduğu için geçersiz kalıyor. Bu, borç dipnotu incelemesinin geri alınması değildir.

## 6. Tamamlanmayan veri işi

Hesaplamalarda kullanılan 310 benzersiz rapor/kapsam kaydı envantere alındı. Kaynakla doğrulanmış 29 kaydın 26'sı bu envanterde kullanılıyor; diğer üçü bu tarih/kapsam birleşimlerinde gerekli olmuyor. Farklı dosya TTM hesapları için **284 rapor/kapsam incelemesi açık**.

Bu sayı, 284 finansal raporun hiç indirilmediği anlamına gelmez. Bazılarının ham tabloları veya PDF'leri zaten mevcut; eksik olan bu politika altında kabul edilmiş ölçüm bazı kanıtı. Tarih, kapsam, yayımlanma zamanı ve KAP bağlantıları `remaining_measurement_documents.csv` içinde veriliyor.

Sıradaki veri işi iki parçalıdır:

1. Eksik dönemlerin kendi resmî raporlarından muhasebe rejimini ve ölçüm tarihini doğrulamak. Banka/finansal şirketlerde nominal istisna, ilgili şirket ve dönem belgesiyle gösterilmeli; başka şirketin notundan taşınmamalı.
2. Gerçekten farklı satın alma gücü tarihlerindeki tutarlar için aynı baza getirilmiş kaynak veya kaynakla doğrulanmış dönüştürme yöntemi kurmak. Yalnız daha çok PDF indirmek, kanıtlanmış tarih uyumsuzluğunu çözmez. Cari dosyanın önceki YTD sütununu almak da önceki FY'nin tarihini tek başına düzeltmez.

Bu görevde TÜFE/endeks katsayısıyla yeni bir yeniden ifade hesabı yapılmadı. Böyle bir katman, her katsayının kaynağını, baz tarihlerini ve o tarih kesiminde erişilebilir olmasını kaydetmeli; nominal dönemlere körlemesine uygulanmamalı. Ortalama bilanço bakiyelerinin baz kontrolü de bu sonraki yönteme dahil edilmeli.

## 7. Dosyalar, sürüm ve doğrulama

Başlıca değişiklikler:

- `src/providers/measurement_basis.py`: kaynak doğrulaması, tarihli nominal/restated politika kontrolü ve TTM koruması.
- `scripts/research/review_measurement_bases.py`: mevcut KAP belgelerinden kabul edilebilir tarihli kanıtları çıkarır; genel bir nominal varsayımı yoktur.
- `config/report_measurement_reviews.toml`: 29 kaynak/kapsam kaydı ve dosya özetleri.
- `src/ratios/metrics.py`: metrik ve hata kayıtlarında ölçüm kanıtları/uyarıları; TTM ve FAVÖK kontrol bağlantısı.
- `src/ratios/financial_ratios.py`: alt bağımlılık ve başarısız girdi uyarılarının/kaynaklarının rasyoya aktarımı.
- `scripts/research/audit_ttm_measurement.py`: 13 aylık denetim, açık kaynak listesi ve önceki 220 uyarının kontrolü.
- `scripts/build_financial_scores.py`: ölçüm incelemesi özeti çıktılarına eklendi; sıfır seçim durumunda da başlıklı CSV üretilebilir.
- `tests/test_ttm_measurement_basis.py`: bağımsız örneklerle ortak baz, farklı tarih, eksik kanıt, nominal politika, dosya değişimi ve alt uyarı aktarımı kontrolleri.

Finansal kalite stratejisinin ağırlıkları aynı kaldı; davranış değişikliğinin izlenebilmesi için sürüm **1.1.0**, ölçüm politikası sürümü **1.0.0** oldu. Formül kataloğu sürümü değişmedi. Bağımsız test verileri gerçek KAP kanıtı yerine kullanılmadı; KAP kaynaklarında her zaman resmî arşiv incelemesi aranıyor.

**182 test ve 148 alt test geçti.** Aylık denetim, 220 uyarının geri kazanımını ve değişmeyen ağırlıkları doğruladı. Kaynak dosya değişimi, farklı kapsam/birim/para birimi, eksik kanıt ve gelecekte erişilebilir ölçüm bilgisiyle kontrol atlanamıyor.

Güncel çıktılar:

| Dosya/dizin | İçerik |
|---|---|
| `outputs/ttm_measurement_review/summary.json` | Toplu denetim sonucu ve inceleme dosyası özeti |
| `metric_measurement_checks.csv` | 2.730 metrik kaydı, durumlar ve bileşen kanıtları |
| `source_measurement_inventory.csv` | 310 kaynak/kapsam kaydının ölçüm envanteri |
| `remaining_measurement_documents.csv` | Açık 284 inceleme ve KAP bağlantıları |
| `ttm_warning_recovery.csv` | Önceki 220 uyarı eksiğinin yeni durumu |
| `ratios/` | Her kesimin Decimal değerleri korunmuş rasyo CSV'si |
| `company_scores.csv`, `monthly_summary.csv` | Yeni politika altındaki skor/uygunluk sonuçları |
| `outputs/financial_scores_with_peers/` | Ana skorlama komutunun güncel çıktıları |
| `outputs/financial_scores_before_measurement_guard/` | Önceki sonuçların korunmuş kopyası |

Eski 139 senaryoluk duyarlılık çalışması, koruma öncesindeki kod/ayar özetlerine bağlı tarihsel bir incelemedir. Bu görevde o sonuçlar yeni politika sonucu gibi yeniden adlandırılmadı. Yeni kaynak/ölçüm düzeltmeleri tamamlandığında duyarlılık çalışması yeni sürümle tekrarlanmalı.

Tekrar çalıştırma:

```powershell
.\.venv\Scripts\python.exe -m scripts.review_measurement_bases
.\.venv\Scripts\python.exe -m scripts.audit_ttm_measurement
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_peer_financials
.\.venv\Scripts\python.exe -m scripts.research.borrowing_audits audit-klgyo
.\.venv\Scripts\python.exe -m pytest -q
```

CSV'ler pandas ile okunabilir. Ham KAP finansal verileri/PDF'leri değiştirilmedi; veri tabanına yeni finansal tutar yazılmadı. Getiri backtesti ve fiyat/pay doğrulaması bu çalışmanın kapsamında değildi.
