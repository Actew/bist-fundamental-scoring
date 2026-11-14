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
[Düzenleme ve birebir sonuç kontrolü](../docs/research/runtime_refactor_2026-11-12.md).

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
| `audit_dataset_coverage` | Şirket/dönem kalem kapsamı ve eksik girdi raporu |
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
[Uygulama, testler ve araştırma sınırları](../docs/portfolio_engine_2026-11-12.md).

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
[Kullanım ve gerçek karşılaştırma raporu](../docs/strategy_comparison_2026-11-12.md).

Bu komut artık birleşik MVP raporunu da üretir: çıktı klasöründeki
`report.html` dosyasını tarayıcıda açın. Strateji/ay/şirket seçimi; ilk beş,
rasyo ve dışlama ayrıntıları; net/brüt değer grafiği ve aylık getiriler aynı
yerdedir. Filtre seçicileri rapor görünümünü değiştirir; ağırlık/filtre TOML
dosyasını değiştirdikten sonra yeni çıktı klasörüyle tekrar çalıştırmak gerekir.
`report.json` tam hassasiyetli birleşik veriyi, `workflow.json` kaynak/çıktı
özetlerini ve tamamlanma durumunu taşır. Ham rasyo kesiti yeniden hesaplanmaz.
[Tek akışın kapsamı ve yerel arşiv gereksinimleri](../docs/research/mvp_workflow_2026-11-14.md).

Ana stratejiye dokunmadan ağırlık ve filtre değişikliği denemek için ayrı
eğitici varyant hazırdır:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --strategies config/strategy_variants/cashflow_screen_demo_v1.toml --output outputs/cashflow_trial_yeni
```

Bu seçenek varsayılan varyant listesini dosyada değiştirmez; yalnız bu çağrıda
ana strateji + verilen varyantı çalıştırır. Frontend'i kendin geliştirmek için
`examples/frontend_demo.html` dosyası, üretilen `report.json` üzerinden sonuç
tablosu ve aylık ilk beş için iki basit örnek içerir.
[Deneme sonucu, JSON alanları ve örnek kullanımı](../docs/research/strategy_trial_2026-11-14.md).

Tek bir varyantın üretilmiş seçimlerini ayrıca çalıştırırken `run_portfolio`
için `--scores <skor_klasörü> --strategy <aynı_klasör/strategy.toml>` birlikte
verilir. Seçimin ait olduğu tam strateji kopyası doğrulanır; ana dosya değiştirilmez.

## Uzman incelemeleri: research klasörü

Öncelikle şu üç ortak aracı kullanın:

| Ortak modül | Alt komutlar |
|---|---|
| `scripts.research.fx_tools` | `inspect-fx`, `inspect-cash`, `audit-fx`, `audit-cash` |
| `scripts.research.source_plans` | `plan-ttm`, `plan-balances`, `plan-october` |
| `scripts.research.borrowing_audits` | `audit-all`, `audit-klgyo` |

```powershell
.\.venv\Scripts\python.exe -m scripts.research.fx_tools --help
.\.venv\Scripts\python.exe -m scripts.research.source_plans --help
.\.venv\Scripts\python.exe -m scripts.research.borrowing_audits audit-all --help
```

Bu 9 işlevin eski yönlendirme dosyaları kullanıcı onayıyla kaldırıldı.
Eski komutlar yerine tablodaki ortak alt komutlar kullanılır. Ayrıntı ve eşleme:
[birleştirme raporu](../docs/arac_birlestirme_2026-11-12.md).

- `collect_*`, `archive_capital_support`: kaynak ve belge toplama.
- `inspect_*`, `review_*`, `plan_*`: kaynak inceleme, planlama ve sicil üretme.
- `audit_*`: belirli kaynaklar ve dönemler için ayrıntılı kontroller.
- `analyze_score_sensitivity`, `compare_balance_review`: sonuç karşılaştırması.
- `build_capital_timeline`, `reconcile_kap_capital_evidence`: sermaye tarihçesi.

Örnek:

```powershell
.\.venv\Scripts\python.exe -m scripts.research.collect_financial_notes --help
.\.venv\Scripts\python.exe -m scripts.research.compare_balance_review --help
```

Eski `scripts.collect_financial_notes` ve `scripts.compare_balance_review`
modül adları da çalışır. `scripts/__init__.py` araştırma klasörünü paket arama
yoluna ekler; kopya çalıştırma dosyaları oluşturulmaz. Mevcut iç importlar eski
adları kullanmayı sürdürür. Aynı işlem içinde eski ve yeni adlardan alınan sınıf
kimliklerini karşılaştıran yeni kod yazmayın; tek import adını tutarlı kullanın.

ASTOR veya ertelenmiş sermaye araştırmaları bu düzenleme nedeniyle yeniden
başlatılmaz. Bu araçlar kanıt geçmişini yeniden üretebilmek için korunmuştur.
