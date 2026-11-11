# BIST Scoring

KAP finansal tabloları ve DataStore verileriyle rasyo, sektör karşılaştırması ve
aylık hisse seçimi üreten yerel Python projesi. Finansal kalite stratejisi ile
araştırma stratejisi ayrı tutulur. Getiri/işlem motorunun tamamlanma durumu için
[güncel MVP planını](docs/mvp_ve_ogrenme_yol_haritasi.md) okuyun.

## Dosyaları nerede bulurum?

| Klasör | İçerik |
|---|---|
| `src/` | Uygulama: veri okuyucuları, normalizasyon, veritabanı, rasyolar ve skorlar |
| `scripts/` | Rutin aktarım, hesaplama ve kapsam kontrolü komutları |
| `scripts/research/` | Kaynak toplama, özel şirket incelemeleri ve ayrıntılı denetimler |
| `config/` | Formüller, sektörler, stratejiler ve kaynak doğrulama sicilleri |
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
.\.venv\Scripts\python.exe -m scripts.calculate_database_ratios --help
.\.venv\Scripts\python.exe -m scripts.build_research_scores --help
.\.venv\Scripts\python.exe -m pytest -q
```

Aktarım ve hesaplama komutları mevcut yerel kaynaklar ve uygun veritabanı
ayarları gerektirir. Bağlantı ayarı `.env.example` üzerinden hazırlanır;
parolaları paylaşmayın. `main.py` şu anda yalnız veritabanı bağlantısını kontrol
eder; bütün uygulamayı çalıştıran giriş olarak değerlendirilmemelidir.

Birleştirilen 9 aracın eski komutları kullanıcı onayıyla kaldırıldı; bunların
yerine `fx_tools`, `source_plans` ve `borrowing_audits` alt komutları kullanılır.
[Eski/yeni komut eşlemesi](docs/arac_birlestirme_2026-11-12.md) rehberdedir.
Diğer taşınmış araçların eski `python -m scripts.<ad>` modül adları desteklenir.
Python dosyalarını doğrudan dosya yoluyla başlatmak yerine `-m` biçimini kullanın.
