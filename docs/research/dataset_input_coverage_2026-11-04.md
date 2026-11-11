# Rasyo girdileri: şirket ve dönem bazında mevcut / eksik veri raporu

Denetim tarihi: 4 Kasım 2026. Veri arşivinin ve backtestin son bilgi tarihi: **23 Ekim 2026**.

## Kapsam ve yöntem

Sabit BIST 30 evrenindeki 30 şirket incelendi. AGHOL, ALARK, DOHOL, KLGYO ve OZKGY yalnız karşılaştırma şirketidir; CSV dosyalarında `comparison_only` olarak ayrı tutuldu.

İki kontrol birlikte yapıldı: her rapor sürümündeki 13 temel finansal kalemin standartlaştırılmış sayısal değerleri tarandı; ardından Ekim 2025–Ekim 2026 arasında her ayın 23. günü için mevcut hesaplama motoru yeniden çalıştırıldı. Sonraki tarihlerde yayımlanan bilgi önceki kesitlere taşınmadı. Ham tablolar, kaynak belgeler, rasyo formülleri ve skorlama kuralları değiştirilmedi. Bu çalışma yerel arşiv denetimidir; KAP üzerinde yeni bir yayın veya dipnot taraması yapılmadı.

Ana evrende **488 rapor/kapsam kaydı** var. Bunun 487 adedi ana manifestteki finansal raporlardır; DSTKF 2024-Q3 için ayrıca bir kısmi bilanço kaynağı bulunur. Manifestteki **1461 tablo CSV kaydı** indirilmiş durumda ve işaret edilen yerel CSV/ham dosyalar mevcut. Emsal arşivinde ayrıca **85 rapor/kapsam kaydı** incelendi.

## Dönem kapsamı

2023-Q1–2026-Q3 aralığı 15 finansal dönem içerir. 2026-FY, 23 Ekim 2026 tarihinde henüz tamamlanmadığından `FUTURE_PERIOD` olarak ayrıldı; veri eksiği sayılmadı. Ana evrende **418 şirket-dönem kaydı** var. Bir şirket-dönem kaydının bulunması bütün kalemlerin veya üç tablonun da tam olduğu anlamına gelmez.

| Şirket | Rapor/kapsam kaydı | Veri bulunan dönem | Arşivde bulunmayan geçmiş dönemler |
| --- | --- | --- | --- |
| AEFES | 14 | 14 | 2026-Q3 |
| AKBNK | 28 | 14 | 2026-Q3 |
| ASELS | 14 | 14 | 2026-Q3 |
| ASTOR | 14 | 14 | 2026-Q3 |
| BIMAS | 14 | 14 | 2026-Q3 |
| DSTKF | 10 | 10 | 2023-Q1, 2023-H1, 2023-Q3, 2024-Q1, 2026-Q3 |
| EKGYO | 28 | 14 | 2026-Q3 |
| ENKAI | 14 | 14 | 2026-Q3 |
| EREGL | 15 | 15 | Yok |
| FROTO | 14 | 14 | 2026-Q3 |
| GARAN | 28 | 14 | 2026-Q3 |
| GUBRF | 14 | 14 | 2026-Q3 |
| ISCTR | 28 | 14 | 2026-Q3 |
| KCHOL | 14 | 14 | 2026-Q3 |
| KOZAL | 14 | 14 | 2026-Q3 |
| KRDMD | 14 | 14 | 2026-Q3 |
| MGROS | 14 | 14 | 2026-Q3 |
| PETKM | 14 | 14 | 2026-Q3 |
| PGSUS | 14 | 14 | 2026-Q3 |
| SAHOL | 14 | 14 | 2026-Q3 |
| SASA | 14 | 14 | 2026-Q3 |
| SISE | 14 | 14 | 2026-Q3 |
| TAVHL | 15 | 15 | Yok |
| TCELL | 14 | 14 | 2026-Q3 |
| THYAO | 14 | 14 | 2026-Q3 |
| TOASO | 14 | 14 | 2026-Q3 |
| TTKOM | 14 | 14 | 2026-Q3 |
| TUPRS | 14 | 14 | 2026-Q3 |
| ULKER | 14 | 14 | 2026-Q3 |
| YKBNK | 28 | 14 | 2026-Q3 |

2026-Q3 yalnız EREGL ve TAVHL için mevcut. Diğer 28 şirkette bu dönem arşivde yok. İlk indirme kaydı bunu kesim tarihinde erişilemeyen veya yayımlanmamış rapor olarak sınıflandırıyor; bu denetim güncel yayın durumunu yeniden doğrulamıyor. DSTKF 2024-Q3 ek kaydı yalnız toplam varlıklar ve toplam özkaynak bilgilerini içeren kısmi kaynaktır. Eski `missing.csv` ilk toplamanın günlüğüdür; sonradan eklenen kısmi kaynaklar için güncel tamlık sonucu olarak kullanılmadı.

## Son kullanılabilir rapordaki ham kalemler

Aşağıdaki sayılar her şirketin 23 Ekim 2026 itibarıyla seçilen son finansal dönemine aittir. `Mevcut`, standart kalem olarak sayısal değer bulunduğunu gösterir. `Boş/yok` bir eşlenmiş satırın boş olmasını veya sayısal eşleşmenin bulunmamasını gösterir. Bunlar tek başına rasyo eksiği değildir: sektör uygulanabilirliği ve incelenmiş borç sunumları ayrıca dikkate alınır.

| Kalem | Sayısal değer mevcut | Boş/yok | Çoklu satır incelemesi |
| --- | --- | --- | --- |
| Dönen varlıklar | 25 | 5 | 0 |
| Kısa vadeli yükümlülükler | 25 | 5 | 0 |
| Toplam varlıklar | 30 | 0 | 0 |
| Özkaynak (ana ortaklık / toplam) | 30 | 0 | 0 |
| Kısa vadeli finansal borçlar | 25 | 5 | 0 |
| Uzun vadeli borçların kısa vadeli kısmı | 22 | 8 | 0 |
| Uzun vadeli finansal borçlar | 25 | 5 | 0 |
| Nakit ve nakit benzerleri | 29 | 1 | 0 |
| Hasılat | 25 | 5 | 0 |
| Net kâr (ana ortaklık / toplam) | 30 | 0 | 0 |
| Esas faaliyet kârı | 25 | 5 | 0 |
| İşletme faaliyetlerinden nakit akışı | 25 | 5 | 0 |
| Amortisman ve itfa | 25 | 5 | 0 |

Bankalar ve finansal şirketlerde sanayi tipi hasılat, cari oran veya finansal borç kalemleri istenmeyebilir. Bazı şirketler kısa vadeli borç toplamına uzun vadeli borcun cari kısmını zaten dahil eder; dipnotla doğrulanan bu sunumlarda boş alt satır sıfıra çevrilmez ve borç iki kez sayılmaz. İşlevsel yeterlilik aşağıdaki aylık metrik/rasyo sonuçlarıyla değerlendirilir.

Özkaynak ve net kâr satırlarında ana ortaklık payı ile toplam tutar `value_scope` ve `item_code` sütunlarında ayrıdır. Aynı isimli net kâr ve kapsamlı gelir dağılımı satırları birlikte toplanmadı. Motorun kullandığı ilk standart satır gösterildi; diğer eşleşmeler `additional_mapped_lines_json` içinde ayrıca korundu. Bu ek eşleşmeler kendiliğinden eksik veri sayılmadı.

### Ana ortaklık / toplam özkaynak kapsamı için ek inceleme

AKBNK, GARAN, ISCTR, YKBNK ve DSTKF son konsolide raporlarında ana ortaklık özkaynağı ayrı standart kalemde bulunmuyor. Mevcut motor toplam özkaynağı kullanıyor. Bu beş şirkette toplam özkaynağın ana ortaklık kârıyla uyumu ve varsa kontrol gücü olmayan payların etkisi kaynak üzerinde ayrıca doğrulanmalı. Mevcut `OK` sonuçları bu kapsam kontrolünün tamamlandığını göstermiyor. Bu denetimde hesaplama davranışı değiştirilmedi.

## 13 aylık finansal rasyo sonuçları

Bu sayılar **30 şirket × 13 tarih × 9 finansal rasyo = 3510 sonuç** içindir; rasyo çeşidi veya eksik belge sayısı değildir. Aynı rapor birden fazla ay kullanıldığı için aynı girdi sorunu birden fazla sonucu etkileyebilir.

| Sonuç | Adet |
| --- | --- |
| Hesaplanabildi | 2755 |
| Girdi eksik | 19 |
| Girdi mevcut, gerekli doğrulama tamamlanmamış | 48 |
| Sıfır/negatif payda nedeniyle oran üretilmedi | 116 |
| Sektör/profil için uygulanmıyor | 572 |

| Şirket | Hesaplanan | Eksik girdi | Doğrulama bekleyen | Geçersiz payda | Uygulanmıyor |
| --- | --- | --- | --- | --- | --- |
| AEFES | 117 | 0 | 0 | 0 | 0 |
| AKBNK | 39 | 0 | 0 | 0 | 78 |
| ASELS | 117 | 0 | 0 | 0 | 0 |
| ASTOR | 98 | 19 | 0 | 0 | 0 |
| BIMAS | 117 | 0 | 0 | 0 | 0 |
| DSTKF | 39 | 0 | 0 | 0 | 78 |
| EKGYO | 114 | 0 | 0 | 3 | 0 |
| ENKAI | 111 | 0 | 6 | 0 | 0 |
| EREGL | 117 | 0 | 0 | 0 | 0 |
| FROTO | 117 | 0 | 0 | 0 | 0 |
| GARAN | 39 | 0 | 0 | 0 | 78 |
| GUBRF | 109 | 0 | 0 | 8 | 0 |
| ISCTR | 39 | 0 | 0 | 0 | 78 |
| KCHOL | 36 | 0 | 0 | 3 | 78 |
| KOZAL | 116 | 0 | 0 | 1 | 0 |
| KRDMD | 97 | 0 | 0 | 20 | 0 |
| MGROS | 117 | 0 | 0 | 0 | 0 |
| PETKM | 79 | 0 | 0 | 38 | 0 |
| PGSUS | 90 | 0 | 11 | 3 | 13 |
| SAHOL | 26 | 0 | 0 | 13 | 78 |
| SASA | 101 | 0 | 0 | 16 | 0 |
| SISE | 117 | 0 | 0 | 0 | 0 |
| TAVHL | 92 | 0 | 20 | 5 | 0 |
| TCELL | 117 | 0 | 0 | 0 | 0 |
| THYAO | 90 | 0 | 11 | 3 | 13 |
| TOASO | 114 | 0 | 0 | 3 | 0 |
| TTKOM | 117 | 0 | 0 | 0 | 0 |
| TUPRS | 117 | 0 | 0 | 0 | 0 |
| ULKER | 117 | 0 | 0 | 0 | 0 |
| YKBNK | 39 | 0 | 0 | 0 | 78 |

### Hesaplamayı engelleyen girdi sorunları: şirket ve finansal dönem

| Şirket | Kullanılan finansal dönem sonu | Durum | Girdi | Etkilenen aylık kesit |
| --- | --- | --- | --- | --- |
| ASTOR | 2025-06-30 | MISSING_INPUT | AVERAGE_TOTAL_ASSETS | 1 |
| ASTOR | 2025-06-30 | MISSING_INPUT | CFO_TTM | 1 |
| ASTOR | 2025-06-30 | MISSING_INPUT | D_AND_A_TTM | 1 |
| ASTOR | 2025-06-30 | MISSING_INPUT | EBITDA_TTM | 1 |
| ASTOR | 2025-06-30 | MISSING_INPUT | OPERATING_PROFIT_TTM | 1 |
| ASTOR | 2025-06-30 | MISSING_INPUT | REVENUE_TTM | 1 |
| ASTOR | 2025-09-30 | MISSING_INPUT | AVERAGE_TOTAL_ASSETS | 3 |
| ASTOR | 2025-09-30 | MISSING_INPUT | CFO_TTM | 3 |
| ASTOR | 2025-09-30 | MISSING_INPUT | D_AND_A_TTM | 3 |
| ASTOR | 2025-09-30 | MISSING_INPUT | EBITDA_TTM | 3 |
| ASTOR | 2025-09-30 | MISSING_INPUT | OPERATING_PROFIT_TTM | 3 |
| ASTOR | 2025-09-30 | MISSING_INPUT | REVENUE_TTM | 3 |
| ASTOR | 2026-03-31 | MISSING_INPUT | AVERAGE_TOTAL_ASSETS | 3 |
| ENKAI | 2026-06-30 | UNVERIFIED_INPUT | CFO_TTM | 3 |
| ENKAI | 2026-06-30 | UNVERIFIED_INPUT | D_AND_A_TTM | 3 |
| ENKAI | 2026-06-30 | UNVERIFIED_INPUT | EBITDA_TTM | 3 |
| PGSUS | 2025-06-30 | UNVERIFIED_INPUT | CFO_TTM | 1 |
| PGSUS | 2025-09-30 | UNVERIFIED_INPUT | CFO_TTM | 4 |
| PGSUS | 2026-03-31 | UNVERIFIED_INPUT | CFO_TTM | 3 |
| PGSUS | 2026-06-30 | UNVERIFIED_INPUT | CFO_TTM | 3 |
| TAVHL | 2025-09-30 | UNVERIFIED_INPUT | CFO_TTM | 4 |
| TAVHL | 2025-09-30 | UNVERIFIED_INPUT | D_AND_A_TTM | 4 |
| TAVHL | 2025-09-30 | UNVERIFIED_INPUT | EBITDA_TTM | 4 |
| TAVHL | 2026-03-31 | UNVERIFIED_INPUT | CFO_TTM | 3 |
| TAVHL | 2026-03-31 | UNVERIFIED_INPUT | D_AND_A_TTM | 3 |
| TAVHL | 2026-03-31 | UNVERIFIED_INPUT | EBITDA_TTM | 3 |
| TAVHL | 2026-06-30 | UNVERIFIED_INPUT | CFO_TTM | 2 |
| TAVHL | 2026-06-30 | UNVERIFIED_INPUT | D_AND_A_TTM | 2 |
| TAVHL | 2026-06-30 | UNVERIFIED_INPUT | EBITDA_TTM | 2 |
| TAVHL | 2026-09-30 | UNVERIFIED_INPUT | CFO_TTM | 1 |
| TAVHL | 2026-09-30 | UNVERIFIED_INPUT | D_AND_A_TTM | 1 |
| TAVHL | 2026-09-30 | UNVERIFIED_INPUT | EBITDA_TTM | 1 |
| THYAO | 2025-06-30 | UNVERIFIED_INPUT | CFO_TTM | 1 |
| THYAO | 2025-09-30 | UNVERIFIED_INPUT | CFO_TTM | 4 |
| THYAO | 2026-03-31 | UNVERIFIED_INPUT | CFO_TTM | 3 |
| THYAO | 2026-06-30 | UNVERIFIED_INPUT | CFO_TTM | 3 |

Bu tablo doğrudan rasyo girdileriyle birlikte alt bileşenleri de gösterir; satır sayıları birbirine eklenerek eksik rasyo sayısı bulunmaz. Tam tarih, kaynak kimliği ve gerekçe `unavailable_required_inputs.csv` içindedir. Sayısal değeri bulunduğu halde döviz çevrimi, ölçüm temeli veya tanımı doğrulanmayan girdiler eksik ham veriyle birleştirilmedi.

### Son kesitte hesaplamayı engelleyen finansal girdiler

| Şirket | 23 Ekim 2026 itibarıyla kullanılamayan finansal girdiler |
| --- | --- |
| AEFES | Yok |
| AKBNK | Yok |
| ASELS | Yok |
| ASTOR | Yok |
| BIMAS | Yok |
| DSTKF | Yok |
| EKGYO | Yok |
| ENKAI | CFO_TTM, D_AND_A_TTM, EBITDA_TTM |
| EREGL | Yok |
| FROTO | Yok |
| GARAN | Yok |
| GUBRF | Yok |
| ISCTR | Yok |
| KCHOL | Yok |
| KOZAL | Yok |
| KRDMD | Yok |
| MGROS | Yok |
| PETKM | Yok |
| PGSUS | CFO_TTM |
| SAHOL | Yok |
| SASA | Yok |
| SISE | Yok |
| TAVHL | CFO_TTM, D_AND_A_TTM, EBITDA_TTM |
| TCELL | Yok |
| THYAO | CFO_TTM |
| TOASO | Yok |
| TTKOM | Yok |
| TUPRS | Yok |
| ULKER | Yok |
| YKBNK | Yok |

## Fiyat ve pay adedi

Ana fiyat dosyasında **15480 günlük kayıt** var; bağımsız ham fiyat doğrulamasından geçen kayıt sayısı **0**. 29 şirkette 1 Ekim 2024–23 Ekim 2026 arasında 519 kayıt, DSTKF için 6 Şubat 2025–23 Ekim 2026 arasında 429 kayıt bulunuyor. Bu kayıt sayımı borsa seans takviminin bağımsız tamlık doğrulaması değildir.

Sermaye/pay adedi aday dosyasında **164 kayıt** var. `VERIFIED` statüsünde kayıt bulunmuyor. KAP’ta sermaye tutarının bulunması, her geçmiş işlem gününün pay adedinin ve piyasa yürürlük tarihinin doğrulandığı anlamına gelmiyor. ISCTR için A/B/C sınıf fiyatları ve sınıf sermayeleri ayrıca kontrol ediliyor.

**30 şirketin 13 kesitinin tamamında (390 şirket-tarih) doğrulanmış piyasa değeri üretilemiyor.** Bu nedenle sektör için uygulanabilir F/K, PD/DD ve FD/FAVÖK sonuçları kullanıma açılmadı. Şirket, tarih, kullanılan kapanış, pay adedi adayı ve engelleme gerekçesi `monthly_market_inputs.csv` dosyasında bulunur.

## Durumların anlamı ve sınırlar

- `PRESENT`: sayı veya hesaplanabilir metrik mevcut. Motorun mevcut kuralları kapsamındaki kullanılabilirliktir; bütün muhasebe tanımlarına bağımsız onay verildiği anlamına gelmez.
- `MISSING_INPUT`: gereken dönem, aynı kapsamlı bakiye veya kalem sağlanamamış.
- `UNVERIFIED_INPUT`: gerekli kaynak/doğrulama koşulu tamamlanmadığı için kullanım engellenmiş.
- `INVALID_DENOMINATOR`: veri var; sıfır/negatif payda nedeniyle tanımlı rasyo hesaplanmıyor.
- `NOT_APPLICABLE`: sektör/profil kuralıyla kapalı. Veri tamamlama işi sayılmaz.
- `ARCHIVE_ABSENT`: yerel tarihsel arşivde rapor yok. Güncel KAP yayını yoktur iddiası değildir.

Küçük farklarla kullanım izni verilen girdilerin uyarıları `flags` sütununda korundu. ROE/ROA ortalama bakiyelerinde mevcut motorun dönem eşleştirmesi kullanıldı; bu bakiyelerin enflasyon/döviz ölçüm temelleri, TTM bileşenleri için yapılan inceleme düzeyinde ayrıca doğrulanmış sayılmamalıdır. Ham satırın bulunması veya motorun `OK` üretmesi bu açık incelemenin tamamlandığı anlamına gelmez.

## Ayrıntılı dosyalar

- `company_period_items.csv`: 30 şirket ve 5 emsal için 2023–2026 dönem matrisi, 13 kalemin durumu ve değeri, rapor tarihi, sürüm ve kapsam.
- `report_items.csv`: bütün rapor/kapsam kayıtlarındaki kalemler ve karşılaştırmalı sütunlar. Önceki sürümler ve kısmi kaynaklar korunur.
- `monthly_metrics.csv`: 13 aylık kesitte 21 temel/türetilmiş metrik, kaynak ve uyarılar.
- `monthly_ratios.csv`: 12 rasyo için hesaplanma durumu ve kullanılamayan girdiler.
- `unavailable_required_inputs.csv`: yalnız uygulanabilir rasyolarda gereken ve kullanılamayan girdiler.
- `monthly_market_inputs.csv`: 30 şirketin 13 tarihli fiyat/pay adedi adayları ve doğrulama durumu.
- `company_summary.csv`: şirket bazında dönem ve finansal rasyo özeti.
- `summary.json`: toplu sayılar ve kullanılan manifest/konfigürasyon dosyalarının SHA-256 özetleri.

CSV dosyaları UTF-8 BOM kodlamalı, virgülle ayrılmıştır. Sayısal değerlerde ondalık ayırıcı noktadır. `value` tam para birimi cinsindedir; `original_value` raporun gösterim birimindedir. Para birimi ve birim çarpanı ayrıca saklanır. Farklı para birimleri doğrudan toplanmamalıdır. Eksik sayısal alanlar boş bırakılır; sıfırla doldurulmaz.

Yeniden çalıştırma: `python -m scripts.audit_dataset_coverage`. Çıktı dizini: `outputs/dataset_coverage_2026-11-04`.
