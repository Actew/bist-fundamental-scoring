# Merkezi şirket sicili ve tarihli profil seçimi

14 Kasım 2026 — yapı tamamlandı; sabit BIST 30 evreni ve hesap sonuçları korundu.

## Ortak dosyalar

| Dosya | Sorumluluk |
|---|---|
| `config/company_registry.toml` | Şirket kimliği, kayıt durumu ve açık üyeli sabit yatırım evrenleri |
| `config/company_sector_history.csv` | Mevcut 30 şirketin korunmuş sektör tarihçesi |
| `config/company_sector_extensions.csv` | Bundan sonra eklenecek bütün şirketlerin ortak sektör tarihçesi; başlangıçta yalnız başlık var |
| `config/sector_ratio_profiles.toml` | Mevcut yedi ortak profil ve rasyo/kapsam kuralları |

Yeni şirket için yeni Python veya profil dosyası açmak gerekmez. Mevcut bir
profil uygunsa sicile kimlik, ortak ek tarihçeye sınıflandırma satırı eklenir.
Bilinmeyen sektör genel sanayi profiline sessizce atanmaz. Yeni ekonomik
profil gerekiyorsa ortak rasyo/profil kuralları ayrıca incelenmelidir.

Eski sektör CSV'si korunmuştur: mevcut 13 aylık rasyo arşivi bu dosyanın
SHA-256 özetine bağlıdır. Yeni şirketleri ortak ek tarihçeye yazmak eski
kaynak kilidini bozmaz. Ek dosya mevcut şirketlerin tarihçesini geçersiz
kılamaz; mevcut tarihçe değişikliği ayrı inceleme ve yeni kesit gerektirir.

## Şirket havuzu yatırım evreni değildir

Başlangıç sicilinde **30 mevcut şirket** vardır. `bist30_2025_10_23` evreninin
üyeleri aynı dosyada açıkça listelenir; varsayılan evren budur. Havuza yeni
şirket kaydetmek bu listeyi büyütmez. `load_sector_catalog()` ve mevcut
komutların varsayılanı aynı 30 şirketi döndürür.

Başka şirketler için açık `company_codes`, ayrı `universe_id` veya komutta
`--companies` seçimi gerekir. Kayıt, otomatik yatırım adayı ya da emsal onayı
oluşturmaz. Mevcut emsal kaynak kapısı değişmedi. Kanonik analiz kodları,
kod değişimi/pay sınıfı sicilleriyle karıştırılmaz; KOZAL/TRALT veya
ISCTR/ISATR/ISBTR ilişkileri isimden otomatik birleştirilmez.

## Yeni şirket ekleme

### 1. Sicile bekleyen kimlik kaydı ekle

`company_registry.toml` sonuna şu yapıda kayıt eklenir. Metinler şablondur;
gerçek kod/ad/kaynakla değiştirilmelidir. Üretim siciline bu örnek eklenmedi.

```toml
[[companies]]
company_code = "YENI"
company_name = "ŞİRKETİN RESMÎ ADI"
status = "pending_review"
source_name = ""
source_url = ""
```

Bekleyen kayıt listelenebilir fakat profil/hesap seçimine alınmaz. Kimlik ve
resmî kaynak incelenince kaynak alanları doldurulup durum `active` yapılır.
**`active` yalnız kimlik kaydının hazır olduğunu belirtir; finansal rapor,
fiyat, pay adedi veya temettü onayı değildir.**

### 2. Ortak ek tarihçeye sınıflandırmayı ekle

`company_sector_extensions.csv` kolonları:

```text
company_code,company_name,sector_group,subsector,valid_from,valid_to,classification_method,source_name,source_url,notes
```

Gerçek kod, incelenmiş sektör/alt sektör, geçerlilik tarihleri ve kaynak
bağlantısı gerekir. Tarihler `[valid_from, valid_to)` biçimindedir. Bir açık
uçlu son kayıt bulunmalı; aralıklar çakışmamalıdır. Tarih öncesi veya aralık
boşluğunda profil uydurulmaz. Şirket adı sınıflandırma kuralı değildir.

### 3. Veritabanına bağlanmadan kontrol et

```powershell
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --list-registered
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --validate-only --as-of 2026-10-23 --output outputs/profil_kontrol_yeni.csv
.\.venv\Scripts\python.exe -m scripts.import_company_sectors --validate-only --companies YENI --as-of 2026-10-23
```

Kontrol tarihi gerçek sınıflandırma kapsamına uygun olmalıdır. Varsayılan
kontrol tarihi 23.10.2025'tir. Çıktı dosyası varsa üzerine yazılmaz.
`--registry`, `--sector-history`, `--extra-sector-history` ile ayrı dosyalar
seçilebilir. Bu iki kontrol yolu veritabanı modülünü bile yüklemez.
Seçenek verilmeden çağrılan eski sektör aktarım komutu PostgreSQL'e yazmaya
devam eder; bu görevde çalıştırılmadı.

### 4. Gerçek raporları mevcut veri hattından kullan

Finansal raporun dönem, yayımlanma, konsolide/solo ve sürüm bilgileri rapor
kaydında kalır. Sicilde şirketin her dönemini temsil eden sabit bir
konsolide/solo bayrağı üretilmez. Mevcut motor tarihli profilin kapsam
politikasıyla raporu seçer; büyüme/TTM kapsam kuralları gevşetilmez.

Yerel KAP CSV/manifest arşivinden açık şirket seçimiyle ham rasyo üretme:

```powershell
.\.venv\Scripts\python.exe -m scripts.calculate_raw_ratios YEREL_KAP_KLASORU --as-of 2026-10-23T23:59:59+03:00 --companies YENI --output outputs/yeni_sirket_rasyolari.csv
```

Yerel klasör gerçek raporları içermelidir. Sicil rapor indirmez. Eksik fiyat,
pay adedi, temettü veya kalem mevcut eksik/doğrulanmamış durumları üretir;
sıfır veya tahminle doldurulmaz.

PostgreSQL'e daha geniş bir kayıt havuzundan veri seti aktarmanın açık seçeneği:

```powershell
.\.venv\Scripts\python.exe -m scripts.import_kap_dataset YEREL_KAP_KLASORU --registered-companies
```

Bu son komut **veritabanına yazar**. Veri setinin `companies.csv` şirketlerini
sicil/profille doğrular. Bekleyen veya sınıflandırılmamış şirket kabul edilmez.
Varsayılan komut yine mevcut sabit evreni kullanır. Bu görevde DB'ye yazılmadı.

Ayrı `[universes.research_pool]` tablosu tanımlanabilir: ad, `fixed_snapshot`
türü, tarih, beklenen sayı, kaynak ve açık `company_codes` listesi gerekir.
`--universe research_pool` ile profil kontrolünde seçilir. Varsayılan BIST 30
tablosu değiştirilmemelidir. Bu özellik tek başına geniş evrenli backtest
anlamına gelmez; ayrı rasyo kesiti ve fiyat/olay kapsamı gerekir.

## Kaynak izi ve küçük komut düzeltmesi

Yeni çalışma manifestleri sicili, ek tarihçeyi ve yükleyici kodlarını kaynak
özetlerine dahil eder. Yeni araştırma kesitleri seçilen şirketlerin
`selection_registry_sha256` ve `selection_sector_history_sha256` özetlerini
saklar. Seçilmemiş şirkete kayıt eklemek bu projeksiyonları değiştirmez.
Eski arşiv dosyaları değiştirilmeden desteklenir.

Bu bağlantı yapılırken `build_research_scores` komutunda dosya özetleme
fonksiyonunun strateji SHA metniyle aynı değişken adını kullanması da
düzeltildi. Manifest yazarken oluşabilecek hata için regresyon testi eklendi.
Rasyo/puan formülleri değişmedi.

## Test ve sonuç raporu

| Kontrol | Sonuç |
|---|---:|
| Tam test paketi | **510 test + 185 alt test geçti**; 123,91 saniye |
| Şirket/tarih bazında profil ve sınıflandırma | **390/390 aynı** |
| Rasyo uygulanabilirliği | **5.070/5.070 aynı** |
| Dört stratejinin finansal CSV'leri | **76/76 birebir aynı** |
| Net/brüt senaryolar | **8/8 tamamlandı; 252'şer seans** |
| Korunan eski ayar, finansal motor ve çıktı dosyaları | **176/176 aynı SHA-256** |
| Ayrı test siciline şirket ekleme | Havuz 31; varsayılan evren **30** |
| Bu test siciliyle gerçek 13 aylık ana skor tekrarı | Eski skor ve seçimlerle eşleşti |
| Bağımsız günlük ekonomik hesap | **8/8 senaryoda eşleşti** |

Ana strateji net/brüt **%6,2582 / %6,8279**; kalite **%2,4940 / %2,9934**;
sıkı filtreli **%11,7714 / %12,3694**; nakit akışı denemesi
**−%8,3386 / −%7,8877** olarak korundu. Başlangıç 1.000.000 TL ve mevcut
sıfır maliyet varsayımı değişmedi.

Testler kayıt/evren ayrımını, bekleyen/bilinmeyen şirketi, açık ayrı evreni,
tarih sınırlarını, yanlış sektör/çakışma/kopya hatalarını, bankanın sanayi
oranlarından korunmasını, gerçek konsolide/solo seçimini, eski/yeni kesit
uyumluluğunu ve DB'ye bağlanmayan kontrol komutunu kapsar.

Üretim siciline yeni gerçek şirket veya hayalî finansal veri eklenmedi.
31'inci şirket yalnız test/inceleme klasöründeki temsili kimliktir. Kaynak
güvenilirliği statüsü yükseltilmedi; frontend ve temettü/sermaye kapıları
değiştirilmedi. Yeni şirketler için kaynak belgelerin temin/doğrulaması sürer.

Çıktılar `outputs/company_registry_parity_20261114/`, test ve kabul kanıtları
`outputs/company_registry_review_20261114/` altındadır.

**Dosya silinmedi, veritabanına yazılmadı ve GitHub'a push yapılmadı.**
