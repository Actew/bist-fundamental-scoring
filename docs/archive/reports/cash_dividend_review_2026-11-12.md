# Seçili portföyü etkileyen yedi temettünün KAP doğrulaması

**Tarih: 12 Kasım 2026. Sonuç: 7/7 takvim doğrulandı ve veri modeline bağlandı.**

**Takip notu:** [Fiyat ve temettü politikası çalışması](portfolio_price_dividend_policy_2026-11-12.md)
daha sonra tamamlandı: DataStore OHLC türü `RAW_TRADED`, ana nakit senaryosu
KAP neti, karşılaştırma brüt olarak belirlendi. Aşağıdaki önce/sonra tablosu ve
politika seçilmedi açıklaması bu ilk incelemenin korunmuş durumudur.

Kapsam, 8 Kasım tarihli dengeli araştırma seçimlerinin olası elde tutma
aralıklarıyla kesişen yedi nakit temettü olayıdır. Bu çalışma temettü
takvimini ve kaynakta bildirilen tutarları doğrular; getiri/portföy motorunu
çalıştırmaz ve gerçekleşmiş banka ödemesi dekontu onayı anlamına gelmez.

## Doğrulanan tutarlar ve tarihler

Tutarlar KAP tablosundaki **1 TL nominal değerli işlem birimi** içindir;
şirketin toplam dağıtımı veya yüzde sütunu değildir. Yedi ondalıklı kaynak
tutarları korunmuştur. Net tutar işlem gören pay grubunun kaynakta bildirilen
netidir; her yatırımcı için otomatik vergi kuralı oluşturulmamıştır.

| Şirket / KAP | Hak kullanım (temettüsüz işlem) | Brüt TL | Net TL | Kayıt tarihi | KAP hesaba giriş tarihi |
|---|---|---:|---:|---|---|
| [ASELS — 1443371](https://www.kap.org.tr/tr/Bildirim/1443371) | 25.11.2025 | 0,2346491 | 0,1994517 | 26.11.2025 | 27.11.2025 |
| [FROTO — 1521070](https://www.kap.org.tr/tr/Bildirim/1521070) | 03.12.2025 | 6,0500000 | 5,1425000 | 04.12.2025 | 05.12.2025 |
| [FROTO — 1571600](https://www.kap.org.tr/tr/Bildirim/1571600) | 16.03.2026 | 3,6400000 | 3,0940000 | 17.03.2026 | 18.03.2026 |
| [GARAN — 1581049](https://www.kap.org.tr/tr/Bildirim/1581049) | 07.04.2026 | 5,2668872 | 4,4768541 | 08.04.2026 | 09.04.2026 |
| [TUPRS — 1570793](https://www.kap.org.tr/tr/Bildirim/1570793) | 30.09.2026 | 6,7469533 | 5,7349103 | 01.10.2026 | 02.10.2026 |
| [KOZAL/TRALT — 1639873](https://www.kap.org.tr/tr/Bildirim/1639873) | 06.10.2026 | 0,5000000 | 0,4250000 | 07.10.2026 | 08.10.2026 |
| [ASTOR — 1645625](https://www.kap.org.tr/tr/Bildirim/1645625) | 15.10.2026 | 2,1911471 | 1,8624750 | 16.10.2026 | 19.10.2026 |

Ödeme tarihleri takvimden T+2 varsayımıyla üretilmedi; KAP'ın ödeme tarihi
sütunundan alındı. Brüt ve net tutarlar yeniden hesaplanıp kaynak değerlerinin
üzerine yazılmadı. Yuvarlama farkları kaynak hassasiyetinde kontrol edildi.

## Önemli kapsam ayrımları

- **TUPRS:** 30 Eylül olayı ikinci taksittir. Birinci taksit veya toplam yıllık
  dağıtım bu olayın tutarı olarak kullanılmadı.
- **FROTO:** İşlem gören A grubu ve TRAOTOSN91H6 ISIN'i seçildi. İşlem görmeyen
  B/C gruplarındaki farklı net tutarlar bu paya aktarılmadı.
- **KOZAL:** Şirket kimliği sabit evrende KOZAL, olayın işlem kodu TRALT olarak
  korundu. Kimlik eşleştirmesi mevcut resmî tarihli sicille doğrulandı.
- **Diğerleri:** İşlem gören pay grubunun ISIN'i ve kaynak tablosundaki 1 TL
  nominal baz açıkça saklandı. Aynı isimli işlem görmeyen satırlar seçilmedi.
- Kabul statüsü `VERIFIED_KAP_SCHEDULE` oldu. Teklif tarihi yerine kesinleşen
  hak kullanım sütunu ve görüşülmüş genel kurul bilgisi zorunlu tutuldu.

## Tarihsel kullanılabilirlik

| Olay | KAP yayımlanma zamanı (İstanbul) | İlgili sinyal anında bu kesinleşmiş kayıt biliniyor muydu? |
|---|---|---|
| ASELS 25.11.2025 | 29.05.2025 19:14:41 | Evet |
| FROTO 03.12.2025 | 28.11.2025 13:13:10 | Hayır — sinyal 23.11.2025 |
| FROTO 16.03.2026 | 12.03.2026 13:36:14 | Hayır — sinyal 23.02.2026 |
| GARAN 07.04.2026 | 31.03.2026 19:23:50 | Hayır — sinyal 23.03.2026 |
| TUPRS 30.09.2026 | 11.03.2026 18:58:50 | Evet |
| KOZAL/TRALT 06.10.2026 | 30.07.2026 21:07:39 | Evet |
| ASTOR 15.10.2026 | 07.08.2026 18:40:40 | Evet |

Tablo seçilen kesinleşmiş bildirimin erişilebilirliğini gösterir; daha eski
tekliflerin hiç bulunmadığı anlamına gelmez. Keşif indeksindeki önceki adaylar
ayrıca saklandı. Kesinleşmiş kayıtlar kendi yayımlanma saatlerinden önce
`as_of` sorgusuna verilmez. Sonradan açıklanan bir temettü, elde tutulan payın
nakit hakkı olabilir; buna ilişkin bilgi önceki sinyalin puanına taşınmaz.
Mevcut skorlar, ağırlıklar ve seçimler değiştirilmedi.

## Uygulama ve kanıt

- `src/providers/dividends.py`: pay grubu, nominal birim, taksit ve kesinleşmiş
  tarihe göre ayrıştırma; kaynak hash'i, resmî bildirim kimliği ve yayımlanma
  zamanı doğrulaması; tarihsel görünürlük filtresi.
- `config/dividend_event_reviews.json`: yedi inceleme kaydı, sürüm 1.0.0.
- `config/data_sources.toml`: KAP nakit temettü takvimlerinin kaynak politikası.
- Mevcut `scripts.audit_market_data --portfolio-readiness` denetimi olayları
  kaynak sicilinden yükleyip şirket/kod/tarih üzerinden fiyat işaretlerine bağlar.

Yeni bir şirkete özel çalıştırma dosyası eklenmedi. Kaynak HTML'leri byte
olarak ayrı bildirim klasörlerinde, SHA-256 ve KAP indeks metadata kopyasıyla
saklandı. Hız sınırı kontrolü kullanıldı; yedi hedef bildirim indirildi.
Finansal tablo PDF eklerinin yeniden indirilmesine gerek duyulmadı: tutar ve
tarih tabloları doğrudan resmî bildirim içeriğinde bulunuyordu.

Yerel temettü arşivi: `outputs/dividend_review_20261112/`.
`verified_dividend_schedules.csv` tam kaynak ve pay grubu bilgilerini içerir.

Yeni piyasa denetimi çıktısı:
`outputs/portfolio_data_review_with_dividends_20261112/`.
Önceki `outputs/portfolio_data_review_20261112/` başlangıç karşılaştırması
olarak korundu.

## Önce / sonra

| Gösterge | Önce | Sonra |
|---|---:|---:|
| Kaynakla doğrulanmış tekil temettü takvimi | 0 | 7 |
| Mevcut seçimleri etkileyen eksik olay | 7 | 0 |
| Tam evrendeki ayrıntısı eksik olay işareti | 31 | 24 |
| Günlük fiyat kaydı | 7.560 | 7.560 |
| Fiyat kalite sorunu | 0 | 0 |
| Kaynak CSV / PostgreSQL satır farkı | 0 | 0 |

`corporate_actions.csv` 31 işaretin tamamını, `corporate_action_gaps.csv`
yalnız kalan 24 açığı içerir. `selected_holding_events.csv` yedi doğrulanmış
takvimi içerir; `selected_holding_event_gaps.csv` artık yalnız başlıklıdır.

Tutarlar `gross_cash_per_quoted_unit` ve `net_cash_per_quoted_unit` olarak ayrı
kolonlardadır. Genel `cash_per_quoted_unit` alanı, brüt/net portföy politikası
henüz seçilmediği için boş bırakıldı. Bu yedi olayda veri eksikliği değildir;
motorun nakit politikasını açıkça belirlemesi gerekir. Nakit getiri hesaplanmadı.

## Kalan kapsam

Diğer 23 temettü ve BIMAS bedelsizinin ayrıntıları bu görevde tamamlanmadı.
SASA olaylarının portföy etkisi, fiyat düzeltme türü, araştırma sinyallerinin
tarihsel onayı ve son kesitin dönem sonu kuralı önceki durumuyla kaldı.
`returns_ready=false` ve araştırma/doğrulama ayrımı korunuyor.
Bu çalışma yedi temettü kaynağını tamamlar; toplam getiri motorunun tamamlandığı
anlamına gelmez. Gelecek motorda hak kazanma, temettü alacağı ve ödeme tarihinde
nakit girişi ayrı ele alınmalı; temettü günü yeni alınan paya aynı hak yazılmamalı.

## Yeniden üretim ve test

Yerel kaynaklar mevcutken:

```powershell
.\.venv\Scripts\python.exe -m scripts.audit_market_data --portfolio-readiness --with-database --output outputs/portfolio_data_review_with_dividends_20261112
.\.venv\Scripts\python.exe -m pytest -q
```

**345 test ve 185 alt test geçti.** Yeni 17 test; doğru işlem gören grup ve
ikinci taksit seçimini, TOPLAM satırının dışlanmasını, teklif/boş tarihlerin
reddini, nominal birim hatasını, kaynak/kimlik/hash/yayımlanma zamanı
değişikliklerini ve gelecekte açıklanan kaydın görünmemesini kontrol eder.
PostgreSQL yalnız okunarak 7.560 kayıt kaynak CSV'siyle tekrar eşleştirildi.
