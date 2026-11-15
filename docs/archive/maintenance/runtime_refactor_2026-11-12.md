# İlk düzenleme paketi: ortak araçlar, iş akışları ve çalışma ayarları

**12 Kasım 2026 — Tamamlandı; finansal sonuçlar korunuyor.**

Rasyo formülleri, ağırlıklar, filtreler, sektör kuralları ve portföy/temettü
hesaplama algoritması değiştirilmedi. Düzenleme, hesapların nasıl başlatıldığı
ve ortak dosya işlemleriyle ilgilidir. Hiçbir dosya silinmedi.

## Yapılanlar ve gerekçeleri

| Parça | Yeni sorumluluk | Neden? |
|---|---|---|
| `src/file_io.py` | CSV okuma/yazma ve SHA-256 dosya özeti | Tekrarlanan araçları ortaklaştırmak; hassasiyet ve dosya biçimini korumak |
| `src/market_sessions.py` | İncelenmiş seanslar, olay kodları, fiyat kontrolleri ve aynı 13 kesit | Takvimi komut dosyasından bağımsızlaştırmak |
| `src/run_settings.py` | Çalışma profili ve seçenek önceliği | Dağınık çalışma yollarını ve varsayılanları tek yerden yönetmek |
| `src/services/portfolio_runs.py` | Kaynak doğrulama, mevcut net/brüt motoru çalıştırma ve çıktı | Komut dosyasının hesaplama iş akışını uygulamaya taşımak |
| `src/services/strategy_experiments.py` | Yeniden puanlama ve karşılaştırma iş akışı | Karşılaştırmanın başka bir komut dosyasını çağırmasını kaldırmak |
| `src/services/market_audit.py` | Mevcut piyasa denetimleri | Denetimi komut satırından bağımsız kullanabilmek |

`scripts/run_portfolio.py`, `compare_strategies.py` ve `audit_market_data.py`
seçenekleri okuyup servise istek ileten küçük girişler olarak kaldı. Mevcut
komut adları ve kullanılan yardımcı importları korundu. Servisler komut
paketini veya `argparse` nesnelerini yüklemiyor; açık alanlı veri sınıfları
kullanıyor. İki skor üretim komutu da ortak CSV/hash yardımcılarına bağlandı.

## Tek çalışma profili

Ana dosya: **`config/run_settings.toml`**.

- `period`: mevcut 23.10.2025–23.10.2026 dönemi.
- `paths`: veri/skor klasörleri, strateji, sermaye takvimi, kaynak sicilleri,
  kanıt kökü ve denetim yolları.
- `portfolio`: başlangıç para, komisyon, kayma ve lot varsayılanları.
- `comparison`: mevcut iki örnek varyantın dosyaları.

Rasyo ağırlıkları mevcut strateji dosyalarında, temettü sözleşmesi mevcut
`portfolio_policy.toml` içinde kalır. Öncelik **açık komut seçeneği → profil**
şeklindedir. Açık sıfır komisyon bir geçersiz kılmadır; varsayılan ücrete dönmez.
Göreli profil yolları terminale/profil klasörüne değil proje köküne bağlanır.

Profil okumak veri indirme veya veritabanı bağlantısı başlatmaz. Yanlış alan,
boş yol, geçersiz maliyet ve ters/inceleme dışı dönem reddedilir. Profil dönemi
veri manifestiyle eşleşmelidir. Tarihi değiştirmek yeni veri veya takvim onayı
üretmez; kaynak hash'i ve eksik veri kapıları korunur. Sabit 13 kesit mevcut
kayıtlı strateji/veri evreninin kuralıdır.

## Çalıştırma

Proje kökünde, her seferinde yeni çıktı klasörüyle:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --output outputs/portfolio_new
.\.venv\Scripts\python.exe -m scripts.compare_strategies --output outputs/comparison_new
.\.venv\Scripts\python.exe -m scripts.audit_market_data --portfolio-readiness --output outputs/audit_new
```

Ana profili başka bir TOML dosyasına kopyalayıp düzenleyerek seçebilirsiniz:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_portfolio --run-settings config/my_run.toml --output outputs/my_run
```

Tek seferlik maliyet değişikliği de aynı şekilde çalışır:

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --commission-bps 10 --slippage-bps 5 --output outputs/comparison_cost_new
```

Üç aktif komutta `--help` kaynak arşivi, veritabanı ayarı veya geçerli profil
dosyası istemez. Gerçek çalışma için yerel veri ve kanıt arşivi gereklidir;
arşiv hâlâ Git dışındadır. `main.py` bağlantı kontrolü olarak yerinde kaldı.

## Sonuçların korunması

Düzenleme öncesi 219 korunacak dosyanın hash'i ve takip edilen 239 dosyanın
listesi kaydedildi. Korunanlar eski sonuçlar, veri aktarımı/manifesti, sermaye
takvimi, mevcut yapılandırmalar ve finansal hesaplama kodlarıdır. Kaynak
paketleri de resmî manifest hash'leriyle yeniden denetlendi.

| Kontrol | Sonuç |
|---|---:|
| Üç-strateji karşılaştırması CSV'leri | 60/60 byte düzeyinde aynı |
| Komisyon/kayma portföy CSV'leri | 16/16 byte düzeyinde aynı |
| Piyasa denetimi CSV'leri | 11/11 byte düzeyinde aynı |
| Finansal JSON özetleri | 16/16 aynı |
| Korunacak dosyalar | 219/219 aynı hash |
| Önceden takip edilen dosyalar | 239/239 yerinde |
| Silinen dosya | 0 |

Yeni koşunun kaynak kayıtları (`input_sha256`) yeni kod/ayar yollarını tanımlar;
eski manifestler değiştirilmedi. Piyasa denetimi bu görevde dosya/kaynak
üzerinden yapıldı; önceki isteğe bağlı PostgreSQL karşılaştırma alanı finansal
JSON eşleşmesinden ayrıldı. PostgreSQL'e yazılmadı.

| Strateji | Net getiri | Brüt getiri | Durum |
|---|---:|---:|---|
| Mevcut | %6,2582 | %6,8279 | Aynı |
| Sıkı filtreli örnek | %11,7714 | %12,3694 | Aynı |
| Kalite ağırlıklı örnek | — | — | Aynı GUBRF 14.10.2026 temettü eksikliğinde engellendi |

Araştırma/doğrulama etiketleri, kaynak eksikleri ve son sinyalin beklemesi
önceki kurallarıyla kaldı. Sonuçları iyileştiren bir strateji ayarı yapılmadı.

## Testler ve kayıtlar

**474 test ve 185 alt test geçti. Bu paket için 23 test eklendi.** CSV
hassasiyeti/biçimi, eski importlar, profil önceliği, açık sıfır maliyet, proje
kökü, geçersiz ayarlar/dönem ve veritabanısız yardım kontrol edildi. Servislerin
komut paketini yüklemediği ayrıca doğrulandı.

İnceleme kayıtları `outputs/refactor_review_20261112/` altındadır:

- `before.json`: önceki koruma kaydı.
- `parity_receipt.json`: 87 CSV ve 16 finansal JSON eşleşmesi, dosya koruması.
- `comparison_final/`: üç stratejinin yeniden çalıştırılan altı senaryosu.
- `cost_portfolio/`: farklı profil dosyasıyla aynı komisyon/kayma koşusu.
- `audit/`: 7.560 fiyat kaydı ve 28 kaynak paketi denetimi.

Paket aktif portföy/strateji/piyasa denetimi hattını kapsar. Kaynak toplama
araçlarının tamamı yeniden tasarlanmadı; veritabanı başlatma, bağımlılık
kilitleme ve otomatik GitHub kontrolü ayrı iyileştirme işleridir.

Dosya silmek gerekmediği için silme onayı istenmedi. Eski dosyalar ve çıktı
klasörleri korundu. Değişiklikler henüz GitHub'a gönderilmedi.
