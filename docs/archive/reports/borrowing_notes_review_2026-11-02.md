# BİM, Koza ve Migros borç girdisi incelemesi

2 Kasım 2026. İnceleme, sabit evrendeki BIMAS, KOZAL ve MGROS'un 23 Ekim 2025–23 Ekim 2026 arasındaki 13 aylık kesimde eksik borç girdisi veren raporlarını kapsar. Beş BİM, beş Koza ve bir Migros raporu olmak üzere 11 resmî KAP PDF'i indirildi; bilanço ve ilgili dipnotlar karşılaştırıldı. Bu şirketlerin bütün tarihsel raporlarının incelendiği anlamına gelmez: hedef, backtest kesimlerinde kullanılan eksik raporlardır.

## Neden eksik görünüyordu?

Motor üç bağımsız kalem arıyordu: kısa vadeli borçlanmalar, uzun vadeli borçlanmaların cari kısmı ve uzun vadeli borçlanmalar. İncelenen raporlarda kısa vadeli toplam, cari kiralama/finansman kısmını zaten içeriyor. KAP CSV'sindeki ayrı cari kısım hücresi boş. Bu hücreye dipnottaki tutarı yazıp üç kalemi toplamak aynı borcu iki defa sayardı.

Her rapor için kısa vadeli ve uzun vadeli toplamlar dipnot bileşenleriyle ayrı ayrı uzlaştırıldı. Bu raporlarda brüt borç iki toplamın toplamıdır. Diğer raporlarda eski üç bileşenli kontrol geçerlidir. Boş değerler sıfır yapılmadı; ham CSV, Excel, finansal kalemler ve veritabanı kayıtları değiştirilmedi.

## 2026 ilk yarıyıl sonuçları

Tutarlar gerçek TL'dir; CSV'nin 1.000 sunum çarpanı yalnız bir kez uygulandı. Kiralama yükümlülükleri dahildir.

| Şirket | Kısa vadeli toplam | Uzun vadeli toplam | Brüt finansal borç |
|---|---:|---:|---:|
| BIMAS | 15.350.001.000 | 47.242.509.000 | 62.592.510.000 |
| MGROS | 4.974.529.000 | 34.053.178.000 | 39.027.707.000 |
| KOZAL | 32.711.000 | 49.387.000 | 82.098.000 |

BİM: 739.568 bin TL banka finansmanı + 14.610.433 bin TL cari kira borcu = 15.350.001 bin TL kısa vadeli toplam. Uzun vadeli kira borcu 47.242.509 bin TL. Kaynak: [KAP 1651656, PDF fiziksel sayfa 30, dipnot 6](https://www.kap.org.tr/tr/api/file/download/4028328c9f52dc4001a010eec8f10efb).

Migros: banka borcu 173.880 + 649.128 = 823.008 bin TL; kira borcu 4.800.649 + 33.404.050 = 38.204.699 bin TL. Birlikte 39.027.707 bin TL. Dipnot 7'deki banka borcu toplamı tek başına kiralama dahil toplam değildir. Kaynak: [KAP 1648240, PDF fiziksel sayfalar 23–25, dipnotlar 5 ve 7](https://www.kap.org.tr/tr/api/file/download/4028328c9f52dc3f019ff1dd24a2749d).

Koza: bilançodaki borçlanmalar 32.711 + 49.387 bin TL kiralama yükümlülüğüdür. Dipnot 19, Türkiye Maden'e 1.551.836 bin TL ruhsat devir bedeli borcunun diğer borçlarda sunulduğunu açıklar. İlişkili taraflara diğer borçların tamamı 1.591.459 bin TL'dir; tümünü banka kredisi gibi sınıflandırmadık. Dipnot 20'de şirketin kendi net borç ölçüsü ilişkili taraflara diğer borçları da içerir. Bu nedenle katalogdaki borçlanma temelli sonuç, şirketin açıkladığı net borç ölçüsüne eşit değildir. İlgili sonuçlar `COMPANY_NET_DEBT_DEFINITION_DIFFERS` ve güncel raporda `DEFERRED_LICENSE_PAYABLE_EXCLUDED` notlarını taşır. Kaynak: [KAP 1647398, PDF fiziksel sayfalar 6, 45 ve 52](https://www.kap.org.tr/tr/api/file/download/4028328c9f52dc3f019fece0f74813d2). Vadeli ruhsat bedelini de kapsayan daha geniş bir ekonomik borç ölçüsü eklenirse ayrı bir metrik olarak tanımlanmalıdır.

## İncelenen dönemler

| Şirket | Dönem | KAP bildirim no | Brüt borç, bin TL |
|---|---|---|---:|
| BIMAS | 2025 H1 | 1478794 | 46.461.313 |
| BIMAS | 2025 Q3 | 1514897 | 48.852.022 |
| BIMAS | 2025 FY | 1570150 | 52.726.368 |
| BIMAS | 2026 Q1 | 1605794 | 58.075.167 |
| BIMAS | 2026 H1 | 1651656 | 62.592.510 |
| KOZAL | 2025 H1 | 1476236 | 2.812 |
| KOZAL | 2025 Q3 | 1515783 | 1.537 |
| KOZAL | 2025 FY | 1562969 | 18.605 |
| KOZAL | 2026 Q1 | 1607454 | 12.641 |
| KOZAL | 2026 H1 | 1647398 | 82.098 |
| MGROS | 2026 H1 | 1648240 | 39.027.707 |

Her kaynak bağlantısı, yayımlanma zamanı, kapsam, PDF özeti, fiziksel sayfa numarası ve bileşen tutarı `config/borrowing_note_reviews.toml` içinde kayıtlıdır. Kural başka bildirim numarasına veya yeni sürüme taşınmaz.

## Kodda yapılanlar

- `src/providers/borrowing_notes.py`: ilgili raporun KAP kaynağını, kimliğini, dönemini, yayımlanma tarihini, konsolide/solo kapsamını, para birimini, çarpanını, kaynak dosya özetlerini ve bilanço/dipnot toplamlarını kontrol eder. Çelişki ya da eksik kaynak dosyası varsa sayı üretmez.
- `src/ratios/metrics.py`: yalnız doğrulanan raporlarda kısa + uzun toplamını kullanır; net borç, borç/özkaynak ve net borç/FAVÖK bu girdiyi devralır. PDF bağlantısı ve özeti metrik kaynak zincirinde korunur. Finansal raporun yayımlandığı andan önce kullanılamaz; eski rapor yaş sınırını aşarsa dipnot bunu aşamaz.
- `config/metric_definitions.toml` ve `config/ratio_definitions.toml`: kapsam açıklaması güncellendi; katalog sürümü 1.2.1 oldu.
- `scripts/research/collect_financial_notes.py`: KAP ana bildirimlerini ve açıkça seçilmiş Türkçe ekleri arşivler; mevcut dosyaları tekrar indirmez. İstekler arasında en az altı saniye bekler, 403/429 alırsa durur ve ortak bekleme kaydını korur. Bu çalışmada istekler başarılı oldu.
- `scripts/research/borrowing_audits.py`: 11 incelemeyi yerel kaynaklardan tekrar doğrular, pandas ile okunabilir uzlaştırma CSV'si üretir.

## Ölçülen etki

| Ölçüm | Önce | Sonra |
|---|---:|---:|
| 23 Ekim 2026: OK | 211 | 217 |
| 23 Ekim 2026: MISSING_INPUT | 6 | 0 |
| 13 ay: OK | 2.705 | 2.763 |
| 13 ay: MISSING_INPUT | 111 | 53 |

BİM ve Koza'da ayrı ayrı 26, Migros'ta 6 olmak üzere **58 ek rasyo sonucu** hesaplanıyor. Bunlar yeni rasyo türleri değildir; mevcut iki borç rasyosunun şirket/ay sonuçlarıdır. Daha önce OK olan 2.705 sonucun tamamında sayı ve durum aynı kaldı. Toplam sonuç sayısı 4.680'dir.

Bu üç şirkette incelenen backtest kesimlerinde borç kaynaklı MISSING_INPUT kalmadı. Kalan 53 MISSING_INPUT: ASTOR 41, DSTKF 6, TOASO 6. İlk ikisinde aynı kapsamlı geçmiş dönem raporları; TOASO'da eski borç sunumu incelenmelidir. Son kesimde finansal bağımlılık eksiği yoktur; fiyat/pay verilerinin doğrulanması tamamlanmış değildir. Piyasa kaynaklı durumlar aynen korundu: 13 ayda 1.014 UNVERIFIED_INPUT ve 26 STALE_DATA.

## Yeniden çalıştırma ve veri arşivi

PDF, HTTP yanıtı, ana bildirim HTML'i, indirme zamanı ve SHA-256 kanıtları `outputs/financial_notes/<şirket>/<bildirim>/` altındadır. `outputs/` Git tarafından dışlanır. Başka bilgisayara yalnız kodu taşımak yeterli değildir: kaynak arşivi de taşınmalı veya resmî bağlantılardan yeniden indirilmelidir. Kanıt dosyaları yokken motor bu alternatif borç hesabını açmaz. Veritabanına yeni veya yapay finansal kalem yazmak gerekmedi; hesaplama katmanı, mevcut raporlarla doğrulanmış arşivi birleştirir.

```powershell
python -m scripts.collect_financial_notes --backtest-gaps --download-selected
python -m scripts.research.borrowing_audits audit-all
python -m scripts.audit_dataset_coverage inputs --with-market-data --output outputs/financial_input_audit_debt_notes
python -m pytest -q
```

İlk komut önceki finansal incelemenin `outputs/financial_input_audit/report_inventory.csv` dosyasını kullanır. İndirme gerekmeden diğer kontroller yerel dosyalarla çalışır.

Çıktılar: `outputs/financial_notes/borrowing_reconciliation.csv` ve `outputs/financial_input_audit_debt_notes/` altındaki aylık rasyolar, metrik kaynakları, eksik girdi dökümü ve özet. Ham finansal envanter 487 rapor / 87.935 kalem olarak kaldı.

## Testler

Testler bağımsız küçük kaynak dosyalarıyla çift sayımı, çarpanın bir kez uygulanmasını, eksik/değişmiş PDF ve HTML'i, yanlış tarih/kapsam/birim/para birimini, çelişen bilanço tutarını, yinelenen kalemi, cari kısım sunumunun değişmesini, yayımdan önce kullanımın engellenmesini ve yaş sınırını kontrol eder. İncelenmeyen raporlarda eski üç bileşenli hesabın korunduğu ve boş hücrelerin sıfıra çevrilmediği de doğrulanır.

Sonuç: **139 test ve 129 alt test geçti**; 11 kaynak incelemesinin tamamı doğrulandı. Yeni teste özgü geçici dosyalar proje içindeki test alanında oluşturulur ve test sonunda temizlenir.
