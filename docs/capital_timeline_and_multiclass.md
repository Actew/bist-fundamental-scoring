# Sermaye zaman çizelgesi ve ISCTR çok sınıflı değerleme

**Güncelleme — 2 Kasım 2026:** Aşağıdaki 31 Ekim incelemesindeki 172 eksik belgenin 100'ü indirildi. [Yeni rapor](archive/reports/kap_capital_progress_2026-11-02.md), 191/263 kapsamı ve MKK kaynaklarıyla düzeltilen sermaye zamanlarını açıklar. Mayıs/Haziran kayıtları artık 12 Mayıs/9 Haziran kaydi ihraç tarihleriyle ve o gün yayımlanan MKK kaynaklarıyla yüklenir; eski şirket tamamlama tarihleri yalnızca ayrı karşılaştırma kanıtlarıdır. Bu dosyanın aşağıdaki sonuçları önceki çalışma anını belgeler.

31 Ekim 2026. Katalog sürümü 1.2.0. Backtest kapsamı 23 Ekim 2025–23 Ekim 2026.

Motor ve veri çıktıları oluşturuldu; bütün tarihsel kanıtların doğrulanması tamamlanmadı. Yeni KAP HTTP 429 yanıtı nedeniyle eksik belge indirmeleri durdu. ISATR günlük fiyat kaynağı da yeterli kapsama sahip değil. Bu iki engel devam ederken doğrulanmış rasyo sonucu üretilmiyor.

## Olay kapsamı

Önceki genel arama önbelleğine ek olarak dört şirketin üye kimlikleriyle konu filtresiz dört resmî KAP sorgusu arşivlendi:

| Aralık | Dönen kayıt |
|---|---:|
| 2023 | 805 |
| 2024 | 697 |
| 2025 | 602 |
| 1 Ocak–23 Ekim 2026 | 571 |

Ham yanıtlar, tam sorgu gövdesi, kaynak özeti ve indirme anı `outputs/kap_capital_scope/` altında tutulur. Yanıtlar ilişkili başka kuruluşların bildirimlerini de içerir; toplam 2.675 yanıt kaydı 2.675 şirket sermaye olayı değildir.

Kendi pay koduyla eşleşen şirket bildirimleri ile Borsa İstanbul/MKK tarafından `relatedStocks` üzerinden duyurulan işlemler ayrı kaynak türleridir. Diğer şirketlerin veya fonların ilişkili payları, ihraççı sermaye bildirimi sayılmaz. Borsa/MKK hak kullanım bildirimleri ise piyasa yürürlük tarihi incelemesi için ayrıca adaydır.

Geniş aday filtresi sonunda 263 kayıt indekslendi: 91'inin belgesi mevcut, 172'sinin belgesi eksik. İlk geniş filtreyle indirilen ve daraltılmış filtreye girmeyen ham dosyalar da korunmuştur. Bu 172 kayıt 172 gerçekleşmiş sermaye değişimi anlamına gelmez; tavan, başvuru, tahvil, temettü veya bağlı ortaklık işlemleri de adaydır. Belgeler incelenmeden kapsam tam kabul edilmez.

Eksik aday belge sayıları: ISCTR 41, SAHOL 25, SASA 93, ULKER 13. Ayrıntılı liste `outputs/kap_capital_scope/candidate_manifest.csv` dosyasındadır. Sorgu kapsamının arşivlenmesi ile bütün aday belgelerin incelenmesi birbirinden ayrı durumlardır.

İlk sonraki inceleme öncelikleri, yalnızca indeks bilgileri görülmüş olan MKK bildirimleridir:

- SASA 1606173, yayımlanma 12 Mayıs 2026 14:20:21.
- SASA 1615470, yayımlanma 9 Haziran 2026 17:13:18.
- SASA 1624883, yayımlanma 6 Temmuz 2026 15:10:07.
- Eski başlangıç işlemleri için ISCTR 1252066/1251949/1252109/1253003, SAHOL 1246468/1246650 ve ULKER 1190585/1190278.

İndeks yayımlanma tarihi, belgenin içindeki piyasa yürürlük tarihi değildir. İçerik henüz indirilmemişken bu tarihler otomatik aktifleştirme kanıtı olarak kullanılmaz.

## İki ayrı zaman

`src/providers/capital_timeline.py` her kayıt için sermayenin etkili olduğu gün ile bilginin yayımlandığı anı ayrı tutar. Aynı zamanda tescil günü korunur. Seçim, hem yürürlük tarihi hem yayımlanma anı kesime uygunsa yapılır; eski bir olayın sonradan yeniden yayımlanması daha yeni olayı ezmez.

| SASA sermayesi (TL) | İncelenen gerçekleşme tarihi | Şu an bağlanan kaynak yayımlanması | Kaynak |
|---|---|---|---|
| 43.815.615.360,80 | Başlangıç bakiyesi | 11 Aralık 2024 tarihli bildirim | 1365165 |
| 46.255.615.356,80 | 13 Mayıs 2026 | 21 Mayıs 2026 18:12:38 | 1610042 |
| 47.040.878.514,69 | 10 Haziran 2026 | 23 Haziran 2026 08:58:15 | 1619643 |
| 52.501.931.146,27 | 6 Temmuz 2026 | 8 Temmuz 2026 15:34:50 | 1628718 |

Kaynaklar, resmî KAP `https://www.kap.org.tr/tr/Bildirim/<kimlik>` bağlantılarıdır. Bağlanan yayım anları eldeki incelenmiş kanıtlardır; yeni MKK/ihraç belgeleri ilk biliniyor olma anını daha erkene çekebilir. Örneğin 10 Haziran tarihini içeren başka yapılandırılmış bildirim de vardır; yalnızca karar/tarih alanı gerçekleşme onayı olarak kabul edilmemiştir.

SAHOL, ULKER ve ISCTR için başlangıç sermayesi ayrı `INITIAL_OBSERVATION` kaydıdır. `effective_date=2025-10-23`, başlangıç bakiyesinin bu çalışma penceresinde kullanılmaya başladığı günü gösterir; şirketin o gün sermaye artırdığı anlamına gelmez. SAHOL'de 15 Ocak 2024 tescili ile daha sonra planlanan pay takası zaten farklıdır. 1246428, 5 Şubat 2024 için planlanan takası açıklar; bu plan tamamlanmış olay gibi tarihlenmedi.

Yedi incelenmiş kayıt ve 52 aylık kesim satırı üretildi. Yayım gecikmeleri ayrıca `late_publication_intervals.csv` içinde yalnızca çevrimdışı bütünlük incelemesi için gösterilir. Bu dosyadaki gelecekte öğrenilen bilgi geçmişteki işlem kararına girdi olmaz.

Yeni `share_count_history_reviewed_candidates.csv`, dört şirketin eski adaylarını bu olay gözlemleriyle değiştirir ve diğer şirketleri korur. Orijinal kaynak CSV'si değiştirilmez. Yeni kayıtlar `KAP_REPORTED` durumundadır; eksik kapsam ve nominal/piyasa kanıtı nedeniyle `VERIFIED` yapılmaz. Başlangıç veya ilan edilmiş gelecekteki olay için kullanılabilir zaman, kaynak yayımı ile geçerlilik başlangıcının erken olmayanıdır; gerçek kaynak yayımlanması ayrı olay dosyasında korunur.

## ISCTR için uygulanan çözüm

Politika, banka düzeyindeki piyasa değeridir:

```text
Banka piyasa değeri =
  P_A × (A nominal sermayesi / A fiyatının nominal birimi)
+ P_B × (B nominal sermayesi / B fiyatının nominal birimi)
+ P_C × (C nominal sermayesi / C fiyatının nominal birimi)
```

A 1.000 TL, B 29.000 TL ve C 24.999.970.000 TL toplamı 25.000.000.000 TL ile uzlaşır. Hukuki pay adedi doğrudan fiyat çarpanı yapılmaz. Örneğin 0,01 TL hukuki pay nominali ile 1 TL kotasyon birimi birbirinin yerine kullanılmaz.

[İş Bankası resmî yatırımcı sayfası](https://www.isbank.com.tr/en/about-us/shareholder-information), A/B/C değerlerini ve toplam banka piyasa değerini ayrı gösterir. Bu, yöntem için birincil kaynaktır; sayfadaki eski dönem tablosu tarihsel yayımlanma anı bilinmeden backtest girdisi yapılmaz. ISKUR, bankanın bu A/B/C sermaye piyasa değeri toplamına eklenmez; sermaye payı gibi miktar türetilmez. Politika bütün ihraç edilmiş her tür sözleşmenin veya kurucu hakkın bağımsız değerlemesi değildir.

F/K = banka toplam piyasa değeri / bankanın ana ortaklığa ait TTM kârı.
PD/DD = banka toplam piyasa değeri / bankanın ana ortaklığa ait özkaynağı.

Bu banka düzeyindeki çarpanlar stratejinin ISCTR satırına atanır. Bunlar C grubunun imtiyazlara göre ayrıştırılmış kârına özgü çarpanlar olarak sunulmaz. C grubuna kâr veya özkaynak, nominal sermaye oranıyla keyfî dağıtılmaz.

`src/ratios/issuer_market.py`, sınıf seti, sınıf nominal sermayesi ve kotasyon birimini modeller. `metrics.py` bu toplamı doğrudan kullanır; yapay fiyat=1 veya pay=1 ile eski modele sığdırılmaz. Tek C fiyatını banka toplam sermayesiyle çarpan eski yol ISCTR için `SCOPE_MISMATCH` verir.

Hesaplamanın koşulları:

- A/B/C sınıf seti eksiksiz, tekil ve kaynaklı olmalı.
- Sınıf sermayeleri banka toplam sermayesine tam eşit olmalı.
- Her sınıf fiyatı aynı işlem seansından, aynı para biriminde ve kesimde biliniyor olmalı.
- Ham fiyat, nominal fiyat birimi, miktar ve sınıf seti tarih aralığıyla doğrulanmış olmalı.
- Çelişen fiyat/miktar sürümleri, eksik sınıf ve eski fiyatlar hesaplanmamalı.

`config/issuer_valuation_profiles.json` politikayı; `isbank_class_inputs.json` kaynaklı aday girdileri tutar. JSON para alanları ondalık metin, doğrulama alanları gerçek boolean olmak zorundadır.

## Gerçek veri denemesi ve sınır

Mevcut sağlayıcıyla ayrı klasöre A/B fiyatları çekildi: ISBTR 509 satır; ISATR yalnızca 26 Eylül 2025 tarihli bir satır. Bu bulgu ISATR'de diğer günlerde işlem yapılmadığının veya resmî kapanış yayımlanmadığının kanıtı değildir; sağlayıcının döndürdüğü kapsamı gösterir.

A'nın tek eski fiyatı ileri taşınmadı. 13 aylık banka değerleme denemesi `STALE_DATA`, değer alanları boş. Ham fiyatın bağımsız doğrulaması ve sınıf miktarı/kapsam onayı da henüz tamamlanmış değildir.

30 şirket, 360 ham rasyo üzerinde doğrulama: 183 OK, 78 UNVERIFIED_INPUT, 2 STALE_DATA, 34 MISSING_INPUT, 54 NOT_APPLICABLE ve 9 INVALID_DENOMINATOR. Eski 183 hesaplanabilir sonuç korunmuştur. ISCTR F/K ve PD/DD, veri koşullarını sağlayamadığı için STALE_DATA'dır.

122 test ve 112 alt test geçti. Testler üç sınıf toplamını bağımsız aritmetikle, finansal motora aktarımı, tek C yolunun kapanmasını, tüm doğrulama kapılarını, çelişen sürümleri, farklı seansları, gelecek yayımını ve tescil/gerçekleşme ayrımını kapsar. Testlerdeki doğrulanmış fiyatlar sentetik fixture'lardır; gerçek veriler doğrulanmış ilan edilmez.

## Çıktılar ve tekrar üretme

- `outputs/kap_capital_scope/query_coverage.csv`: dört sorgu ve kaynak özetleri.
- `outputs/kap_capital_scope/candidate_manifest.csv`: belge bazında indirme eksikleri ve kaynak türleri.
- `outputs/kap_capital_evidence/capital_timeline.csv`: yedi kaynaklı başlangıç/olay kaydı.
- `outputs/kap_capital_evidence/monthly_capital_timeline.csv`: 52 aylık sermaye gözlemi.
- `outputs/kap_capital_evidence/share_count_history_reviewed_candidates.csv`: diğer şirketleri de koruyan aday tarihçe.
- `outputs/kap_capital_evidence/isbank_class_inputs.json`: A/B/C aday sınıf girdileri.
- `outputs/kap_capital_evidence/monthly_isbank_valuation.csv`: 13 banka değerleme denemesi ve son sınıf bar tarihleri.
- `outputs/isbank_class_prices/`: A/B ham ve düzeltilmiş fiyat adayları.
- `outputs/raw_ratios_multiclass_review_2026-10-23.csv`: 360 sonuçlu deneme.

```powershell
python -m scripts.research.collect_kap_capital_evidence scope --offline
python -m scripts.research.build_capital_timeline timeline
python -m scripts.calculate_raw_ratios outputs/BIST30_KAP_2025-10-23_asof_2026-10-23 --as-of 2026-10-23T23:59:59+03:00 --prices outputs/market_data/daily_prices.csv --share-counts outputs/kap_capital_evidence/share_count_history_reviewed_candidates.csv --additional-prices outputs/isbank_class_prices/daily_prices.csv --issuer-class-inputs outputs/kap_capital_evidence/isbank_class_inputs.json --output outputs/raw_ratios_multiclass_review_2026-10-23.csv
python -m pytest -q
```

Ağlı KAP toplama komutu `python -m scripts.research.collect_kap_capital_evidence scope` şeklindedir. Mevcut hız sınırı kaydı dolmadan yeni belge isteği göndermez; bir sonraki 403/429'da tekrar denemeden durur. Sonraki çalışmada daha yeni belgeler önceliklidir. Kalan belgeler indirilip gerçekleşmiş şirket olayları, tavan/başvuru/bağlı ortaklık/temettü işlemlerinden ayrılmadan tarihsel kapsam onayı verilmez. ISATR için yeterli ve doğrulanmış günlük kapanış kaynağı olmadan gerçek banka çarpanları da açılmaz.
