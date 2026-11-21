# ASTOR, DSTKF ve TOASO: eksik finansal girdilerin tamamlanması

2 Kasım 2026. İnceleme, sabit 30 şirketin 23 Ekim 2025–23 Ekim 2026 arasındaki 13 aylık kesimini kapsar. Bu çalışma öncesinde 53 MISSING_INPUT rasyo sonucu vardı. **34 sonuç daha hesaplanabilir hale geldi; 19 sonuç yalnız ASTOR'da açık kaldı.** Yeni bir rasyo türü eklenmedi; mevcut 12 rasyonun şirket/ay sonuçları tamamlandı.

| Şirket | Önce eksik sonuç | Tamamlanan | Kalan |
|---|---:|---:|---:|
| ASTOR | 41 | 22 | 19 |
| DSTKF | 6 | 6 | 0 |
| TOASO | 6 | 6 | 0 |
| Toplam | 53 | 34 | 19 |

## ASTOR: solo tablolarla konsolide tablolar birleştirilmedi

2024 ve 2025 ilk çeyrek kayıtları solo, sonraki raporlar konsolide. Bu raporları otomatik olarak aynı kapsam kabul etmedik. Bunun yerine konsolide raporun kendi karşılaştırmalı sütunları ve özkaynak değişim tablosu kullanıldı.

### Kullanılan bilgiler

- **2025 yıl sonu bilançosu:** aynı konsolide dosyadaki 31 Aralık 2024 toplam varlık ve özkaynak karşılaştırmaları okundu. Böylece 2026 Şubat–Nisan kesimlerindeki ROE ve ROA için ortalama bakiyeler tamamlandı. Ara dönem bilançosunun önceki Aralık bakiyesi, önceki yılın aynı çeyrek bakiyesi yerine kullanılmaz.
- **2026 ilk çeyrek gelir/nakit akış tabloları:** aynı dosyadaki 2025 ilk çeyrek karşılaştırmaları, eksik önceki YTD raporu yerine kullanıldı. Aynı kapsamlı 2025 yıllık raporu da mevcut olduğundan faaliyet kârı, hasılat, nakit akışı ve amortisman TTM girdileri üretilebildi. Mevcut dönemler arası TTM yaklaşımının `CROSS_RELEASE_TTM` notu korunur; farklı raporların enflasyon satın alma gücü bazlarının aynı olduğu ayrıca varsayılmaz.
- **Özkaynak değişim tabloları:** 2025 H1, 2025 Q3 ve 2026 Q1 raporlarında önceki yılın aynı dönem kapanış özkaynakları bulundu. Alt bileşenlerin toplamı kontrol edildi ve cari kapanış bilançosuyla uzlaştırıldı.
- **Önceki yıllık net kâr:** aynı üç tablonun yıl başı satırındaki açıkça etiketlenmiş “net dönem kârı” sütunu okundu. Bu, önceki yılın devreden net dönem kârıdır; geçmiş yıllar kârları değişiminden tahmin edilmedi. Yıl başı özkaynak bileşenleri de ayrıca uzlaştırıldı. Eksik rapor nedeniyle hesaplanamayan net kâr TTM, cari YTD + bu yıllık kâr − aynı dosyadaki önceki YTD kârıyla üretildi. Üç tutar aynı dosyanın sunum bazındadır.

| Girdi | Rapor | Değer, TL | Fiziksel PDF sayfası |
|---|---|---:|---:|
| 30 Haziran 2024 özkaynak | 2025 H1 | 22.320.349.008 | 8 |
| 2024 yıllık net kâr, 1 Ocak 2025 satırı | 2025 H1 | 5.862.725.095 | 8 |
| 30 Eylül 2024 özkaynak | 2025 Q3 | 24.432.264.358 | 6 |
| 2024 yıllık net kâr, 1 Ocak 2025 satırı | 2025 Q3 | 6.302.686.378 | 6 |
| 31 Mart 2025 özkaynak | 2026 Q1 | 31.186.808.924 | 6 |
| 2025 yıllık net kâr, 1 Ocak 2026 satırı | 2026 Q1 | 8.438.880.744 | 6 |

Aynı yılın kârının iki farklı raporda farklı görünmesi, farklı sunum/satın alma gücü tarihlerinden kaynaklanabilir. Bunlar birbirinin üzerine yazılmadı; hangi raporun içindeki karşılaştırma kullanıldıysa o dosyanın tutarı ve yayımlanma tarihi korundu.

Kaynaklar: [2025 H1 KAP eki](https://www.kap.org.tr/tr/api/file/download/4028328c98455aea0198bcf20b0c507d), [2025 Q3 KAP eki](https://www.kap.org.tr/tr/api/file/download/4028328c998ee9d7019a6f5fd2900f28), [2025 FY KAP eki](https://www.kap.org.tr/tr/api/file/download/4028328d9c4c12c8019c6c0d8a6c104a), [2026 Q1 KAP eki](https://www.kap.org.tr/tr/api/file/download/4028328c9d7b22d3019e1763c74a1312).

ASTOR'da tamamlanan 22 sonuç: 10 ROE, 3 ROA, 3 net kâr marjı, 3 net borç/FAVÖK ve 3 faaliyet nakdi/net kâr. Son üç grubun tamamlanan ayları 2026 Mayıs–Temmuz'dur.

## DSTKF: halka arz öncesi rapor bulundu

Eksik 30 Eylül 2024 konsolide raporu, şirketin [resmî halka arz sayfasındaki Ek 5](https://www.destekfaktoring.com.tr/halka-arz) içinde bulunuyor. [Resmî şirket PDF'i](https://www.destekfaktoring.com.tr/pdf/ek-5-finansal-tablolar-ve-bdr.pdf) taranmış belge olduğu için otomatik metin çıktısı boştu. İlgili sayfalar görsel olarak incelendi; yalnız gereken iki bakiye aktarıldı:

| Bakiye | Rapordaki tutar, bin TL | Gerçek TL | Fiziksel PDF sayfası |
|---|---:|---:|---:|
| Toplam varlıklar | 18.983.655 | 18.983.655.000 | 7 |
| Toplam özkaynak | 3.997.227 | 3.997.227.000 | 8 |

Raporun denetçi imzası 15 Kasım 2024'tür; bu tarih yayımlanma tarihi kabul edilmedi. Halka arz lideri Tera Yatırım'ın [22 Ocak 2025 tarihli izahname ve ekleri duyurusu](https://www.terayatirim.com/duyurular/destek-finans-faktoring-a-s-onayli-izahname-ve-ekleri/173) yayım gününün kanıtı olarak arşivlendi. Kesin saat bilinmediği için tarih hassasiyeti ayrıca kaydedildi ve veri **23 Ocak 2025 00:00 Türkiye saati** itibarıyla kullanılabilir kabul edildi. Modeldeki 22 Ocak 00:00 değeri günün tarih gösterimidir; gerçek bildirim saati olduğu iddia edilmez.

Bu iki bakiyeyle 2025 Kasım, Aralık ve 2026 Ocak kesimlerinin ROE/ROA sonuçları tamamlandı. TTM net kârın eksik eski YTD bileşeni ise 2025 Q3 KAP gelir tablosunun tarihleri doğrulanmış karşılaştırmalı sütunundan sağlandı. Kaynak: [2025 Q3 KAP eki](https://www.kap.org.tr/tr/api/file/download/4028328d998eebe8019a6e7fc2f77174).

Yeni kayıt tam ayrıştırılmış bir rapor değildir: kaynak adı `ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY`, kimliği `DSTKF-IPO-2024Q3-BALANCE` olan, iki kalemlik kısmi bilanço çıkarımıdır. Üç tablonun tamamı ayrıştırılmış gibi gösterilmedi. Orijinal PDF saklanıyor.

## TOASO: ayrı kısa vadeli satır gerekmiyor

31 Aralık 2025 raporunun dipnot 24'ü, borçların tamamını cari kısım ve uzun vadeli borçlar olarak açıklıyor. Bilanço ile dipnot bileşenleri uzlaştırıldı:

| Borç grubu | Bin TL |
|---|---:|
| Cari TL kredileri | 13.846.748 |
| Cari Avro kredileri | 1.007.500 |
| Cari tahviller | 1.367.750 |
| Cari kiralama yükümlülüğü | 31.584 |
| **Cari toplam** | **16.253.582** |
| Uzun vadeli TL kredileri | 22.509.012 |
| Uzun vadeli Avro kredileri | 11.163.785 |
| Uzun vadeli tahviller | 3.739.192 |
| Uzun vadeli kiralama yükümlülüğü | 3.431 |
| **Uzun vadeli toplam** | **37.415.420** |
| **Brüt finansal borç** | **53.669.002** |

Boş “kısa vadeli borçlanma” hücresine sıfır yazılmadı. Yalnız bu rapora bağlı, kaynak özeti ve alt toplamlarla doğrulanan cari kısım + uzun vadeli toplam kuralı uygulandı. 2026 Şubat–Nisan kesimlerindeki borç/özkaynak ve net borç/FAVÖK olmak üzere 6 sonuç tamamlandı. Kaynak: [KAP PDF'i, fiziksel sayfa 9 ve 66](https://www.kap.org.tr/tr/api/file/download/4028328d9b827483019c43fd2470706d).

Dipnot, konsolide borcun KSF tüketici finansmanı bağlı ortaklığının kredilerini içerdiğini de belirtiyor. Bu nedenle oran, sadece otomotiv işletmesinin solo borç yükü olarak yorumlanmamalıdır.

## ASTOR'da kalan 19 sonuç

| Eksik sonuç | Etkilenen aylık kesimler | Gereken doğrulanmış girdi |
|---|---|---|
| ROA: 7 sonuç | Ekim 2025–Ocak 2026 ve Mayıs–Temmuz 2026 | Sırasıyla 30 Haziran 2024, 30 Eylül 2024 ve 31 Mart 2025 aynı kapsamlı toplam aktif bakiyeleri |
| Net kâr marjı: 4 sonuç | Ekim 2025–Ocak 2026 | Aynı kapsamlı 2024 yıllık hasılat; 2024 aynı YTD karşılaştırması mevcut |
| Net borç/FAVÖK: 4 sonuç | Ekim 2025–Ocak 2026 | Aynı kapsamlı 2024 yıllık faaliyet kârı ve amortisman/itfa; 2024 aynı YTD karşılaştırmaları mevcut |
| Faaliyet nakdi/net kâr: 4 sonuç | Ekim 2025–Ocak 2026 | Aynı kapsamlı 2024 yıllık faaliyet nakit akışı; net kâr artık tamam |

İncelenen ve doğrulanan kaynaklarda bu girdiler ilgili geçmiş kesim için bulunamadı. Ayrı solo raporlar veya 2026 Şubat'ta yayımlanan yıllık karşılaştırmalar geçmişte biliniyormuş gibi kullanılmadı. Özkaynak tablosundan toplam aktif, hasılat veya faaliyet nakdi türetilmedi. Tamamlanmış olduklarını söyleyebilmek için bu dönemlere ait ilave, aynı kapsamlı ve geçmişte erişilebilir bir kaynak gerekir.

## Teknik uygulama ve veritabanı

- `kap_dataset.py` bilanço karşılaştırma tarihlerini de okuyor. Akışlarda kümülatif başlangıç/bitiş tarihleri; bilançoda tek tarih korunuyor. Aralık bakiyesi ile geçen yılın aynı çeyrek bakiyesi karıştırılmıyor.
- `metrics.py` eksik eski dönem girdisini yalnız tarihi doğrulanmış aynı dosya karşılaştırmasıyla tamamlıyor. Önceden hesaplanabilen sonuçların mevcut yöntemi korunuyor. Kaynak para birimleri farklıysa sayı üretilmiyor.
- `equity_comparatives.py` ve `config/equity_comparative_reviews.toml`, ASTOR'un üç raporuna ait özkaynak/yıllık kâr gözlemlerini PDF/ana bildirim özetleri, kapsam, birim, tarih ve bileşen toplamlarıyla doğruluyor. Yıllık net kâr gözlemi başka akış kalemlerine taşınmıyor.
- `supplemental_financials.py` ve `config/supplemental_financial_reports.toml`, DSTKF'nin tarih hassasiyeti açık kısmi kaydını ayrı kaynak olarak yüklüyor. KAP manifestinin ham içeriği değiştirilmedi. Sadece KAP envanteri istenirse `load_financial_reports(..., supplemental_reviews_path=None)` kullanılabilir.
- `borrowing_notes.py`, TOASO'nun farklı sunumunu da kaynak kontrolüyle destekliyor. Mevcut BİM/Koza/Migros kuralları korunuyor.
- İçe aktarıcı rapor kimliğini **kaynak adı + kaynak rapor kimliği** birlikte kullanarak çözüyor. Böylece resmî şirket eki KAP kaydıymış gibi saklanmıyor; farklı kaynaklarda aynı kimlik metni çakışmıyor.
- Katalog sürümü **1.2.2**. Aynı dosyadan ortalama bakiye, aynı dosya TTM ve özkaynak tablosundan yıllık kâr kullanımı sonuçlarda ayrıca işaretleniyor.

Veritabanı aktarımı başarıyla tamamlandı: 30 şirket, 488 rapor/kısmi kaynak kaydı, 87.937 finansal kalem. Bunların 487'si orijinal KAP raporu/sürümüdür; bir kayıt iki kalemlik DSTKF ekidir. KAP bilanço karşılaştırmalarının 30.942'si kaydedildi. DSTKF'nin iki tutarı veritabanından geri okunarak doğrulandı. Var olan kalem değerleri değiştirilmedi; karşılaştırma alanları ve ayrı ek kaynak kaydı eklendi. ASTOR PDF incelemeleri ve borç sunum kuralları hesaplama katmanındaki kaynak kilitli inceleme dosyalarıdır; yapay ham finansal satır oluşturmazlar.

## Sonuç ve doğrulama

| Ölçüm | Önce | Sonra |
|---|---:|---:|
| 13 ayda OK | 2.763 | 2.797 |
| 13 ayda MISSING_INPUT | 53 | 19 |
| Toplam şirket/ay/rasyo sonucu | 4.680 | 4.680 |
| Önceden OK olup değeri/durumu değişen | — | 0 |

Son kesimde zaten finansal eksik yoktu: 23 Ekim 2026'da 217 OK sonucu korunuyor. Tarihsel fiyat/pay doğrulaması tamamlanmış sayılmadı; 13 ayda 1.014 UNVERIFIED_INPUT ve 26 STALE_DATA sonucu aynen duruyor. Geçersiz paydalar ve sektör nedeniyle uygulanmayan oranlar da korunuyor.

Kanıt arşivi `outputs/financial_notes/` altındadır. KAP eklerinin özgün HTTP yanıtları, PDF'leri, ana bildirimleri ve SHA-256 kayıtları saklanır. DSTKF taranmış kaynak PDF'i, şirket ekler sayfası ve tarihli Tera duyurusu ayrıca saklanır. `outputs/` Git'e dahil değildir; başka bilgisayarda hesaplamayı tekrarlamak için bu kanıt arşivi de taşınmalıdır. Kaynak içerikleri değişirse yeni içerikler otomatik onaylanmaz.

Pandas ile okunabilecek çıktılar:

- `outputs/financial_input_audit_remaining_review/monthly_ratios.csv`: 4.680 aylık sonuç.
- Aynı klasörde `ratio_inputs.csv`, `missing_financial_input_details.csv`, `summary.json`, `regression_comparison.json`: girdiler, kaynaklar, kalan eksikler ve önceki sonuçlarla karşılaştırma.
- `outputs/financial_notes/comparative_reconciliation.csv`: altı ASTOR gözlemi ve iki DSTKF bakiyesinin kanıt izi.
- `outputs/financial_notes/borrowing_reconciliation.csv`: önceki 11 borç incelemesine eklenen TOASO dahil 12 doğrulama.

Yerel kaynaklarla tekrar doğrulama:

```powershell
python -m scripts.audit_dataset_coverage inputs --with-market-data --output outputs/financial_input_audit_remaining_review
python -m scripts.audit_comparative_evidence
python -m scripts.research.borrowing_audits audit-all
python -m pytest -q
```

Testler; çeyrek/yıl sonu ayrımını, kümülatif dönemleri, sunum çarpanını, farklı para birimlerini, gelecek raporları, kapsam geçişini, bozulmuş kaynakları, özkaynak/yıllık kâr uzlaştırmalarını, tarih hassasiyetini ve birden fazla kaynağın veritabanında ayrı tutulmasını kapsar.

Son doğrulama: **157 test ve 141 alt test geçti**. Ek gözlemlerin 8/8'i ve borç incelemelerinin 12/12'si yerel kaynaklardan doğrulandı.
