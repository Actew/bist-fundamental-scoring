# Komut rehberi

Komutlar proje kökünde `python -m scripts.<ad>` biçiminde çalıştırılır.
Çalıştırma öncesinde ilgili aracın seçeneklerini ve kaynak/çıktı gereksinimini
okuyun. Bazı araçların varsayılan çıktı klasörleri tarihli ve sabittir.

Portföy, strateji karşılaştırması ve piyasa denetiminin çalışma yolları/dönemi
`config/run_settings.toml` dosyasındadır. Üçü de `--run-settings başka.toml`
seçeneğini kabul eder. Açık komut seçenekleri profil değerlerini geçersiz kılar;
örneğin `--commission-bps 0` profildeki ücret yerine sıfır kullanır. Göreli
profil yolları proje köküne göre çözülür.

Bu komutlar `src/services/` içindeki iş akışlarını başlatır. CSV/hash araçları
`src/file_io.py`, incelenmiş takvim `src/market_sessions.py` içindedir.
[Düzenleme ve birebir sonuç kontrolü](../docs/archive/maintenance/runtime_refactor_2026-11-12.md).

ForInvest piyasa kanıtlarını ana girdileri değiştirmeden yeniden denetlemek için:

```powershell
python -m scripts.audit_market_data --run-settings config/run_settings_bist50.toml --forinvest-review outputs/forinvest_market_review_20261125 --price-archive outputs/forinvest_bist50_expansion_20261123 --financial-dataset outputs/bist50_financial_inputs_20261124/kap_dataset
```

Bu akış günlük OHLC'yi resmî arşivle, temettü taksitlerini MCP'nin aktardığı KAP
tablolarıyla ve sermaye adaylarını KAP raporlarının gösterim hassasiyetiyle
karşılaştırır. Kaynaklar değiştirilmez. Sermaye eşleşmesi, pay sınıfı/nominal
birim/yürürlük ve tarihsel kapsam kanıtının yerine geçmez. Güncel sermaye geçmiş
backtest girdisi olarak kabul edilmez; düzeltilmiş fiyatlara temettü eklenmez.

Aynı arşivde yalnız KAP/ForInvest sermaye incelemesini sürdürmek için:

```powershell
python -m scripts.audit_market_data --run-settings config/run_settings_bist50.toml --forinvest-review outputs/forinvest_market_review_20261125 --capital-followup --financial-dataset outputs/bist50_financial_inputs_20261124/kap_dataset
```

Bu seçenek fiyat veya DataStore verisi okumaz. KAP kaynakları ve veri biçimindeki
inceleme kararları tek `capital_evidence.zip` arşivindedir. Sonuçlar
`capital_followup.csv`, açıklamalar ve kaynak özetleri `capital_followup_report.json`
içine yazılır. Tescil ve piyasa tarihleri ayrı hesaplanır. Güncel profil geçmiş
pay sınıfı kanıtı olarak onaylanmaz; sermaye eşleşmesi backteste otomatik aktarılmaz.

`[selection] rule = "month_end"` ayın son işlem günü 23:59:59 İstanbul kesitini
seçer. Emirler sonraki seans açılışında simüle edilir. `build_research_scores`
ve `build_financial_scores` da `--run-settings` ile aynı takvimi kullanır.
Tarih değiştirmek mevcut rasyo CSV'lerini yeniden etiketlemek değildir:
`build_research_scores --input-source local --output YENI_KLASOR` yeni finansal
kesitleri üretir; `paths.scores` bu klasörü göstermelidir. DataStore'un kaynak
tarihleri korunur; hafta sonuna/tatile tarihli aylık değerler geriye çekilmez.
`--input-source database` salt okunur DB girdilerini kullanır. Eski `day_23`
profili yalnız karşılık gelen eski kesitlerle yeniden üretim içindir.
Profilde takvim belirtilmişse portföy ve karşılaştırma komutları yanlış tarihli
veya eksik kesitleri reddeder. Henüz tamamlanmamış aya sinyal üretilmez.

Merkezi şirket sicili, veri havuzunu sabit BIST 30 yatırım evreninden ayrı
tutar. Yeni şirket başına komut veya Python dosyası gerekmez:

```powershell
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --list-registered
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --validate-only --as-of 2026-10-23
```

Kontrol için `--companies KOD` veya `--universe KIMLIK` açık seçimdir.
`calculate_raw_ratios --companies KOD` kayıtlı şirketin mevcut raporlarından
hesaplar. `import_kap_dataset --registered-companies` daha geniş veri setini
sicille doğrulayıp **DB'ye aktarır**; varsayılan evreni değiştirmez.
[Yeni şirket ekleme ve güvenlik sınırları](../docs/company_registry.md).

## Rutin akış: bu klasör

| Modül | İş |
|---|---|
| `build_bist30_kap_dataset` | KAP arşivini oluşturma; internet erişimi ve hız kuralları gerektirir |
| `import_kap_dataset` | Yerel KAP arşivini veritabanına aktarma |
| `import_company_sectors` | Merkezi sicil/profil kontrolü (`--validate-only`, `--list-registered`) ve tarihsel sektör aktarımı |
| `import_datastore` | DataStore dosyalarını okuma ve isteğe bağlı veritabanına aktarma |
| `download_market_data` | İkincil piyasa verisi adaylarını indirme |
| `calculate_raw_ratios` | Yerel raporlardan ham rasyo hesabı |
| `calculate_database_ratios` | Veritabanı bağlantılı rasyo hesabı |
| `build_financial_scores` | Finansal kalite stratejisinin skor ve seçimleri |
| `build_research_scores` | Ayrı dengeli araştırma stratejisinin skor ve seçimleri |
| `run_portfolio` | Mevcut sıralı seçimlerle ayrı net/brüt portföy, işlem, temettü ve getiri raporu; rasyo ağırlıklarını değiştirmez |
| `compare_strategies` | Ana stratejiyi koruyarak aynı rasyo kesitinde farklı ağırlık/filtrelerden ilk beşi yeniden üretir; net/brüt sonuçları karşılaştırır |
| `audit_dataset_coverage` | `coverage`: şirket/dönem envanteri; `inputs`: rasyo girdileri ve eksik kaynaklar |
| `audit_market_data` | Fiyat/pay adedi adayları; `--portfolio-readiness` ile DataStore portföy girdi denetimi |
| `validate_growth_ratios` | Karşılaştırmalı dönem ve büyüme kontrolü |

Bir aracın burada bulunması otomatik çalıştırılacağı veya çıktısının tarihsel
olarak doğrulanmış olduğu anlamına gelmez. Araştırma skoru ve veri statüleri
korunmuştur.

Portföy raporunu mevcut yerel kanıt arşiviyle üretmek için yeni bir çıktı
klasörü seçin. Aynı klasörün üzerine yazılmaz:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_new
```

Varsayılan başlangıç 1.000.000 TL, 1 nominal işlem birimi lot ve sıfır
komisyon/kaymadır. `--initial-cash`, `--commission-bps`, `--slippage-bps`,
`--lot-size` ayarlanabilir. 1 baz puan %0,01'dir; maliyet oranları alış ve
satışın her birine uygulanır. `net/` ve `gross/` ayrı çıktılardır.
[Uygulama, testler ve araştırma sınırları](../docs/archive/reports/portfolio_engine_2026-11-12.md).

Ayrı örnek stratejileri aynı veri, dönem ve maliyetle karşılaştırmak için:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/strategy_comparison_new
```

Varsayılan deneme dosyaları `config/strategy_variants/` altındadır. Kendi TOML
dosyalarını `--strategies yol1.toml yol2.toml` ile verebilirsin; mevcut ana
strateji her zaman ayrıca referans olarak eklenir. Dosyaların farklı `id`
değerleri olmalı. Ağırlıklar 1'e toplamlanır; 0 ağırlık puanlamayı kapatır,
bağımsız filtreyi kapatmaz. `--commission-bps`, `--slippage-bps`,
`--initial-cash`, `--lot-size` bütün stratejilere aynı uygulanır.
[Kullanım ve gerçek karşılaştırma raporu](../docs/archive/reports/strategy_comparison_2026-11-12.md).

Bu komut artık birleşik MVP raporunu da üretir: çıktı klasöründeki
`report.html` dosyasını tarayıcıda açın. Strateji/ay/şirket seçimi; ilk beş,
rasyo ve dışlama ayrıntıları; net/brüt değer grafiği ve aylık getiriler aynı
yerdedir. Filtre seçicileri rapor görünümünü değiştirir; ağırlık/filtre TOML
dosyasını değiştirdikten sonra yeni çıktı klasörüyle tekrar çalıştırmak gerekir.
`report.json` tam hassasiyetli birleşik veriyi, `workflow.json` kaynak/çıktı
özetlerini ve tamamlanma durumunu taşır. Ham rasyo kesiti yeniden hesaplanmaz.
[Tek akışın kapsamı ve yerel arşiv gereksinimleri](../docs/archive/reports/mvp_workflow_2026-11-14.md).

Ana stratejiye dokunmadan ağırlık ve filtre değişikliği denemek için ayrı
eğitici varyant hazırdır:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --strategies config/strategy_variants/cashflow_screen_demo_v1.toml --output outputs/cashflow_trial_yeni
```

Bu seçenek varsayılan varyant listesini dosyada değiştirmez; yalnız bu çağrıda
ana strateji + verilen varyantı çalıştırır. Frontend'i kendin geliştirmek için
`examples/frontend_demo.html` dosyası, üretilen `report.json` üzerinden sonuç
tablosu ve aylık ilk beş için iki basit örnek içerir.
[Deneme sonucu, JSON alanları ve örnek kullanımı](../docs/archive/reports/strategy_trial_2026-11-14.md).

Tek bir varyantın üretilmiş seçimlerini ayrıca çalıştırırken `run_portfolio`
için `--scores <skor_klasörü> --strategy <aynı_klasör/strategy.toml>` birlikte
verilir. Seçimin ait olduğu tam strateji kopyası doğrulanır; ana dosya değiştirilmez.

## Veri kapsamı ve rasyo girdileri: tek araç

İki denetim mevcut `scripts.audit_dataset_coverage` modülünde ayrı alt
komutlardır. Finansal hesap kuralları ortak rasyo motorunda kalır.

| Alt komut | Kapsam | Varsayılan çıktı |
|---|---|---|
| `coverage` | Sabit yatırım evreni ve onaylı, yalnız karşılaştırma amaçlı emsaller; ham kalem, dönem, metrik, rasyo ve piyasa girdisi envanteri | `outputs/dataset_coverage_2026-11-04` |
| `inputs` | Ana finansal arşiv; rasyo girdileri, eksik dönem/kapsam ayrıntıları ve bilanço denklik kontrolleri | `outputs/financial_input_audit` |

```powershell
python -m scripts.audit_dataset_coverage --help
python -m scripts.audit_dataset_coverage coverage --help
python -m scripts.audit_dataset_coverage inputs --help
python -m scripts.audit_dataset_coverage inputs --with-market-data --output outputs/input_review_new
```

Son örnek mevcut yerel fiyat/pay adedi adaylarını ekler; indirme yapmaz veya
doğrulanmamış girdileri kullanıma açmaz. `inputs` seçeneği bu bayrak olmadan
piyasa dosyalarını okumaz. Emsal şirketler `coverage` çıktısında ayrı rollerle
gösterilir ve yatırım evrenine eklenmez.

Eski alt komutsuz çağrı ve `--output` seçeneği `coverage` çalıştırmayı sürdürür.
`--help` hiçbir denetim başlatmaz. Eski `audit_financial_inputs.py` yönlendirme
dosyası kullanıcı onayıyla kaldırıldı; yerine `inputs` alt komutunu kullanın.
Kaynak dosyaları ve mevcut skor/portföy çıktıları değiştirilmez; denetim
raporları seçilen çıktı klasörüne yazılır.

Kapsam denetiminin katalog boyutu kontrolü, temettü getirisi dahil mevcut
13 tanımı katalogdan okur. Eski sabit 12 kontrolü kaldırıldı; formüller ve
strateji ağırlıkları değişmedi. Ham metrik listesi ve iki denetimin farklı
kapsamları korunur.

## KAP toplama: üç ortak araç

Dokuz toplama işlemi üç uygulama dosyasında bulunur. Aşağıdaki komutlar proje
kökünde çalıştırılır; `--help` indirme veya dosya yazma başlatmaz.

| Modül | Alt komut | İş |
|---|---|---|
| `scripts.build_bist30_kap_dataset` | `universe` | Sabit BIST 30 finansal tablo arşivi |
| aynı | `peers` | Ayrı emsal şirket finansal tablo arşivi |
| `scripts.research.collect_financial_notes` | `notes` | Dipnot indeksi ve açıkça seçilmiş raporlar |
| aynı | `ttm` | Eksik TTM belge listesi |
| aynı | `fx-cash` | İki sabit İngilizce destek raporu |
| aynı | `peer-reviews` | Yedi emsal şirketin yıllık kaynak raporları |
| `scripts.research.collect_kap_capital_evidence` | `notices` | Sermaye bildirimi indeksi; indirme için `--download` gerekir |
| aynı | `scope` | Tarihsel sermaye sorguları; `--offline` mevcut arşivle çalışır |
| aynı | `support` | Açıkça tanımlı sermaye destek belgeleri |

```powershell
python -m scripts.build_bist30_kap_dataset universe --help
python -m scripts.build_bist30_kap_dataset peers --help
python -m scripts.research.collect_financial_notes notes --help
python -m scripts.research.collect_financial_notes ttm --help
python -m scripts.research.collect_kap_capital_evidence scope --help
```

Eski `collect_peer_financials`, `collect_ttm_sources`, `collect_fx_cash_support`,
`review_peer_sources`, `collect_capital_scope` ve `archive_capital_support`
dosyaları kullanıcı onayıyla kaldırıldı. Yerlerine tablodaki ortak alt komutları
kullanın. Üç ana modülün eski seçenekleri ve alt komutsuz
varsayılan işlemleri de korunur. Bu nedenle alt komutsuz çağrı bir toplama
işlemi başlatabilir; seçenekleri görmek için açıkça `--help` kullanın.

Ham belge yolları, manifest alanları, tarih/kapsam/sürüm ayrımı, mevcut
kanıtlarla çelişki kontrolleri ve her işlemin önceki erişim/bekleme kuralları
korunur. Bu düzenleme belgeleri kendiliğinden yeniden indirmez veya onaylamaz.

## Sermaye inceleme: tek ortak araç

Belge toplama sonrasındaki dört çevrimdışı işlem mevcut
`scripts.research.build_capital_timeline` modülünde birleştirildi:

| Alt komut | Önceki araç | İş |
|---|---|---|
| `reconcile` | `reconcile_kap_capital_evidence` | Finansal rapor, aday pay kaydı ve tescil tutarlarının karşılaştırılması |
| `discrepancies` | `review_capital_discrepancies` | ISCTR, SAHOL, SASA ve ULKER için tarihsel fark incelemesi |
| `audit-scope` | `audit_capital_scope` | Belge kapsamı, ek kuyruğu ve MKK/şirket/tescil/BIST tarihlerinin uzlaştırılması |
| `timeline` | `build_capital_timeline` | Sermaye tarihçesi, aylık kesitler ve ISCTR sınıf değerleme adayları |

```powershell
python -m scripts.research.build_capital_timeline --help
python -m scripts.research.build_capital_timeline reconcile --help
python -m scripts.research.build_capital_timeline discrepancies --help
python -m scripts.research.build_capital_timeline audit-scope --help
python -m scripts.research.build_capital_timeline timeline --help
```

`--help` veri yüklemez ve çıktı yazmaz. Alt komutsuz eski çağrı `timeline`
işlemini sürdürür. Diğer üç eski yönlendirme dosyası kullanıcı onayıyla
kaldırıldı. Yeni kullanımlarda yukarıdaki alt komutları seçin. Kaynak yolları,
çıktı adları ve doğrulama koşulları korundu; tutar eşleşmesi tek başına pay
adedini doğrulamaz. Eksik kapsam ve sınıf/birim onayları kapatılmaz.

<details>
<summary>Uzman araştırma araçları ve eski komut uyumluluğu</summary>

## Uzman incelemeleri: research klasörü

Günlük rapor için bu araçları çalıştırmak gerekmez. Araştırma gerektiğinde ortak araçlar:

| Ortak modül | Alt komutlar |
|---|---|
| `scripts.research.fx_tools` | `inspect-fx`, `inspect-cash`, `audit-fx`, `audit-cash` |
| `scripts.research.source_plans` | `plan-ttm`, `plan-balances`, `plan-october` |
| `scripts.research.borrowing_audits` | `audit-all`, `audit-klgyo` |
| `scripts.research.analyze_score_sensitivity` | `analyze`, `audit`, `materiality`, `compare-balances` |

```powershell
.\.venv\Scripts\python.exe -m scripts.research.fx_tools --help
.\.venv\Scripts\python.exe -m scripts.research.source_plans --help
.\.venv\Scripts\python.exe -m scripts.research.borrowing_audits audit-all --help
```

Bu 9 işlevin eski yönlendirme dosyaları kullanıcı onayıyla kaldırıldı.
Eski komutlar yerine tablodaki ortak alt komutlar kullanılır. Ayrıntı ve eşleme:
[birleştirme raporu](../docs/archive/maintenance/arac_birlestirme_2026-11-12.md).

- KAP kaynak toplama: yukarıdaki üç ortak araç.
- `inspect_*`, `review_*`, `plan_*`: kaynak inceleme, planlama ve sicil üretme.
- `audit_*`: belirli kaynaklar ve dönemler için ayrıntılı kontroller.
- `analyze_score_sensitivity`: duyarlılık ve sonuç karşılaştırması.
- `build_capital_timeline`: yukarıdaki dört sermaye inceleme alt komutu.

Örnek:

```powershell
.\.venv\Scripts\python.exe -m scripts.research.collect_financial_notes --help
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity compare-balances --help
```

Taşınmış araçlardan `scripts.collect_financial_notes` gibi korunmuş modül
adları da çalışır. `scripts/__init__.py` araştırma klasörünü paket arama
yoluna ekler; kopya çalıştırma dosyaları oluşturulmaz. Mevcut iç importlar eski
adları kullanmayı sürdürür. Aynı işlem içinde eski ve yeni adlardan alınan sınıf
kimliklerini karşılaştıran yeni kod yazmayın; tek import adını tutarlı kullanın.

ASTOR veya ertelenmiş sermaye araştırmaları bu düzenleme nedeniyle yeniden
başlatılmaz. Bu araçlar kanıt geçmişini yeniden üretebilmek için korunmuştur.


Skor araştırmasının dört uygulaması artık tek modüldedir. Eski
`audit_score_sensitivity`, `audit_materiality_impact` ve `compare_balance_review`
dosyaları kullanıcı onayıyla kaldırıldı. Karşılıkları sırasıyla
`audit`, `materiality`, `compare-balances`
alt komutlarıdır. Parametresiz `analyze_score_sensitivity` önceki analizi
çalıştırmaya devam eder. `--help` iş veya indirme başlatmaz.

```powershell
python -m scripts.research.analyze_score_sensitivity --help
python -m scripts.research.analyze_score_sensitivity audit --help
python -m scripts.research.analyze_score_sensitivity materiality --help
python -m scripts.research.analyze_score_sensitivity compare-balances --help
```

Veri kapsamı aracı raporunu `--output` klasöründeki `report.md` dosyasına
yazar. Geçmiş raporlar `docs/archive/`, öğrenme belgeleri `docs/learning/`
altındadır. Güncel belge başlangıcı [docs/README.md](../docs/README.md) dosyasıdır.

</details>

## Sabit evren seçimi

Veri aktarımında `import_datastore --universe bist50_2025_10_23` ve
`import_kap_dataset <arsiv_klasoru> --universe bist50_2025_10_23` kullanılır.
KAP aktarımı yalnız seçilen evrenin arşivde bulunan raporlarını işler;
eksik şirket raporları oluşturulmaz. SQL'e yazan komutları yalnız aktarım
istendiğinde çalıştırın; skor araştırması varsayılan olarak yerel arşivleri okur.

`calculate_raw_ratios`, `calculate_database_ratios`, `build_financial_scores`,
`build_research_scores`, `run_portfolio` ve `compare_strategies` de `--universe`
alır. Açık şirket listesi ile evren seçimi veri/rasyo komutlarında birlikte verilemez.
Araştırma/portföy akışında `--run-settings config/run_settings_bist50.toml`
evreni, ayrı strateji kopyasını ve çıktı yollarını birlikte seçer.
Çalışma ayarındaki evren `--universe` ile değiştirilebilir; kaynak ve strateji
yolları kendiliğinden değiştirilmez. Yeni evrende stratejinin emsal politikası
`same_sector_group_selection_universe` olmalıdır. Ana BIST 30 dosyası korunmuştur.

BIST 50 finansal kalite incelemesi için ayrıca `--without-peers --output <yeni_klasor>`
gereklidir; emsal arşivleri yatırım girdilerine otomatik eklenmez.
Eksik yeni evren verileri `universe_coverage.csv` ve skor özetinde gösterilir.
Eksik evrenle portföy/strateji karşılaştırması ve farklı evrenin skorlarını
yeniden kullanmak engellenir. Yeni fiyat arşivinin fiyat düzeltmesi, şirket işlemi
ve kimlik/kod değişikliği kontrolleri ayrıca tamamlanmalıdır.

ForInvest toplama arşivinin çevrimdışı incelemesi de mevcut araçtadır:
`python -m scripts.compare_forinvest_balances collection <arsiv_klasoru> --output <yeni_klasor>`.
`--kap-reference-root <mevcut_emsal_arsivi>` ALARK ve DOHOL'un karşılaştırılabilir
bilanço kalemlerini mevcut KAP arşiviyle kontrol eder. Kaynak indirme veya SQL
yazımı yapmaz. Finansal kalemler, ayrı rapor üst bilgileri, günlük OHLC, yayımlanma
olayları, şirket/dönem kapsamı ve kaynak dosya özetleri CSV olarak çıkarılır.
Fiyatların eksik hacmi doldurulmaz; istenen konsolide kapsam teyit edilmiş sayılmaz.
Sayısal eşitlik, tarihsel sürümün veya fiyat düzeltmesinin onayı değildir.
## İncelenmiş rapor sürümleri ve aylık bilinirlik

`python -m scripts.compare_forinvest_balances versions --output outputs/new_version_review`

Komut çevrimdışıdır; yeni çıktı klasörü gerekir. Kaynak kilitleri
`config/financial_version_reviews.json` içindedir. Her bilanço kaleminin
muhasebe dönemi, ölçüm tarihi, kaynak sürümü, yayımlanma ve gözlem tarihi ayrı
tutulur. `--reviews` ile başka incelenmiş kaynak listesi, `--run-settings` ile
başka aylık kesitler verilebilir. Tam rapor aktarımı, rasyo stratejisi değişikliği
ve SQL yazımı yapmaz. Geçmiş sağlayıcı sürümü kanıtlanmadığında eski tarihli
bir bildirim kaydı bugünkü tutarı geçmiş aylara kullanılabilir hâle getirmez.

## Ek evren finansalları ve aylık eksik girdiler

`python -m scripts.build_bist30_kap_dataset expansion --output-dir outputs/yeni_ek_kap`

Sabit BIST 50 ile varsayılan BIST 30 arasındaki şirketleri seçer. Resmî KAP
kimlik ve bildirim tarihlerini, önbellekteki resmî dönem ZIP'leriyle eşleştirir.
`--offline` yeni HTTP isteğini engeller; arşiv tamamlandıysa tekrar toplamak
gerekmez. Kaynak dosyaları ve çıkarılan CSV'ler içerik özetleriyle kilitlenir.
Eski yayımlanma tarihi kimliği eşleşmeyen bir çalışma kitabına atanmaz.

`python -m scripts.build_research_scores --run-settings config/run_settings_bist50.toml --audit-additional-companies --output outputs/yeni_bist50_inceleme`

Ek KAP kökleri profilde `[financial_sources] kap_datasets = ["..."]` olarak
belirtilir. Normal rasyo/seçim çıktıları yanında iki toplu denetim CSV'si oluşur:
`monthly_metric_inputs.csv` ve `monthly_company_input_coverage.csv`. Değerin
bulunmaması, ölçüm/kapsam kanıtının eksik olması ve sektörde uygulanmaması
ayrılır. Bu seçenek hesap formüllerini, ağırlıkları veya filtreleri değiştirmez;
veri tabanına yazmaz. Varsayılan profil ve normal çıktılar korunur.
