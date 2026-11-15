# Eksik veri ve skorlama kuralları — ilk strateji

**1.7.1 / ölçüm politikası 2.3.1**: 23 Ekim 2025 kesitindeki 28 kaynak arşivi tamamlandı; 24 ölçüm bazı doğrulandı. 31 rasyo hesabı açıldı ve uygun şirket sayısı 3'ten 16'ya çıktı. Beşli seçim GARAN, ASELS, TCELL, FROTO, TTKOM. Ağırlıklar ve formüller korunur. Bu çalışma yalnız Ekim kesitini yeniden hesaplar; önceki 13 aylık dosyaların üzerine yazılmaz. [Kaynak incelemesi ve karşılaştırma](archive/reports/october_2025_source_validation.md).

5 Kasım 2026 — **1.7.0 / ortalama bakiye politikası 1.1.0**: Hedefli tarihsel kaynak tamamlama ve aynı raporun tam uzlaştırılmış özkaynak değişim karşılaştırmalarıyla 195 rasyo hesabı açıldı. Sıkı kontrol sonrası 110 olan uygun şirket/ay sayısı 171, beş seçim tamamlanan ay sayısı 6'dan 12'ye ve seçim kaydı 42'den 63'e çıktı. Ekim 2025 üç adayla eksik kalır. Ağırlıklar ve sektör kuralları korunur. Yeni çıktı `outputs/financial_scores_recovered_balances_2026-11-05` altındadır. [Kaynak incelemesi ve sonuçlar](archive/reports/balance_source_recovery_2026-11-05.md). Aşağıdaki önceki sürüm sayıları tarihsel referanstır.

5 Kasım 2026 — yeni kod sürümü **1.6.0 / ortalama bakiye politikası 1.0.0**: Konsolide özkaynakta ana ortaklık satırı yoksa yalnız sayısal toplam özkaynak ve sayısal azınlık payı ile ana ortaklık tutarı türetilir. Boş azınlık satırı sıfır değildir. Ortalama bakiyelerde aynı raporun tarihli karşılaştırması önceliklidir; raporlar arası tutarlar doğrulanmış nominal bazda veya tarihsel kullanılabilir endeksle ortak satın alma gücünde birleştirilir. Finansal akışlara özgü döviz kanıtı bilanço bakiyelerini onaylamaz. Eksik kanıt engellenir. Ağırlıklar ve rasyo formülleri korunmuştur. Önceki 1.5.0 çıktı dosyaları yerinde korunur; yeni inceleme çıktısı `outputs/financial_scores_balance_review_2026-11-05` altındadır. Aşağıdaki 1.5.0 sayıları tarihsel referanstır; yeni sonuç diye okunmamalıdır.

Güncel sürüm **1.5.0 / ölçüm politikası 2.3.0**: Aynı raporda aynı grup D&A kalemi arasındaki küçük tutar farkı, hem 100.000 tam TL hem %0,001 sınırını sağlıyorsa `IMMATERIAL_RECONCILIATION_DIFFERENCE` uyarısıyla kabul edilir. Kaynak nakit tutarı korunur; dönem, kapsam, sınıflama ve tarih engelleri devam eder. 10 TTM kaydı açıldı, açık TTM 61 oldu. 253 uygun/137 dışlanan şirket-ay kararı ve 13 aylık seçimler, sayısal skorlar ve sıralamalar önceki sürümle aynı. Ağırlıklar değişmedi. [Tolerans ve etki raporu](archive/reports/materiality_policy_impact_2026-11-04.md). Aşağıdaki sürüm sonuçları tarihsel aşamalardır.

Güncel sürüm **1.4.0 / ölçüm politikası 2.2.0**: Nakit tablosuna özgü çevrim kanıtı, tarihli önceki FY bağlantısı ve cari/karşılaştırmalı nakit mutabakatı kontrol edilir. D&A için gider dipnotu uzlaştırması veya doğrulanmış bütün nakit tablosu çevrimi aranır; kullanılan yol sonuçlarda işaretlenir. 209 gerekli kaydın 192'si tamamen, 17'si kısmen incelendi. Açık TTM kaydı 71, uygun şirket/ay 253, dışlanan 137 ve seçim kaydı 65. Ağırlıklar değişmedi. Ayrıntılar [nakit akışı raporunda](archive/reports/cash_fx_review_2026-11-04.md). Aşağıdaki sürüm sonuçları tarihsel aşamalardır.

Güncel sürüm **1.3.0 / ölçüm politikası 2.1.0**: Döviz esaslı raporların yalnız kaynakla doğrulanmış tablo/metrikleri tarihsel TL sunumuyla TTM'ye alınır; gelir tablosu onayı nakit akışına yayılmaz. Aktif planda 181 kaynak tamamen, 28 kaynak kısmen incelendi. 159 TTM ve 159 rasyo/şirket/ay kaydında ölçüm engeli kalktı; uygun şirket/ay sayısı 235, seçim sayısı 65 olarak kaldı. Ağırlıklar değişmedi. Ayrıntılar [döviz TTM raporunda](archive/reports/fx_ttm_review_2026-11-04.md). Aşağıdaki 1.2.0 sonuçları önceki aşamadır.

Güncel sürüm 1.2.0 / ölçüm politikası 2.0.0: Kaynakla doğrulanabilen TTM bileşenleri aynı satın alma gücüne getirilir; kanıtı tamamlanmayan birleşimler `UNVERIFIED_INPUT` olarak engellenir. Ağırlıklar değişmedi. Güncel denemede 235 uygun, 155 dışlanan şirket/ay kararı ve 65 seçim kaydı var; 13 kesimin her birinde beş aday üretilebiliyor. Aktif plandaki 209 raporun PDF arşivi tamamlandı; 179 ölçüm bazı kabul edildi, beş döviz esaslı şirkette 30 inceleme açık. ROE/ROA ortalama bilanço bazının ayrıca doğrulanması gerekiyor. Ayrıntılar [4 Kasım kaynak tamamlama raporunda](archive/reports/ttm_source_completion_2026-11-04.md). Aşağıdaki önceki sayılar tarihsel aşamalardır.

3 Kasım 2026. ASTOR tarihsel veri araştırması kullanıcının talebiyle şimdilik bırakıldı. Eksik 19 rasyo sonucu korunuyor; bunları doldurmak için yeni varsayım yapılmadı. Sonraki aşama olan finansal skorlama motoru oluşturuldu.

Son güncelleme: KLGYO borç dipnotları uzlaştırıldıktan sonra emsal destekli denemede 261 uygun, 129 dışlanan şirket/ay kararı oluştu. KLGYO'nun önceki 14 borç girdisi eksiği giderildi; 8 sonuç OK, 6 sonuç negatif TTM FAVÖK nedeniyle geçersiz payda olarak kaldı. Kaynak incelemesi `docs/archive/reports/klgyo_borrowing_review_2026-11-03.md` içindedir. Aşağıdaki önceki deneme sayıları aşamaları karşılaştırmak için korunmuştur.

## Stratejinin kapsamı

`financial_quality_v1`, fiyat doğrulaması beklenirken kullanılabilen, açıkça **finansal kaliteye odaklı** bir başlangıç stratejisidir. On iki rasyonun dokuzunu seçer. F/K, PD/DD ve FD/FAVÖK bu stratejinin baştan itibaren dışında olduğundan, eksik piyasa girdilerine göre ağırlık dağıtımı değişmez. Değerleme rasyoları ham motor içinde doğrulama koşullarını korur.

Bu strateji optimize edilmiş veya kazandırdığı gösterilmiş bir model değildir. Ağırlıklar, doygunluk sınırları ve en az emsal sayısı sürümlenen başlangıç varsayımlarıdır. Gelecekteki getirilerle ayarlanmadılar.

## Eksik veri politikası

| Durum | Uygulama |
|---|---|
| Seçili ve sektöre uygun rasyo OK | Skor bileşenine girer |
| MISSING_INPUT veya sonuç satırı yok | Şirket o kesimde dışarıda; toplam skor boş |
| UNVERIFIED_INPUT | Şirket o kesimde dışarıda |
| STALE_DATA | Şirket o kesimde dışarıda |
| INVALID_DENOMINATOR | Şirket o kesimde dışarıda; zarar veya sıfır payda ucuzluk puanına çevrilmez |
| CURRENCY_MISMATCH / SCOPE_MISMATCH | Şirket o kesimde dışarıda |
| Katalogda sektöre uygulanmayan rasyo | Gerekli rasyo ve ağırlık toplamından çıkarılır |
| Uygulanabilir rasyoda beklenmedik NOT_APPLICABLE | Başarısız sonuçtur; şirket dışarıda |
| İlgili rasyo için aynı grupta üç geçerli emsal yok | Şirket dışarıda; başka gruba otomatik geçilmez |

Seçili ve uygulanabilir oranlarda **%100 girdi kapsamı** gerekir. Kapsama oranı tanı amacıyla ayrıca yazılır; %70, %90 gibi oranlar şirketi sıralamaya sokmaz. Sektör kataloğundaki genel %70 kapsama alanı bu stratejide kullanılmaz; strateji daha sıkıdır.

Eksikler sıfırla doldurulmaz, önceki ay skoru taşınmaz, gelecek rapor kullanılmaz. Eksik oran nedeniyle mevcut oranların ağırlıkları yeniden dağıtılmaz. Yalnız yapısal sektör dışlamaları için ağırlıklar kalan uygulanabilir toplamına bölünür. Örneğin bankalarda uygulanabilir üç oran eşit başlangıç ağırlığı taşıyorsa her biri etkin olarak 1/3 olur; birinin eksik olması diğerlerini 1/2'ye çıkarmaz, şirketi dışarıda bırakır.

ASTOR bu kuralla Ekim 2025–Ocak 2026 ve Mayıs–Temmuz 2026 kesimlerinde dışarıda; diğer altı kesimde değerlendirilir. Kalıcı olarak evrenden silinmez. Sabit evren 30 şirket olarak korunur.

## Başlangıç ağırlıkları

| Rasyo | Ağırlık | Amaç |
|---|---:|---|
| ROE | %10 | Özkaynak verimliliği |
| ROA | %10 | Varlık verimliliği |
| Net kâr marjı | %10 | Satışların kârlılığı |
| Hasılat büyümesi | %10 | İş hacmi gelişimi |
| Net kâr büyümesi | %10 | Kâr gelişimi |
| Cari oran | %10 | Kısa vadeli ödeme kapasitesi |
| Finansal borç/özkaynak | %12,5 | Finansman yükü |
| Net borç/FAVÖK | %12,5 | Kazanca göre borç yükü |
| Faaliyet nakdi/net kâr | %15 | Kârın nakitle desteklenmesi |

Kategori dağılımı: kârlılık %30, büyüme %20, likidite %10, borçluluk %25, nakit kalitesi %15. ROE/ROA, iki büyüme ve iki borç oranı ilişkili bilgiler taşır; kategorilere verilen ağırlıklar bu tekrarın kontrol edilmesini kolaylaştırır. Gelecek strateji kıyaslarında bu ilişkiler ayrıca değerlendirilmelidir.

## Normalizasyon ve sıralama

1. Yalnız aynı tarih kesiminin sonuçları alınır. Farklı tarih, yinelenen şirket/rasyo satırı, farklı katalog sürümü ve tutarsız sektör/profil bilgisi reddedilir.
2. Sektör geçmişi o kesimin tarihiyle seçilir. Normalizasyon mevcut sınıflandırmadaki `sector_group` içinde yapılır. `non_financial` geniş bir sanayi/hizmet grubudur; alt sektör düzeyinde emsal ayrımının tamamlandığı iddia edilmez.
3. Her rasyonun emsal dağılımı, o oranı OK olan şirketlerden kurulur. Başka oranı eksik diye dışlanan bir şirketin bu geçerli gözlemi dağılımda kalır. Böylece her rasyo için mevcut geçerli veri kullanılır.
4. En az üç geçerli gözlem gerekir. Kendisi de bu sayıya dahildir. Varsayılan çalıştırma, sabit 30 şirkete ek olarak onaylanmış beş karşılaştırma şirketinin geçerli oranlarını kullanır. Bu şirketler seçim adayı değildir. `--without-peers` yalnız 30 şirketlik temel dağılımı üretir.
5. Büyük değer olumluysa ortalama sıralı yüzdelik puan kullanılır: `100 × (daha düşük gözlem sayısı + (eşit gözlem sayısı − 1)/2) / (n − 1)`. Küçük değer olumluysa `100 − puan` alınır. Eşit gözlemler aynı puanı alır; tüm değerler eşitse 50 olur. Ek bir z-skor dönüşümü uygulanmaz.
6. Ham oran değişmez. Yalnız puanlama değeri cari oranda en çok 3, faaliyet nakdi/net kârda en çok 2 olacak şekilde sınırlandırılır. Net borç/FAVÖK'te negatif değerler puanlamada 0'a doygunlaşır; daha fazla net nakde sınırsız ek ödül verilmez. Bunlar şirketlerin sağlıklı olduğunu ilan eden evrensel eşikler değildir.
7. Toplam skor, uygulanabilir oran puanlarının normalize edilmiş ağırlıklı ortalamasıdır; aralık 0–100'dür. Bu, sektör içindeki göreli konumu temsil eder; beklenen getiri yüzdesi değildir. Sektörlerde farklı sayıda oran kullanılmasının etkisi ileride strateji duyarlılık analizinde incelenmelidir.
8. Uygun şirketler skora göre azalan sıralanır. Toplam skor eşitse şirket kodu alfabetik olarak bağlayıcı olur. En çok beş aday seçilir. Beşten az uygun şirket varsa eksik kontenjan başarısız şirketle doldurulmaz ve kesim ayrıca işaretlenir. Bunun portföy nakit yönetimi kuralı olduğu iddia edilmez.

PD/DD gibi bağlama bağlı yönü olan bir oran, ayrıca tanımlanmış strateji yaklaşımı olmadan bu motora eklenemez. Önce anlamı, yönü ve ROE ile ilişkisi kararlaştırılmalıdır.

## Emsal eklenmeden önceki temel deneme sonucu

13 tarih × 30 şirket = **390 uygunluk kararı** üretildi. 249 şirket/ay uygun, 141 şirket/ay dışarıda. Her ay beş aday bulundu; ay başına uygun şirket sayısı 17–21 arasında değişti. Son kesimde 21 uygun şirket vardı.

141 dışlama kaydının 78'inde yetersiz emsal gerekçesi bulunuyor; diğer 63'ünde rasyo girdisi/geçersiz payda gibi nedenler var. Bu bir öncelikli neden gruplamasıdır: bir kayıtta birden fazla gerekçe bulunabilir.

Yalnız sabit evren kullanıldığında DSTKF, EKGYO, KCHOL, SAHOL, PGSUS ve THYAO'nun sektör gruplarında üç emsal yoktu. Sonuçları farklı sektörlerle karıştırılmadı. Sonraki emsal incelemesinde AGHOL, ALARK, DOHOL, KLGYO ve OZKGY koşullu olarak bağlandı; GARFA ve LIDFA beklemede tutuldu. Emsal destekli sonuçta 260 uygun, 130 dışlanan şirket/ay kararı oluştu. Kaynaklar ve sınırlamalar `docs/archive/reports/peer_pool_review_2026-11-03.md` içinde açıklanıyor. Her tarih ve oran için üç geçerli gözlem koşulu ayrıca aranır.

Hesaplanmış oranların mevcut `CROSS_RELEASE_TTM`, `APPROXIMATE_EBITDA` ve şirket borç tanımı farkları gibi açıklama bayrakları bileşen çıktısında korunur. OK durumu, bu açıklamaların ortadan kalktığı anlamına gelmez. Özellikle Koza'nın şirketçe açıklanan net borç tanımıyla standart katalog tanımı farklıdır; önceki inceleme notları geçerlidir.

Bu çalışma **getiri backtesti değildir**: alım-satım fiyatı, pay doğrulaması, işlem günü, gerçekleşme, komisyon, kayma, temettü/sermaye hareketleri veya portföy getirisi hesaplanmadı. Mevcut fiyat verileri doğrulanmış sayılmadı. Ayın 23'ü gün sonu finansal kesimidir; tatil gününde bu saate işlem yapılabildiği varsayılmaz.

## Dosyalar ve tekrar çalıştırma

- `config/scoring_strategy.toml`: strateji sürümü, dokuz ağırlık, doygunluk sınırları ve uygunluk kuralları.
- `src/services/score_companies.py`: uygunluk, emsal dağılımı, puanlama ve ilk beş seçimi.
- `scripts/build_financial_scores.py`: mevcut raporlardan 13 aylık finansal deneme üretir.
- `tests/test_company_scoring.py`: eksikler, sektör dışlamaları, sıralama yönü, eşitlik, emsal azlığı, doygunluk ve hatalı kesimler.

```powershell
python -m scripts.build_financial_scores
python -m pytest -q
```

Varsayılan çıktılar `outputs/financial_scores_with_peers/` altındadır: `company_scores.csv`, `ratio_score_components.csv`, `selected_candidates.csv`, `summary.json`. `--without-peers` çıktıları `outputs/financial_scores_baseline/` altına yazar. Önceki temel deneme `outputs/financial_scores/` içinde korunur. CSV'ler pandas ile okunabilir. Şirket kararında strateji/katalog sürümü ve ayar dosyasının SHA-256 özeti; bileşenlerde ham değer, puanlama değeri, emsal sayısı, kullanılan şirketler, etkin ağırlık, kaynak kimlikleri ve açıklama bayrakları bulunur.

Doğrulama: **165 test ve 148 alt test geçti**. Üretilen karar tablosunda eksik oranı olan bir şirketin sayısal toplam skor almadığı ve ASTOR'un yedi sorunlu kesimde dışarıda kaldığı ayrıca kontrol edildi.

Sıradaki uygulama adımı: DSTKF ve havayollarında karşılaştırılabilir emsal kapsamını çözmek; getiri backtestine geçerken doğrulanmış fiyat/pay girdilerini, işlem takvimini ve portföy kurallarını bağlamak. ASTOR araştırması bu akışı bekletmiyor.
