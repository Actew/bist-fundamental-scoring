# Rasyo ağırlığı ve filtre denemeleri: ayrı net/brüt karşılaştırma

**12 Kasım 2026 — Mevcut strateji korunarak karşılaştırma yapısı tamamlandı.**

**13 Kasım takip notu:** Aşağıdaki tablo 12 Kasım çalışma kaydıdır.
GUBRF temettüsü KAP'tan doğrulanarak kalite stratejisinin net/brüt hesapları
tamamlandı: **%2,4940 / %2,9934**. Altı senaryo da artık tamamlandı;
[güncel kaynak ve sonuç raporu](research/gubrf_dividend_2026-11-13.md).

Artık her strateji ayrı TOML dosyasında tanımlanabiliyor. Aynı kayıtlı finansal
rasyo kesitleriyle yeniden skor, sıralama ve ilk beş üretiliyor. Ardından aynı
fiyatlar, dönem, başlangıç parası, portföy dağılımı ve maliyetlerle ayrı net ve
brüt hesaplar çalışıyor. Sadece portföy getirisine farklı ağırlık uygulanmıyor;
**hisse seçimi baştan hesaplanıyor**.

Mevcut `config/research_balanced_strategy.toml`, eski skor klasörü ve önceki
portföy sonuçları değiştirilmedi. Ana strateji her karşılaştırmaya otomatik
referans olarak ekleniyor; getirisi yüksek çıkan varyant otomatik ana strateji
yapılmıyor.

## Gerçek karşılaştırma sonucu

Dönem 23.10.2025–23.10.2026, başlangıç **1.000.000 TL**, komisyon/kayma
**sıfır**. Toplam üç strateji × iki temettü senaryosu denendi.

| Strateji | Net getiri | Brüt getiri | Net azami düşüş | Üye listesi değişen ay | Durum |
|---|---:|---:|---:|---:|---|
| Mevcut dengeli strateji | %6,2582 | %6,8279 | −%29,4739 | 0 | Tamamlandı |
| Sıkı filtreli örnek | %11,7714 | %12,3694 | −%29,4770 | 4 | Tamamlandı |
| Kalite ağırlıklı örnek | — | — | — | 11 | Eksik olay nedeniyle engellendi |

Mevcut stratejinin son değerleri **1.062.582,40 / 1.068.278,54 TL** olarak
korundu. Sıkı filtreli örneğin net/brüt son değerleri **1.117.714,04 /
1.123.693,72 TL**. Net getiri farkı yaklaşık **5,5132 yüzde puanı**, brüt
farkı **5,5415 yüzde puanı**. Bu tek dönemdeki örnek sonuç daha genel başarıyı
kanıtlamaz; örnek stratejiler bu sonuç görüldükten sonra ayarlanmadı ve ana
stratejiye terfi ettirilmedi.

Sıkı filtreli örnekte 252 seans, 12 dengeleme, senaryo başına 71 işlem ve 7
temettü hakkı işlendi. Mevcut stratejide 73 işlem vardı. Son sinyalin beklemesi
ve dönem sonu kapanışla değerleme kuralı bütün stratejilerde aynıdır.

### Neden kalite örneğinin getirisi boş?

Bu varyant GUBRF'yi **14.10.2026 temettü gününde** elde tutuyor. Kaynak günlük
dosyasında temettü işareti var; tutar/ödeme takvimi henüz doğrulanmış yedi
olay arasında değil. Motor iki senaryoda da `MISSING_HELD_DIVIDEND:GUBRF:2026-10-14`
gerekçesiyle durdu.

244 günlük ve 70 işlemlik önceki kayıtlar inceleme için saklandı; **yıllık
getiri, son portföy değeri ve yıllık azami düşüş karşılaştırmasına alınmadı**.
Eksik temettü sıfır kabul edilmedi, eksikliği önlemek için hisse listesi
değiştirilmedi. Bu varyantın tam dönem sonucunu almak için söz konusu olayın
KAP tutarı ve ödeme tarihi ayrıca doğrulanmalı. Bu görevde belge kapsamı
genişletilmedi.

## Hazırlanan örnek stratejiler

### Kalite ağırlıklı örnek: `quality_focus_v1`

Filtreler mevcut stratejiyle aynıdır. ROE ağırlığı artırılıp değerleme ve
temettü ağırlıkları aşağıdaki gibi azaltıldı. Diğer ağırlıklar değişmedi.

| Rasyo | Mevcut / sıkı filtreli | Kalite örneği |
|---|---:|---:|
| ROE | %15 | %25 |
| ROA | %10 | %10 |
| Net kâr marjı | %10 | %10 |
| Hasılat büyümesi | %8 | %8 |
| Net kâr büyümesi | %7 | %7 |
| Cari oran | %5 | %5 |
| Finansal borç/özkaynak | %5 | %5 |
| Net borç/FAVÖK | %5 | %5 |
| Faaliyet nakdi/net kâr | %10 | %10 |
| F/K | %10 | %6 |
| PD/DD | %8 | %5 |
| FD/FAVÖK | %4 | %2 |
| Net temettü verimi | %3 | %2 |
| Toplam | %100 | %100 |

Üye listesi 11 ayda, sıralı liste ise 13 ayda değişti. Sıra değişimiyle üye
değişimi ayrı raporlanır: aynı beş hisse yalnız yer değiştiriyorsa eşit para
dağılımı nedeniyle tek başına farklı bir portföy anlamına gelmez.

### Sıkı filtreli örnek: `stricter_filters_v1`

Ağırlıklar mevcut stratejiyle tamamen aynıdır.

| Filtre | Mevcut | Sıkı örnek |
|---|---:|---:|
| Asgari ağırlıklı veri kapsamı | %75 | %80 |
| Finansal borç/özkaynak üst sınırı | 2 | 1,5 |
| Net borç/FAVÖK üst sınırı | 4 | 3 |

Pozitif ROE/FK/PD-DD gereklilikleri, sektör kuralları, ilk beş sayısı ve diğer
parametreler korunmuştur. Borç filtreleri sektör bakımından uygulanabilir ve
sayısal veri bulunan kalemlerde değerlendirilir; eksikler kapsam ve uyarılarda
görünür kalır.

İlk beşin üyeleri yalnız ilk dört kesitte değişti:

| Kesit | Çıkan | Giren |
|---|---|---|
| 23.10.2025 | ULKER | TTKOM |
| 23.11.2025 | ULKER | GUBRF |
| 23.12.2025 | ULKER | ASELS |
| 23.01.2026 | ULKER | ASELS |

## Neleri değiştirebilirsin?

- 13 rasyonun ağırlıkları. Toplam **1,00** olmalı; negatif veya sonlu olmayan
  sayı kabul edilmez. 0,15 ağırlık dosyada `"0.15"` olarak yazılır.
- Bir rasyoya **0 ağırlık** vererek puanlamadan çıkarabilirsin. Anahtar dosyada
  kalır. Diğer ağırlıkları kendin toplam 1 olacak şekilde düzenlersin; sistem
  hatalı toplamı sessizce düzeltmez.
- Pozitif ROE/FK/PD-DD filtrelerinin açılıp kapanması (`true`/`false`).
- Borç oranlarının üst sınırları, asgari veri kapsamı ve azami değerleme yaşı.
- Asgari emsal sayısı ve finansal rasyo sayısı: emsal için en az 3, finansal
  gösterge için en az 2 korunur; daha yüksek eşik seçilebilir.
- Mevcut puanlama doygunluk sınırları (`caps`) geçerli sonlu aralıklarla
  düzenlenebilir. Ham rasyo yine değiştirilmez.

**Puanlama ağırlığı ve filtre ayrı karardır.** Örneğin ROE ağırlığını 0 yapmak,
`positive_roe_required = true` filtresini kapatmaz. Borç rasyosunun ağırlığını
0 yapmak da yapılandırılmış borç filtresini kaldırmaz. Sektöre uygulanmayan
rasyolar ise filtre veya puanlama için zorla kullanılmaz.

Şirket evreni, sektör bazlı uygulanabilirlik, kaynak doğrulama durumları,
gelecek tarih kontrolü, araştırma etiketi ve ilk beş sayısı bu deneylerle
değişmez. `UNVERIFIED_INPUT` veya `MISSING_INPUT` değerleri ağırlık artırılarak
geçerli veri haline getirilemez. Tanınmayan parametre/rasyo adları reddedilir.

### Kendi stratejini oluşturma

1. Ana stratejiyi `config/strategy_variants/benim_stratejim_v1.toml` gibi
   **başka bir dosyaya kopyala**; ana dosyayı düzenleme.
2. `[strategy]` altında `id = "benim_stratejim_v1"` ve `version = "1.0.0"`
   yaz. Kimlik küçük harf, rakam ve alt çizgiden oluşmalı ve diğerlerinden
   farklı olmalı. Yeni deney veya değişiklik için sürüm/kimliği güncelle.
3. Ağırlıkları/filtreleri düzenle. Örneğin temettü ağırlığını `"0"` yapıp
   ROE'yi `"0.18"` yaparsan toplam aynı kalır; bu yalnız kullanım örneğidir.
4. Yeni çıktı klasörüyle karşılaştırmayı çalıştır:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --strategies config/strategy_variants/benim_stratejim_v1.toml --output outputs/benim_karsilastirmam
```

Birden çok dosya `--strategies` sonrasında boşlukla ayrılarak verilir. Ana
stratejiyi ayrıca yazmaya gerek yoktur; aynı kimlik iki kez verilirse hata
alınır. Aynı çıktının üzerine yazılmaz.

Hazır iki örneği ve ana stratejiyi karşılaştıran varsayılan komut:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/strategy_comparison_new
```

Başlangıç parası, lot büyüklüğü, komisyon ve kayma **ortak** parametrelerdir:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/strategy_cost_new --initial-cash 1000000 --commission-bps 10 --slippage-bps 5
```

Son komut komisyon için %0,10, kayma için %0,05 kullanır. Bu rapordaki ana
sonuçlar sıfır maliyetlidir. Her stratejiye farklı maliyet verilerek haksız
karşılaştırma yapılmaz.

## Aynı veriyi kullandığımızı nasıl kontrol ediyoruz?

- Kayıtlı 13 kesitte **5.070 ham rasyo** bir kez okunur. Yeni KAP indirme,
  veritabanı değişikliği veya yeniden finansal rasyo hesabı yapılmaz.
- Her rasyo orijinal değeri, `OK/RESEARCH_ONLY/eksik` durumu, rapor dönemi,
  yayımlanma zamanı, kapsam, kaynak kimlikleri ve uyarılarıyla yüklenir.
- Sektör tarihçesi/profil hash'leri ve katalog sürümü kontrol edilir. İleri
  dönem, ileri yayımlanma, mükerrer kalem, eksik şirket/rasyo ızgarası veya
  kaynak aritmetik uyuşmazlığı reddedilir.
- Ana strateji yeniden puanlanır: **390 şirket kararının bütün alanları ve
  5.070 skor bileşeni** eski çıktıyla karşılaştırılır. Sayılar `Decimal` ile
  tam değer olarak karşılaştırılır; `0E+3` ve `0` gibi eşdeğer sıfır gösterimi
  veri değişikliği sayılmaz. Metadata ve seçim sırası korunur.
- Başlangıçta ve sonda ana dosya, eski kaynak çıktıları, varyantlar ve kullanılan
  kodların hash'leri karşılaştırılır. Ana strateji yanlışlıkla değiştirilirse
  eski kesitle eşleşme bozulur ve karşılaştırma durur.
- Her portföy koşusu kendi skor dosyasıyla **aynı strateji kopyasını** doğrular.
  Varyant skorları ana stratejinin dosyasıymış gibi çalıştırılmaz.

Bu kontrol eski finansal oranların doğrulama seviyesini yükseltmez; yalnız
stratejiler arasında aynı veri zemininin kullanıldığını gösterir.

## Dosya düzeni

Yeni aktif parçalar:

- `config/strategy_variants/quality_focus_v1.toml`: ayrı ağırlık örneği.
- `config/strategy_variants/stricter_filters_v1.toml`: ayrı filtre örneği.
- `src/services/strategy_experiments.py`: kayıtlı kesit okuyucusu, tekrar
  puanlama, ana sonuçla eşleşme ve skor çıktısı.
- `scripts/compare_strategies.py`: ortak karşılaştırma komutu.
- `tests/test_strategy_experiments.py`: parametre/veri/karşılaştırma korumaları.

Mevcut araştırma puanlama aracı 0 ağırlık ve parametre doğrulamasıyla
genişletildi. Portföy komutuna açık `--strategy` seçeneği eklendi. Ayrı bir
ikinci rasyo, skorlama veya portföy formülü oluşturulmadı.

Güncel çıktı: **`outputs/strategy_comparison_verified_20261112/`**.

| Dosya/klasör | İçerik |
|---|---|
| `comparison.csv` | Her strateji × net/brüt: durum, getiri, son değer, düşüş, referansa fark, maliyet ve engelleme nedeni |
| `comparison.md` | Okunabilir karşılaştırma tablosu |
| `selection_differences.csv` | Ay bazında eski/yeni ilk beş, sıra ve üye değişimleri, uygun şirket sayısı |
| `strategy_parameters.csv` | Kullanılan tüm ağırlıklar, filtreler ve puanlama parametreleri |
| `manifest.json` | Ortak veri/ayarlar, kaynak/kod hash'leri, ana eşleşme ve tamamlanma sayıları |
| `validation_receipt.json` | Bağımsız defter kontrolü ve çıktı hash'leri |
| `strategies/<id>/scores/` | O stratejinin TOML kopyası, 390 şirket kararı, 5.070 bileşen ve seçimleri |
| `strategies/<id>/portfolio/net/` ve `gross/` | Ayrı günlük NAV, işlem, pozisyon, temettü, nakit, aylık getiri ve hata defterleri |

Ham finansal kesit dosyaları her varyant için yeniden kopyalanmaz; ortak
kaynak klasörüne referans ve hash tutulur. CSV'ler pandas ile okunabilir.
Engellenen stratejinin tam dönem sayısal sonuç alanları boş bırakılır.

## Testler ve bağımsız hesap

**451 test ve 185 alt test geçti. Bu yapı için 38 yeni test eklendi.**

Toplamı yanlış/negatif/sonlu olmayan ağırlıklar, 0 ağırlıkla filtre ayrımı,
filtre açma-kapama, farklı ağırlıkla gerçekten farklı sıralama, hatalı eşikler,
sektör/sürüm değişimi, gelecekteki veri, kaynak durumu, mükerrer/eksik kayıt,
aynı strateji kimliği, çıktı üzerine yazma, ortak maliyet ve engellenen koşunun
boş toplam getiriyle gösterilmesi kontrol edildi. Aynı motorla sentetik uçtan
uca karşılaştırma da çalıştırıldı.

Gerçek altı senaryo ayrıca motor fonksiyonlarını kullanmadan defterden tekrar
hesaplandı. Tamamlanan dört senaryonun her birinde 252 NAV ve 7 KAP hakkı;
engellenen ikisinde 244 önceki günlük NAV ve 5 kaynaklı hak kontrol edildi.
Nakit, adet, kaynak fiyat, temettü ve portföy değerleri eşleşti; engellenen
koşuların tam getirisinin boş kaldığı doğrulandı.

## Sınırlar ve sonraki kullanım

Tüm sonuçlar `research_only=true`, `historical_validated=false` durumunda.
Kaynakların tarihsel erişilebilirliği, şirket işlemi arşivinin tamamlığı ve
açılışta işlem gerçekleşmesi varsayımı önceki sınırlarıyla kalıyor. Yeni bir
strateji başka hisseleri tutacağından daha önce kullanılmayan bir olayın
eksikliği görünür hale gelebilir; kalite örneği bunu gösterdi.

Örnekleri bu dönemin kazananını bulmak için otomatik tarayan bir optimizasyon
eklenmedi. Yeni strateji kararı vermeden önce ayarlarda kullanılmamış ayrı
bir dönemle sınama yapılmalı; bu rapor böyle bir dış dönem testi değildir.
Ana strateji ve geçmiş çıktılar yerinde kaldı, dosya silinmedi, PostgreSQL'e
yazılmadı ve GitHub'a gönderim yapılmadı.
