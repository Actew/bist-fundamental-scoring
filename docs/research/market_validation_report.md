# Ham fiyat ve pay adedi doğrulama raporu

Denetim kesiti: 23 Ekim 2026, 23:59:59 Europe/Istanbul.

## Sonuç

Doğrulanmamış piyasa verisiyle değerleme rasyosu üretimi kapatıldı. Veri incelemesi tamamlandı; bütün fiyat/pay kayıtlarının doğrulanmış hale getirilmesi henüz tamamlanmadı. Eldeki kaynaklar bunu kanıtlamaya yetmiyor.

30 şirket, 15.480 fiyat satırı ve 198 aday sermaye kaydı mevcut. Aday pay kayıtlarının 181'i HISTORICAL_UNVERIFIED, 11'i CURRENT_MATCH ve 6'sı KAP_REPORTED durumunda. Bu etiketlerin hiçbiri tam tarihsel pay doğrulaması değildir.

## Bulgular

- 30 şirketin 17'sinde aday sermaye son bilinen KAP sermayesine sayısal olarak eşit.
- 13 şirkette sayısal uyuşmazlık var: AEFES, ENKAI, ISCTR, KCHOL, KRDMD, MGROS, SAHOL, SASA, SISE, TAVHL, TUPRS, ULKER, YKBNK.
- KAP'ın bin TL sunumu nedeniyle küçük farklar yuvarlama kaynaklı olabilir. Otomatik olarak eşit kabul edilmedi veya aday değer değiştirilmedi.
- ISCTR ve KRDMD için pay grupları ve bütün şirketin piyasa değeri ayrıca çözülmeli.
- SASA kaynağındaki 43280112944.799995 değeri yuvarlanarak düzeltilmedi.
- ForInvest'in 23 Ekim 2026 tarihli ASELS, AEFES, ISCTR ve KRDMD OHLC değerleri yerel seriyle tam eşleşti. Kaynak yanıtında ham/düzeltilmiş tanımı bulunmadığından sonuç yalnızca gözlem eşleşmesidir; diğer günlere genellenmez.
- Fiyatların 18:10 kullanılabilirlik zamanı model varsayımıdır. Özel seans/yarım gün ve resmî tarihsel takvim doğrulaması henüz yoktur.
- KAP finansal rapor sermayesi, şirket işleminin kesin yürürlük tarihinin yerine geçmez.

## Uygulanan kontroller

MarketDataPoint varsayılan olarak doğrulanmamıştır. Fiyat ve pay doğrulaması ile kaynak kanıtı birlikte bulunmadığında MARKET_CAP oluşturulmaz. ENTERPRISE_VALUE aynı engeli devralır.

Pay kayıtlarında VERIFIED durumu yalnızca nominal değer, pay grubu, kaynak ve geçerli tarih aralığı birlikte verildiğinde kabul edilir. Güncel profil eşleşmesi veya KAP raporundan okunmuş olması bu onayı otomatik vermez. Doğrulama süresi bitince kayıt hesaplamaya kapanır.

Ham CSV'ler korunur. Güncellenen outputs/raw_ratios_2026-10-23.csv dosyasında 360 sonuç vardır: 130 OK, 80 UNVERIFIED_INPUT, 91 MISSING_INPUT, 54 NOT_APPLICABLE, 5 INVALID_DENOMINATOR. Piyasa verisine bağlı uygulanabilir rasyoların tamamı bloke edilmiştir. 130 OK yalnızca piyasa verisinden bağımsız finansal rasyolardır; bunların TMS 29 karşılaştırılabilirlik uyarıları devam eder.

## Yeniden açılabilmesi için gerekli kanıt

1. Tarih aralığını kapsayan, ham fiyat tanımı belgelenmiş Borsa İstanbul veya lisanslı sağlayıcı çıktısı.
2. KAP sermaye işlemleri ve pay grubu/nominal değer belgeleri; açıklanma ve yürürlük tarihleriyle tarihçe.
3. Çok pay gruplu şirketlerde bütün ilgili grupları kapsayan piyasa değeri yöntemi.
4. Resmî tarihsel işlem takvimi, halka arz ve işlem durdurma kayıtlarıyla kapsam denetimi.

Bu belgeler alınmadan herhangi bir kayıt VERIFIED olarak yükseltilmez. ForInvest'in mevcut mum yanıtı fiyat düzeltme politikasını belirtmediği için tek başına birinci gereksinimi karşılamamaktadır.

## Dosyalar

- config/price_validation_evidence.csv: Bağımsız örnek fiyat yanıtları.
- outputs/market_validation/company_validation.csv: 30 şirketin KAP karşılaştırması, engel nedenleri ve kaynak bağlantıları.
- outputs/market_validation/price_reference_checks.csv: Dört OHLC kontrolünün sonucu.
- scripts/audit_market_data.py: Tekrarlanabilir, kaynakları değiştirmeyen denetim.

Doğrulama: 86 test ve 107 alt test başarılı. Testler doğrulanmamış piyasa girdilerinin reddini, güncel profil eşleşmesinin yetersizliğini ve doğrulama geçerlilik tarihinin aşılmasını kapsar.
