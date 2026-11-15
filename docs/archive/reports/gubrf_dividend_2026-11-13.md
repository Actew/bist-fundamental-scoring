# GUBRF temettüsü ve kalite ağırlıklı stratejinin tamamlanması

13 Kasım 2026

GUBRF'nin 14 Ekim 2026 hak kullanımına ait tutar ve ödeme tarihi üç resmî
KAP kaydıyla eşleştirildi. Eksik temettü nedeniyle duran `quality_focus_v1`
net ve brüt hesapları 23 Ekim 2026'ya kadar tamamlandı. Rasyo ağırlıkları,
filtreler, sıralamalar ve ilk beş seçimleri korundu.

## Kaynak doğrulaması

| Kaynak | Yayımlanma zamanı (Türkiye) | Doğrulanan bilgi |
|---|---|---|
| [GUBRF kesinleşmiş dağıtım takvimi, 1674751](https://www.kap.org.tr/tr/Bildirim/1674751) | 07.10.2026 16:04:10 | Pay başına brüt/net tutar, hak kullanımı, kayıt ve ödeme tarihleri |
| [Borsa İstanbul hak kullanımı, 1680644](https://www.kap.org.tr/tr/Bildirim/1680644) | 13.10.2026 16:49:57 | 14 Ekim hak kullanımı ve aynı brüt/net tutarlar |
| [MKK nakit ödeme, 1683209](https://www.kap.org.tr/tr/Bildirim/1683209) | 16.10.2026 16:58:01 | Aynı ISIN için 16 Ekim nakit ödeme ve dağıtım oranları |

| Alan | Doğrulanan değer |
|---|---|
| Şirket / ISIN | GUBRF / TRAGUBRF91E2 |
| Genel kurul | 30.09.2026; görüşülmüş/onaylanmış dağıtım |
| Hak kullanım tarihi | **14.10.2026** |
| Kayıt tarihi | **15.10.2026** |
| Ödeme tarihi | **16.10.2026** |
| 1 TL nominal pay başına brüt | **4,4910179 TL** |
| 1 TL nominal pay başına net | **3,8173652 TL** |
| Stopaj oranı | %15 |
| Ödeme şekli / para birimi | Peşin / TRY |

MKK'daki brüt %449,10179 ve net %381,73652 oranları 100'e bölündüğünde
ihraççıdaki pay başına TL tutarlarıyla eşleşir. Yüzde ile TL tutarı birbirine
karıştırılmadı. Net tutar, brüt tutardan yeniden türetilmek yerine KAP'ta
yayımlandığı hassasiyetle saklandı.

MKK kaydı sistemdeki nakit ödeme işlemini destekler; bireysel yatırımcının
banka hesabına gün içi geçiş saati doğrulanmış değildir. Mevcut muhafazakâr
portföy kuralıyla ödeme gün sonunda nakde alınır.

## Uygulanan değişiklik

`config/dividend_event_reviews.json` sürümü **1.1.0** oldu. Eski yedi kayıt
aynı kaldı; GUBRF eklenerek doğrulanmış takvim sayısı sekize çıktı.
Kayda resmî kaynak URL'si, bildirim ve ihraççı kimlikleri, yayımlanma zamanı,
ISIN, tarihler, tutarlar ve indirilen belgenin SHA-256 özeti eklendi.

Birincil belgenin SHA-256 özeti:
`d6d1cdd7141e18d2b6d2725fd336c9891afcbc6d67a02bd823f281c588bb066d`.

Üç resmî HTML belgesi değiştirilmeden
`outputs/gubrf_dividend_review_20261113/notices/` altında saklandı.
`source_evidence.json` kaynakları, indirme zamanlarını ve dosya özetlerini;
`verification_receipt.json` çapraz kontrolleri içerir. Kaynak dosyası veya
özeti uyuşmadığında mevcut yükleme kontrolü kaydı kabul etmez.

Kesinleşmiş takvimin kullanılabilirlik zamanı **7 Ekim** olarak korundu.
23 Eylül kesitinde bu kayıt görünmez; yayımlanma anından sonra görünür.
16 Ekim MKK teyidi geçmişte daha erken biliniyormuş gibi kullanılmadı.
Bu çalışma geçmiş rasyo kesitlerini veya seçimleri yeniden yazmadı.

## Tamamlanan kalite stratejisi

Dönem **23.10.2025–23.10.2026**, başlangıç **1.000.000 TL**. Her iki hesapta
komisyon ve fiyat kayması sıfır; fiyat türü `RAW_TRADED`, tam lot ve beş eşit
yatırım dilimi politikası aynı kaldı. Net/brüt ayrımı temettünün KAP net veya
brüt tutarıyla işlenmesidir; işlem maliyeti öncesi/sonrası ayrımı değildir.

| Ölçü | Net temettü senaryosu | Brüt temettü senaryosu |
|---|---:|---:|
| Son toplam portföy değeri | **1.024.939,59 TL** | **1.029.933,89 TL** |
| Dönem getirisi | **%2,4940** | **%2,9934** |
| Azami düşüş | **−%32,7785** | **−%32,6506** |
| Ödenen toplam temettü | 29.999,10 TL | 35.346,69 TL |
| Son nakit | 10.911,74 TL | 12.997,70 TL |
| Son hisse değeri | 1.014.027,85 TL | 1.016.936,19 TL |
| Son temettü alacağı | 0 TL | 0 TL |
| İşlenen seans / dengeleme / işlem | 252 / 12 / 70 | 252 / 12 / 70 |
| Temettü hakkı | 7 | 7 |

GUBRF için net hesapta **606 pay × 3,8173652 = 2.313,3233112 TL**;
brüt hesapta **607 pay × 4,4910179 = 2.726,0478653 TL** hak oluştu.
Her iki tutar 16 Ekim'de `AFTER_CLOSE` hareketiyle nakde geçti. Önceki
temettülerin farklı nakit üretmesi nedeniyle iki senaryodaki pay adetleri
zaten farklıdır; dönem sonu 4.994,30 TL fark yalnız GUBRF stopajı değildir.

Hak, hak kullanım günündeki işlemlerden önce mevcut paylara yazılır.
Ödeme öncesi alacak nakit gibi harcanmaz. Ödeme sonrası para mevcut sonraki
dengeleme kuralıyla değerlendirilir; ek bir yeniden yatırım işlemi eklenmedi.
Son 23 Ekim sinyali, sonraki işlem günü veri aralığı dışında kaldığı için
bekler. Dönem sonu mevcut pozisyonlar kapanışla değerlenir, zorla satılmaz.

## Diğer stratejiler ve koruma kontrolleri

| Strateji | Net getiri | Brüt getiri | Durum |
|---|---:|---:|---|
| Mevcut dengeli | %6,2582 | %6,8279 | Tamamlandı; önceki sonuç aynı |
| Kalite ağırlıklı | %2,4940 | %2,9934 | GUBRF engeli kaldırıldı; tamamlandı |
| Sıkı filtreli | %11,7714 | %12,3694 | Tamamlandı; önceki sonuç aynı |

Üç stratejinin altı senaryosu da tamamlandı; engellenen senaryo kalmadı.
Strateji TOML dosyaları ve dondurulmuş rasyo kaynaklarının özetleri değişmedi.
Önceki karşılaştırmayla dokuz skor CSV'si ve diğer iki stratejinin 32 portföy
CSV'si birebir aynı. Kalite stratejisinin işlem dosyaları aynı; eksik olaydan
önceki günlük değer, pozisyon, nakit ve temettü kayıtları aynen korundu.

Bağımsız kontrol, portföy motorunu çağırmadan kaynak fiyatlar ve temettü
kayıtlarıyla altı senaryonun her birindeki 252 günlük nakit, pay, alacak ve
toplam değer hesabını tekrar yaptı. İşlem fiyatları, hak miktarları, ödeme
hareketleri ve zincirlenmiş getiriler eşleşti. Çalışan senaryolarda hata
kaydı bulunmuyor. Sonuçlar `validation_receipt.json` ve kaynak incelemesindeki
`validation_delta.json` dosyalarında kayıtlıdır.

Net tutarın KAP'taki yuvarlama hassasiyetiyle korunduğunu doğrulayan bir
regresyon testi mevcut `tests/test_dividend_events.py` dosyasına eklendi.
Tam test paketi **475 test ve 185 alt test** ile geçti (71,65 saniye).
Test günlüğü `outputs/gubrf_dividend_review_20261113/pytest_final.log` altında.

## Çıktılar ve tekrar çalıştırma

Güncel çıktı kökü: `outputs/strategy_comparison_gubrf_20261113/`.

- `comparison.csv`: altı senaryonun getirisi, son değeri, düşüşü ve durumu.
- `strategies/quality_focus_v1/portfolio/net/` ve `gross/`: günlük değer,
  aylık getiri, işlemler, pozisyonlar, nakit hareketleri ve temettü hakları.
- `manifest.json`: kaynak özetleri, çalışma ayarları ve araştırma durumu.
- `validation_receipt.json`: bağımsız kontrol sonucu ve çıktı özetleri.

CSV'ler pandas ile doğrudan okunabilir. Önceki eksik çalışma ve kaynak
arşivleri korundu; tarihli eski raporun başına bu tamamlamaya bağlantı eklendi.

Kaynak belgeler yerindeyken yeniden üretme komutu:

```powershell
.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/strategy_comparison_gubrf_20261113_yeniden
```

## Kalan sınırlar

Bu iş, kalite stratejisinin GUBRF kaynaklı hesap engelini kapattı.
Çıktılar hâlâ `research_only=true`, `historical_validated=false` ve
`fully_validated_backtest=false` durumundadır. Sinyal kaynaklarının tarihsel
erişilebilirliği, şirket işlemleri kapsamının bağımsız tamlık onayı ve
açılış fiyatından gerçekleşme varsayımıyla ilgili mevcut sınırlar sürer.
Doğrulanmış sekiz temettü takvimi bütün BIST 30 olaylarının doğrulandığı
anlamına gelmez. Bu tek dönem karşılaştırmasına göre ağırlık ayarlanmadı
ve otomatik kazanan strateji seçilmedi.

Bu görevde motor davranışı değiştirilmedi, dosya silinmedi, veritabanına
yazılmadı ve GitHub'a push yapılmadı.
