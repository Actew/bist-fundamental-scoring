# Ana ortaklık özkaynağı ve ortalama bakiye incelemesi

Tarih: 5 Kasım 2026. Tarihsel bilgi kesimi: 23 Ekim 2026. Sabit 30 yatırım şirketi ve beş onaylı emsal korundu. Başlangıç commit'i `41b53be`; çalışma ağacı başlangıçta temizdi. Önceki beş rapor, kaynak sicilleri ve hesaplama kodu incelendi. Yeni internet taraması veya toplu indirme yapılmadı.

## Kaynakta bulunan kapsam farkı

Dört bankanın konsolide bilançosunda azınlık payları ayrı sayısal satırdır. Konsolide gelir tablosundaki `Grubun Karı (Zararı)` ana ortaklık payını temsil eder: örneğin GARAN 2026-H1 için toplam net kâr 64.414, grup payı 63.442 ve azınlık kârı 972 milyon TL'dir; 63.442 + 972 = 64.414. Dolayısıyla grup kârıyla toplam özkaynağın doğrudan eşleştirilmesi uygun kapsamı sağlamıyordu.

Son raporların tam TL karşılıkları:

| Şirket | KAP bildirimi | Toplam özkaynak | Azınlık payı | Ana ortaklık özkaynağı |
|---|---|---:|---:|---:|
| AKBNK | [1637884](https://www.kap.org.tr/tr/Bildirim/1637884) | 324.751.000.000 | 0 | 324.751.000.000 |
| GARAN | [1639060](https://www.kap.org.tr/tr/Bildirim/1639060) | 489.428.000.000 | 2.769.000.000 | 486.659.000.000 |
| ISCTR | [1642312](https://www.kap.org.tr/tr/Bildirim/1642312) | 540.585.000.000 | 86.540.000.000 | 454.045.000.000 |
| YKBNK | [1639924](https://www.kap.org.tr/tr/Bildirim/1639924) | 286.499.000.000 | 8.000.000 | 286.491.000.000 |
| DSTKF | [1636636](https://www.kap.org.tr/tr/Bildirim/1636636) | 14.817.002.000 | Boş | Doğrulanmadı |

Kaynaklar yerel `outputs/financial_notes/ŞİRKET/BİLDİRİM/` altındaki PDF, `pages.json` ve kaynak URL/SHA-256 taşıyan `evidence.json` dosyalarıdır; ayrıca manifestin işaret ettiği bilanço/gelir CSV'leri incelendi. GARAN PDF sayfa 12, ISCTR sayfa 13 ve YKBNK sayfa 10 bilanço toplamı ve azınlık satırlarını açıkça gösterir. AKBNK PDF sayfa 8 bilanço ve sayfa 12 özkaynak değişim tablosu güncel toplamı destekler. Sayfalar PDF dosyasının fiziksel sayfa numaralarıdır.

DSTKF PDF sayfa 6 bilançosunda kontrol gücü olmayan paylar için sayısal tutar bulunmuyor. Sayfa 10 özkaynak değişim tablosu toplamı ve geçmiş yıl karşılaştırmasını gösteriyor; ana ortaklık/azınlık özkaynak ayrımını tek başına doğrulamıyor. Gelir tablosundaki sıfır azınlık kârı, bilanço azınlık payının sıfır olduğunu kanıtlamaz. Bu nedenle toplam özkaynak otomatik ana ortaklık özkaynağı sayılmadı. Bağlı ortaklık sahiplik zinciri ve tarihsel dönemler için ayrıca kanıt gerekir.

## Uygulama

- Konsolide raporda ayrı ana ortaklık özkaynağı önceliklidir. Bulunmazsa yalnız sayısal toplam özkaynak ve sayısal kontrol gücü olmayan paylar ile fark alınır. Boş satırlar sıfır yapılmaz; yinelenen özkaynak eşleşmelerinde otomatik türetme yapılmaz. Solo raporun toplam özkaynak davranışı korunur.
- Aynı rapordaki doğru tarihli bilanço karşılaştırması, eski rapor bakiyesinden önce kullanılır. İncelenmiş özkaynak değişim kaydı mevcutsa aynı kaynak yolu korunur.
- Raporlar arası ortalama bakiyede iki raporun ölçüm bazı doğrulanır. İki nominal bakiye doğrudan kullanılabilir. İki enflasyon düzeltilmiş bakiyede yalnız önceki bakiye, tarihsel olarak kullanılabilir ve mevcut kaynak sicilince doğrulanan aynı endeks tablosuyla cari satın alma gücüne getirilir. Ham bakiyeler değiştirilmez.
- Ölçüm rejimi bilinmiyorsa, farklıysa veya gereken endeks kanıtı yoksa ortalama bakiye `UNVERIFIED_INPUT` olur. Akış metriklerine verilmiş döviz çevrim onayı bilanço bakiyelerine taşınmaz. Döviz esaslı bilanço yöntemi bu sürümde henüz açılmadı.
- Metrik kaynakları, endeks kontrol ayrıntıları ve politika bayrakları korunur. Strateji sürümü 1.6.0, metrik sözlüğü 1.3.0, ortalama bakiye politikası 1.0.0 oldu. TTM politikası 2.3.0 ve bütün ağırlıklar aynıdır. Rasyo formülleri ve sektör profilleri değiştirilmedi.

## Önce / sonra

Referans skorlar `outputs/financial_scores_before_balance_review_2026-11-05` altında kopyalandı. Eski `outputs/financial_scores_with_peers` dosyalarının bu kopyayla aynı olduğu SHA-256 ile kontrol edildi. Kapsam denetiminin referans dosyaları da ayrıca korundu. Yeni skorlar ayrı `outputs/financial_scores_balance_review_2026-11-05` klasöründedir; 4 Kasım kapsam raporu tarihsel referans olarak yerinde bırakıldı, yeni motor sonucu diye güncellenmedi.

| Gösterge | Önce | Sonra |
|---|---:|---:|
| Uygun şirket/ay | 253 | 110 |
| Dışlanan şirket/ay | 137 | 280 |
| Beş adayın tamamlandığı ay | 13 | 6 |
| Seçim kaydı | 65 | 42 |

390 şirket/ay kararı ve 2.938 uygulanabilir finansal rasyo/skor bileşeni aynı anahtarlarla karşılaştırıldı. İki tarafta da sayısal skoru olan 68 kayıtta skor değişti; 143 eski skor yeni kontrolde boş kaldı. 228 sıralama alanı değişti; bu sayı boşalan sıralamaları da içerir. 11 ayın sıralı seçim listesi değişti; Eylül ve Ekim 2026 listeleri aynıdır.

Rasyo ham değer alanında 710 fark var: 245'i iki sayısal değer arasında değişim, 465'i eski sayısal değerin artık hesaplanmamasıdır. Farklar ROE'de 380, ROA'da 330 kayıttır. Diğer yedi finansal rasyonun ham değerleri değişmedi. 488 bileşenin durumu değişti; bunlar ham rasyo engelleri yanında emsal yetersizliğini de içerir. Bu sayılar bütün 35 şirketin 4.095 sonucu ile karıştırılmamalıdır: bu karşılaştırma 30 yatırım şirketinin uygulanabilir skor bileşenlerini kapsar. Emsal girdileri de yeni motorla hesaplanarak dağılımlara katıldı.

Ekim 2025–Ocak 2026 kesitlerinde uygun şirket yok. Mayıs–Temmuz 2026 kesitlerinde dört banka uygun, ancak beşinci doğrulanmış şirket yok. Kontenjan eksik veriyle doldurulmadı. Şubat, mart, nisan, ağustos, eylül ve ekim 2026 kesitlerinde beş aday bulundu. Bu, stratejinin getirisi hakkında bir sonuç değildir; önceki hesaplarda ayrıca doğrulanmamış ortalama bilanço girdilerinin etkisini gösterir.

Yeni son kesit sırası: KOZAL, AKBNK, GARAN, TUPRS, ASTOR. Bu liste getiri backtesti veya işlem önerisi değildir; mevcut finansal kalite motorunun kayıtlı çıktısıdır.

## Doğrulama ve açık işler

**221 test ve 165 alt test geçti.** Sayısal azınlık payı çıkarımı, sıfır/boş ayrımı, solo kapsam, yalnız eski bakiyeye endeks uygulanması, kaynak kanıtının taşınması, nominal/yeniden düzeltilmiş baz farkı, eksik endeks ve döviz kanıtının bilanço için yeterli sayılmaması test edildi. Aynı rapor içindeki doğrulanmış karşılaştırmanın dış endekse ihtiyaç duymadığı kontrol edildi. `git diff --check` geçti.

Ortalama bakiye kaynak kapsamı henüz tamamlanmadı. Örneğin AEFES ve AKBNK 2024-H1 PDF'si mevcut aktif dipnot arşivinde bulunmuyor; ISCTR ve YKBNK'nin 2024-H1 PDF'leri mevcut olsa da ölçüm bazı sicilindeki kabul koşullarını karşılayan kayıt yok. Bunlar önceki TTM planındaki 209 kaynağın indirme durumu ile aynı kapsam değildir. Aynı dönemlerin raporlarındaki karşılaştırmalı/özkaynak değişim tabloları ve tarihsel endeksler incelenerek, yalnız yeterli kanıt bulunan kayıtlar açılmalıdır. Özellikle DSTKF'nin sahiplik kapsamı ve döviz esaslı şirketlerin bilanço bazları açık kalır.

ENKAI, PGSUS, THYAO ve TAVHL için önceki nakit akışı/amortisman sicilleri değiştirilmedi; bu dosyada bu incelemelerin tamamlandığı iddia edilmez. ASTOR'un durdurulmuş kaynak araştırması, fiyat/pay adedi doğrulaması ve ertelenmiş sermaye belgesi taraması yeniden başlatılmadı. PostgreSQL güncellenmedi. Değişiklikler yereldir; commit/push yapılmadı.

Yeniden üretim:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.build_financial_scores --output outputs/financial_scores_balance_review_2026-11-05
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity compare-balances
```

Son klasörde `changes.csv` alan bazlı farkları, `comparison.json` eşleştirme sayılarını ve kaynak/kod hashlerini, `summary.json` aylık seçim yeterliliğini içerir. Kayıtların `INSUFFICIENT_ELIGIBLE_COMPANIES` durumu korunur.
