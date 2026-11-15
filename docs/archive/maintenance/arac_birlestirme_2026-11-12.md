# Araştırma araçlarının birleştirilmesi

12 Kasım 2026. Bu çalışma kod tekrarını azaltır. İlk birleştirmeden sonra
kullanıcının açık onayıyla 9 eski yönlendirme dosyası kaldırıldı. Gerçek finansal
arşiv veya skor sonuçları yeniden yazılmadı. İndirme ve canlı veritabanı işlemi
yapılmadı. Önceki klasör düzenlemesi korunmuştur.

## Ne birleştirildi?

9 ayrı uygulama 3 ortak araçta toplandı. Döviz/nakit akışı denetimlerinin
CSV okuma/yazma kodu, planların katalog/rapor yüklemesi ve plan/borç denetimlerinin
CSV yazma blokları ortaklaştırıldı. Aynı modüldeki tekrarlanan importlar kaldırıldı.
Şirkete ve kaynağa özel hesaplama/doğrulama şartları ayrı işlevlerde korunur.

| Eski dosya (`scripts/research/` altında) | Yeni ortak araç ve alt komut |
|---|---|
| `inspect_fx_ttm_sources.py` | `fx_tools inspect-fx` |
| `inspect_cash_flow_fx.py` | `fx_tools inspect-cash` |
| `audit_fx_ttm_review.py` | `fx_tools audit-fx` |
| `audit_cash_fx_review.py` | `fx_tools audit-cash` |
| `plan_ttm_sources.py` | `source_plans plan-ttm` |
| `plan_average_balance_sources.py` | `source_plans plan-balances` |
| `plan_october_2025_sources.py` | `source_plans plan-october` |
| `audit_borrowing_notes.py` | `borrowing_audits audit-all` |
| `audit_klgyo_borrowings.py` | `borrowing_audits audit-klgyo` |

Çalıştırma örneği: `python -m scripts.research.source_plans plan-balances`.
Bu bir çalıştırma örneğidir; düzenleme sırasında gerçek kaynak planı üretilmedi.
Varsayılan veri/çıktı klasörleri ve tarihli raporların anlamı önceki araçlarla aynıdır.

`borrowing_audits audit-all` önceki `--dataset` ve `--output` seçeneklerini
destekler. Yardım ekranı iş başlatmaz. Diğer alt komutlarda bilinmeyen seçenekler
iş başlamadan reddedilir. Yardımcı CSV ve komut yönlendirme kodu mevcut
`scripts/research/__init__.py` içinde paylaşılır.

## Onaylanan kaldırma ve dosya sayısı

Tablodaki 9 eski dosya birleştirmeden sonra beşer satırlık yönlendirmeydi.
Kullanıcı onayının ardından yalnız bu 9 dosya kaldırıldı. Yeni ortak araçlar
ve 9 işlemin uygulamaları korunmuştur. Eski komut adları artık kullanılmaz.

**Kaldırılanlar: tablodaki 9 yönlendirme dosyası.** Araç dosyalarında 9 eski
uygulama yerine 3 ortak araç, yani net 6 dosya azalma sağlandı. Bir ortak test
dosyası ve bu rapor ayrıca eklenmiştir;
tüm depo sayısında net azalma araç sayısından farklıdır.

Eski `scripts.<eski_ad>` / `scripts.research.<eski_ad>` komutları yerine yeni
ortak komutlar kullanılmalıdır. Kullanım belgeleri ve öğrenme takibindeki
bağlantılar güncellendi. Testlerde kalan eski adlar geçmiş eşdeğerlik
senaryolarının etiketleri veya kaldırılan adların artık yüklenmediğinin
kontrolüdür; kaldırılmış dosyalardan canlı import yapılmaz. Günlük kullanılan
12 rutin komut ve diğer araştırma araçları korunur.

Diğer araştırma araçları yalnız adları benziyor diye birleştirilmedi. Kaynak
indiren araçların bekleme/kanıt kuralları, sicil üreten araçların kaynak
doğrulamaları ve farklı denetimlerin kabul koşulları farklıdır. Uygulama
çekirdeğinden güvenle silinebileceği kanıtlanan yeni bir dosya bulunmadı.

Önbellekleri silme için önceki soru da henüz onaylanmadı; onlar da silinmedi.

## Doğrulama

- Önceki 9 uygulamanın tam metni yerel
  `outputs/consolidation_backup_20261112/` altında korunur.
- Her eski uygulama ve yeni karşılığı, ayrı geçici klasörlerde aynı bağımsız
  deneme verileriyle çalıştırıldı. 9 işlevin tamamında üretilen dosyaların
  baytları ve standart çıktıları birebir eşleşti. Gerçek kaynak arşivi kullanılmadı.
- Eşdeğerlik kaydı: `outputs/consolidation_equivalence_20261112/verification.json`.
- Denemeler; geçmiş kaynak seçimi, kalan doğrulanmamış değerlerin boş kalması,
  amortisman/nakit akışı iyileşmeleri ve KLGYO'nun 14 sonuçluk borç kapsamını içerir.
- Kalıcı testlerde gelecekteki bilgi, doğrulanmamış sayısal değer ve sıfır
  olmayan nakit köprüsü reddi ayrıca kontrol edilir. Bunlar üretim kaynağının
  bağımsız muhasebe doğrulamasının yerine geçmez.

**Tam test sonucu: 311 test ve 179 alt test geçti.** Önceki aşamada geçen 292
teste ortak araçların 19 kontrolü eklendi. Uygulama çekirdeği, ayarlar,
migrationlar ve önceki test dosyalarının korunduğu içerik özetleriyle kontrol edildi.

Bu sonuç birleştirme aşamasına aittir.

### Onaylı kaldırma sonrası son kontrol

**324 test ve 179 alt test geçti.** Eklenen 13 kontrol; kaldırılan 9 adın
artık dosya/import olarak bulunmamasını ve ortak araçların dört ayrı yeni
Python sürecinde yardım ekranıyla hatasız açılmasını denetler. Önceki
araştırma işlevleri, finansal kontroller ve rutin komut testleri de geçti.

- Onaylanan 9 dosyanın tamamı yok; 3 ortak araç mevcut.
- `src/`, komutlar ve testlerde kaldırılan dosyalardan canlı import kalmadı.
- Kullanım, tarihli rapor ve öğrenme bağlantıları güncellendi; yerel Markdown
  bağlantılarında kırık hedef yok.
- 128 korunmuş kaynak/ayar/migration/mevcut test dosyasının içerik özetleri aynı.
- Python komut dosyaları toplamı paket başlatıcıları dahil 44 oldu.
- Kaldırma ve bağlantı kontrolü kaydı:
  `outputs/retired_tool_docs_backup_20261112/verification.json`.

Çalıştırılabilir finansal işlevler ortak araçlarda korundu. Testler ve giriş
kontrolleri bu düzenlemeyle yeni hata göstermedi; canlı veri indirme veya
PostgreSQL'e yazma işlemi bu doğrulamanın parçası değildir.
