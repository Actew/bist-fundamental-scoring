# Kurulum

## İlk kurulum

Bu kontrol Windows üzerinde Python **3.14.3** ile yapıldı. Proje kökünde,
henüz sanal ortam oluşturulmamış yeni bir kaynak kopyası için:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --validate-only --as-of 2026-10-23
```

Son komut kimlik/evren/profil kurallarını kontrol eder; finansal veri
indirmez veya veritabanına yazmaz. Önceden kullanılan sanal ortamın üzerine
kurulum yapılması bu temiz kurulum örneğinin parçası değildir.

Bağımlılıkların sürüm aralıkları `requirements.txt` içindedir.
Kurulumdan sonra `pip check` ile paket uyumunu kontrol edin.

## Git dışında gereken yerel veriler

GitHub kodu aşağıdaki arşivleri içermez. Mevcut rapor akışı kayıtlı rasyo
kesitini kullanır; sıfırdan KAP indirme veya finansal rasyo hesaplama değildir.

| Yerel kaynak | İçerik |
|---|---|
| `outputs/research_month_end_scores_20261121/` | Güncel 12 ay sonu ham rasyo/bağlam/kontrol CSV'leri ve ana stratejinin referans skor/seçimleri |
| `outputs/research_balanced_scores_20261108/` | Eski `day_23` profiliyle yeniden üretim için korunan 13 kesit; varsayılan akış kullanmaz |
| `data/datastore_identity_complete_20261108/` | Veri manifesti ve günlük fiyat CSV'si |
| `data/kap_capital_evidence/capital_timeline.csv` | İncelenmiş sermaye olayları |
| `data/price_basis_review_20261112/` | Fiyat düzeltme türünün resmî kanıtları |
| `data/dividend_review_20261112/` | Önceki yedi temettünün KAP HTML kaynakları |
| `data/gubrf_dividend_review_20261113/` | GUBRF kesinleşmiş takvimi ve KAP kaynakları |
| `data/datastore_ticker_evidence/duyuru-41008-TR.pdf` | TRALT/KOZAL tarihli kod eşleştirmesinin resmî kanıtı |

Kaynak sicillerindeki göreli dosya yolları ve SHA-256 değerleriyle arşiv
uyuşmalıdır. Eksik kanıt, yanlış dosya veya farklı sürüm sessizce kabul edilmez.
Orijinal KAP mali tablo arşivi, veri aktarımı/ham rasyo üretimi gibi diğer
komutlar için ayrıca gerekir.

## Arşiv farklı klasördeyse

`config/run_settings.toml` dosyasını ayrı bir profile kopyalayın. Veri
konumları için `paths.dataset`, `paths.scores`, `paths.capital_timeline` ve
`paths.evidence_root` değerlerini gerçek arşiv yollarına göre düzenleyin.

`evidence_root`, `data/` klasörünün bulunduğu arşiv köküdür. Eski sicillerdeki
`outputs/...` yolları `config/data_sources.toml` üzerinden bu kökteki `data/...`
yollarına çözülür. Temettü, fiyat türü ve kod eşleştirmesi aynı kökü kullanır. Mutlak Windows yollarını TOML içinde `C:/Arsiv/...` biçiminde
yazabilirsiniz. Profilin bütün zorunlu alanlarını koruyun. Kod/ayar dosyaları
aynı kaynak kopyasında kalabilir; veri arşivini her kopyaya çoğaltmak gerekmez.

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --run-settings config/run_local.toml --output outputs/ilk_rapor
```

Çıktı klasörü yeni olmalıdır. Ana strateji ve varsayılan iki varyant çalışır;
net/brüt sonuçlar, `report.html`, `report.json` ve `workflow.json` üretilir.
Dosya tabanlı bu komut için `.env`, `DATABASE_URL` veya çalışan PostgreSQL
gerekmez. Yeni raporu normal tarayıcıda açabilirsiniz; frontend geliştirmesi
kullanıcıya bırakılmıştır.

## Testleri gerçek veritabanından bağımsız çalıştırma

Tam test paketi için çalışan PostgreSQL veya `DATABASE_URL` gerekmez.
Testler kendi geçici veritabanlarını kullanır:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

PostgreSQL kurulumu, migration ve gerçek veritabanı aktarımı bu kontrolün
kapsamında değildir. O işlemler `.env.example` ve ilgili aktarım komutlarıyla
ayrıca hazırlanır.

Kaynak arşivleri ve doğrulama kayıtları `data/`, çalışma sonuçları `outputs/` altındadır.
Eski kaynak kayıtlarındaki yollar `config/data_sources.toml` üzerinden çözülür;
belge içerikleri ve doğrulama özetleri değiştirilmez.
