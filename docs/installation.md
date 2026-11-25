# Kurulum, yerel veri arşivi ve temiz ortam kontrolü

15 Kasım 2026

Projenin dosya tabanlı rapor akışı ayrı kaynak kopyası ve yeni Python ortamında
doğrulandı. Mevcut `.venv` ve `.env` kullanılmadı; gerçek PostgreSQL'e
bağlanılmadı. Yerel veri/kanıt arşivi kopyalanmadan, ayrı çalışma profilindeki
yollarla okundu. Finansal hesaplar ve stratejiler korundu.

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

Kurulum dosyasındaki sürüm aralıkları değiştirilmedi. Bu denemede pandas
**2.3.3**, SQLAlchemy **2.1.8**, alembic **1.20.1**, psycopg **3.3.9** ve
pytest **9.2.0** kuruldu; doğrudan gereksinimlerin hepsi doğrulandı ve
`pip check` geçti. Önceden çalışan ortamda pandas 3.1.0 bulunuyordu;
`requirements.txt` ise `>=2.3,<3` istiyor. Eski ortam değiştirilmedi.
Bu kurulumda bildirilen aralıkla da aynı finansal sonuçların çıktığı gösterildi.

## Git dışında gereken yerel veriler

GitHub kodu aşağıdaki arşivleri içermez. Mevcut rapor akışı kayıtlı rasyo
kesitini kullanır; sıfırdan KAP indirme veya finansal rasyo hesaplama değildir.

| Yerel kaynak | İçerik |
|---|---|
| `outputs/research_month_end_scores_20261121/` | Güncel 12 ay sonu ham rasyo/bağlam/kontrol CSV'leri ve ana stratejinin referans skor/seçimleri |
| `outputs/research_balanced_scores_20261108/` | Eski `day_23` profiliyle yeniden üretim için korunan 13 kesit; varsayılan akış kullanmaz |
| `outputs/datastore_identity_complete_20261108/` | Veri manifesti ve günlük fiyat CSV'si |
| `outputs/kap_capital_evidence/capital_timeline.csv` | İncelenmiş sermaye olayları |
| `outputs/price_basis_review_20261112/` | Fiyat düzeltme türünün resmî kanıtları |
| `outputs/dividend_review_20261112/` | Önceki yedi temettünün KAP HTML kaynakları |
| `outputs/gubrf_dividend_review_20261113/` | GUBRF kesinleşmiş takvimi |
| `outputs/datastore_ticker_evidence/duyuru-41008-TR.pdf` | TRALT/KOZAL tarihli kod eşleştirmesinin resmî kanıtı |

Kaynak sicillerindeki göreli dosya yolları ve SHA-256 değerleriyle arşiv
uyuşmalıdır. Eksik kanıt, yanlış dosya veya farklı sürüm sessizce kabul edilmez.
Orijinal KAP mali tablo arşivi, veri aktarımı/ham rasyo üretimi gibi diğer
komutlar için ayrıca gerekir.

## Arşiv farklı klasördeyse

`config/run_settings.toml` dosyasını ayrı bir profile kopyalayın. Veri
konumları için `paths.dataset`, `paths.scores`, `paths.capital_timeline` ve
`paths.evidence_root` değerlerini gerçek arşiv yollarına göre düzenleyin.

`evidence_root`, kaynak sicillerindeki `outputs/...` yollarının başladığı
kök klasördür. Temettü, fiyat türü ve kod eşleştirmesi kanıtları aynı arşiv
köküyle çözülür. Mutlak Windows yollarını TOML içinde `C:/Arsiv/...` biçiminde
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

Tam paket veritabanı modüllerini de sınadığı için bir yapılandırma adresi
ister. Testlerin gerçek bir PostgreSQL adresi kullanmasına gerek yoktur.
Aşağıdaki blok yalnız o süreçte bellek içi SQLite kullanır ve terminaldeki
önceki ortam değişkenlerini sonunda geri yükler:

```powershell
$previousTestDatabase = $env:DATABASE_URL
$previousDotenvSetting = $env:PYTHON_DOTENV_DISABLED
try {
    $env:PYTHON_DOTENV_DISABLED = "1"
    $env:DATABASE_URL = "sqlite+pysqlite:///:memory:"
    .\.venv\Scripts\python.exe -m pytest -q
} finally {
    $env:DATABASE_URL = $previousTestDatabase
    $env:PYTHON_DOTENV_DISABLED = $previousDotenvSetting
}
```

PostgreSQL kurulumu, migration ve gerçek veritabanı aktarımı bu kontrolün
kapsamında değildir. O işlemler `.env.example` ve ilgili aktarım komutlarıyla
ayrıca hazırlanır. Bu görevde gerçek veritabanına yazılmadı.

## Ayrı kurulumda bulunan ve giderilen hata

İlk çalıştırmada temettüdeki TRALT/KOZAL kod eşleştirmesi, kanıt PDF'sini
ayarlanan arşiv kökü yerine kod klasöründe aradı. Kod eşleştirme yükleyicisine
isteğe bağlı `archive_root` eklendi; temettü yükleyicisi aynı kökü aktarır.
Varsayılan proje içi arşiv davranışı korunur.

Kod eşleştirme politikası ve kullanılan kanıt dosyası portföy manifestinin
kaynak özetlerine de dahil edildi. Eksik/değişmiş kanıt yine reddedilir;
yanlış yoldan başka kanıta sessizce geri dönülmez. Kuralların, tutarların,
alış/satış tarihlerinin veya strateji seçimlerinin değiştirilmesi gerekmedi.
Eksik/değişmiş kanıt ve ayrı arşiv kökü için dört regresyon kontrolü eklendi.

## Doğrulama sonucu

| Kontrol | Sonuç |
|---|---:|
| Ayrı kaynak kopyası | 260 takip edilen dosyadan başlatıldı; düzeltmeler eşlendi |
| Temiz Python ortamında tam paket | **514 test + 185 alt test geçti**, 44,15 saniye |
| Eski ortamda ilgili kontroller | **51 test geçti** |
| Paket bağımlılıkları | `pip check` başarılı; 11 doğrudan gereksinim uyumlu |
| Dört strateji × net/brüt | **8/8 tamamlandı; 252'şer seans** |
| Önceki finansal CSV'lerle karşılaştırma | **79/79 birebir aynı**; 76 strateji CSV'si + 3 ortak tablo |
| Birleşik HTML ve JSON raporu | Önceki dosyalarla **birebir aynı** |
| Bağımsız günlük ekonomik hesap | **8/8 senaryo eşleşti** |

Çalışma başlatıldığında kaynak sürümü `17f97b1` idi; rapor edilen arşiv yolu
düzeltmesi bu sürüm üzerine uygulandı. Temiz ortam için kullanıcı site
paketleri kapalı, `.env` yüklemesi devre dışıydı. Aynı makinedeki ayrı
Windows/Python kurulumudur; farklı işletim sistemi veya yeni bilgisayar
testi olarak sunulmuyor.

Kurulum/test günlükleri, paket sürümleri, indirilen paket bilgileri, önceki
başarısız deneme ve kabul kayıtları `outputs/clean_install_review_20261115/`
altında korundu. Nihai çalışma:
`outputs/clean_install_review_20261115/checkout/outputs/clean_verification_run_final/`.

Finansal sonuçlar araştırma simülasyonu statüsündedir. Kaynakların tarihsel
erişilebilirliği ve şirket işlemi tamlığına ilişkin mevcut sınırlar devam
eder. Görsel tarayıcı kontrolü bu kurulum testiyle tamamlanmış sayılmaz.
Dosya silinmedi; mevcut sanal ortam değiştirilmedi; GitHub'a push yapılmadı.
