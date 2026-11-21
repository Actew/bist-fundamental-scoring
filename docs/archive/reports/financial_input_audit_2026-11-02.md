# Finansal tablo ve rasyo girdisi incelemesi

2 Kasım 2026. Sabit 30 şirket, 487 rapor/sürüm ve 87.935 finansal kalem incelendi. Hesaplama kesimleri 23 Ekim 2025–23 Ekim 2026 arasında ayın 23'ü gün sonudur; bugünün raporları geçmiş kesimlere taşınmadı.

## İlk tamamlanan düzeltme

Eksik görünen bazı girdiler KAP tablosunda mevcut olduğu halde standart kodla eşleşmiyordu. Şu bilanço adları mevcut standart kodlara eklendi:

| Raporda yazan kalem | Standart kod |
|---|---|
| TOPLAM DÖNEN VARLIKLAR | TOTAL_CURRENT_ASSETS |
| TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER | TOTAL_CURRENT_LIABILITIES |
| VARLIKLAR TOPLAMI | TOTAL_ASSETS |
| TOPLAM DURAN VARLIKLAR | TOTAL_NON_CURRENT_ASSETS |
| TOPLAM UZUN VADELİ YÜKÜMLÜLÜKLER | TOTAL_NON_CURRENT_LIABILITIES |

İlk iki eşleştirme 23 şirkette cari oranı, üçüncüsü dört banka ve DSTKF'de aktif kârlılığını tamamladı. Son iki eşleştirme bilanço toplamlarını kontrol etmek için kullanıldı. Başka tablo türündeki benzer adlar bu kodlara eşleştirilmedi.

### Ölçülen sonuç

| Ölçüm | Önce | Sonra |
|---|---:|---:|
| 23 Ekim 2026: hesaplanan rasyo | 183 | 211 |
| 23 Ekim 2026: MISSING_INPUT sonucu | 34 | 6 |
| 13 aylık kesim: hesaplanan rasyo | 2.344 | 2.705 |
| 13 aylık kesim: MISSING_INPUT sonucu | 472 | 111 |

Son kesimde 28, bütün aylarda toplam 361 ek rasyo hesaplanabilir hale geldi. Sonuç sayısı her ay 30 × 12 = 360, toplam 4.680'dir.

Tutarlar değiştirilmedi veya sıfırla doldurulmadı. Sunum birimi mevcut kurala göre bir kez uygulandı. Beş yeni adın eşleştirilmesi mevcut 487 rapor/87.935 kalemle veritabanına da yeniden aktarıldı. Veritabanında TOTAL_ASSETS 487, TOTAL_CURRENT_ASSETS 366 ve TOTAL_CURRENT_LIABILITIES 366 kalemde bulunuyor.

## Hangi rasyo hangi bilgiyi istiyor?

Tablo 23 Ekim 2026 kesimindeki durumu gösterir. Eski aylardaki ek eksikler sonraki bölümde ayrılmıştır.

| Rasyo | Gereken finansal bilgiler | Güncel durum |
|---|---|---|
| ROE | Ana ortaklığa ait TTM net kâr; cari ve bir yıl önceki özkaynağın ortalaması | 30 şirket hesaplanıyor |
| ROA | TTM net kâr; cari ve bir yıl önceki toplam varlıkların ortalaması | 30 şirket hesaplanıyor; beş şirketteki ad eşleştirmesi düzeltildi |
| Net kâr marjı | TTM net kâr ve hasılat | 23 hesaplanıyor; 7 sektörel kapsam dışı |
| Hasılat büyümesi | Aynı raporda cari kümülatif hasılat ve önceki yılın aynı kümülatif dönemi | 23 hesaplanıyor; 7 kapsam dışı |
| Net kâr büyümesi | Aynı raporda cari ve önceki yıl aynı kümülatif net kâr | Girdiler mevcut; 26 hesaplanıyor, 4'ünde önceki yıl paydası geçersiz |
| Cari oran | Dönen varlıklar ve kısa vadeli yükümlülükler | 23 hesaplanıyor; 7 kapsam dışı |
| Finansal borç/özkaynak | Kısa vadeli borçlanma; uzun vadeli borcun kısa vadeli kısmı; uzun vadeli borçlanma; özkaynak | BİM, KOZAL ve Migros'ta bir borç bileşeni boş |
| Net borç/FAVÖK | Aynı borç bileşenleri; nakit; TTM faaliyet kârı ve amortisman/itfa | Aynı üç şirkette borç girdisi eksik; 17 hesaplanıyor, 1 geçersiz payda, 9 kapsam dışı |
| Faaliyet nakdi/net kâr | TTM işletme faaliyetlerinden nakit akışı ve net kâr | Girdiler mevcut; 19 hesaplanıyor, 4 geçersiz payda, 7 kapsam dışı |
| F/K | TTM net kâr; doğrulanmış tarihsel fiyat ve pay miktarı/piyasa değeri | Finansal kâr girdisi mevcut; 29 doğrulanmamış piyasa girdisi, ISCTR eski/eksik sınıf fiyatı nedeniyle bloke |
| PD/DD | Ana ortaklık özkaynağı; doğrulanmış piyasa değeri | Finansal özkaynak girdisi mevcut; piyasa doğrulaması bekliyor |
| FD/FAVÖK | Piyasa değeri + net borç; TTM faaliyet kârı ve amortisman/itfa | Piyasa doğrulaması bekliyor; aynı üç şirkette ayrıca net borç eksik |

`NOT_APPLICABLE` veri hatası değildir. `INVALID_DENOMINATOR` da boş veriyle aynı şey değildir: sıfır/negatif payda için mevcut formül gereği oran üretilmez. Bu sonuçlar tahmini değerle doldurulmadı.

## Kalan finansal girdiler ve somut kaynak ihtiyacı

### BİM, KOZAL ve Migros: borç vade kırılımı

Üç şirketin son 2026 H1 bilanço CSV'sinde `Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları` satırı vardır; cari tutar hücresi boştur. Aynı satırın alt kırılımları da boştur. Bu durum sayısal sıfır olarak yorumlanmadı.

| Şirket | KAP kaynağı | Gerekli ek inceleme |
|---|---|---|
| BIMAS | [1651656](https://www.kap.org.tr/tr/Bildirim/1651656) | Finansal borçlanmalar ve kira yükümlülükleri dipnotunda kısa/uzun vade toplamlarının doğrulanması |
| KOZAL | [1647398](https://www.kap.org.tr/tr/Bildirim/1647398) | Borçlanmalar/kiralama dipnotunda mevcut kısa ve uzun vade satırlarının kapsamı |
| MGROS | [1648240](https://www.kap.org.tr/tr/Bildirim/1648240) | Borçlanmalar ve kira yükümlülüklerinin vade kırılımı |

Son kesimde iki borç rasyosu × üç şirket = 6 MISSING_INPUT sonucu vardır. FD/FAVÖK de bu borç eksikliğinden etkilenir; ancak aynı anda piyasa değeri doğrulanmamış olduğundan üst sonuç UNVERIFIED_INPUT görünür. İnceleme aracı alt bağımlılıkları da açarak bu üç ek finansal eksikliği gösterir.

Öncelik, bu üç finansal raporun dipnotlarıdır. Eksik satır için sıfır varsaymak veya kira borçlarını farklı vadelere yeniden dağıtmak bu çalışmanın parçası değildir. Raporlanan toplam borçtan alternatif bir hesap yapılacaksa, kapsamı kanıtlanmış ayrı bir yöntem olarak uygulanmalıdır.

### ASTOR: konsolidasyon kapsamı değişimi

Arşivde 2024 raporları ve 2025 Q1 solo; 2025 H1 ve sonrası konsolidedir. Bazı aylarda TTM için gerekli önceki FY/aynı YTD ile ortalama bakiyeler aynı konsolidasyon kapsamında bulunmuyor.

İncelenecek karşılaştırmalı dönemler: 30 Haziran 2024, 30 Eylül 2024, 31 Aralık 2024 ve 31 Mart 2025. Gereken şey yalnızca herhangi bir eski rapor değil, kullanılan konsolide kapsamla uyumlu resmî karşılaştırmalı değerlerdir. Solo rakamlar konsolide rakamlara eklenmedi. Cari rapordaki karşılaştırmalı sütunlar, dipnotlar ve kapsam geçişi açıklamaları bu sırayla incelenmelidir.

Aylık sonuçlarda bu durum ROE, ROA, net kâr marjı, net borç/FAVÖK ve faaliyet nakdi/net kârı etkiliyor. F/K ve FD/FAVÖK tarafında da finansal alt girdiler eksik olabilir; piyasa sorunu üst sonuçta bunu gizleyebilir.

### DSTKF: eski aynı ara dönem

Kasım 2025–Ocak 2026 kesimlerinde seçilen dönem 2025 Q3'tür. Arşivde 2024 H1 ve FY mevcut, 2024 Q3 bulunmuyor. Ortalama özkaynak/varlık ve ilgili TTM bileşeni için gereken 30 Eylül 2024 verisi tamamlanmalıdır. 31 Aralık 2024 bakiyesi, 30 Eylül yerine geçirilmedi.

### Diğer eski aylardaki borç eksikleri

TOASO ve MGROS'ta bazı önceki aylarda da borç bileşenleri boş. Dönem, seçilen kaynak rapor ve eksik standart kod `missing_financial_input_details.csv` dosyasındadır. BİM ve KOZAL için borç eksikliği bütün 13 kesimde sürmektedir.

## Kontroller ve yöntem sınırı

Mevcut toplamlar üzerinden 732 bilanço eşitliği tam eşleşti. Kalan 729 kontrol için gereken bütün sınıflandırılmış toplamlar mevcut değildi; bunlar başarılı sayılmadı. Kontrol edilebilen satırlarda fark bulunmadı.

487 orijinal KAP ham dosyasının SHA-256 özeti manifestle eşleşti. Önceden hesaplanabilen 2.344 aylık sonuç, düzeltme sonrasında hem durum hem sayısal değer olarak aynı kaldı; yalnızca 361 ek sonuç hesaplanabilir hale geldi. Piyasa verisi bağlanmadan çalışan finansal inceleme modu da kontrol edildi; aynı finansal eksikleri gösteriyor ve fiyat/pay arşivine ihtiyaç duymuyor.

129 test ve 117 alt test geçti. Yeni uçtan uca test, gerçek KAP CSV düzenindeki toplam adlarının cari orana kadar doğru aktarılmasını, birim çarpanının bir kez uygulanmasını ve boş borç hücresinin sıfıra çevrilmemesini kontrol ediyor.

TTM ve ortalama bakiye hesaplarında mevcut CROSS_RELEASE_TTM/CROSS_RELEASE_AVERAGE işaretleri korunur. Farklı raporlardaki enflasyon sunum temellerinin karşılaştırılabilirliği, ad eşleştirmesinin düzeltilmesiyle kendiliğinden doğrulanmış olmaz. Sonuçlar ham hesaplama katmanına aittir; bütün backtest girdilerinin tamamen onaylandığı anlamına gelmez.

## Üretilen dosyalar

`outputs/financial_input_audit_before/` ilk durumu; `outputs/financial_input_audit/` düzeltme sonrası durumu saklar.

- `report_inventory.csv`: şirket/dönem/sürüm/kapsam/yayımlanma zamanı ve KAP kaynağı.
- `monthly_ratios.csv`: 13 × 30 × 12 sonuç ve durumları.
- `ratio_inputs.csv`: her rasyo için doğrudan ve türetilmiş alt girdilerin durumu.
- `missing_financial_input_details.csv`: eksik standart kalem, gerekli dönem ve başka kapsamda rapor bulunup bulunmadığı.
- `balance_checks.csv`: mevcut toplamlar için bilanço eşitliği kontrolleri.
- `summary.json`: toplamlar, eksik dağılımları ve eşleştirme dosyasının SHA-256 özeti.
- `outputs/raw_ratios_financial_review_2026-10-23.csv`: son kesimin güncellenmiş 360 rasyo sonucu.

Tekrar üretmek için:

```powershell
python -m scripts.audit_dataset_coverage inputs --with-market-data
python -m pytest -q
```

Bir sonraki veri işi sırası: üç şirketin borç dipnotları; ASTOR'un karşılaştırmalı konsolide dönemleri; DSTKF 2024 Q3 bilgileri. Piyasa girdileri bekleyen rasyolar bu finansal tablo çalışmalarından ayrı izlenir.

Yalnızca finansal tabloları incelemek için `--with-market-data` verilmez; araç o durumda fiyat/pay dosyalarına ihtiyaç duymaz. Finansal eksiklerin ayrıntı listesi yine üretilir. Bu raporun önce/sonra durum toplamları, eldeki piyasa adayları bağlanmış iki karşılaştırılabilir çalışmadan alınmıştır. Piyasa katmanı bağlanmadığında değerleme rasyolarının üst durumunun MISSING_INPUT olması, KAP finansal tablosunun eksik olduğu şeklinde yorumlanmamalıdır.
