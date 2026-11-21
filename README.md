# BIST Scoring

KAP finansal tabloları ve DataStore verileriyle rasyo, sektör karşılaştırması ve
aylık hisse seçimi, ayrı net/brüt portföy simülasyonu ve strateji karşılaştırması
üreten yerel Python projesi. Finansal kalite stratejisi ile araştırma stratejisi
ayrı tutulur. Sonuçların araştırma/doğrulama statüsü korunur.
[Güncel durum](docs/mvp_delivery_plan.md) ·
[Günlük komut rehberi](scripts/README.md).

[Kurulum ve temiz ortam doğrulaması](docs/installation.md): ayrı Python
ortamında 514 test ve 185 alt test geçti; sekiz senaryo ve önceki 79 CSV aynı
sonucu verdi. Yerel veri arşivi koddan ayrı bir çalışma profiliyle kullanılabilir.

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
| `docs/learning/` | Öğrenme ve kod sahipliği takibi |
| `docs/research/` | Bekleyen araştırma notları |
| `docs/archive/` | Eski sonuç raporları ve düzenleme geçmişi |
| `outputs/` | Yerel veri ve sonuç arşivi; Git'e dahil değil |

[Komut rehberi](scripts/README.md) · [Belge rehberi](docs/README.md)

Şirket havuzu `config/company_registry.toml` içinde tutulur; varsayılan BIST 30
üyeliği ayrı ve açıktır. Yeni şirketlerin tarihli sınıflandırmaları tek ortak
`config/company_sector_extensions.csv` dosyasına eklenir. Şirket eklemek mevcut
backtest evrenini büyütmez. [Kayıt ve profil kontrolü rehberi](docs/company_registry.md).

## Temel kullanım

Komutları proje kökünden, `.venv` içindeki Python ile çalıştırın:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_new
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/comparison_new
.\.venv\Scripts\python.exe -m pytest -q
```

Bu iki dosya tabanlı komut mevcut yerel veri/kanıt arşivini gerektirir;
GitHub kodunu indirmek arşivi de indirmez. Veri yolları, dönem ve varsayılan
maliyetler [config/run_settings.toml](config/run_settings.toml) içindedir.
Başka profil `--run-settings dosya.toml` ile seçilir; açık komut seçenekleri
profil değerlerinin önüne geçer. Çıktı için yeni bir klasör seçin.

**Tek MVP akışı:** `compare_strategies` aynı çalıştırmada kayıtlı rasyo kesitini
okur, mevcut skor/ilk beş ve net/brüt portföy motorlarını çalıştırır; çıktı
klasörüne **`report.html`** üretir. Bu dosyayı tarayıcıda açarak strateji,
bilgi kesiti ve şirket seçebilir; rasyo ayrıntıları, portföy grafiği, aylık
getiri ve veri uyarılarına tek yerden ulaşabilirsiniz. `report.json` birleşik
veriyi, `workflow.json` aşamaları ve dosya özetlerini saklar. İnternet veya
veritabanı gerekmez; gerekli yerel kaynak arşivi bulunmalıdır.
[Kullanım, yerel girdiler ve sonuçların korunması](docs/archive/reports/mvp_workflow_2026-11-14.md).

Veritabanı aktarım/hesaplama komutlarının bağlantısı `.env.example` üzerinden
hazırlanır; parolaları paylaşmayın. `main.py` mevcut veritabanı bağlantı kontrolü
olarak yerinde kaldı. Günlük çalıştırma için yukarıdaki komutları kullanın.

Birleştirilen 9 aracın eski komutları kullanıcı onayıyla kaldırıldı; bunların
yerine `fx_tools`, `source_plans` ve `borrowing_audits` alt komutları kullanılır.
[Eski/yeni komut eşlemesi](docs/archive/maintenance/arac_birlestirme_2026-11-12.md) rehberdedir.
Diğer taşınmış araçların eski `python -m scripts.<ad>` modül adları desteklenir.
Python dosyalarını doğrudan dosya yoluyla başlatmak yerine `-m` biçimini kullanın.

Skor araştırmaları da tek araçta toplandı: `scripts.research.analyze_score_sensitivity`
altında `analyze`, `audit`, `materiality` ve `compare-balances` işlemleri bulunur.
Üç eski yönlendirme dosyası kullanıcı onayıyla kaldırıldı; bu işlemler ortak
alt komutlarla çalıştırılır. Araştırma komutları günlük rapor için gerekli
değildir ve otomatik başlatılmaz.

KAP belge toplamanın dokuz işlemi de üç uygulamada toplandı:
`build_bist30_kap_dataset` (`universe`, `peers`), `collect_financial_notes`
(`notes`, `ttm`, `fx-cash`, `peer-reviews`) ve `collect_kap_capital_evidence`
(`notices`, `scope`, `support`). [Ortak komutlar](scripts/README.md#kap-toplama-üç-ortak-araç)
rehberdedir. Altı eski giriş dosyası kullanıcı onayıyla kaldırıldı.

Sermaye/pay incelemeleri de `scripts.research.build_capital_timeline` altında
`reconcile`, `discrepancies`, `audit-scope` ve `timeline` alt komutlarında
birleşti. [Sermaye inceleme komutları](scripts/README.md#sermaye-inceleme-tek-ortak-araç)
rehberdedir; üç eski yönlendirme dosyası kullanıcı onayıyla kaldırıldı.

Veri kapsamı ve rasyo girdisi denetimleri `scripts.audit_dataset_coverage`
altında `coverage` ve `inputs` işlemlerinde birleşti. `inputs --with-market-data`
mevcut piyasa adaylarını isteğe bağlı ekler. [Denetim komutları](scripts/README.md#veri-kapsamı-ve-rasyo-girdileri-tek-araç)
rehberdedir; eski girdi denetimi dosyası kullanıcı onayıyla kaldırıldı.
