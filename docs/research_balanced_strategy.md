# 13 aylık dengeli araştırma stratejisi

Sürüm: `balanced_quality_value_research_v1` / 1.0.0. 8 Kasım 2026.

12 Kasım'da [ayrı ağırlık/filtre dosyalarıyla karşılaştırma](archive/reports/strategy_comparison_2026-11-12.md)
eklendi. Bu sayfadaki ana strateji ve sonuçlar korunur; deneyler başka kimlik
ve çıktı klasörleriyle çalışır.

Amaç, sabit 30 yatırım şirketinin 23 Ekim 2025–23 Ekim 2026 arasındaki 13
kesitinde kaliteyi ve makul değerlemeyi birlikte incelemektir. Bu ayrı bir
araştırma stratejisidir; `financial_quality_v1` kurallarını ve önceki çıktılarını
değiştirmez. Ağırlıklar ve eşikler getirilerle optimize edilmedi; gerçekleşmiş
getiri hesabı bu çalışmanın kapsamında değildir.

Kaliteyi kârlılık ve borçlulukla birlikte değerlendirme yaklaşımına ilişkin
genel örnekler [MSCI kalite yaklaşımında](https://www.msci.com/indexes/group/quality-indexes)
ve [S&P kalite yaklaşımında](https://www.spglobal.com/spdji/en/index-family/dividends-factors/single-factor/quality/)
yer alır. Buradaki rasyo tanımları, ağırlıklar ve eşikler bu projenin başlangıç
tercihleridir; bu kuruluşların endeksini kopyalama veya aynı performansın
bekleneceği iddiası taşımaz.

## Sabit ağırlıklar

| Grup | Rasyo | Ağırlık |
|---|---|---:|
| Kârlılık / kalite | ROE | %15 |
| Kârlılık / kalite | ROA | %10 |
| Kârlılık / kalite | Net kâr marjı | %10 |
| Büyüme | Hasılat büyümesi | %8 |
| Büyüme | Net kâr büyümesi | %7 |
| Bilanço / nakit | Cari oran | %5 |
| Bilanço / nakit | Finansal borç / özkaynak | %5 |
| Bilanço / nakit | Net borç / FAVÖK | %5 |
| Bilanço / nakit | Faaliyet nakdi / net kâr | %10 |
| Değerleme / temettü | F/K | %10 |
| Değerleme / temettü | PD/DD | %8 |
| Değerleme / temettü | FD/FAVÖK | %4 |
| Değerleme / temettü | Net temettü verimi | %3 |

Grup toplamları: **%35 kalite, %15 büyüme, %25 bilanço/nakit, %25 değerleme**.
ROE/ROA/marj ilişkili göstergelerdir; ortak kategori bütçesi bu tekrarın sınırsız
ağırlık almasını önler. Temettüye düşük ağırlık verilmesinin nedeni kaynağın
önerilen/kararlaştırılan ödemeleri de içerebilmesi ve büyüme şirketlerini
yalnız dağıtım yapmadıkları için aşırı cezalandırmamaktır.

## Filtre

1. ROE sayısal `OK` ve pozitif olmalı. Kaynak kesitinden F/K ve PD/DD de pozitif
   olmalı. Böylece düşük PD/DD, negatif kârlılığa otomatik ucuzluk ödülü vermez.
2. Sektöre uygulanabilir ağırlığın en az **%75'i**, sayısal ve yeterli emsalle
   puanlanabilir olmalı. En az iki finansal kalite rasyosu puanlanmalı.
3. Uygulanabilir ve sayısal olarak mevcutsa finansal borç/özkaynak **0–2**, net
   borç/FAVÖK **en çok 4** olmalı. Finansal sektörlerde yapısal olarak dışlanan
   oranlar bu filtreye alınmaz. Veri yoksa filtre geçmiş sayılmaz; `NOT_EVALUABLE`
   uyarısı ve kapsama kaybı görünür. Bu eşikler sektörler için evrensel doğrular değildir.
4. Değerleme kesiti gelecekte olamaz ve en çok 62 günlük olmalı. Her rasyo için
   aynı sektör grubunda en az üç geçerli gözlem gerekir.

Her ay 30 şirketin tamamı karara girer. Filtre dışındakilerin nihai skoru boş,
gerekçeleri açık olur. Beş aday bulunamazsa kontenjan başarısız şirketle doldurulmaz.

## Puanlama ve veri kapsamı

Her rasyo aynı tarihte aynı sektör grubu içinde 0–100 yüzdelik sıraya çevrilir.
Eşit değerlere ortalama sıra verilir. F/K, PD/DD ve borç çarpanlarında düşük;
diğerlerinde yüksek değer olumlu yöndür. PD/DD yönü yalnız pozitif ROE filtresiyle
birlikte tanımlıdır. Cari oranda 3, nakit/kârda 2 üst sınır; net borç/FAVÖK'te
net nakit için 0 doygunluğu yalnız puanlama değerine uygulanır. Ham rasyo değişmez.

Referans havuz, sabit 30 şirketin aynı sektör grubundaki geçerli değerleridir.
Başka bir rasyodan elenen şirketin bu geçerli oranı dağılımda kalır. Bu strateji
önceki finansal kalite çalışmasındaki ek beş emsal dosyasını kullanmaz. Bu nedenle
tek/iki şirketli gruplarda yeterli emsal bulunamayabilir; başka sektörle otomatik
birleştirme yapılmaz. Banka ve sanayi farklı uygulanabilir oran/ağırlık setleri
taşır; sektörler arası toplam skor karşılaştırmasının bu sınırlaması korunur.

Yalnız yapısal sektör dışlamaları uygulanabilir ağırlıktan çıkarılır. Eksik veya
doğrulanmamış rasyo sıfırla doldurulmaz. Şeffaf güven cezası uygulanır:

`mevcut_veri_skoru = puanlanan ağırlıklı puan toplamı / puanlanan ağırlık`

`kapsam = puanlanan ağırlık / sektöre uygulanabilir ağırlık`

`nihai_skor = mevcut_veri_skoru × kapsam`

Örneğin mevcut verilerden 80 puan ve %80 kapsam varsa nihai skor 64'tür. Bu,
eksik ham rasyoya sıfır değer atamak değildir; sonuçta iki ayrı alan ve açık
bir güven cezası gösterilir. Filtreyi geçenler nihai skora göre sıralanır;
eşitlikte şirket kodu alfabetik bağlayıcıdır. İlk beş seçilir.

## Araştırma durumu ve tarihler

KAP finansal oranlarında yalnız `OK` değerler kabul edilir. `RESEARCH_ONLY`
durumu yalnız açıkça tanımlanan DataStore F/K, PD/DD ve temettü verimine
izinlidir. Diğer doğrulama/eksik/geçersiz durumlar sayısal puana dönüştürülmez.

DataStore dosyaları ay sonu kesitidir. Ayın 23'ü hesabında sonraki ay sonu
kullanılmaz; her satırın gerçek değerleme tarihi ayrıca gösterilir. Ancak
yayımlanma/kullanılabilirlik zamanları henüz onaylanmadığından nihai seçimler
**RESEARCH_ELIGIBLE**, rapor `research_only=true` olarak işaretlenir. Bu sonuçlar
tarihsel olarak tamamen doğrulanmış portföy veya geçmiş getiri başarısı değildir.

## Tekrar çalıştırma ve çıktılar

```powershell
.\.venv\Scripts\python.exe -m scripts.build_research_scores `
  --output outputs/research_balanced_scores_new
```

PostgreSQL'den bir kez salt okunur görüntü alınır. Her kesitte rapor dönemi,
yayımlanma/kullanılabilirlik zamanı ve kaynak tarihi yeniden filtrelenir;
son tarihte okunan sonraki raporlar erken aylara taşınmaz. Veritabanına yazılmaz.

- `company_scores.csv`: 13 × 30 = 390 şirket kararı, kapsam, filtre ve skor.
- `ratio_score_components.csv`: 5.070 bileşen, ham oran, yüzdelik sıra, emsal,
  ağırlık ve kaynak bilgileri.
- `selected_candidates.csv`: her ay sıralı ilk beş; yeterli aday varsa 65 kayıt.
- `monthly_selections.md`: 13 ayın okunabilir ilk beş tablosu.
- `ratios/YYYY-MM-DD/`: her kesitin 390 rasyo sonucu ve kaynak kontrolleri.
- `strategy.toml`, `input_manifest.json`, `summary.json`: kullanılan kurallar,
  giriş raporu içerik özetleri, yapılandırma hashleri ve toplu sonuçlar.

Bu çalışmanın çıktı klasörü: `outputs/research_balanced_scores_20261108`.

## Gerçek çalıştırma sonucu

13 kesitin tamamı işlendi: **5.070 rasyo sonucu, 390 şirket/ay kararı**.
184 karar filtreleri geçti, 206 karar gerekçeleriyle dışarıda kaldı. Her ay
beş aday bulundu; toplam **65 sıralı seçim kaydı** oluştu. Ay başına uygun
şirket sayısı 10–18 arasındadır.

| Kesit | Uygun | İlk beş, sıralı |
|---|---:|---|
| 2025-10-23 | 14 | GARAN, TCELL, FROTO, ULKER, GUBRF |
| 2025-11-23 | 10 | KOZAL, TTKOM, FROTO, ASELS, ULKER |
| 2025-12-23 | 10 | KOZAL, TTKOM, FROTO, GUBRF, ULKER |
| 2026-01-23 | 10 | KOZAL, TTKOM, FROTO, GUBRF, ULKER |
| 2026-02-23 | 17 | GARAN, KOZAL, TTKOM, ASTOR, FROTO |
| 2026-03-23 | 17 | GARAN, TTKOM, KOZAL, ASTOR, FROTO |
| 2026-04-23 | 17 | GARAN, TTKOM, KOZAL, FROTO, ASTOR |
| 2026-05-23 | 12 | GARAN, YKBNK, GUBRF, ASELS, FROTO |
| 2026-06-23 | 12 | GARAN, GUBRF, YKBNK, ASELS, FROTO |
| 2026-07-23 | 12 | GARAN, GUBRF, YKBNK, ASELS, FROTO |
| 2026-08-23 | 17 | GARAN, TUPRS, KOZAL, GUBRF, AKBNK |
| 2026-09-23 | 18 | GARAN, TUPRS, KOZAL, ASTOR, TTKOM |
| 2026-10-23 | 18 | GARAN, TUPRS, KOZAL, ASTOR, GUBRF |

Son kesitin 0–100 puanları: GARAN 79,25; TUPRS 68,72; KOZAL/TRALT 62,45;
ASTOR 59,01; GUBRF 58,79. Bu değerler yalnız gösterim için yuvarlandı.

**280 test ve 179 alt test geçti.** Gerçek çıktıda ayrıca tarih/şirket/rasyo
anahtarları, her ayın sıralı ilk beşi, %75 kapsam koşulu, pozitif zorunlu oranlar,
mevcut borçluluk sınırları, skor formülü, gelecek kaynak tarihi kullanılmaması
ve çalışma boyunca strateji hash'inin değişmemesi kontrol edildi.

13 ayın 1.170 değerleme karşılaştırmasında 1.118 sayısal eşleşme var, sayısal
uyuşmazlık yok; 52 kaynak oranı sayısal değildir. Bu, aritmetik kontroldür ve
bilinmeyen DataStore yayımlanma tarihlerini onaylamaz. Kontrol özeti aynı
klasörde `validation_receipt.json` dosyasındadır.
