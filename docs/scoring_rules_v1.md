# Eksik veri ve skorlama kuralları — ilk strateji

## Stratejinin kapsamı

`financial_quality_v1`, fiyat doğrulaması beklenirken kullanılabilen, açıkça **finansal kaliteye odaklı** bir başlangıç stratejisidir. On iki rasyonun dokuzunu seçer. F/K, PD/DD ve FD/FAVÖK bu stratejinin baştan itibaren dışında olduğundan, eksik piyasa girdilerine göre ağırlık dağıtımı değişmez. Değerleme rasyoları ham motor içinde doğrulama koşullarını korur.

Bu strateji optimize edilmiş veya kazandırdığı gösterilmiş bir model değildir. Ağırlıklar, doygunluk sınırları ve en az emsal sayısı sürümlenen başlangıç varsayımlarıdır. Gelecekteki getirilerle ayarlanmadılar.

## Eksik veri politikası

TTM bileşenlerinin dönem, kapsam, para birimi ve ölçüm bazı uyumlu olmalıdır.
Gelir tablosu için verilen çevrim onayı nakit akışına veya bilanço bakiyesine
otomatik uygulanmaz. Küçük tutar farkları yalnız yapılandırılmış önemlilik
sınırları içinde uyarıyla kabul edilir; dönem veya tanım belirsizliği engellenir.
Konsolide ana ortaklık özkaynağı ancak toplam özkaynak ve sayısal azınlık
payından türetilebilir. Boş azınlık payı sıfır sayılmaz.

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
