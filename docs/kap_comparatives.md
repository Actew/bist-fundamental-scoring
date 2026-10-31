# KAP karşılaştırmalı dönem bağlantısı

Katalog 1.1.0, 31 Ekim 2026.

## Yapılan değişiklik

Gelir tablosu ve nakit akışı CSV'lerinden cari yıl kümülatif dönem ve önceki yıl aynı kümülatif dönem başlıkları okunur. Başlangıç/bitiş tarihleri doğrulanmadan yan sütuna önceki dönem anlamı verilmez. Bilinmeyen düzenler ve tarih uyuşmazlıkları eksik veri olarak kalır.

FinancialItemData ve finance.financial_items şu alanları taşır: period_start, period_end, comparative_value, comparative_period_start, comparative_period_end, comparative_basis, comparative_source_column. Karşılaştırmalı değer sunum biriminde aynen saklanır; rasyo metriklerine geçerken birim çarpanı bir kez uygulanır. Mevcut rapor kaydı yayımlanma zamanı, konsolidasyon kapsamı, sürüm ve kaynak bağlantısını taşımaya devam eder.

Yeni migration: 8c21d7e09a43. İçe aktarma eski rapor sürümlerini birlikte korur. Kaynak CSV'ler değiştirilmez; eksik karşılaştırmalı değer eski rapordan otomatik doldurulmaz.

## Büyümenin kesin tanımı

- Hasılat: REVENUE_YTD / REVENUE_YTD_PRIOR - 1.
- Net kâr: NET_INCOME_YTD / NET_INCOME_YTD_PRIOR - 1.
- Q1/Q1, H1/H1, Q3/Q3, FY/FY karşılaştırılır. Yalnızca FY karşılaştırması yıllık toplam büyümesidir. Ara dönem büyümesi son on iki ay büyümesi değildir.
- İki değer aynı raporun aynı satırından gelir. Konsolide net kârda ana ortaklık payı zorunludur; toplam kârla karıştırılmaz. Banka şablonundaki Grubun Karı (Zararı) ana ortaklık kârına eşlenir.
- As_of anında bilinmeyen rapor veya düzeltme geleceğe dönük olarak kullanılmaz.
- Önceki değer sıfır/negatifse INVALID_DENOMINATOR üretilir. Önceki zarar cari kâra dönmüşse TURNAROUND işaretlenir.
- Sektör uygulanabilirlik kuralları korunur; örneğin bankalar için sanayi hasılat büyümesi üretilmez.

Önceki 1.0.0 katalogda tasarlanan TTM büyümesi yerine bu tanım açıkça 1.1.0 ile sürümlenmiştir. Yeni CSV'lerde period_basis ve catalog_version kolonları bulunur. Eski TTM lag metrikleri geriye uyum için tutulmuştur; yeni büyüme formüllerinde kullanılmaz.

## Tekrarlanabilir kontrol

Proje kökünde:

    python -m scripts.validate_growth_ratios

Bu işlem Ekim 2025–Ekim 2026 arasındaki her ayın 23'ü gün sonu için 30 şirket ve iki büyüme rasyosu üretir. Çıktı: outputs/growth_validation/monthly_growth_ratios.csv. Bu bir veri kapsamı kontrolüdür; işlem fiyatı veya portföy backtesti değildir.

Son tek-kesit çıktı: outputs/raw_ratios_2026-10-23.csv.

## Doğrulama sonucu

487 rapor ve 87.935 finansal kalem veritabanına aktarıldı. Kaynak arşivde 19.242 gelir tablosu, 26.351 nakit akışı kaleminin karşılaştırmalı değeri okundu. 13 aylık kesitte 780 büyüme sonucu: 622 OK, 91 NOT_APPLICABLE, 67 INVALID_DENOMINATOR; MISSING_INPUT yok.

23 Ekim 2026 kesitinde hasılat büyümesi 23 şirkette, net kâr büyümesi 26 şirkette hesaplandı. KRDMD, PETKM, SAHOL ve SASA için önceki dönem zararından kâra dönüş TURNAROUND ile işaretlendi; büyüme yüzdesi üretilmedi.

Tüm testler: 92 test ve 107 alt test başarılı. Cari/önceki sütun ayrımı, yanlış veya eksik tarih başlığı, üç aylık sütunların reddi, birim çarpanı, sıfır/negatif/eksik karşılaştırmalı değer, gelecekte yayımlanan düzeltme, solo/konsolide kâr ayrımı ve FY hesabı sınandı.

## Kalan veri sınırları

Kaynağın aynı raporda sunduğu karşılaştırmalı değer korunur; enflasyon düzeltmesinin yapıldığı veya karşılaştırılabilirliğin kusursuz olduğu kendiliğinden varsayılmaz. Diğer rasyoların ayrı raporlardan oluşturulan TTM bileşenleri için CROSS_RELEASE_TTM uyarısı geçerlidir. Finansal tablo sütunlarının bağlanması, tarihsel fiyat/pay adedi doğrulamasını tamamlamaz.
