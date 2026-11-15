# BIST Scoring Piyasa Verisi Hattı

Güncel DataStore günlük fiyatları ve şirket işlemlerinin getiri hesabına
uygunluğu için [12 Kasım portföy veri denetimini](archive/reports/portfolio_data_readiness_2026-11-12.md)
okuyun. Aşağıdaki prototip hattının veri statüleri ayrı tutulur.

Sürüm: 1.0.0  
Tarih: 30 Ekim 2026

Bu hat sabit BIST 30 evreninin günlük fiyatlarını ve tarihsel pay adedini point-in-time rasyo motoruna hazırlar.

## Kaynak politikası

- Prototip fiyat kaynağı `borsapy 0.11.x` paketidir.
- Ham ve split-düzeltilmiş OHLC ile hacim değerleri ayrı kolonlarda tutulur; biri diğerinin üzerine yazılmaz.
- Her kayıt kaynak adı, kaynak bağlantısı, işlem günü, kullanılabilirlik zamanı ve indirme zamanı taşır.
- Şirket içi eksik işlem günleri bütün evrende gözlenen işlem takvimine göre bulunur. Yalnızca bu kayıtlar ForInvest ile çapraz kontrol edilir.
- Üretim sürümünde aynı sağlayıcı arayüzü Borsa İstanbul veya lisanslı veri sağlayıcıyla değiştirilebilir.

`borsapy` resmî Borsa İstanbul kaynağı değildir. Bu nedenle prototip ve backtest geliştirme kaynağıdır; yatırım veya üretim kararı için lisanslı kaynak doğrulaması gerekir.

## Pay adedi

Pay adedi iki kademeli üretilir:

1. `borsapy` sermaye işlemleri geçmişindeki `Capital` değeri ilk prototipte 1 TL nominal fiyat birimi varsayımıyla fiyatla çarpılacak miktara çevrilmiştir. Bu miktar, hukuki pay adedi olarak doğrulanmış değildir.
2. Sermaye işlemi geçmişi yoksa KAP finansal raporundaki `Ödenmiş Sermaye` satırı kullanılır. Rapor yayımlanmadan önce değer görünür sayılmaz.

KAP yedeği gelecekte yayımlanan raporu geçmişe taşımaz. Sermaye artırımının kesin işlem tarihi KAP şirket işlemlerinden ayrıca bağlandığında bu kaynak daha hassas hale getirilecektir.

## Dosyalar

`outputs/market_data/` altında:

- `daily_prices.csv`: Ham ve düzeltilmiş günlük OHLCV
- `share_count_history.csv`: Pay adedi ve sermaye kaynak geçmişi
- `download_manifest.csv`: Şirket bazında indirme durumu ve hata bilgisi
- `missing_price_sessions.csv`: ForInvest kontrolüne gönderilecek şüpheli boşluklar

## Çalıştırma

```powershell
python -m scripts.download_market_data `
  --start 2024-10-01 `
  --end 2026-10-23 `
  --kap-dataset-root outputs/BIST30_KAP_2025-10-23_asof_2026-10-23 `
  --output outputs/market_data
```

Rasyo motoruna bağlamak için:

```powershell
python -m scripts.calculate_raw_ratios `
  outputs/BIST30_KAP_2025-10-23_asof_2026-10-23 `
  --as-of 2026-10-23T23:59:59+03:00 `
  --prices outputs/market_data/daily_prices.csv `
  --share-counts outputs/market_data/share_count_history.csv `
  --output outputs/raw_ratios.csv
```

## İlk tam çekim ve sonraki doğrulama denetimi

- 30/30 şirketin fiyat serisi indirildi.
- 30/30 şirket için aday pay adedi üretildi; bunlar doğrulanmış pay adedi değildir.
- 15.480 günlük fiyat satırı ve 198 pay-adedi tarihçe satırı oluştu.
- Şirketlerin gözlenen ilk–son fiyat aralığında ortak tarihlerle karşılaştırmada boşluk bulunmadı. Resmî işlem takvimiyle tam kapsam doğrulanmadı.
- Son güvenlik denetiminden sonra 30 şirketin tamamının piyasa girdileri doğrulama bekliyor; değerleme hesabına alınmıyor.

İlk çekimde ForInvest kullanılmadı. Sonraki denetimde tek ForInvest isteğiyle 23 Ekim 2026 tarihindeki ASELS, AEFES, ISCTR ve KRDMD OHLC değerleri karşılaştırıldı. Dördü de eşleşti; fakat yanıt düzeltme türünü belgelemediği için ham fiyat doğrulaması olarak onaylanmadı.

## Zorunlu doğrulama kapısı

Eski CSV dosyaları geriye uyumlu okunur; doğrulama alanları eksikse kayıt varsayılan olarak doğrulanmamıştır.

- Fiyat için tarih bazında bağımsız ham fiyat kanıtı ve kaynak kimliği gerekir.
- Pay için VERIFIED durumu, nominal değer ve pay grubu doğrulaması, kanıt kaynağı ve doğrulamanın geçerli olduğu son tarih gerekir.
- CURRENT_MATCH yalnızca güncel profil eşleşmesidir. KAP_REPORTED yalnızca raporlanmış sermaye kaydıdır. İkisi de tarihsel pay adedi onayı değildir.
- Kanıtlanmamış veya geçerlilik süresi dolmuş piyasa girdisi MARKET_CAP ve ENTERPRISE_VALUE üretmez. Bağlı rasyolar UNVERIFIED_INPUT alır.
- Ham kaynak dosyaları düzeltilmez veya yuvarlanmaz. SASA gibi kaynak hassasiyeti sorunları denetime bırakılır.
- ISCTR ve KRDMD için toplam şirket sermayesi tek pay grubunun fiyatıyla doğrulanmış piyasa değeri sayılmaz.
- Hukuki payın nominal değeri ile bir kotasyonun temsil ettiği nominal tutar ayrı tutulur. VERIFIED kaydı quantity_basis=QUOTED_NOMINAL_UNITS, valuation_scope=SINGLE_PRICE_ISSUER ve legal_share_nominal_value kanıtı gerektirir. Çok pay gruplu şirket için tek grubun miktarı bu kapsama yükseltilmez.

Denetimi yeniden çalıştırmak için proje kökünde:

    python -m scripts.audit_market_data

Çıktılar outputs/market_validation/ klasöründedir. Denetim, aynı para birimindeki son bilinen KAP sermayesini karşılaştırır; farklı dönem veya sunum hassasiyeti nedeniyle bir uyuşmazlık tek başına hangi kaynağın yanlış olduğunu kanıtlamaz.
