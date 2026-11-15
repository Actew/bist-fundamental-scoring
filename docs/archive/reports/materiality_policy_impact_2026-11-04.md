# Küçük fark politikası ve skorlama etkisi

**Tarih:** 4 Kasım 2026. **Ölçüm politikası:** 2.3.0. **Strateji:** 1.5.0. **Tolerans politikası:** 1.0.0.

## Sonuç

**Küçük farklar uyarıyla kullanılıyor; tanım/kapsam belirsizlikleri engelli kalıyor.** PGSUS'taki iki fark kabul edildi. 10 ek TTM metrik/şirket/ay kaydı, beş D&A ve beş türetilmiş FAVÖK kaydı olmak üzere uyarıyla hesaplanabilir oldu.

| Gösterge | Sıkı kural | Uyarılı kural |
|---|---:|---:|
| Doğrulanmamış TTM kaydı | 71 | 61 |
| Uygun şirket/ay | 253 | 253 |
| Dışlanan şirket/ay | 137 | 137 |
| Aktif dokuz rasyoda OK sonuç | 3.054 | 3.054 |
| Aktif dokuz rasyoda UNVERIFIED_INPUT | 48 | 48 |
| Seçim kaydı / aylık kesim | 65 / 13 | 65 / 13 |

390 şirket/ay kararı eşleştirildi. **Sayısal skoru değişen kayıt: 0; en büyük mutlak skor farkı: 0; sırası değişen kayıt: 0.** 13 ayın beşli seçim listesi, liste içi sıralama dahil aynı kaldı. Şirket uygunluk durumları da değişmedi. Strateji sürümü ve denetim dosyası özetleri değişti; bunlar sayısal skor değişimi olarak sayılmadı.

Bu sonuç, küçük farkları bu stratejide engellemenin seçimleri değiştirmediğini gösteriyor. PGSUS'un CFO incelemeleri devam ettiği ve sektör uygulanabilirliği korunduğu için bu D&A/FAVÖK kayıtlarının açılması şirketi otomatik olarak tam stratejiye uygun hale getirmedi. Kısmen açık rapor sayısı **17** olarak kaldı; D&A bakımından açık rapor sayısı dokuzdan yediye indi. Kalan 61 TTM kaydı **CFO 35 + D&A 13 + FAVÖK 13** şeklinde dağılır.

**216 test ve 165 alt test geçti.** İki eşikten yalnız birini sağlayan durumlar, tam sınır ve sınırın üzeri, bin TL ölçeği, sıfır/işaret değişimi, yanlış dönem, değer düşüklüğü ve alt toplam kapsamı, sıkı mod, kaynak tutarının korunması ve uyarının farklı TTM bileşenlerinden FAVÖK'e aktarımı test edildi. Toplam 1.594 yaprak TTM denklemi denetimde yeniden hesaplandı. Önceki 220 uyarı kontrolü, emsal ham dosya kontrolü ve KLGYO borç denetimi de geçti. Ana skorlama, TTM denetimi ve etki raporunun tolerans sicili özetleri eşleşti.

## Uygulanan kural

Küçük parasal tutar farklılıkları, açık eşiklerle uyarılı kullanıma alındı. Bu sürümün kapsamı aynı raporun **grup giderleri dipnotundaki saf amortisman/itfa** ile nakit akışındaki aynı kalemin doğrulanmasıdır. Bu, evrensel bir muhasebe önemlilik standardı veya getiriyi artırmak için seçilmiş bir parametre değildir; inceleme öncesinde sabitlenmiş, sürümlenen bir başlangıç kuralıdır.

İki koşul birlikte sağlanmalı:

```text
Mutlak fark = |nakit akışı tutarı − gider dipnotu tutarı| × sunum birimi
Göreli fark = mutlak fark / büyük olan mutlak tutar (tam TL)

Mutlak fark ≤ 100.000 TL
VE
Göreli fark ≤ 0,00001  [yüzde olarak %0,001]
```

“100.000 TL veya %0,001” şeklinde alternatif bir kabul yoktur. Küçük tabanlı bir kalemde 20 TL bile göreli sınırı aşarsa reddedilebilir. Bin/milyon TL sunumunda önce tam TL ölçeğine geçilir. Sıfırdan farklı tutara geçiş, işaret değişimi veya sonlu olmayan tutarlar küçük fark adıyla kabul edilmez. Tam eşleşen sıfır tutarlar exact kontrolünü korur.

Parasal eşikten önce şirket, rapor kimliği, kapsam, para birimi, birim, tarih ve YTD/çeyrek sütunları eşleşmelidir. Tolerans yalnız aynı ekonomik kalemin iki sunumunda uygulanır. Satış maliyeti veya segment alt toplamındaki yakın bir tutar grup toplamına eşit sayılmaz. Amortisman, itfa ve değer düşüklüğünü birlikte gösteren satır saf D&A yerine kullanılamaz. Birden fazla farklı uygun karşılık varsa otomatik seçim yapılmaz.

Kural `config/materiality_policy.toml` içinde saklanır. Skorlama ağırlıkları, doygunluk sınırları, emsal sayısı, sektör kuralları ve sıralama yöntemi değiştirilmedi.

## Uyarı ve kaynak değerinin korunması

Kabul edilen fark için `IMMATERIAL_RECONCILIATION_DIFFERENCE` uyarısı yazılır. Kaynak sicilinde iki orijinal tutar, tam TL farkı, göreli fark, sunum birimi, kaynak sayfası ve politika sürümü/özet değeri saklanır. Bu kayıt TTM D&A'ya ve onu kullanan FAVÖK'e aktarılır. Türetilmiş rasyolarda ilgili girdinin uyarıları mevcut aktarım kurallarıyla korunur.

**Hesaplamada nakit akışında yayımlanmış tutar kullanılmaya devam eder.** Gider dipnotu değerine geçilmez; ortalama alınmaz; bir sütun düzeltilmiş gibi yeniden yazılmaz. Ham PDF, XLS, finansal CSV ve veri tabanı tutarları değişmedi.

Kaynak dosya özetleri her kullanımda kontrol edilir; kayıtlı uzlaştırma kaynak sayfasından yeniden üretilir. Tolerans politikası değişirse eski uzlaştırma kanıtı aynıymış gibi kullanılamaz. Ana skorlama ve denetim çıktıları tolerans dosyasının SHA-256 özetini de içerir.

## Hangi örnekler açıldı?

PGSUS'un **1477669 (2025/6)** ve **1513578 (2025/9)** bildirimlerinde aynı önceki YTD amortismanının iki sunumu arasındaki sırasıyla **18 TL** ve **57.425 TL** fark her iki eşiği sağladı. Yayımlanmış nakit akışı tutarları korundu ve karşılaştırma kanıtına uyarı eklendi. Somut tutarlar ve göreli oranlar `outputs/materiality_impact/accepted_differences.csv` içindedir.

| Bildirim | Yayımlanmış nakit akışı karşılaştırması | Gider dipnotu karşılaştırması | Tam TL farkı | Göreli fark (%) |
|---|---:|---:|---:|---:|
| 1477669 | 5.584.589.446 | 5.584.589.464 | 18 | yaklaşık %0,0000003223 |
| 1513578 | 8.736.670.720 | 8.736.728.145 | 57.425 | yaklaşık %0,000657283 |

Bu kabul yalnız D&A girdisine ilişkindir. PGSUS'un faaliyet nakdi çevrim/sınıflama açıklaması eksik dönemleri otomatik onaylanmadı. Şirkete tek bir genel “doğrulandı” etiketi verilmedi.

## Engelli kalan durumlar

- **TAVHL:** Birleşik amortisman/itfa/değer düşüklüğü kapsamı ve eksik nakit çevrim kanıtı küçük tutar farkı sayılmıyor.
- **THYAO:** Kur etkisinin faaliyet nakdine ilişkin sınıflaması dönemler arasında uzlaştırılmadan CFO açılmıyor.
- **ENKAI 1650586:** Çelişkili yıl referansı parasal toleransla çözülmüyor. Tarihli politika bağlantısı otomatik onaylanmıyor.
- Eksik karşılaştırmalı sütun, yanlış dönem, farklı kapsam/para birimi ve ileri tarihli kaynak engelleri devam ediyor.
- Nakit açılış–kapanış mutabakatı bu sürümde tam eşitlik arıyor; eksik kur etkisi bir denkleştirme tutarıyla doldurulmuyor.

## Deneyin kapsamı ve tekrar üretim

Yeni kural çalıştırılmadan önce sıkı sürümün çıktıları `outputs/ttm_measurement_before_materiality_2026-11-04` ve `outputs/financial_scores_before_materiality_2026-11-04` altında korundu. Önceki strateji ve FX sicili `outputs/fx_reviews_before_materiality_2026-11-04` altında saklandı.

Karşılaştırma aynı 30 seçim şirketi, aynı beş onaylı emsal, aynı 13 kesim, aynı finansal kaynaklar ve aynı ağırlıklarla yapıldı. Sonraki getiriler kullanılmadı. Sayısal skorlar Decimal ile, sıralar ve beşli seçim listeleri ayrıca karşılaştırıldı. Yeni kuralın test edilen bu strateji dışındaki her olası skoru etkilemeyeceği iddia edilmiyor.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_fx_ttm_sources
.\.venv\Scripts\python.exe -m scripts.audit_ttm_measurement
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_ttm_source_completion
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity materiality
.\.venv\Scripts\python.exe -m pytest -q
```

Çıktılar `outputs/materiality_impact/` içinde: `accepted_differences.csv`, `recovered_ttm_metrics.csv`, `warning_ttm_metrics.csv`, `company_score_comparison.csv`, `monthly_selection_comparison.csv`, `summary.json`. CSV'ler pandas ile okunabilir.
