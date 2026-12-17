# Ayrıntılı kullanım (Türkçe)

KAP finansal tabloları ve DataStore verileriyle rasyo, sektör karşılaştırması ve
aylık hisse seçimi, ayrı net/brüt portföy simülasyonu ve strateji karşılaştırması
üreten yerel Python projesi. Finansal kalite stratejisi ile araştırma stratejisi
ayrı tutulur. Sonuçların araştırma/doğrulama statüsü korunur.
[Güncel durum](mvp_delivery_plan.md) ·
[Günlük komut rehberi](../scripts/README.md).

[Kurulum](installation.md): yerel veri arşivi koddan ayrı bir çalışma
profiliyle kullanılabilir.

## Dosyaları nerede bulurum?

| Klasör | İçerik |
|---|---|
| `src/` | Veri okuyucuları, finansal motorlar, iş akışları ve ortak araçlar |
| `scripts/` | Rutin aktarım, hesaplama ve kapsam kontrolü komutları |
| `scripts/research/` | Kaynak toplama, özel şirket incelemeleri ve ayrıntılı denetimler |
| `config/` | Çalışma ayarları, formüller, sektörler, stratejiler ve kaynak sicilleri |
| `tests/` | Otomatik testler |
| `migrations/` | Veritabanı şema geçmişi |
| `docs/` | Güncel kullanım ve yöntem rehberleri |
| `data/` | Kaynak veriler, belgeler ve doğrulama kayıtları; Git'e dahil değil |
| `outputs/` | Hesaplama sonuçları ve çalışma raporları; Git'e dahil değil |

[Komut rehberi](../scripts/README.md) · [Belge rehberi](README.md)

Şirket havuzu `config/company_registry.toml` içinde tutulur; varsayılan BIST 30
üyeliği ayrı ve açıktır. Yeni şirketlerin tarihli sınıflandırmaları tek ortak
`config/company_sector_extensions.csv` dosyasına eklenir. Şirket eklemek mevcut
backtest evrenini büyütmez. [Kayıt ve profil kontrolü rehberi](company_registry.md).

## Temel kullanım

Komutları proje kökünden, `.venv` içindeki Python ile çalıştırın:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_new
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/comparison_new
.\.venv\Scripts\python.exe -m pytest -q
```

Bu iki dosya tabanlı komut mevcut yerel veri/kanıt arşivini gerektirir;
GitHub kodunu indirmek arşivi de indirmez. Veri yolları, dönem ve varsayılan
maliyetler [config/run_settings.toml](../config/run_settings.toml) içindedir.
Başka profil `--run-settings dosya.toml` ile seçilir; açık komut seçenekleri
profil değerlerinin önüne geçer. Çıktı için yeni bir klasör seçin.

Seçimler artık `[selection] rule = "month_end"` ile ayın **son işlem günü
23:59:59 (İstanbul)** kesitinde yapılır; işlemler **sonraki seansın açılışında**
simüle edilir. Tatiller ve yarım günler incelenmiş BIST takviminden gelir.
Ağırlıklar ve filtreler değişmedi. Fiyat aralığı 23 Ekim 2026'da bittiğinden
son yeni seçim 30 Eylül 2026'dır; eksik Ekim ayı 23'üne çekilmez.
Yeni tarihlerin rasyoları yeniden hesaplandı; eski CSV'lerin tarihleri değiştirilmedi.

Varsayılan rasyo arşivi `outputs/research_month_end_scores_20261121/` içindedir.
Yeni bir arşiv oluşturmak için aşağıdaki komutta kullanılmamış bir çıktı yolu
seçin ve ardından çalışma profilindeki `paths.scores` değerini oraya yönlendirin:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_research_scores --input-source local --output outputs/month_end_scores_new
```

Yerel seçenek KAP ve DataStore kaynak arşivlerini doğrulayarak okur; veritabanına
yazmaz. Veritabanından okumak için `--input-source database` seçilir.
Eski sonuçları tekrar üretmek için ayrı profilde `rule = "day_23"` ve eski
rasyo arşivi birlikte seçilmelidir; yeni takvim eski kesitlerle çalıştırılmaz.
İki takvimde de kaynakların araştırma/doğrulama sınırlamaları devam eder.

**Ayrı momentum denemesi:** `config/strategy_variants/momentum_positive_63_v1.toml`
ana stratejinin bütün finansal ağırlık/filtrelerini korur; son 63 seans getirisi
pozitif olan adayları geçirir. 64 kapanış gerekir. Sinyalde doğrulanmış brüt
temettüler ex-date kapanışında yeniden yatırıma yönlendirilmiş kabul edilir;
portföyün gerçek net/brüt ödeme tarihleri ayrı kalır. Eksik fiyat veya
doğrulanmamış şirket işlemi penceresi elenir; negatif momentumla aynı neden
olarak raporlanmaz. Sermaye işlemi içeren momentum pencereleri bu sürümde
düzeltilmez. Boş yatırım dilimleri nakitte kalır.

Adil karşılaştırma için çalışma profilinin ayrı kopyasına aşağıdaki bölüm
eklenir; fiyat arşivinin `[period]` sınırları değiştirilmez:

```toml
[evaluation]
first_selection = "2026-01-30"
```

Bu çalışmanın hazır profili ve sonuçları yerel `outputs/momentum_review_20261121/`
altındadır. Yeni çıktı klasörüyle tekrar çalıştırma:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --run-settings outputs/momentum_review_20261121/run_settings.toml --strategies config/strategy_variants/momentum_positive_63_v1.toml --output outputs/momentum_new
```

İki portföy de 30 Ocak'ta nakitle başlar; ilk emir 2 Şubat açılışında.
Yetersiz geçmişle başlatılan momentum karşılaştırması reddedilir. Varsayılan
profil ve ana strateji korunur. Raporun momentumlu strateji görünümünde 63
seans getirisi, eleme nedeni ve `momentum_checks.csv` indirmesi bulunur.

**Tek MVP akışı:** `compare_strategies` aynı çalıştırmada kayıtlı rasyo kesitini
okur, mevcut skor/ilk beş ve net/brüt portföy motorlarını çalıştırır; çıktı
klasörüne **`report.html`** üretir. Bu dosyayı tarayıcıda açarak strateji,
bilgi kesiti ve şirket seçebilir; rasyo ayrıntıları, portföy grafiği, aylık
getiri ve veri uyarılarına tek yerden ulaşabilirsiniz. `report.json` birleşik
veriyi, `workflow.json` aşamaları ve dosya özetlerini saklar. İnternet veya
veritabanı gerekmez; gerekli yerel kaynak arşivi bulunmalıdır.
[Güncel durum ve kullanım](mvp_delivery_plan.md).

Veritabanı aktarım/hesaplama komutlarının bağlantısı `.env.example` üzerinden
hazırlanır; parolaları paylaşmayın. `main.py` mevcut veritabanı bağlantı kontrolü
olarak yerinde kaldı. Günlük çalıştırma için yukarıdaki komutları kullanın.

Araştırma işlemleri için `fx_tools`, `source_plans` ve `borrowing_audits`
alt komutları kullanılır. Ayrıntılar [komut rehberinde](../scripts/README.md).
Diğer taşınmış araçların eski `python -m scripts.<ad>` modül adları desteklenir.
Python dosyalarını doğrudan dosya yoluyla başlatmak yerine `-m` biçimini kullanın.

Skor araştırmaları da tek araçta toplandı: `scripts.research.analyze_score_sensitivity`
altında `analyze`, `audit`, `materiality` ve `compare-balances` işlemleri bulunur.
Araştırma komutları günlük rapor için gerekli değildir ve otomatik başlatılmaz.

KAP belge toplamanın dokuz işlemi de üç uygulamada toplandı:
`build_bist30_kap_dataset` (`universe`, `peers`), `collect_financial_notes`
(`notes`, `ttm`, `fx-cash`, `peer-reviews`) ve `collect_kap_capital_evidence`
(`notices`, `scope`, `support`). [Ortak komutlar](../scripts/README.md#kap-toplama-üç-ortak-araç)
rehberdedir.

Sermaye/pay incelemeleri de `scripts.research.build_capital_timeline` altında
`reconcile`, `discrepancies`, `audit-scope` ve `timeline` alt komutlarında
birleşti. [Sermaye inceleme komutları](../scripts/README.md#sermaye-inceleme-tek-ortak-araç)
rehberdedir.

Veri kapsamı ve rasyo girdisi denetimleri `scripts.audit_dataset_coverage`
altında `coverage` ve `inputs` işlemlerinde birleşti. `inputs --with-market-data`
mevcut piyasa adaylarını isteğe bağlı ekler. [Denetim komutları](../scripts/README.md#veri-kapsamı-ve-rasyo-girdileri-tek-araç)
rehberdedir.

### Ayrı BIST 50 evreni

Varsayılan evren hâlâ `bist30_2025_10_23`. `config/run_settings_bist50.toml`
ayrı `bist50_2025_10_23` evrenini ve ayrı skor çıktısını seçer. Ana stratejinin
13 rasyo ağırlığı, filtreleri, ilk beş kuralı ve maliyetleri korunur; emsal
karşılaştırması seçilen evrenin kendi sektör gruplarında yapılır.

```powershell
python -m scripts.build_research_scores --run-settings config/run_settings_bist50.toml --output outputs/bist50_research_scores_20261122
python -m scripts.run_portfolio --run-settings config/run_settings_bist50.toml --output outputs/bist50_portfolio_yeni
```

İlk komut yeni bir klasör ister. `universe_coverage.csv` her şirketin eksik
finansal kesitlerini, işlem günlerini ve aylık değerlemelerini listeler.
Mevcut işlenmiş kaynaklar 30 şirketi kapsar; yeni 20 şirket bu akışta eksiktir.
Bu nedenle ikinci komut şimdilik eksik evren uyarısıyla durur ve getiri üretmez.
Girdi varlığı, doğrulanmış tarihsel yayımlanma veya şirket işlemi kapsamı demek değildir.

Üyelik kaydı güncel ForInvest XU050 listesinden resmî BIST/KAP değişiklikleri
geriye uygulanarak oluşturuldu; bugünkü liste doğrudan 2025'e taşınmadı.
Kaynak ve işlemler `config/universe_evidence/bist50_2025_10_23.json` içindedir.
Yeni kaynak politikası: ana veri ForInvest, belge/doğrulama KAP, endeks üyeliği
resmî Borsa İstanbul kayıtlarıdır. Mevcut KAP/DataStore akışı değiştirilmedi;
ForInvest finansallarının ana girdilere geçişi bu evren seçimiyle otomatik yapılmaz.

Yeni 20 şirketin ForInvest toplaması
`data/forinvest_bist50_expansion_20261123` altında ayrı saklandı. Ham yanıtları
analiz CSV'lerine ve kapsam raporuna dönüştürmek için mevcut ortak araç kullanılır:

```powershell
python -m scripts.compare_forinvest_balances collection data/forinvest_bist50_expansion_20261123 --output outputs/yeni_forinvest_inceleme --kap-reference-root data/peer_financials
```

Bu komut çevrimdışı çalışır, yeni bir çıktı klasörü ister ve SQL'e yazmaz.
Sağlayıcının dönem etiketleri, gözlem zamanı ve istenen konsolide kapsamı korunur;
kesin mali dönem sonu, tarihsel sürüm, para birimi ve fiyat düzeltmesi varsayılmaz.
Sıfırlar ham değer olarak saklanır; mevcut rasyo girdilerine otomatik eklenmez.
Son inceleme `outputs/forinvest_bist50_expansion_20261123/review_final/report.html`
içindedir. Kalan kaynak kontrolleri bitene kadar BIST 50'nin ana koşusu engellenir.

Şirkete özgü mali takvim, işlem durması ve ForInvest fiyat politikası
`config/company_data_rules.json` içinde birlikte tutulur; ortak okuyucu
`src/company_data_rules.py` dosyasıdır. MAVI'nin 2026/6 etiketi 31 Temmuz'a,
2026/9 etiketi 31 Ekim'e eşlenir. Rasyo motoru da TTM, yıllık karşılaştırma
ve ortalama bakiye seçiminde bu mali takvimi kullanır; uyumsuz rapor tarihi
sessizce değiştirilmez.

ForInvest fiyat serisinin proje politikası `CORPORATE_ACTION_ADJUSTED / EMBEDDED`:
ayrı nakit temettü ve sermaye çarpanı eklenmez. `adjusted_interval_return` yalnız
sağlayıcının düzeltilmiş fiyat değişimini verir; ayrı net/brüt veya gerçek lotla
alış/satış sonucu üretmez. Mevcut ham fiyatlı NET/GROSS portföy politikası korunur.

KONTR'nin 17 Haziran 2026 işlem durması yalnız bu paya uygulanır. Pozisyon varsa
son geçerli kapanışla değerlenir; fiyat satırı veya gerçekleşmiş işlem uydurulmaz.
Bir yeniden dengeleme kapalı paya ihtiyaç duyarsa seçilen şirketler korunarak
sepetin tamamı sonraki işlem yapılabilir seansa ertelenir. Erteleme ve değerleme
kaynağı çıktıdaki ilgili satırlara yazılır. Teyitsiz fiyat boşlukları engellenmeye
devam eder.

Raporun bilanço tarihi (`period_end`), satın alma gücü tarihi
(`measurement_date`), kaynak raporun dönemi (`source_filing_period_end`),
yayımlanma tarihi (`origin_published_at`) ve sağlayıcı yanıtının gözlem tarihi
(`observed_at`) birbirinden ayrıdır. `version_id` ve `value_origin` tutarın cari
sütundan mı, sonraki raporun karşılaştırmalı sütunundan mı geldiğini saklar.
`src/services/point_in_time.py` ortak bilinirlik kontrolünü rasyo motorunda ve
önceden yüklenmiş veri kesitlerinde uygular. Doğrulanmamış sağlayıcı sürümü,
eski bir KAP tarihi eklenerek gözlem tarihinden önceye taşınamaz. Son bilinen
sürüm yayımlanma/erişim zamanıyla seçilir; en büyük ölçüm tarihiyle seçilmez.
Gözlem tarihi bir erişim sınırıdır: eski bir kaynak sürümünün daha geç indirilmesi,
daha yeni yayımlanmış bir sürümün önüne geçmesini sağlamaz.

ALARK/DOHOL için kaynak dosyaları kilitli ayrı sürüm incelemesi:

```powershell
python -m scripts.compare_forinvest_balances versions --output outputs/new_version_review
```

Bu komut `config/financial_version_reviews.json` içindeki incelenmiş bilanço
kalemlerinden orijinal, sonraki KAP karşılaştırmalı ve gözlenen ForInvest
sürümlerini ayrı CSV'lere çıkarır. Yeni çıktılar `balance_versions.csv`,
`monthly_version_selection.csv` ve `knowledge_boundaries.csv` dosyalarıdır.
KAP'ta saklanmış eski rapor kendi kanıtlı yayımlanma tarihinde kullanılabilir;
ForInvest yanıtı ise en erken gözlem tarihinde kullanılabilir. Ölçüm bazı
kanıtlanmamışsa bilinmiyor olarak kalır; mevcut TTM/ortalama bakiye kontrolleri
devam eder. Bu ayrı inceleme eksik üst bilgili ForInvest verilerini ana stratejiye
veya SQL'e otomatik aktarmayı açmaz; mevcut BIST 30 girdileri korunur.

BIST 50'nin yeni şirket finansalları, `config/run_settings_bist50.toml` içindeki
isteğe bağlı `[financial_sources] kap_datasets` listesiyle ayrı KAP arşivinden
yüklenir. Varsayılan BIST 30 profilinde ek arşiv yoktur. Aynı kaynak sürümünün
birebir kopyası tekilleştirilir; çelişen sürüm ve arşiv özetleriyle uyuşmayan
dosyalar engellenir. MAVI'nin karşılaştırmalı sütunları mali takvimiyle okunur.

```powershell
python -m scripts.build_research_scores --run-settings config/run_settings_bist50.toml --audit-additional-companies --output outputs/yeni_bist50_inceleme
```

Bu komut mevcut rasyo ve skorlama motorunu kullanır; ayrıca
`monthly_metric_inputs.csv` ve `monthly_company_input_coverage.csv` üretir.
İlk dosya şirket/ay/rasyo/girdi bazında değer, kaynak, tarih ve eksik/engelli
durumunu; ikinci dosya şirket/ay özetini gösterir. Bankalarda uygulanmayan
rasyolar eksik veri sayılmaz. Ham fiyat, pay adedi veya temettü verisi eksikse
finansal tablolar bunların yerine geçirilmez; tamamlanmamış evren portföy
koşusuna otomatik yükseltilmez.

Tarihli pay sınıfı ve fiyatın temsil ettiği nominal birim için ayrı inceleme:

```powershell
python -m scripts.audit_market_data --run-settings config/run_settings_bist50.toml --forinvest-review data/forinvest_market_review_20261125 --financial-dataset data/bist50_financial_inputs_20261124/kap_dataset --class-scope
```

Komut yalnız arşivlenmiş KAP ve ForInvest yanıtlarını okur; ağ isteği veya veri
tabanına yazma yapmaz. KAP kaynakları, istek kapsamları ve inceleme kararları
aynı `capital_evidence.zip` içinde tutulur. Kesintisiz bildirim taraması,
gerçekleşme teyidi, pay sınıfı, tarihli hukuki nominal ve piyasa miktarı birlikte
doğrulanır. İlgili tarih aralığındaki şirket genel bilgi formu güncellemeleri de
çelişen pay sınıfı/nominal değer açısından okunur. Boş alanlar doldurulmaz.

`class_scope.csv` aylık ve dönem sonu uygunluğunu, `class_scope_report.json`
kaynakları ve tarihli onayları gösterir. Hukuki pay nominali, fiyatın temsil
ettiği nominal birimden ayrıdır: miktar hesabında yanlış birimin kullanılması
100 kat farka yol açabilir. Güncel ForInvest `Nominal` alanı geçmişe taşınmaz;
onay en erken gerekli son belgenin yayım zamanında başlar ve incelenen tarihte
biter. Bu çıktılar aktif pay adedi girdilerine veya stratejiye otomatik aktarılmaz;
pay miktarının doğrulanması fiyat/finansal veri eksiklerini tek başına kapatmaz.

### BIST 50 tam veri seti koşusu

`config/run_settings_bist50_full.toml`, 50 şirketin tamamını içeren DataStore
veri setini (`data/datastore_bist50_20261212`) ve BIST 50'ye özel inceleme
dosyalarını seçer. Bu veri seti KOZAA → TRMET kod değişikliği için ayrı
`config/datastore_ticker_history_bist50.toml` dosyasıyla içe aktarıldı; ortak
kod geçmişi dosyası ve BIST 30 sonuçları değişmez. Rasyo motoru değiştirilmez;
ek davranışlar yalnız araştırma sarmalayıcısında çalışır:

```powershell
python -m scripts.research.forinvest_bist50_valuations scores --ticker-history config/datastore_ticker_history_bist50.toml --fill-zero-debt-lines --run-settings config/run_settings_bist50_full.toml --audit-additional-companies --output outputs/yeni_bist50_skorlar
python -m scripts.run_portfolio --run-settings config/run_settings_bist50_full.toml --output outputs/yeni_bist50_portfoy
```

#### TSKB notu

TSKB, 12 ayın 12'sinde ilk beşe seçilir. Girdiler doğrudur: motorun F/K ve
PD/DD değerleri DataStore'un kendi değerleriyle her ay aynıdır. Sonuç yöntemden
gelir:

- TSKB bir kalkınma bankasıdır (`development_bank`), ancak ticari bankalarla
  aynı `bank` grubunda karşılaştırılır. Mevduat yerine uzun vadeli dış
  fonlamayla çalıştığı için ROA'sının yüksek olması doğaldır.
- Banka grubunda 7 şirket vardır; ROE/ROA karşılaştırmasında bazı aylarda
  yalnız 4 şirket bulunur. Küçük grupta birinci olmak yüzdelik skoru 100'e taşır.
- Bankalarda kullanılan 6 rasyonun ağırlığının yaklaşık %80'i ROE, ROA, F/K ve
  PD/DD'dedir; TSKB'nin en güçlü olduğu rasyolar bunlardır.

Duyarlılık denemesinde TSKB ayrı gruba alındı. Grupta tek kaldığı için skor
almadı; strateji ve diğer girdiler değişmedi:

| Koşu | Net getiri | Brüt getiri | En büyük düşüş |
|---|---|---|---|
| Mevcut strateji (TSKB dahil) | +0,9% | +1,3% | -23,6% |
| Duyarlılık (TSKB seçilmez) | +13,2% | +13,6% | -19,7% |
| XU100 fiyat endeksi | +4,8% | – | – |

TSKB dönem boyunca %27,7 değer kaybetti ve portföye yaklaşık -70 bin TL
etki etti. Farkın kalanı, yerine seçilen şirketlerin zamanlamasından gelir.
Strateji bu sonuca göre değiştirilmedi: sonucu gördükten sonra şirket çıkarmak
geriye dönük uydurma olur. Bu tablo, sonuçların tek bir şirkete ne kadar
duyarlı olduğunu göstermek içindir. Tüm sonuçlar araştırma amaçlıdır ve
yatırım tavsiyesi değildir.
