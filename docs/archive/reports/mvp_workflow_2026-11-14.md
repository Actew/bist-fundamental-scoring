# Tek MVP çalışma akışı ve birleşik sonuç raporu

15 Kasım takip notu: [temiz kurulum kontrolü](../../installation.md) tamamlandı.
Ayrı kod/arşiv kökünde TRALT/KOZAL kanıtının yolu düzeltildi; arşiv gereksinimleri
kod eşleştirme PDF'sini de içerir. Aşağıdaki rapor 14 Kasım çalışma kaydıdır.

14 Kasım 2026

Mevcut `scripts.compare_strategies` komutu birleşik sonuç raporuyla tamamlandı.
Ayrı bir çalıştırıcı veya yeni web uygulaması eklenmedi. Kayıtlı ham rasyo
kesiti okunur; mevcut skor ve ilk beş motoru, mevcut net/brüt portföy motoru
ve son olarak salt okunur raporlama katmanı aynı komutla çalışır.

## Kullanım

Proje kökünde, mevcut sanal ortamla:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/mvp_yeni
```

Çalışma tamamlanınca `outputs/mvp_yeni/report.html` dosyasını bir tarayıcıda
açın. Rapor çevrimdışı çalışır; sunucu, CDN veya yeni Python paketi gerektirmez.
Üretilmiş raporu açmak veritabanı bağlantısı, kaynak indirmesi veya yeni
hesaplama başlatmaz. Her çalışma için **yeni bir çıktı klasörü** gerekir;
önceki sonuçların üzerine yazılmaz.

Veri yolları, dönem ve varsayılan maliyetler `config/run_settings.toml`
içindedir. `--run-settings`, `--strategies`, `--snapshot`, `--dataset`,
`--initial-cash`, `--commission-bps`, `--slippage-bps` ve `--lot-size`
seçenekleri korunur. `--strategies` seçeneğini dosya vermeden kullanmak
yalnız ana stratejiyi çalıştırır. Ana strateji bütün karşılaştırmalarda
referanstır; en yüksek getirili örnek otomatik ana stratejiye dönüştürülmez.

Örneğin bütün stratejilere aynı maliyeti uygulamak için:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --commission-bps 10 --slippage-bps 5 --output outputs/mvp_maliyetli
```

1 baz puan %0,01'dir. Bu örnek mevcut varsayılan ayarları değiştirmez.
Raporun strateji/ay/şirket seçicileri görünümü değiştirir. Ağırlıkları veya
hesap filtrelerini değiştirmek için ayrı strateji TOML dosyasıyla yeni bir
çalışma başlatılmalıdır.

## Raporda görülenler

- Altı senaryonun son değeri, getirisi, azami düşüşü, seans kapsamı ve varsa
  engelleme nedeni aynı karşılaştırma tablosundadır.
- Seçilen strateji ve bilgi kesitinde ilk beş hisse sıralı skor ve veri
  kapsamasıyla gösterilir. Son sinyalin beklemede oluşu ayrıca görünür.
- Otuz şirketin uygunluk/dışlama kararı, puanı, değerleme tarihi ve uyarıları
  incelenebilir. Şirkete tıklamak rasyo ayrıntısını değiştirir.
- Rasyo adı, katalog formülü/sektör notu, ham değer, okunur yüzde/çarpan,
  kaynak kimlikleri, ham durum ve puanlama durumu ayrı korunur.
- Net/brüt günlük portföy değeri grafiği, takvim ayı getirileri ve toplam
  temettüler gösterilir. Ay seçicisi şirket/rasyo kesitini değiştirir;
  grafik ve getiri tablosu bütün gözlenen döneme aittir.
- Kapsam sayıları, tarihsel kaynak sınırlamaları ve engelleyen olay kayıtları
  sonuçların yanında kalır. Uygun olmayan rasyo veya eksik girdi sıfır sayılmaz.
- İşlem, pozisyon, nakit, temettü, dengeleme ve skor CSV'lerine yerel
  bağlantılar bulunur. Tam hassasiyetli birleşik veri `report.json` içindedir.

`workflow.json` hangi aşamaların çalıştığını, girdi/çıktı dosyalarının SHA-256
özetlerini, senaryo sayılarını ve araştırma durumunu kaydeder. Raporlama
katmanı mevcut manifest ve portföy özetlerinin kaynak özetlerini yeniden
denetler; karşılaştırma tutarlarını senaryo özetleriyle eşleştirir.
Kaynak eksik/değişmişse, sayılar veya strateji kimlikleri uyuşmuyorsa başarılı
rapor yayımlamaz. Motorun kaydettiği dosyalar inceleme için korunur.

Engellenen senaryonun tam dönem getirisi, son değeri ve azami düşüşü boş kalır.
Gözlenen kısmi eğri gösterilebilir; açıkça kısmi olarak etiketlenir. İlk ve
son takvim ayı yalnız çalışma dönemindeki seansları kapsar. Takvim ayı
getirisi, ayın 23'ündeki seçimden sonraki bir aylık elde tutma getirisi değildir.

## Mevcut sonuçlar

Son çalışma: `outputs/mvp_workflow_final_20261114/`.
Dönem 23.10.2025–23.10.2026, başlangıç 1.000.000 TL, komisyon/kayma sıfır.

| Strateji | Net getiri | Brüt getiri | Net son değer | Brüt son değer |
|---|---:|---:|---:|---:|
| Mevcut dengeli | %6,2582 | %6,8279 | 1.062.582,40 TL | 1.068.278,54 TL |
| Kalite ağırlıklı | %2,4940 | %2,9934 | 1.024.939,59 TL | 1.029.933,89 TL |
| Sıkı filtreli | %11,7714 | %12,3694 | 1.117.714,04 TL | 1.123.693,72 TL |

Net ve brüt, KAP net/brüt temettü tutarlarıyla yapılan ayrı simülasyonlardır;
işlem maliyeti öncesi/sonrası isimlendirmesi değildir. Her iki senaryoya da
aynı maliyet ayarları uygulanır. Altı hesap da 252 seansı tamamlar; dönem sonu
fiyat aralığının dışındaki son sinyal için işlem veya getiri uydurulmaz.

## Yerel girdi gereksinimleri

Kod deposu yerel kaynak arşivini içermez. Mevcut varsayılan profil şunları
gerektirir; özel profil farklı yollar gösterebilir:

| Yerel arşiv | Gereken içerik |
|---|---|
| `outputs/research_balanced_scores_20261108/` | Dondurulmuş 13 kesit, ham rasyolar, bağlam/kontrol CSV'leri, ana stratejinin referans skor ve seçimleri, manifest |
| `outputs/datastore_identity_complete_20261108/` | Veri manifesti ve 7.560 günlük fiyat kaydı |
| `outputs/kap_capital_evidence/` | İncelenmiş `capital_timeline.csv` |
| `outputs/price_basis_review_20261112/` | Fiyat türünü doğrulayan resmî kaynak dosyaları |
| `outputs/dividend_review_20261112/` | Önceki yedi temettünün KAP kaynakları |
| `outputs/gubrf_dividend_review_20261113/` | GUBRF kesinleşmiş takviminin KAP HTML kaydı |
| `config/` | Sektör/rasyo katalogları, ana/varyant stratejiler, temettü/fiyat kaynak sicilleri ve çalışma/portföy ayarları |

Kaynak sicillerinde belirtilen dosyalar aynı SHA-256 özetleriyle yerinde
olmalıdır. Bu dosya tabanlı akış PostgreSQL'e yazmaz, `.env` bağlantısı veya
internet erişimi istemez. Eksik arşiv olduğunda internetten sessizce yeni
veri indirip geçmiş çalışmanın sürümünü değiştirmez.

## Yapılan kod değişikliği

`src/services/research_report.py` mevcut çıktıları okuyan ve HTML/JSON ile
çalışma kaydı üreten tek raporlama modülüdür. Mevcut komut yalnız son rapor
aşamasını çağıracak şekilde genişletildi. `tests/test_research_report.py`
gerçek skor ve portföy motorlarından üretilen verilerle kabul kontrollerini
çalıştırır. Kaynak metinleri HTML/JavaScript içine güvenli biçimde gömülür;
dış betik, ağ isteği veya üçüncü taraf grafik kütüphanesi kullanılmaz.

Rasyo, skor, seçim ve portföy motorlarının kodu, mevcut strateji dosyaları,
ağırlıklar, filtreler ve temettü politikası değiştirilmedi. Dosya silinmedi.
GitHub'a push bu görevin parçası olarak yapılmadı.

## Test ve teslim sınırı

| Kontrol | Sonuç |
|---|---:|
| Tam otomatik test paketi | **487 test + 185 alt test geçti**; 59,58 saniye |
| Önceki 13 Kasım karşılaştırmasıyla CSV eşleşmesi | **60/60 birebir aynı** |
| Kaynak, ayar, motor ve önceki sonuç dosyası | **172/172 aynı SHA-256** |
| Net/brüt senaryo özetleri | **6/6 öncekiyle aynı** |
| Rapor/çalışma kaydındaki girdi özetleri | **142/142 doğrulandı** |
| Rapor/çalışma kaydındaki çıktı özetleri | **79/79 doğrulandı** |
| Gerçek raporun JavaScript seçim/grafik/bağlantı kontrolü | **3 strateji / 6 senaryo geçti** |

Üç stratejinin toplamında 195 seçim kaydı ve 15.210 rasyo puan bileşeni
rapora eksiksiz aktarıldı. Aynı 5.070 ham rasyo sonucundan üç ayrı strateji
puanlaması yapılır; bu sayılar ek ham veri toplandığı anlamına gelmez.
Test günlüğü ve bağımsız kabul kaydı
`outputs/mvp_workflow_review_20261114/` içindedir:
`pytest_full.log`, `acceptance_receipt.json` ve `protected_inputs.json`.

Yeni kabul kontrolleri, gerçek motorlarla tamamlanan/engellenen senaryoları,
tam hassasiyetli tutarların aktarımını, dosya özetlerini, kaynak değişimi ve
eksik dosya durumlarını, tekrar yazma engelini, HTML içine metin gömme
güvenliğini ve maliyet uyarılarının gerçek ayarlara uymasını kapsar.

Strateji/ay/şirket seçimi, tablo satırları, grafik üretimi ve dosya bağlantıları
ayrıca ağ ve tarayıcı kullanmayan bağımsız JavaScript ortamında sınanır.
Bu testler Node kuruluysa çalışır; raporu üretmek/açmak Node gerektirmez.
Uygulama içi tarayıcının yerel `file:` adreslerini açma güvenlik politikası
nedeniyle **görsel tarayıcı incelemesi yapılamadı**. JavaScript etkileşim
kontrolü gerçek tarayıcıda piksel/yerleşim kontrolü yerine geçmez.

Sonuçlar hâlâ araştırma simülasyonudur: tarihsel veri erişilebilirliği ve
şirket işlemi tamlığı için mevcut kaynak onayları açık; açılıştan gerçekleşme
varsayımı sürüyor. Raporlama bu durumları tarihsel doğrulanmış statüsüne
yükseltmez. Gerçekleşme/maliyet duyarlılığı, temiz kurulumun bağımsız kontrolü
ve kullanıcı tarayıcısında görsel son kontrol MVP teslim kontrolünde kalır.
