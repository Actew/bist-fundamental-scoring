# 23 Ekim 2025 kesitinin kaynak doğrulaması

Bu çalışma yalnız **23 Ekim 2025 saat 23:59:59 Europe/Istanbul** finansal kesitini yeniler. Referans, `financial_quality_v1` 1.7.0 sürümünün `outputs/financial_scores_recovered_balances_2026-11-05` çıktısıdır. Sabit 30 yatırım şirketi ve beş onaylı emsal korunur. ASTOR'un ertelenmiş tarihsel araştırması yeniden başlatılmadı.

## Sonuç

| Gösterge | Önce | Sonra |
|---|---:|---:|
| Uygun yatırım şirketi | 3 | **16** |
| Dışlanan yatırım şirketi | 27 | 14 |
| Seçilen şirket | 3 | **5** |
| Uygulanabilir, puanlamaya uygun rasyo sonucu | 154 | 185 |
| Doğrulama bekleyen rasyo sonucu | 48 | 17 |
| Eksik girdili rasyo sonucu | 5 | 5 |
| Geçersiz paydalı rasyo sonucu | 8 | 8 |
| Emsal yetersizliğindeki rasyo bileşeni | 11 | 11 |

30 şirket kararı ve 226 uygulanabilir finansal rasyo/skor bileşeni aynı tarih ve anahtarlarla eşleştirildi. **31 hesap açıldı: 12 ROE ve 19 ROA.** Önceden sayısal olan hiçbir ham rasyo veya toplam skor kapanmadı; önceden sayısal olan ham değerlerde değişiklik yok. Yeni açılan hesaplar 13 şirketin yeniden skora girmesini sağladı. Önceden skoru olan üç bankanın sayısal skorları değişmedi. Diğer yedi finansal rasyonun ham değer ve durumları korunur.

Yeni sıralı seçim: **GARAN, ASELS, TCELL, FROTO, TTKOM**. Eksik kontenjan koşulu kalktı; kesit `COMPLETE` oldu. Bu finansal kalite seçimidir; işlem gerçekleştirme veya getiri backtesti değildir.

## Tamamlanan kaynaklar

Ekim kesitinin güncel ve bir yıl önceki aynı tarihli raporları manifestten seçildi. Arşivde tam kaynak seti olmayan **28 rapor/kapsamın tamamının** PDF, ana bildirim, kaynak kanıtı ve sayfa metni arşivi tamamlandı. Bunlar yeni finansal tablo/dönem icadı değildir: daha önce CSV olarak mevcut tarihsel raporların kaynak doğrulaması tamamlandı. Çoğu 2024-H1, TAVHL kaydı 2024-Q3'tür.

Her hedef için şirket/bildirim/dönem/kapsam, orijinal yayımlanma tarihi, para birimi, sunum birimi ve dosya özetleri kontrol edildi. Konsolide rapor başlıkları kaynak sayfalarında ayrıca kontrol edildi. Yayımlanma tarihi Ekim 2025 kesitinden sonraya düşen kaynak kullanılmadı. İndirme tarihinin bugüne ait olması finansal açıklamayı geçmişe taşımak için kullanılmadı. Altı saniyelik KAP bekleme ve ortak erişim kısıtları korundu.

**24 kaynağın ölçüm bazı doğrulandı.** ENKAI, PGSUS, TAVHL ve THYAO için döviz esaslı bilanço ölçüm yöntemi ayrıca doğrulanmadığı için kaynaklar arşivlense de ortalama bakiyeler otomatik açılmadı.

OZKGY'nin [1339051 bildiriminde](https://www.kap.org.tr/tr/Bildirim/1339051) iki konsolide PDF eki vardı. Otomatik seçim belirsizlikte durdu. Tarihi ve kapsamı açık **Ozak GYO Konsolide 30.06.2024.pdf** eki seçilip incelendi; belge 63 sayfa olup ilgili konsolide finansal tabloları ve dipnotları içerir. Resmî ek: [kaynak PDF](https://www.kap.org.tr/tr/api/file/download/4028328c919f164b0192438477137cbf). Kaynak URL'si ve SHA-256 sicilde korunur.

Ölçüm bazı sicili **225 → 249**, doğrulanmış endeks tablosu sicili **134 → 147** oldu. Eski sicil kayıtlarından silinen yok. Sekiz endeks tablosu otomatik kontrolde reddedilmiş olarak kaldı; bunlar uygun kabul edilmedi. Her dönüşümde mevcut politika uyarınca tek bir kaynak tablosunda yer alan, tarihsel olarak kullanılabilir iki endeks seviyesi aranır; farklı bazlar birleştirilmedi.

## KRDMD'nin tarihli dipnot kanıtı

[1327426 bildirimine](https://www.kap.org.tr/tr/Bildirim/1327426) ait PDF'de tablo başlıkları yalnız TL birimini veriyor. Ancak fiziksel **15. sayfa**, şirketin 2024 ve 2023 tarihli konsolide finansal tablolarını **30 Haziran 2024 satın alma gücüyle sunduğunu** açıkça belirtir. Bu, genel bir TMS 29 açıklaması veya başka şirketin politikasından çıkarım değildir.

Ölçüm kanıtına `dated_policy` türü eklendi. Kabul için aynı sayfanın başlığında cari dönem, finansal tablo ve TL sunumu bulunmalı; açıklama TMS 29'u ve şirketin/grubun kendi konsolide tablolarını tam cari tarih satın alma gücüyle **sunmuş olduğunu** açıkça söylemelidir. Farklı tarih, genel yükümlülük, gelecek zaman, yalnız bağlı ortaklık beyanı veya yabancı para başlığı onay değildir. PDF, ana bildirim ve çıkarılmış sayfa metni hashleri her kullanımda doğrulanmaya devam eder. Eski başlık kanıtı varsayılan yol olarak korunur.

Strateji sürümü **1.7.1**, ölçüm politikası **2.3.1** oldu. Ortalama bakiye politikası **1.1.0** olarak kaldı. Rasyo formülleri, ağırlıklar, sektör profilleri, emsal onayları ve küçük fark toleransı değiştirilmedi. Ham finansal CSV değerleri değiştirilmedi.

## Açık kalanlar

- **ASTOR:** Mevcut eksik tarihsel/aynı kapsamlı girdiler korunur; durdurulmuş araştırma başlatılmadı.
- **DSTKF:** Ana ortaklık özkaynak kapsamı ve eski bakiye ölçüm doğrulaması açık; boş azınlık satırı sıfır yapılmadı. Emsal yeterliliği de ayrıca sınırlıdır.
- **ENKAI, PGSUS, TAVHL, THYAO:** Döviz esaslı ortalama bilanço yöntemi açık. Mevcut nakit akışı/amortisman engelleri ve havayollarındaki emsal kısıtı ayrıca korunur.
- **EREGL:** Cari 2025-Q3 ve önceki 2024-Q3 kaynakları arşivde bulunsa da ortalama bilanço için kabul edilmiş ölçüm kanıtı yok; dosya bulunması tek başına onay sayılmadı.
- **YKBNK:** Cari 2025-H1 nominal bazı doğrulanmış olsa da önceki 2024-H1 bakiye bazı doğrulanmış değil; cari raporun nominal onayı geçmiş rapora yayılmadı.
- **GUBRF, KOZAL, KRDMD, PETKM, SAHOL, SASA:** Sayısal girdileri bulunsa da ilgili oranların sıfır/negatif payda koşulları nedeniyle dışlanırlar. Bu koşullar eksik belge gibi doldurulmadı.

## Kontroller ve dosyalar

**243 test ve 165 alt test geçti.** Yeni tarihli politika kanıtının yanlış tarih, yanlış kapsam, genel veya gelecek zamanlı beyan ve yabancı para hallerinde onay vermemesi test edildi. Tek ay çalıştırmanın yalnız tanımlı 13 tarihten birini seçmesi ve ayrı çıktı klasörü olmadan başlamaması kontrol edildi. Gerçek kaynak arşivinde 28/28 dosya seti, 24/28 ölçüm onayı ve bunların tarihsel kimlikleri yeniden denetlendi.

Yeni sonuç klasörü: `outputs/financial_scores_october_2025_verified`. `changes.csv` ve `comparison.json` yalnız Ekim kesitinin değişikliklerini gösterir; `summary.json` bir aylık sonuç içerir. Önceki 13 aylık skor dosyaları yerinde korundu; diğer 12 ay bu çalışmada yeniden hesaplanmadı. Dolayısıyla bu dosya yeni bir 13 aylık toplam uygunluk sayısı ileri sürmez.

Kaynak çalışma klasörü `outputs/october_2025_source_review`: `requested_sources.csv` başlangıçtaki 28 hedefi, `source_audit.csv` her hedefin dosya/kimlik/ölçüm durumunu, `source_audit_summary.json` toplu sonucu ve `reference_config` önceki sicilleri içerir. İlk otomatik indirme ve OZKGY ek seçimi günlükleri ayrı korunur.

```powershell
.\.venv\Scripts\python.exe -m scripts.audit_october_2025_sources
.\.venv\Scripts\python.exe -m scripts.build_financial_scores --as-of 2025-10-23 --output outputs/financial_scores_october_2025_verified
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity compare-balances --before outputs/financial_scores_recovered_balances_2026-11-05 --after outputs/financial_scores_october_2025_verified --as-of 2025-10-23
```

Kaynak indirme listesini yeniden oluşturmak için `python -m scripts.research.source_plans plan-october` kullanılabilir; bu komut güncel eksik listesini yazar, korunmuş `requested_sources.csv` hedefini değiştirmez. Yerel PDF/CSV arşivi `outputs/` altında Git dışında kalır. Bu çalışmada PostgreSQL güncellenmedi ve GitHub gönderimi yapılmadı.
