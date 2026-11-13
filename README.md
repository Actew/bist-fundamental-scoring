# BIST Scoring

KAP finansal tabloları ve DataStore verileriyle rasyo, sektör karşılaştırması ve
aylık hisse seçimi, ayrı net/brüt portföy simülasyonu ve strateji karşılaştırması
üreten yerel Python projesi. Finansal kalite stratejisi ile araştırma stratejisi
ayrı tutulur. Sonuçların araştırma/doğrulama statüsü korunur.
[Güncel durum](docs/mvp_delivery_plan.md) ·
[Çalıştırma düzeni ve sonuç kontrolü](docs/research/runtime_refactor_2026-11-12.md).

## Dosyaları nerede bulurum?

| Klasör | İçerik |
|---|---|
| `src/` | Veri okuyucuları, finansal motorlar, iş akışları ve ortak araçlar |
| `scripts/` | Rutin aktarım, hesaplama ve kapsam kontrolü komutları |
| `scripts/research/` | Kaynak toplama, özel şirket incelemeleri ve ayrıntılı denetimler |
| `config/` | Çalışma ayarları, formüller, sektörler, stratejiler ve kaynak sicilleri |
| `tests/` | Otomatik testler |
| `migrations/` | Veritabanı şema geçmişi |
| `docs/` | Kullanım, yöntem ve güncel çalışma/öğrenme planları |
| `docs/research/` | Tarihli inceleme raporları ve araştırma geçmişi |
| `outputs/` | Yerel veri ve sonuç arşivi; Git'e dahil değil |

[Komut rehberi](scripts/README.md) · [Belge rehberi](docs/README.md) ·
[Dosya düzenleme ve silme adayları](docs/dosya_duzeni_2026-11-12.md)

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

Veritabanı aktarım/hesaplama komutlarının bağlantısı `.env.example` üzerinden
hazırlanır; parolaları paylaşmayın. `main.py` mevcut veritabanı bağlantı kontrolü
olarak yerinde kaldı. Günlük çalıştırma için yukarıdaki komutları kullanın.

Birleştirilen 9 aracın eski komutları kullanıcı onayıyla kaldırıldı; bunların
yerine `fx_tools`, `source_plans` ve `borrowing_audits` alt komutları kullanılır.
[Eski/yeni komut eşlemesi](docs/arac_birlestirme_2026-11-12.md) rehberdedir.
Diğer taşınmış araçların eski `python -m scripts.<ad>` modül adları desteklenir.
Python dosyalarını doğrudan dosya yoluyla başlatmak yerine `-m` biçimini kullanın.
