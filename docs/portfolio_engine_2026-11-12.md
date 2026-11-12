# Mevcut ilk beş seçiminden portföy ve getiri motoru

**12 Kasım 2026 — Motor tamamlandı, net ve brüt araştırma sonuçları ayrı üretildi.**

Rasyo tanımları, filtreler, yüzdelik sıralama, ağırlıklar ve sıralı ilk beş
seçimleri değiştirilmedi. Motor, `balanced_quality_value_research_v1 / 1.0.0`
stratejisinin mevcut 13 seçim kesitini okur; yeniden rasyo hesaplamaz ve daha
iyi getiri için hisseleri/ağırlıkları değiştirmez.

**Sonuçların statüsü araştırma simülasyonudur.** Seçimlerde kullanılan bazı
kaynakların tarihsel erişilebilirliği ve şirket işlemi arşivinin bağımsız
tamamlık onayı hâlâ eksik. Çalışan motorun aritmetik olarak doğrulanması bu
eksikleri kendiliğinden kapatmaz.

## Ana çalıştırmanın sonucu

Dönem **23.10.2025–23.10.2026**, başlangıç **1.000.000 TL**, komisyon ve kayma
**sıfır**. İlk alışlar 24.10.2025 açılışındadır. Başlangıç gününde henüz pay
yoktur. Her iki senaryoda 252 günlük portföy değeri, 12 dengeleme ve 73 emir
gerçekleşmesi kaydı vardır. Bunlar gerçek aracı kurum işlemleri değildir.

| Gösterge | Net temettü | Brüt temettü |
|---|---:|---:|
| Son portföy değeri | 1.062.582,40 TL | 1.068.278,54 TL |
| Dönem getirisi | %6,2582 | %6,8279 |
| Gün sonu değerlerinden azami düşüş | −%29,4739 | −%29,3805 |
| Toplam temettü nakit girişi | 35.315,35 TL | 41.626,89 TL |
| Son nakit | 8.220,33 TL | 9.901,09 TL |
| Son pay değeri | 1.054.362,07 TL | 1.058.377,45 TL |
| Son ödenmemiş temettü alacağı | 0 TL | 0 TL |
| Temettü hakkı / ödeme | 7 / 7 | 7 / 7 |

Son değer farkı **5.696,14 TL**; getiri farkı yaklaşık **0,5696 yüzde puandır**.
Net ve brüt senaryolar bağımsız nakit bakiyesiyle ilerlediği için ilerleyen
dengelemelerde alınabilen adetler de değişir. Son değer farkı, iki senaryonun
temettü toplamları farkına zorunlu olarak eşit değildir.

Net/brüt ifadesi temettü tutarının bazıdır. Net senaryo kişiye özgü tüm
vergilerin veya aracı kurum masraflarının hesaplandığı anlamına gelmez.

### Aylık sonuçlar

Tablo **takvim ayının gözlenen bölümünün** getirisidir; sinyalden sinyale getiri
değildir. Ekim 2025 yalnız 23–31 Ekim'i, Ekim 2026 yalnız 1–23 Ekim'i kapsar.
Diğer aylarda ilgili ayın son işlem seansına kadar hesap yapılır. Getiriler
birbirine eklenmez, bileşik olarak çarpılır. Burada gösterim için yuvarlandı.

| Ay | Net | Brüt |
|---|---:|---:|
| 2025-10 | %3,46 | %3,46 |
| 2025-11 | −%3,82 | −%3,82 |
| 2025-12 | %8,85 | %9,05 |
| 2026-01 | %26,85 | %26,85 |
| 2026-02 | %3,18 | %3,18 |
| 2026-03 | −%15,04 | −%14,95 |
| 2026-04 | %11,60 | %11,73 |
| 2026-05 | %0,60 | %0,59 |
| 2026-06 | %0,94 | %0,94 |
| 2026-07 | −%8,97 | −%8,97 |
| 2026-08 | %9,58 | %9,58 |
| 2026-09 | −%13,03 | −%12,98 |
| 2026-10 | −%10,26 | −%10,19 |

### Maliyetli ek kontrol

Aynı değişmemiş seçimlerle **işlem başına %0,10 komisyon ve %0,05 fiyat
kayması** varsayılarak ikinci bir çalışma yapıldı. Bu oranlar bir aracı kurum
tarifesi veya gerçekleşmiş kayma tespiti değildir; motorun maliyet davranışını
kontrol eden açık bir örnektir. Alış ve satışın her birine uygulanır.

| Gösterge | Net | Brüt |
|---|---:|---:|
| Son portföy değeri | 1.051.020,27 TL | 1.056.655,38 TL |
| Dönem getirisi | %5,1020 | %5,6655 |
| Toplam komisyon | 9.002,01 TL | 9.026,36 TL |
| Toplam modellenmiş kayma maliyeti | 4.500,75 TL | 4.512,92 TL |

Maliyetler nakitten düşülür ve alınabilecek adetleri etkiler. Aynı tutar ikinci
kez dönem sonu getirisinden düşülmez. Kayma, alışta daha yüksek ve satışta daha
düşük gerçekleşme fiyatı olarak işlenir.

## Motorun çalışma kuralları

1. **Seçimler sabit:** Kayıtlı şirket kararları, seçilenler CSV'si, özet ve
   strateji kopyası karşılaştırılır. İlk beşin skora ve alfabetik eşitlik kuralına
   uygun sırası ile canlı strateji dosyasının hash'i tutarlı olmalıdır.
2. **Sonraki seans:** Her seçimden sonraki ilk resmî işlem gününün ham açılış
   fiyatı kullanılır. Aynı günün kapanışı alım/satım kararına sokulmaz.
3. **Beş eşit para dilimi:** Rasyo ağırlığıyla karıştırılmadan, kullanılabilir
   sermayenin beşte biri her seçime hedeflenir. Beşten az aday varsa kalan
   dilimler nakitte kalır. Temettü alacağı harcanabilir bütçeye eklenmez.
4. **Adet ve maliyet:** Varsayılan lot 1 adet 1 TL nominal işlem birimidir.
   Adetler aşağı yuvarlanır, kalan para nakitte tutulur. Açığa satış/borçlanma
   yoktur. Komisyon ve kaymayla birlikte karşılanabilir ortak bütçe bulunur.
5. **Gereken fark kadar işlem:** Mevcut adet hedefe göre azaltılır/artırılır;
   bütün hisseler her ay gereksiz yere satılıp geri alınmaz. Satışlar alımlardan
   önce gerçekleştirilir. Hiçbir hisseye sıralamadaki yeri nedeniyle fazla
   bütçe verilmez.
6. **Eski sahibin temettü hakkı:** Hak kullanım günü açılış işlemlerinden önce
   eldeki adet kaydedilir. O gün yeni alınan pay temettü almaz; o gün satılan
   eski payın kazanılmış hakkı korunur.
7. **Alacak ve nakit:** Temettü hakkı ilgili günde NAV'a alacak olarak eklenir.
   Ödeme günü sonunda alacak nakde dönüşür; ikinci kez gelir yazılmaz. Ödeme
   saati bilinmediği için aynı gün açılışında harcanmaz. İşlem yapılmayan güne
   düşen ödeme, sonraki seans açılışından önce kullanılabilir hale gelir.
8. **Yeniden yatırım:** Ödeme sonrası ilk planlı dengelemede nakit bütçesine
   katılır. Ödeme geldi diye arada kendiliğinden yeni bir işlem açılmaz.
9. **Günlük değer:** `NAV = ham kapanış × eldeki adetler + nakit + ödenmemiş
   temettü alacağı`. Önceki NAV'dan günlük, ilk sermayeden toplam getiri;
   gözlenen en yüksek gün sonu NAV'ından düşüş hesaplanır.
10. **Eksik girdi:** Elde tutulan payda eksik/geçersiz fiyat, işlem durması,
    türü bilinmeyen/düzeltilmiş fiyat, doğrulanmamış temettü veya desteklenmeyen
    sermaye olayı varsa bütün gün geri alınır, hesap `BLOCKED` olur. Son toplam
    getiri/son değer boş bırakılır; önceki günlerin kısmi kayıtları inceleme
    amacıyla tutulur. Yeni seçim uydurulmaz ve eksik olay sıfır sayılmaz.

### Dönem sonu

23.10.2026 sinyalinin işlem günü 26.10.2026'dır ve mevcut fiyat dosyasının
dışındadır. On üçüncü seçim **beklemede** saklandı. Bu seçimle hayalî işlem
yapılmadı. Son portföy, daha önceki seçimlerle elde bulunan pozisyonların
23 Ekim kapanış değeridir; zorunlu satış ve varsayımsal son satış komisyonu
eklenmedi. Takvimde sonraki işlem gününün bilinmesi o günün fiyatının bilindiği
anlamına gelmez.

## Test ve bağımsız kontrol

**413 test ve 185 alt test geçti. Yeni motor/seçim koruması için 41 test var.**

- Bilinen basit portföylerde tam sayısal son değer ve vergi farkı.
- Hak kullanımında alım/satım, satış sonrası alacağın korunması.
- Ödeme öncesi ve aynı gün açılışında nakdin harcanmaması; hafta sonu ödeme.
- Alacaktan nakde geçişte ikinci kez kazanç oluşmaması.
- Beş eşit dilim, eksik aday diliminin nakitte kalması, lot ve bakiye.
- Komisyon, kayma, satıştan sonra alım, borçlanma olmaması.
- Aynı gün kapanışını işlem adedinde kullanmama ve son sinyali bekletme.
- Fiyat/temettü eksiği ve desteklenmeyen olayda günün atomik olarak durması.
- Rasyo ağırlığı, strateji kopyası, skor veya seçim sırası değişikliğinin reddi.
- Aylık/günlük bileşik getiri ile NAV ve düşüşün uyumu.

Ana ve maliyetli çalışmaların **dört senaryosu** ayrıca motorun fonksiyonlarını
kullanmayan ayrı bir kontrolle tekrar hesaplandı: senaryo başına 252 NAV,
73 emir ve 7 KAP hakkı; kaynak açılış/kapanışları, defterden adetler, brüt/net
tutarlar ve ödeme tarihleriyle eşleşti. Nakit defteri toplamı nakit bakiyesine,
pozisyonlar pay değerine ve aylık getiri çarpımı toplam getiriye eşit.
`validation_receipt.json` dosyaları bu kontrolleri ve çıktı hash'lerini saklar.

Tam test sırasında önceki fiyat kaynağı tanımında eksik bırakılan zorunlu
`point_in_time_field` alanı da yakalanıp `available_at` olarak tamamlandı.
Gerçekte bilinmeyen yayımlanma saatlerine değer atanmadı. Ardından tüm testler
yeniden geçirildi; rasyo formülleri, filtreler ve strateji ağırlıkları değişmedi.

## Uygulama ve dosyalar

- `src/services/portfolio.py`: kaynaklardan bağımsız portföy/işlem/getiri motoru.
- `scripts/run_portfolio.py`: mevcut yerel kaynakları ve seçimleri okuyan komut.
- `tests/test_portfolio.py`: analitik örnekler ve hata/veri koruma testleri.
- `config/portfolio_policy.toml`: mevcut sürüm 1.0.0 muhasebe politikası korunur.

Ana çıktı: `outputs/portfolio_returns_verified_20261112/`.
Maliyet kontrolü: `outputs/portfolio_returns_cost_verified_20261112/`.
İlk deneme klasörleri silinmedi; yukarıdaki `verified` klasörleri son kod ve
doğrulama makbuzlarıyla güncel çalışmalardır.

Her çalışma kökünde `summary.json` ve `validation_receipt.json`; `net/` ve
`gross/` klasörlerinde:

| Dosya | İçerik |
|---|---|
| `daily_nav.csv` | Günlük nakit, pay değeri, alacak, NAV, getiri ve düşüş |
| `monthly_returns.csv` | Gözlenen takvim ayının başlangıç/son değeri ve getirisi |
| `trades.csv` | Sinyal, işlem günü, pay kodu, yön, adet, açılış/gerçekleşme, maliyet ve kaynak |
| `positions.csv` | Günlük eldeki adet, kapanış, piyasa değeri ve NAV ağırlığı |
| `dividend_rights.csv` | Kaynak bildirim, hak edilen adet, kaynak tutarı, tarihler ve ödeme durumu |
| `cash_movements.csv` | Alım/satım ve tekil temettü ödeme hareketleri |
| `rebalances.csv` | 13 değişmemiş seçim: 12 uygulandı, 1 beklemede |
| `issues.csv` | Hesabı engelleyen veri eksikleri; bu çalışmada yalnız başlık |
| `summary.json` | Senaryonun sonuçları, parametreleri ve sayıları |

CSV'ler UTF-8 BOM ve noktalı ondalıklarla yazılır; pandas ile okunabilir.
Hesaplar `Decimal` kullanır, kaynak tutarlarını değiştirmez. Tablo gösterimi
haricinde ara tutarlar iki ondalığa zorla yuvarlanmaz.

```python
from decimal import Decimal
import pandas as pd

daily = pd.read_csv(
    "outputs/portfolio_returns_verified_20261112/net/daily_nav.csv",
    parse_dates=["session_date"],
    converters={name: Decimal for name in
                ["nav", "cash", "stock_value", "dividend_receivable",
                 "daily_return", "cumulative_return", "drawdown"]},
)
```

## Yeniden çalıştırma

Proje kökünde, önceki çıktının üzerine yazmadan:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_new
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_cost_new --commission-bps 10 --slippage-bps 5
.\.venv\Scripts\python.exe -m pytest -q
```

`--initial-cash`, `--lot-size`, `--scores` ve `--dataset` seçenekleri de vardır.
Farklı fiyat dosyası kendi kaynak incelemesini gerektirir; dosya yolu değiştirmek
tek başına ham fiyat onayı vermez. Aynı adla mevcut çıktı klasörü varsa komut
hata verir; kullanıcı dosyaları silinmez veya üzerine yazılmaz.

## Açık kalan sınırlar ve sonraki adım

- Tam evrendeki diğer 24 günlük olay ve üç ayrı SASA sermaye olayı bu seçimlerin
  elde tutma aralıklarına girmedi. Bu nedenle mevcut araştırma hesaplarını
  durdurmadılar. Gelecekte böyle bir pay elde tutulursa motor desteklenmeyen veya
  belgesiz olayı atlamaz; etkilenen hesap durur.
- Günlük işaretlerin bulunması tek başına bütün olayların eksiksiz toplandığını
  kanıtlamaz. Bu bağımsız kaynak incelemesi açık.
- Değerleme kaynaklarının tarihsel kullanılabilirliği henüz bütünüyle onaylı
  olmadığından `research_only=true`, `historical_validated=false` ve
  `fully_validated_backtest=false` korunur.
- Açılıştan gerçekleşme, likidite/sıra ve emir eşleşmesini garanti etmez.
  Nakit faizi, açığa satış, kredili pozisyon, kişisel vergi hesabı, piyasa etkisi
  ve genel bedelli/bedelsiz/birleşme uygulaması bu motor sürümünde yoktur.
- Uyumlu bir endeks toplam getiri serisi bağlanmadığı için endeksi yenme veya
  fazla getiri iddiası üretilmedi. Ağırlıklar bu sonuçlara göre optimize edilmedi.
- Kaynak dosyaları `outputs/` altında ve Git dışında olduğundan farklı
  kurulumda kanıt arşivi de taşınmalıdır. PostgreSQL'e yazılmadı.

Sıradaki ürün adımı, mevcut skor/seçim çıktılarıyla bu sonuçları tek rapor veya
ekranda birleştirmek. Tarihsel kaynak onayları aynı akışta ayrıca görünür kalır.
Bu görevde GitHub'a gönderim yapılmadı.
