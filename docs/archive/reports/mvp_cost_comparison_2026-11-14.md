# Birleşik rapor kontrolü ve komisyon/kayma karşılaştırması

14 Kasım 2026

Mevcut üç strateji değiştirilmeden, sıfır maliyetli çalışma ile **10 baz puan
komisyon + 5 baz puan fiyat kayması** uygulanmış çalışma karşılaştırıldı.
Altı maliyetli senaryo da 252 seansı tamamladı. İlk beş seçimleri ve rasyo
skorları aynı kaldı; getiriler beklenen yönde azaldı. Motor kodunda veya
ayar dosyalarında değişiklik gerekmedi.

## Varsayımlar ve tekrar çalıştırma

- Dönem: **23.10.2025–23.10.2026**; başlangıç: **1.000.000 TL**.
- Her alış ve satışta komisyon: **10 bp = %0,10**.
- Her alış ve satışta aleyhe fiyat kayması: **5 bp = %0,05**.
- Alış fiyatı = ham açılış × 1,0005; satış fiyatı = ham açılış × 0,9995.
- Komisyon = gerçekleşen işlem tutarı × 0,001. Komisyon, kayma uygulanmış
  gerçekleşme fiyatıyla bulunan tutara uygulanır.
- Kayma ayrıca ikinci kez nakitten düşülmez; alış/satış fiyatının içindedir.
  İşlem defterindeki `slippage_cost` açıklayıcı maliyet kaydıdır.
- Beş eşit yatırım dilimi, tam lot, temettü alacak/ödeme takvimi ve son sinyal
  politikası korundu. Net ve brüt temettü senaryolarına aynı işlem maliyeti
  uygulanır; brüt senaryo işlem maliyetinden muaf değildir.

Bu oranlar duyarlılık kontrolü için seçilmiş senaryo varsayımlarıdır; ölçülmüş
gerçekleşme kalitesi veya doğrulanmış aracı kurum tarifesi değildir. Profildeki
varsayılan komisyon ve kayma sıfır olarak kaldı. Yalnız bu çalıştırmada komut
seçenekleriyle değiştirildi:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --commission-bps 10 --slippage-bps 5 --output outputs/mvp_workflow_cost_10_5_20261114
```

Bu çıktı klasörü artık mevcut. Tekrar çalıştırırken yeni klasör adı verilmeli;
önceki sonuçların üzerine yazılmaz.

## Getiri karşılaştırması

| Strateji | Temettü | Sıfır maliyetli getiri | Maliyetli getiri | Azalma (yüzde puanı) | Maliyetli son değer |
|---|---|---:|---:|---:|---:|
| Mevcut dengeli | Net | %6,2582 | **%5,1020** | 1,1562 | **1.051.020,27 TL** |
| Mevcut dengeli | Brüt | %6,8279 | **%5,6655** | 1,1623 | **1.056.655,38 TL** |
| Kalite ağırlıklı | Net | %2,4940 | **%1,6253** | 0,8686 | **1.016.253,49 TL** |
| Kalite ağırlıklı | Brüt | %2,9934 | **%2,1010** | 0,8924 | **1.021.010,20 TL** |
| Sıkı filtreli | Net | %11,7714 | **%10,6836** | 1,0878 | **1.106.836,04 TL** |
| Sıkı filtreli | Brüt | %12,3694 | **%11,2862** | 1,0831 | **1.112.862,46 TL** |

Bu tek dönem ve bu maliyet varsayımı altında getiri sıralaması değişmedi:
sıkı filtreli, dengeli, kalite ağırlıklı. Bu gözlemle ağırlık ayarlanmadı veya
ana strateji değiştirilmedi. Kalite örneğinin net getirisinde kalan pay
diğerlerine göre daha küçüktür; bu sonuç tek başına başka dönemlere genellenmez.

## İşlem maliyetleri ve portföy farkı

| Strateji | Temettü | Komisyon | Kayma maliyeti | İkisinin toplamı | Sıfır maliyete göre son değer kaybı |
|---|---|---:|---:|---:|---:|
| Mevcut dengeli | Net | 9.002,01 TL | 4.500,75 TL | 13.502,76 TL | 11.562,14 TL |
| Mevcut dengeli | Brüt | 9.026,36 TL | 4.512,92 TL | 13.539,28 TL | 11.623,17 TL |
| Kalite ağırlıklı | Net | 7.297,18 TL | 3.648,34 TL | 10.945,52 TL | 8.686,10 TL |
| Kalite ağırlıklı | Brüt | 7.309,86 TL | 3.654,68 TL | 10.964,54 TL | 8.923,69 TL |
| Sıkı filtreli | Net | 8.529,81 TL | 4.264,65 TL | 12.794,46 TL | 10.877,99 TL |
| Sıkı filtreli | Brüt | 8.552,76 TL | 4.276,13 TL | 12.828,89 TL | 10.831,26 TL |

Toplamlar tam hassasiyetli kayıtlardan hesaplandı; yuvarlanmış sütunların
toplamı kuruş düzeyinde farklı görünebilir. Son portföy değeri farkının
komisyon/kayma toplamına eşit olması beklenmez: maliyetler sonraki alım
adetlerini, nakdi, temettü haklarını ve getirilerin birikimini etkiler.
Seçilen şirketler aynı kalırken pay adetleri farklılaşabilir. Sıfır maliyetli
getiriden sabit bir tutar çıkarılmadı; portföy motoru baştan çalıştırıldı.

| Strateji | Temettü | Sıfır maliyetli azami düşüş | Maliyetli azami düşüş | İşlem sayısı |
|---|---|---:|---:|---:|
| Mevcut dengeli | Net | −%29,4739 | −%29,7125 | 73 |
| Mevcut dengeli | Brüt | −%29,3805 | −%29,6192 | 73 |
| Kalite ağırlıklı | Net | −%32,7785 | −%33,0065 | 70 |
| Kalite ağırlıklı | Brüt | −%32,6506 | −%32,8908 | 70 |
| Sıkı filtreli | Net | −%29,4770 | −%29,7101 | 71 |
| Sıkı filtreli | Brüt | −%29,3837 | −%29,6148 | 71 |

## Birleşik rapor ve hesap kontrolleri

| Kontrol | Sonuç |
|---|---|
| Sıfır maliyetli raporun kaynak/çıktı özetleri | 142 girdi ve 79 çıktı özeti doğrulandı |
| Korunan kaynak, ayar, kod ve önceki çıktı dosyaları | **187/187 aynı SHA-256** |
| Skor, bileşen ve ilk beş CSV'leri | **9/9 birebir aynı** |
| Strateji TOML kopyaları | **3/3 birebir aynı** |
| Dengeleme/seçim takvimi CSV'leri | **6/6 birebir aynı** |
| Parametre ve seçim farkı tabloları | Birebir aynı |
| Maliyetli senaryolar | **6/6 tamamlandı; her birinde 252 seans** |
| Net/brüt temettü hakkı | Her senaryoda 7 olay; kaynak kuralları korundu |
| Rapor/portföy/ayar/maliyet testleri | **103 test geçti; 36,90 saniye** |
| Gerçek sıfır ve maliyetli HTML'nin JS etkileşim kontrolü | İkisinde de strateji/ay/şirket, grafik ve bağlantı kontrolleri geçti |

Bağımsız kontrol, portföy motorunu çağırmadan kaynak günlük fiyatları ve KAP
temettü sicilini kullanarak altı maliyetli senaryonun her gününü tekrar
hesapladı. Alış/satış fiyatı, işlem tutarı, komisyon, kayma, işlem nakit
hareketi, pay adedi, temettü hakkı/ödemesi, kapanış değeri ve alacak/nakit
toplamı eşleşti. Zincirlenmiş getiri, azami düşüş ve özet maliyet toplamları
da eşleşti; nakit negatif olmadı ve hata kaydı oluşmadı.

Üretim kodu değişmediğinden bu görevde ilgili 103 test çalıştırıldı. Önceki
tam paket sonucu 487 test + 185 alt testtir; bu görevde tam paket yeniden
çalıştırılmış gibi raporlanmıyor.

Kaynak raporu ve maliyetli rapor dosyaları tahrif edilmedi. Yeni kabul
kayıtları `outputs/mvp_cost_review_20261114/` altındadır:

- `cost_comparison.csv`: net/brüt altı senaryo, getiri/son değer farkı,
  komisyon, kayma ve azami düşüş karşılaştırması; pandas ile okunabilir.
- `acceptance_receipt.json`: koruma, eşleşme ve tamamlanma kontrolleri.
- `ledger_validation_receipt.json`: bağımsız günlük hesap kontrolü.
- `protected_files.json`: çalışma öncesi koruma özetleri.
- `pytest.log` ve `cost_run.log`: test ve gerçek çalıştırma sonuçları.

## Raporları açma ve kalan sınırlar

Sıfır maliyetli birleşik rapor:
`outputs/mvp_workflow_final_20261114/report.html`.

Maliyetli birleşik rapor:
`outputs/mvp_workflow_cost_10_5_20261114/report.html`.

Raporların dosya, tutar, durum ve JavaScript etkileşim tutarlılığı denetlendi.
Önceki görevde uygulama içi tarayıcı yerel `file:` adreslerini güvenlik
politikası gereği engellediğinden bu görevde aynı işlem başka yöntemle
zorlanmadı. **Görsel tarayıcı/yerleşim kontrolü tamamlandı denmiyor.**
JavaScript kontrolü bağımsız, ağ ve tarayıcı kullanmayan ortamda yapıldı.

Maliyet eklenmesi tarihsel veri erişilebilirliği veya şirket işlemleri
kapsamındaki onay açıklarını kapatmaz. Her iki sonuç da araştırma simülasyonu
statüsünde kalır. Varsayılanlar/stratejiler değiştirilmedi, dosya silinmedi,
veritabanına yazılmadı ve GitHub'a push yapılmadı.
