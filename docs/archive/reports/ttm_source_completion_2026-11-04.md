# TTM kaynak tamamlama ve ortak ölçüm bazı

**Sonraki 4 Kasım güncellemesi:** Bu belge 2.0.0 politikasının aşama raporudur. Beş döviz esaslı şirkette gelir tablosu incelemesi tamamlandı; nakit akışında 28 rapor kısmen açık kaldı. Güncel politika 2.1.0, strateji 1.3.0 ve sonuçlar [döviz TTM inceleme raporunda](fx_ttm_review_2026-11-04.md). Aşağıdaki sayılar önceki aşamaya aittir.

**Tarih:** 4 Kasım 2026. **Ölçüm politikası:** 2.0.0. **Finansal kalite stratejisi:** 1.2.0.

## Sonuç

**Aktif strateji için gerekli 209 rapor/kapsam kaydının PDF arşivi tamamlandı. Bunların 179'unda ölçüm bazı doğrulandı; beş şirkete ait 30 kayıtta döviz ölçüm/çevrim incelemesi açık kaldı.** Ortak baz TTM hesabı uygulandı ve doğrulanamayan birleşimler hesaplamaya kapalı tutuldu.

| Gösterge | Önceki aşama | Güncel sonuç |
|---|---:|---:|
| Kaynak inceleme sicilindeki kabul edilmiş kayıt | 29 | 191 |
| Bu denemede kullanılan, ölçüm bazı kabul edilmiş kaynak/kapsam | 26 | 179 |
| Doğrulanmış, tek tablo içinden kullanılabilen endeks tablosu | — | 110 |
| Katsayısı/endeksi uzlaşmadığı için reddedilen tablo | — | 3 |
| Uygun şirket/ay kararı | 53 | 235 |
| Dışlanan şirket/ay kararı | 337 | 155 |
| Seçim kaydı | 15 | 65 |
| Beş aday üretilebilen aylık kesim | 3 / 13 | 13 / 13 |

191 kayıt 31 şirkete aittir: 153'ü tarihli satın alma gücü, 38'i nominal rejim kanıtıdır. Sicil daha önce incelenen ve bu stratejinin güncel bağımlılık planına girmeyen kaynakları da içerir; GARFA'nın mevcut sicil kaydı onu emsal olarak onaylamaz. 209 gerekli kaydın 196'sı konsolide, 13'ü solodur. Bunlar yeni rasyo çeşidi sayıları değildir.

Kaynaklarla yeniden kurulan **1.377 yaprak TTM denklemi**, ölçeklenmiş FY ve önceki YTD çarpımları dahil bağımsız denetim adımında yeniden hesaplandı. FAVÖK için dönüşüm sonrası iki alt bileşenin toplamı ayrıca kontrol edildi. Önceki **220 eksik uyarı kaydının tamamında** uyarı aktarımı korunuyor.

2.730 metrik/şirket/ay kontrolünün dağılımı: **1.593 ortak satın alma gücüne dönüştürülmüş**, 50 doğrulanmış nominal birleşim, 424 tek rapor, 318 ölçüm bazı doğrulanmamış ve 345 mevcut olmayan metrik. 1.593 sayısı türetilmiş FAVÖK satırlarını da içerir; 1.377 yaprak denklem sayısıyla aynı ölçü değildir. Doğrulanmamış birleşimlerde sayısal değer bırakılmadığı kontrol edildi.

35 şirket × 13 kesim × seçili 9 oran = **4.095 rasyo/şirket/ay sonucu**: 2.859 OK, 806 sektörel olarak uygulanamaz, 19 eksik girdi, 243 doğrulanmamış girdi, 168 geçersiz payda. Kalan 19 eksik girdi ASTOR araştırmasındaki önceki açıkları koruyor. KLGYO borç denetimi tekrar geçti: 14 sonucun sekizi OK, altısı negatif/sıfır FAVÖK nedeniyle geçersiz payda; borç girdisi eksiği yok.

| Kesim | Uygun şirket | Seçilen aday |
|---|---:|---:|
| 2025-10-23 | 17 | 5 |
| 2025-11-23 | 18 | 5 |
| 2025-12-23 | 18 | 5 |
| 2026-01-23 | 18 | 5 |
| 2026-02-23 | 21 | 5 |
| 2026-03-23 | 21 | 5 |
| 2026-04-23 | 21 | 5 |
| 2026-05-23 | 15 | 5 |
| 2026-06-23 | 16 | 5 |
| 2026-07-23 | 16 | 5 |
| 2026-08-23 | 18 | 5 |
| 2026-09-23 | 18 | 5 |
| 2026-10-23 | 18 | 5 |

**199 test ve 148 alt test geçti.** Ana skorlama çıktısı ve bağımsız TTM denetiminin kaynak sicili/endeks sicili SHA-256 özetleri ile uygunluk sayıları eşleşti. Emsal arşivindeki 113 ham kaynak özeti yeniden doğrulandı; karşılaştırma şirketlerinden seçim yapılmadı. Ağırlıkların önceki temel stratejiyle aynı olduğu da denetlendi. Eski 53 uygunluk sonucu `outputs/ttm_measurement_before_restatement_2026-11-04` ve `outputs/financial_scores_before_restatement_2026-11-04` altında korundu.

## Kapsam ve amaç

Ekim 2025–Ekim 2026 arasındaki 13 tarih kesiminde, sabit 30 seçim şirketi ve onaylanmış beş karşılaştırma şirketinin TTM girdileri incelendi. Şirket evreni, sektör kuralları ve rasyo ağırlıkları değiştirilmedi. GARFA/LIDFA seçim veya onaylanmış emsal havuzuna eklenmedi.

Önceki politika farklı satın alma gücü tarihlerindeki raporları güvenli biçimde engelliyordu. Bu aşamada eksik KAP PDF'leri arşivlendi; açık tarihli muhasebe politikaları ve TÜFE tablolarıyla, doğrulanabilen tutarların ortak baza taşınması eklendi. Ham PDF, XLS ve finansal CSV tutarları değiştirilmedi. Dönüştürülen değerler yalnız hesaplama katmanında, ayrı kaynak ve formül izleriyle üretiliyor.

## Hesaplama yöntemi

Cari rapor önceki yılın aynı YTD dönemini içeriyorsa:

```text
TTM(cari satın alma gücü)
  = cari YTD
  + önceki FY × [Endeks(cari tarih) / Endeks(önceki FY tarihi)]
  − cari dosyadaki önceki yıl aynı YTD karşılaştırması
```

Cari dosyadaki karşılaştırma zaten cari raporun satın alma gücüyle sunulduğundan ikinci kez enflasyonla çarpılmaz. Böylece gereksiz bir eski YTD dosyasına bağımlılık da kaldırılır. Bu sütun yoksa, eski YTD ancak kendi ölçüm bazı ve dönemi doğrulanırsa ayrı katsayıyla cari tarihe taşınabilir. Nominal raporlarda TÜFE dönüşümü yapılmaz; katsayı 1'dir.

Önceki açık listede 284 kayıt vardı; bu, eski üç dosya yolunun daha geniş metrik envanterindeki açık ölçüm incelemelerini sayıyordu. Yeni 209 sayısı aktif stratejinin **toplam gerekli kaynak** planıdır; 284 eksi indirilen belge hesabı değildir. Geniş altı-metrik denetiminde halen 45 açık kaynak bağımlılığı görünür: döviz esaslı beş şirketin dokuzar raporu. Bunların 30'u aktif plan içindedir; diğer 15'i başarısız eski üç dosya yolunun tarihsel YTD bağımlılıklarıdır. Bu nedenle `remaining_measurement_documents.csv` ile `open_source_reviews.csv` farklı kapsamları gösterir. 45 sayısı aktif planda 45 indirilmemiş PDF olduğu anlamına gelmez.

Bu yöntem genel fiyat düzeyiyle **yeniden ifade edilmiş türetilmiş TTM** üretir. Şirketin yayımladığı bağımsız bir TTM tablosu veya tüm muhasebe politikası/konsolidasyon değişikliklerinin uzlaştırılması olarak sunulmaz. Eski FY ile cari karşılaştırmalı dönemde işletme birleşmeleri, faaliyet sınıflamaları veya muhasebe politikası değişiklikleri ayrıca incelenebilir.

Enflasyon muhasebesinde karşılaştırmaların raporlama sonundaki ölçüm birimiyle ifade edilmesi ilkesi için [IFRS Foundation IAS 29 açıklaması](https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/) esas alındı. Her şirketin ilgili dönem belgesi ayrıca inceleniyor; genel ilke şirketin rejimini otomatik belirlemiyor.

## Kaynak ve güvenlik kontrolleri

- Şirket, bildirim kimliği, dönem, yayımlanma zamanı, konsolide/solo kapsam, para birimi ve ölçek kaynak incelemesine bağlanıyor.
- PDF, ana KAP bildirimi ve sayfa metni dosyalarının SHA-256 özetleri her kullanımda kontrol ediliyor. Yalnız ayrıştırma sonuçları önbelleğe alınıyor; değişmiş kaynak önbellekle onaylanamıyor.
- Dönüşümdeki iki endeks **aynı yayımlanmış tablodan** geliyor. 2003=100 ile 2025=100 bazındaki endeks seviyeleri birbirine bölünmüyor. Örneğin KLGYO'nun [1685525 sayılı raporu](https://www.kap.org.tr/tr/Bildirim/1685525), PDF sayfa 13'te yeni bazdaki karşılaştırılabilir seviyeleri gösteriyor.
- Endeks seviyeleri ve yayımlanmış katsayılar, gösterildikleri basamakların yuvarlama aralıklarıyla uzlaştırılıyor. Kaynağın basamakları keyfî biçimde değiştirilerek tutarsızlık giderilmiyor. Kullanılan oran yayımlanmış seviyelerden Decimal ile hesaplanıyor; `REPORTED_INDEX_ROUNDING` uyarısı korunuyor.
- Finansal rapor ve endeks kanıtı ilgili backtest kesiminde yayımlanmış olmalı. Metrik erişilebilirlik zamanı bütün kullanılan kanıtların en geç yayımlanma/erişilebilirlik zamanını içeriyor.
- Aynı finansal kalem tanımı kullanılıyor; ana ortaklık net kârı ile toplam dönem kârı karıştırılmıyor. Akış tablosu ve YTD dönem tarihleri doğrulanıyor.
- Nominal rejim eşitliği, başarısız KAP yeniden kurulumunu geçersiz kılamıyor. Girdiler uzlaşmıyorsa eski kontrolsüz TTM hesabına dönülmüyor.
- FAVÖK, doğrulama ve dönüşüm sonrasındaki faaliyet kârı + amortisman/itfa bileşenlerinden yeniden hesaplanıyor. Alt uyarılar ve kanıtlar korunuyor; yaklaşık FAVÖK niteliği değişmiyor.

KAP istekleri altı saniye aralıkla, ortak erişim bekleme kaydına uyarak yapılıyor. 403/429 durumunda otomatik tekrar veya engeli aşma uygulanmıyor. Aynı bağlantının HTML'de iki kez görünmesi ikinci belge sayılmıyor; Türkçe/İngilizce ekler ayrılıyor. Belirsiz ek seçimi otomatik tahmin edilmiyor.

## Kullanıma alınmayan kaynaklar

Endeks ile katsayısı uzlaşmayan tablolar değiştirilmeden saklanıyor ve dönüşüm kaynağı olarak reddediliyor:

| Şirket / bildirim | PDF sayfası | Neden |
|---|---:|---|
| [BIMAS 1651656](https://www.kap.org.tr/tr/Bildirim/1651656) | 11 | Cari tarihin katsayısı 1 yerine 1,0701 olarak yayımlanmış |
| [ALARK 1653272](https://www.kap.org.tr/tr/Bildirim/1653272) | 14 | Yayımlanmış endeks seviyeleri ile önceki FY katsayısı, gösterilen hassasiyette uzlaşmıyor |
| [DOHOL 1648007](https://www.kap.org.tr/tr/Bildirim/1648007) | 16 | Yayımlanmış endeks seviyeleri ile önceki FY katsayısı, gösterilen hassasiyette uzlaşmıyor |

Bu, şirketin bütün finansal raporunun reddi değildir; yalnız ilgili endeks tablosu kullanılmaz. Uygun tarih aralığını aynı tabloda gösteren başka bir resmî KAP raporu, o tarih kesiminde zaten yayımlanmışsa ortak makro endeks kanıtı olabilir. Böyle bir kaynak da yoksa hesap boş kalır. PDF düzeninden kaynaklanan yüzde sütunu, yatay tarih tablosu ve bölünmüş ay adı sorunları ise kaynak tutarlarını değiştirmeden ayrıştırıcıda giderildi.

## Açık kalan kapsam

**USD/EUR esaslı ölçüm ve TL sunum:** ENKAI, EREGL, PGSUS, TAVHL ve THYAO için sırf çıktı para birimi TRY olduğu için nominal TL veya TL satın alma gücü rejimi varsayılmıyor. Döviz çevrim yöntemleri dönem ve tablo bazında ayrıca uzlaştırılmalı. Örnek olarak EREGL'nin [1557665 sayılı raporu](https://www.kap.org.tr/tr/Bildirim/1557665), PDF sayfa 16–18; PGSUS'un [1566087 sayılı raporu](https://www.kap.org.tr/tr/Bildirim/1566087), PDF sayfa 16–17; TAVHL'nin [1558025 sayılı raporu](https://www.kap.org.tr/tr/Bildirim/1558025), PDF sayfa 28 ve 33 bu ayrımı açıklıyor. Gerekli kanıtı tamamlanmayan birleşimler `UNVERIFIED_INPUT` olarak korunuyor.

Aktif planda bu şirketlerin her birinin altışar kaydı açık: **ENKAI 6, EREGL 6, PGSUS 6, TAVHL 6, THYAO 6**. PDF'leri yerelde mevcut. Sonraki inceleme, aynı kapsamlı USD/EUR sütunlarını ve her akış tablosuna uygulanan kur yöntemini dönemler arasında uzlaştırmalı; tek bir kapanış kuru veya ortalama kur bütün tablolara varsayımla uygulanmamalı. THYAO'nun [1565996 sayılı raporu](https://www.kap.org.tr/tr/Bildirim/1565996), PDF sayfa 16'da USD fonksiyonel ölçümü açıklıyor. Bu beş şirketin her dönemde tamamen dışlandığı söylenmiyor: farklı dosya birleştirmesi gerektirmeyen tek FY tutarları mevcut kurallarla kullanılabilir.

**Ortalama bilanço bakiyeleri:** Bu aşama TTM akış bileşenleri içindir. ROE/ROA'daki ortalama varlık/özkaynak bakiyelerinin ortak ölçüm bazı kontrolü tamamlanmış sayılmıyor; mevcut `CROSS_RELEASE_AVERAGE` uyarıları devam ediyor. Dolayısıyla bu çalışma bütün rasyoların ve backtestin nihai olarak doğrulandığı anlamına gelmiyor.

**Diğer işler:** ASTOR'un durdurulmuş özel tarihsel veri araştırması ve önceki 19 eksik rasyo sonucu bu çalışma ile tamamlanmış sayılmadı. Fiyat/pay adedi doğrulaması ve getiri backtesti bu aşamanın dışında. Önceki 139 senaryoluk duyarlılık raporu tarihsel sürüme aittir; yeni kaynak ve tutarlar altında aynı sonuçları verdiği iddia edilmiyor. Yeni sürüm için yeniden çalıştırılmalı.

## Dosyalar ve tekrar üretim

| Dosya | İşlev |
|---|---|
| `src/providers/ttm_restatement.py` | Kaynak doğrulamalı ortak baz TTM denklemi |
| `src/providers/price_index.py` | Aynı tabloda iki endeks, katsayı uzlaştırması ve tarihli kaynak çözümleme |
| `src/providers/measurement_basis.py` | Döneme özgü muhasebe rejimi, kaynak doğrulaması ve güvenli engelleme |
| `config/report_measurement_reviews.toml` | Ölçüm bazı incelemeleri ve kaynak dosya özetleri |
| `config/price_index_reviews.toml` | Kabul edilmiş endeks tabloları ve kanıtları |
| `scripts/research/source_plans.py` | Aktif stratejinin gerçekten ihtiyaç duyduğu kaynak bağımlılıkları |
| `scripts.research.collect_financial_notes ttm` | KAP eklerini bekleme kurallarına uyarak arşivleme |
| `scripts/research/review_price_indices.py` | Kabul/ret endeks incelemesi |
| `scripts/research/audit_ttm_source_completion.py` | Kaynak kapsamı ve açık incelemeler |
| `outputs/ttm_source_completion/required_source_coverage.csv` | Her gerekli rapor/kapsamın bağlantısı ve inceleme durumu |
| `outputs/ttm_source_completion/open_source_reviews.csv` | Tamamlanmamış ölçüm bazı incelemeleri |
| `outputs/ttm_measurement_review/metric_measurement_checks.csv` | Metrik tutarı, durum, uyarılar ve yeniden hesaplanabilir bileşen kanıtları |
| `outputs/ttm_price_index_review/table_checks.csv` | Endeks tablosu kabul/ret gerekçeleri |
| `outputs/financial_scores_with_peers/` | Güncel 13 kesimlik finansal kalite denemesi |

```powershell
.\.venv\Scripts\python.exe -m scripts.research.source_plans plan-ttm
.\.venv\Scripts\python.exe -m scripts.review_measurement_bases
.\.venv\Scripts\python.exe -m scripts.review_price_indices
.\.venv\Scripts\python.exe -m scripts.audit_ttm_measurement
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_ttm_source_completion
.\.venv\Scripts\python.exe -m scripts.audit_peer_financials
.\.venv\Scripts\python.exe -m scripts.research.borrowing_audits audit-klgyo
.\.venv\Scripts\python.exe -m pytest -q
```

Toplama komutu yalnız yeni belge gerektiğinde, erişim bekleme durumuna uygun olarak ayrıca çalıştırılır. CSV dosyaları UTF-8 BOM kodlamasında ve pandas ile okunabilir. Kanıt JSON'larında Decimal tutarlar metin olarak korunur. Ham kaynak arşivleri yereldeki `outputs` altındadır ve Git tarafından yok sayılır; yalnız kodun Git'e aktarılması bu ham belgeleri başka bir makineye taşımaz.
