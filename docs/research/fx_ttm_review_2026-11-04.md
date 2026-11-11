# Döviz esaslı 30 raporun TTM incelemesi

**Sonraki aşama:** Bu belge 2.1.0 politikasının tarihsel raporudur. Nakit akışı ve amortisman araştırması sonrasında açık rapor sayısı 17'ye, açık TTM kaydı 71'e indi. Güncel 2.2.0 politika / 1.4.0 strateji sonucu [nakit akışı inceleme raporunda](cash_fx_review_2026-11-04.md).

**Tarih:** 4 Kasım 2026. **Ölçüm politikası:** 2.1.0. **Finansal kalite stratejisi:** 1.3.0.

## Bulgu ve yapılan değişiklik

ENKAI, EREGL, PGSUS, TAVHL ve THYAO'nun aktif kaynak planındaki altışar raporu incelendi. **30 raporun tamamında gelir tablosunun TL sunum yöntemi kanıta bağlandı.** Ancak bütün TTM eksikleri tamamlanmış değildir: nakit akışı tablosu için yalnız iki yıllık PGSUS raporunda yeterince açık doğrudan çevrim açıklaması kabul edildi. Diğer **28 rapor nakit akışı/amortisman bakımından kısmen incelenmiş** durumdadır.

Bu nedenle tek bir rapora koşulsuz “doğrulandı” etiketi vermek yerine, onaylanan metrikler ayrı tutuldu. Hasılat, net kâr ve faaliyet kârı için belgeye dayalı izin; faaliyet nakdi ve amortisman/itfa için ayrı izin aranıyor. Gelir tablosundaki kur açıklaması nakit akışı tablosunu otomatik onaylamıyor. Bu ayrım FAVÖK ve ona bağlı rasyolara da yansıyor.

## Sayısal sonuç ve testler

| Gösterge | İnceleme öncesi | Sonuç |
|---|---:|---:|
| Aktif planda tamamen kabul edilmiş rapor/kapsam | 179 | 181 |
| Aktif planda yalnız kısmen doğrulanmış rapor/kapsam | 30 ölçüm incelemesi bekliyordu | 28; gelir tablosu kabul, nakit akışı açık |
| Ölçüm bazı doğrulanmamış TTM metrik/şirket/ay kaydı | 318 | 159 |
| Yeniden hesaplanan yaprak TTM denklemi | 1.377 | 1.536 |
| Aktif dokuz rasyoda OK sonuç | 2.859 | 3.018 |
| Aktif dokuz rasyoda UNVERIFIED_INPUT sonucu | 243 | 84 |
| Uygun şirket/ay | 235 | 235 |
| Aday seçim kaydı / aylık kesim | 65 / 13 | 65 / 13 |

**159 TTM metrik/şirket/ay kaydı** yeniden hesaplanabilir oldu: ENKAI 33, EREGL 30, PGSUS 33, TAVHL 30, THYAO 33. Bunlar hasılat, net kâr ve faaliyet kârı TTM kayıtlarıdır. **159 rasyo/şirket/ay sonucunda** ölçüm engeli kalktı: ROE 53, ROA 53, net kâr marjı 53. ROE/ROA'nın programda OK durumuna dönmesi, ortalama bilanço bazının ayrıca doğrulandığı anlamına gelmez; aşağıdaki açık iş korunuyor.

Kalan **159 TTM kaydı**, CFO_TTM 53 + D_AND_A_TTM 53 + türetilmiş EBITDA_TTM 53 şeklinde dağılır. Gerekli nakit/FAVÖK girdileri hâlâ engelli olduğundan tam stratejiye uygun şirket sayısı artmadı; beşli seçim listeleri de önceki çalışmayla aynı kaldı. Bu, yalnızca daha çok hisse seçmek amacıyla kontrollerin gevşetilmediğini gösterir. Sonuç getiri backtesti değildir.

PGSUS'un kabul edilen iki FY nakit politikası, ara dönemlerin nakit TTM'sini tek başına açmaz. Bu FY tutarları zaten tek rapor kullanılarak alınabiliyordu; yeni kanıt o kaynakların yöntemini açıklaştırdı.

**204 test ve 151 alt test geçti.** Yeni testler; tarihsel TL tutarlarına TÜFE uygulanmamasını, gelir politikasının CFO onayına dönüşmemesini, fonksiyonel para birimi değişimini, kaynak dosya/birim/kapsam/yayımlanma uyumsuzluğunu ve gelecekteki FY politikasının geçmiş ara döneme taşınamamasını kapsar. 1.536 denklem bağımsız denetimde yeniden hesaplandı; önceki 220 uyarı kontrolü, 113 emsal ham dosya özeti ve KLGYO borç uzlaştırması da geçti. Ana skorlama ile bağımsız denetimin kaynak sicili özetleri ve uygunluk sayıları eşleşti. Başarısız sonuçlarda sayısal değer bırakılmadı.

Geniş altı-metrik envanterinde `remaining_measurement_documents.csv` 43 açık kaynak bağımlılığı gösterir: 28 kısmi kayıt ve eski üç dosya yoluna ait 15 tarihsel bağımlılık. Aktif plandaki açık liste 28'dir; 43 sayısı 43 indirilmemiş PDF demek değildir. Bütün gerekli 209 PDF yerelde mevcut. Kaynak sicillerinde toplam 221 kayıt/36 şirket bulunur; buna önceki kullanılmayan incelemeler ve GARFA da dahildir. Seçim evreni yine 30, onaylı karşılaştırma havuzu yine beş şirkettir.

| Şirket | İncelenen rapor | Gelir tablosu yöntemi | Nakit akışı inceleme durumu |
|---|---:|---|---|
| ENKAI | 6 | İşlem tarihi veya ilgili dönem ortalaması | 6 raporda tamamlanmadı |
| EREGL | 6 | İlgili dönemin ortalama kurları | 6 raporda tamamlanmadı |
| PGSUS | 6 | İşlem tarihindeki kayıtlı kurlar | 2024 ve 2025 FY kabul edildi; 4 ara dönemde açık |
| TAVHL | 6 | Dönem ortalaması; dört ara dönemde önceki FY + açık değişmeme beyanı | 6 raporda tamamlanmadı |
| THYAO | 6 | Aylık ortalama kurlar; karşılaştırmalar için sunum amaçlı yeniden düzenleme yapılmadığı açık | 6 raporda tamamlanmadı |

Tabloda “açık”, araştırmanın henüz kapanmadığı anlamındadır. PDF'lerin eksik olduğu veya şirketin hatalı muhasebe uyguladığı iddia edilmiyor. Buradaki kabul/ret, **programın elindeki kanıtla hangi hesabı güvenle açabileceğine** ilişkindir. İnceleme, tüm 30 PDF'nin bütün sayfalarının elle denetimi değildir: bütün kaynaklarda yöntem ve kaynak bütünlüğü programatik doğrulandı; PGSUS, THYAO ve TAVHL örnek politika sayfaları görüntü olarak da kontrol edildi.

## TTM nasıl hesaplanıyor?

Bu raporlardaki gelir tablosu tutarları, zaten resmî raporda ilgili dönemlerin işlem/ortalama kurlarıyla TL'ye çevrilmiştir. Doğrulanan yol:

```text
Yayımlanmış TL sunumunda TTM
  = cari YTD (TL)
  + önceki FY (TL)
  − cari rapordaki önceki yıl aynı YTD karşılaştırması (TL)
```

Bu katmanda yeni bir dolar/avro kuru çekilmedi ve yayımlanmış tutarlar tekrar çevrilmedi. TÜFE veya kapanış kuru çarpanı uygulanmadı. `translated_historical` rejimi, TL enflasyon muhasebesi rejiminden ve genel nominal rejimden ayrı tutuluyor. Aynı kapsam, aynı sunum para birimi, aynı ana ortaklık kârı tanımı ve uyumlu akış dönemleri koşulları devam ediyor. Fonksiyonel para birimi dönemler arasında değişirse yeni yol onay vermiyor.

**Bu sonuç sabit kurla hesaplanmış TTM değildir.** Kur hareketlerinin yayımlanmış TL sonuçlarındaki etkisi korunur. Özellikle dönem ortalaması kullanılan toplamlarda, FY eksi YTD bakiyesi aylık hareketlerden yeniden kurulmuş kusursuz bir TL nakit akışı serisi olarak yorumlanmamalı. Yöntemi doğrulamak, muhasebe tahminlerini, faaliyet değişikliklerini veya her finansal kalemin ekonomik karşılaştırılabilirliğini bütünüyle doğrulamak değildir.

Sonuçlarda `CROSS_RELEASE_TTM`, `FX_TRANSLATED_HISTORICAL_TRY`, `FX_TRANSLATION_EFFECTS_RETAINED` ve `STATEMENT_SPECIFIC_FX_REVIEW` uyarıları korunur. Eski üç dosya yöntemi gerektiğinde üçüncü dosyanın da ilgili metrik ve fonksiyonel para birimi için onaylı olması gerekir; açık eski raporlar otomatik kabul edilmez.

## Kaynak örnekleri ve önemli farklar

- **ENKAI:** [1566104](https://www.kap.org.tr/tr/Bildirim/1566104), PDF sayfa 18, USD fonksiyonel ölçüm ve gelir/giderin tarihsel veya dönem ortalama kuruyla TL sunumunu açıklıyor. Bağlı ortaklıkların nakit akımlarının USD'ye çevrimine ilişkin açıklama, bütün grubun nihai TL nakit akışının yöntemi yerine kullanılmadı.
- **EREGL:** [1557665](https://www.kap.org.tr/tr/Bildirim/1557665), PDF sayfa 18, bilanço alış/satış kurları ile gelir tablosu ortalama kurlarını açıkça ayırıyor. Gelir tablosuna bilanço kapanış kuru uygulanmadı. USD ve TL nakit akışı sütunlarının varlığı tek başına bütün satırların aynı tek kurla çevrildiğini kanıtlamıyor.
- **PGSUS:** [1566087](https://www.kap.org.tr/tr/Bildirim/1566087), PDF sayfa 16–17, gelir/giderin işlem kurlarıyla çevrimini; gelir, kapsamlı gelir ve nakit akışı tablolarındaki EUR tutarlarının işlem tarihindeki kurlarla TL'den EUR'ya çevrilmesini açıklıyor. Bu açık açıklama 2024/2025 yıllık raporları için kabul edildi. Ara rapordaki “FY ile birlikte okuyunuz” ifadesi tek başına aynı metrik için kesintisiz değişmeme kanıtı sayılmadı.
- **TAVHL:** [1685312](https://www.kap.org.tr/tr/Bildirim/1685312), PDF sayfa 15'te EUR fonksiyonel ölçüm ve yıl içinde muhasebe politikasında değişiklik yapılmadığı açık. Bu ara rapor, daha önce yayımlanmış [1558025](https://www.kap.org.tr/tr/Bildirim/1558025) FY raporunun PDF sayfa 33'teki gelir tablosu çevrim politikasıyla birlikte doğrulandı. Gelecekte yayımlanacak FY raporundan geçmişe bilgi taşınmadı. Bu kanıt zinciri dört ara dönemde kaydedildi.
- **THYAO:** [1565996](https://www.kap.org.tr/tr/Bildirim/1565996), PDF sayfa 18, gelir tablosunda aylık ortalama kur ve karşılaştırmalarda sunum amaçlı yeniden düzenleme yapılmamasını açıklıyor. Bu açıklama nakit akışına genişletilmedi.

PGSUS'un aynı FY raporunda, önceki dönem faaliyet nakdindeki **3.211.711.392 TL'nin** yabancı para çevrim farklarının nakit üzerindeki etkisine yeniden sınıflandığı da açıklanıyor. 2026 ara raporlarında da önceki aynı döneme ilişkin nakit sınıflama düzeltmeleri var. Dolayısıyla sadece kur bilgisini bulmak yeterli değil; karşılaştırmalı sütun ve FY'nin nakit sınıflamalarının uyumu da ayrıca incelenmeli. Gelir tablosu onayından hareketle bu nakit serileri otomatik açılmadı.

[IFRS Foundation IAS 21 açıklaması](https://www.ifrs.org/issued-standards/list-of-standards/ias-21-the-effects-of-changes-in-foreign-exchange-rates/) fonksiyonel ve sunum para birimini ayırır. [IAS 21'in resmî metni](https://www.ifrs.org/content/dam/ifrs/publications/pdf-standards/english/2024/issued/part-a/ias-21-the-effects-of-changes-in-foreign-exchange-rates.pdf?bypass=on), gelir/gider çevriminde işlem tarihi ve uygun ortalama kur yaklaşımını açıklar. Nakit akışının çevrimi ayrıca [IAS 7, paragraf 25–27](https://www.ifrs.org/content/dam/ifrs/publications/pdf-standards/english/2021/issued/part-a/ias-7-statement-of-cash-flows.pdf?bypass=on) kapsamındadır. Standart açıklamaları tek başına ilgili şirketin kaynak onayı yerine konulmadı.

## Kanıt ve teknik kontroller

`config/fx_measurement_reviews.json` her rapor için şirket, dönem, bildirim, yayımlanma zamanı, kapsam, sunum/fonksiyonel para birimi, ölçek, onaylı metrikler ve sayfa bazında politika kanıtını tutar. Önceki FY politikası kullanılan kayıtlarda iki belge de saklanır.

PDF, ana KAP bildirimi ve sayfa metninin SHA-256 özetleri her kullanımda doğrulanır. Ana bildirimde yayımlanma zamanı aranır. Başka şirket/kapsamdan veya cari rapordan sonra yayımlanan bir politika belgesi kabul edilmez. Kaynak sayfası tekrar ayrıştırılır; izin listesi eldeki tablo kanıtını aşamaz. Nakit akışı metriklerini gelir tablosu kanıtıyla onaylayan kayıt reddedilir.

Yeni yol duyarlılık motorunun farklı raporlardan TTM sınıflamasına eklendi. Ana skorlama ve TTM denetimi çıktıları FX inceleme sicilinin SHA-256 özetini de taşır. Ağırlıklar, sektör kuralları ve seçim evreni değişmedi. Veritabanına veya ham PDF/CSV'lere dönüştürülmüş finansal tutar yazılmadı.

## Kalan işler

1. **28 raporun CFO ve amortisman/itfa sunumunu uzlaştırmak:** Bütün grubun TL nakit akışına ilişkin dönemsel yöntem açıklaması veya doğrudan aynı kapsamlı USD/EUR–TL satır mutabakatı gerekiyor. Gelir tablosu ortalamasını nakit akışına kopyalamak çözüm değil.
2. **PGSUS karşılaştırmalı nakit sınıflamaları:** Önceki FY ve aynı YTD'nin, o kesimde bilinen düzeltmelerle aynı sınıflamada olduğunu göstermek gerekiyor. Sonradan yayımlanan bir düzeltme geçmiş kesimde kullanılamaz.
3. **ROE/ROA ortalama bilanço bazları:** Bu görevde çözülmedi; `CROSS_RELEASE_AVERAGE` uyarısı devam ediyor.
4. ASTOR'un önceki 19 eksik sonucu, fiyat/pay doğrulaması ve getiri backtesti bu görevle tamamlanmış sayılmadı.

Önceki aşamanın sonuçları `outputs/ttm_measurement_before_fx_review_2026-11-04` ve `outputs/financial_scores_before_fx_review_2026-11-04` altında korundu. Yeni kaynak incelemesi `outputs/fx_ttm_review/source_reviews.csv`, bütün gerekli kaynakların durumu `outputs/ttm_source_completion/required_source_coverage.csv` içinde. Bu dosyalar pandas ile okunabilir.

Ek çıktılar: `outputs/fx_ttm_review/summary.json`, `recovered_ttm_metrics.csv` ve `remaining_ttm_metrics.csv`. Açık listede dönem, kaynak kimlikleri ve bileşen inceleme bilgileri bulunur; toplu sayılar yeni rasyo çeşidi sayısı değildir.

Yeniden üretim:

```powershell
.\.venv\Scripts\python.exe -m scripts.review_fx_ttm_sources
.\.venv\Scripts\python.exe -m scripts.audit_ttm_measurement
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_ttm_source_completion
.\.venv\Scripts\python.exe -m scripts.research.fx_tools audit-fx
.\.venv\Scripts\python.exe -m pytest -q
```
