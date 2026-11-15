# ISCTR, SAHOL, SASA ve ULKER sermaye incelemesi

31 Ekim 2026. İnceleme kesimi 23 Ekim 2026, 23:59:59 Europe/Istanbul.
Sermaye farklılıklarının kaynakları açıklandı; tarihsel pay adedi doğrulaması tamamlanmadı.
Orijinal fiyat, pay adedi ve finansal tablo dosyaları değiştirilmedi.

## Dört farkın nedeni

| Şirket | Eski aday sermaye (TL) | Son sermaye tescil gözlemi (TL) | Bulgular |
|---|---:|---:|---|
| ISCTR | 24.999.970.000 | 25.000.000.000 | Aday C grubunu, karşılaştırma şirket toplamını temsil ediyor. |
| SAHOL | 1.900.000.000 | 2.100.375.969,18 | Adayın son tarihi 29 Haziran 2009; sonraki sermaye değişimleri eksik. |
| SASA | 43.280.112.944,799995 | 52.501.931.146,27 | Aday 12 Ağustos 2024'te kalıyor; sonraki şarta bağlı artırımlar eksik. Sayı temsilindeki küçük fark ayrıca korunuyor. |
| ULKER | 268.600.000 | 369.275.855 | Adayın son tarihi 28 Aralık 2007; 2023 birleşme artırımını yansıtmıyor. |

Bu sütunlar aynı kapsama sahip, doğrulanmış pay adetleri değildir. ISCTR farkı bir tutar hatası gibi düzeltilmemelidir.

### ISCTR

Sermaye artırımının tescil bildirimi: [1254081](https://www.kap.org.tr/tr/Bildirim/1254081).
Yayımlanma: 1 Mart 2024 20:00:07. Tescil 1 Mart, bedelsiz hak kullanım başlangıcı 27 Şubat 2024.

Artırım sonrası mevcut grup tutarlarını içeren [1267845](https://www.kap.org.tr/tr/Bildirim/1267845) tablosunda A grubu 1.000 TL, B grubu 29.000 TL, C grubu 24.999.970.000 TL'dir. Toplam 25.000.000.000 TL; 30.000 TL fark A+B toplamıdır.
İlk artırım tablosundaki tutarlar artırım ÖNCESİ tutarlardır. A ve B grubu hak sahiplerine verilen yeni payların grubu C olduğundan, her satırdaki artırımı aynı grubun eski miktarına eklemek yanlış sonuç verir. Ayrıştırıcı mevcut grup tutarını ve verilecek menkul alanını birbirine karıştırmaz.

C grubunun fiyatı ile banka toplam sermayesini çarpmak veya C grubuna ait değeri bütün banka kârıyla eşleştirmek otomatik onaylanmaz. A/B/C fiyatları, işlem birimleri ve kâr hakları birlikte değerlendirilmelidir. Mevcut motorun tek fiyatlı şirket modeli bu durumu doğrulanmış saymaz.

### SAHOL

[1240616](https://www.kap.org.tr/tr/Bildirim/1240616) 15 Ocak 2024 19:39:17'de yayımlanır; [1246428](https://www.kap.org.tr/tr/Bildirim/1246428) sonraki sürümdür. Belgelerde Exsa birleşmesi nedeniyle 2.040.403.931 TL mevcut sermayeye 59.972.038,18 TL eklenerek 2.100.375.969,18 TL'ye ulaşıldığı ve 15 Ocak 2024'te tescil edildiği görülür. Önceki 1,9 milyar TL aday tutarı birleşme öncesi sermayeyi bile temsil etmiyor.

Arşivlenen 2025 Q3 faaliyet raporu, 1 kuruş hukuki pay nominalini ve grup ayrımı bulunmadığını destekler. Ancak raporun 30 Eylül dönem sonu, yayımlanma zamanı değildir. İlgili KAP üst bildirimiyle bağlanmadan bu PDF, Ekim 2025 için biliniyormuş gibi kullanılmaz. Geri alınmış paylar, çıkarılmış sermayeden kendiliğinden düşülmez.

### SASA

Sonraki tescil gözlemleri:

| Tescil tarihi | Yeni sermaye (TL) | KAP bildirimi |
|---|---:|---|
| 23 Aralık 2024 | 43.815.615.360,80 | [1367884](https://www.kap.org.tr/tr/Bildirim/1367884) |
| 3 Haziran 2026 | 46.255.615.356,80 | [1612739](https://www.kap.org.tr/tr/Bildirim/1612739), sonraki sürüm 1613299 |
| 22 Haziran 2026 | 47.040.878.514,69 | [1619643](https://www.kap.org.tr/tr/Bildirim/1619643), yayımlanma 23 Haziran |
| 5 Ağustos 2026 | 52.501.931.146,27 | [1643990](https://www.kap.org.tr/tr/Bildirim/1643990) |

Tescil tarihini piyasa etkisi tarihi yerine koymamak gerekiyor. İki ek tamamlanma kanıtı ayrıca incelendi ve `config/capital_event_reviews.csv` dosyasına kaydedildi:

- [1610042](https://www.kap.org.tr/tr/Bildirim/1610042), 21 Mayıs 2026 18:12:38: 46.255.615.356,80 TL'ye artırım işlemlerinin 13 Mayıs'ta tamamlandığını açıklar. 13 Mayıs bilgisi 21 Mayıs öncesine taşınmaz.
- [1628718](https://www.kap.org.tr/tr/Bildirim/1628718), 8 Temmuz 2026 15:34:50: gerçekleştirilmiş şarta bağlı artırımı ve 6 Temmuz artırım tarihini açıklar; hedef 52.501.931.146,27 TL'dir. Sonraki 5 Ağustos tescil belgesini Temmuz'a geriye taşımaya gerek kalmadan ayrı bir kanıt gözlemi saklanır.

Bu iki inceleme kaydı kaynak SHA-256 özeti, metindeki kanıt ifadesi, mevcut/hedef tutarlar ve varsa yapılandırılmış artırım tarihiyle tekrar kontrol edilir. Aylık CSV'de tamamlanma gözlemi, tescil gözleminden ayrı sütundadır; tam piyasa yürürlük sertifikası değildir.

1643990 ekindeki esas sözleşme tadili, hukuki pay nominali ile ilgili 1 kuruş bilgisini destekler. Ekin kaynağı ve biliniyor olma zamanı aynı üst bildirimle bağlandı. Sonraki nakdi/tahsisli artırım başvuruları, uygulanmış yeni sermaye sayılmadı.

### ULKER

[1190540](https://www.kap.org.tr/tr/Bildirim/1190540) ve [1190543](https://www.kap.org.tr/tr/Bildirim/1190543), 31 Ağustos 2023: Ülker Çikolata ve Biskot birleşmesiyle 342.000.000 TL sermayeye 27.275.855 TL eklenir; 369.275.855 TL'ye ulaşılır. 268.600.000 TL aday tutarından bu yeni sermayeye tek bir bedelsiz katsayısıyla geçiş varsayılmaz; aradaki eski olaylar ayrıca bulunmalıdır.

## Yapılan uygulama

- `parse_capital_html`: pay grupları, ilk hücrenin ISIN'i ve doğru sütun başlıkları üzerinden ayrı sayısal kayıtlara ayrılır. Grupların mevcut sermayeleri şirketin mevcut sermayesiyle toplanarak kontrol edilir.
- `kap_capital_history`: ham belge SHA-256 doğrulaması yapar. Başvuruları tescilli sermaye saymaz. Kesimden sonra yayımlanan veya henüz tescil edilmemiş tarihleri seçmez. Sonradan yeniden yayımlanan eski olayın yeni olayı ezmesini önlemek için önce tescil tarihini sıralar. UTC kesim tarihi İstanbul gününe çevrilir.
- Tescil kayıtlarından dört şirket için 16 kaynak/sürüm kaydı üretildi. Aynı olayın ayrı bildirimleri korunur; bu 16 ayrı artırım demek değildir.
- Ekim 2025–Ekim 2026 arasında ayın 23'ü gün sonu için 52 inceleme satırı üretildi. Dönem kapsamı veya eksik olay bulunmadığı varsayılmadı.
- Çıkarılmış sermaye ve 1 TL nominal kotasyon birimi temelinde ayrı KAP aday serisi yazıldı; hukuki pay adedi gibi adlandırılıp 100 katına çıkarılmadı. Bu serideki bütün kayıtlar `KAP_REPORTED`, hiçbir kayıt `VERIFIED` değildir.

[Borsa İstanbul Pay Piyasası Prosedürü](https://www.borsaistanbul.com/files/pay-piyasasi-proseduru.pdf), bölüm 5.1.5, fiyatın nominal birim temelini açıklar. İndirilen güncel prosedürün geçerliliği bütün geçmiş tarihlere otomatik taşınmadı. Güncel şirket profilleri de 31 Ekim 2026 gözlemidir; 23 Ekim kesiminden önce biliniyormuş gibi işlenmez.

## Çıktılar

- `outputs/kap_capital_evidence/kap_registered_capital_candidates.csv`: yalnızca dört şirketin 16 tescil gözlemi; eski 198 satırlık pay tarihçesinin yerine otomatik geçirilmez.
- `outputs/kap_capital_evidence/four_company_monthly_review.csv`: 52 aylık inceleme satırı, tutar farkları, kaynak/yayım/tescil/olay tarihleri ve eksik doğrulamalar.
- `outputs/kap_capital_evidence/isctr_class_scope_evidence.csv`: mevcut A/B/C sermaye ayrımı ve toplam kontrolleri.
- `outputs/kap_capital_evidence/reviewed_completed_events.csv`: iki ek SASA tamamlanma gözlemi.
- `outputs/kap_capital_evidence/support/`: dört resmî PDF ve dört güncel KAP profili; SHA-256 ve indirme zamanlı manifest. KAP'ın PDF'yi Java byte-array zarfında verdiği durumlarda orijinal HTTP yanıtı `.response.bin` olarak da korunur; yalnızca boyutu ve türü doğrulanmış zarfın içindeki PDF çıkarılır. ISCTR ihraç PDF'sinde metin katmanı bulunmadığından, okunmuş nominal kanıtı gibi kullanılmadı.

Tekrar üretme:

```powershell
python -m pip install -r requirements-capital-evidence.txt
python -m scripts.research.collect_kap_capital_evidence support
python -m scripts.research.build_capital_timeline discrepancies
python -m pytest -q
```

İlk komut yalnızca PDF destek belgelerinin okunması için ek bağımlılığı kurar. Arşivleme komutu mevcut dosyaları kontrol eder; eksik belgeler için ağ kullanır. Yeni 403/429 yanıtında tekrar denemeden durur.

## Kalan doğrulama

Farkların nedenleri açıklanmıştır; kalan işler şirket tarihçesi boyunca eksiksiz olay kapsamı, piyasa yürürlük anları ve o tarihte bilinen nominal/grup kanıtlarıdır. ISCTR için ayrıca çok sınıflı değerleme politikası gerekir. Doğrulanmış ham fiyatlar da halen bekleniyor. Bu eksikler kapanmadan `verified_through` atanmaz ve değerleme rasyoları doğrulanmış sayılmaz.
