# KAP sermaye ve pay adedi incelemesi

**2 Kasım 2026 devamı:** [güncel indirme ve sermaye tarihçesi raporu](kap_capital_progress_2026-11-02.md). 100 yeni aday HTML indirildi; geniş listede 191/263 mevcut, 72 eski belge eksik. Yeni HTTP 429'da istekler durdu. Backtest penceresindeki 60 aday HTML mevcut. SASA'nın MKK kaydi ihraç, şirket işlemi, tescil ve endeks tarihleri ayrı uzlaştırıldı. Üç artırımın daha erken MKK bilgileri tarihçeye bağlandı. 127 test ve 112 alt test geçti; tam pay adedi doğrulaması açık.

31 Ekim 2026. Fiyat paketi ücreti araştırması beklemede; bu çalışma bağımsız KAP sermaye kanıtlarını toplar.

En güncel devam: [sermaye zaman çizelgesi ve çok sınıflı değerleme](../../capital_timeline_and_multiclass.md). Katalog 1.2.0; 122 test ve 112 alt test. Dört yeni sorgu yanıtı arşivlendi; genişletilmiş şirket/Borsa/MKK aday listesinde 91 belge mevcut, 172 belge eksik. Yeni HTTP 429 nedeniyle indirme durdu. ISCTR motoru A/B/C toplamına bağlandı; ISATR fiyat kapsamı yetersiz olduğu için gerçek sonuçlar açılmadı. Aşağıdaki 183/183 sayısı önceki dar indeksin tamamlanmış indirmeleridir; yeni aday listesiyle karıştırılmamalıdır.

Son devam çalışması: ISCTR, SAHOL, SASA ve ULKER farklılıklarının nedenleri incelendi; dört şirket için 16 tescil/sürüm gözlemi, 52 aylık inceleme satırı ve iki ek SASA tamamlanma kanıtı üretildi. Sekiz resmî destek belgesi arşivlendi. Güncel test sonucu 108 test ve 107 alt testtir. Pay adedi doğrulaması henüz tamamlanmadı. Ayrıntılar: [dört şirket inceleme raporu](four_company_capital_review.md).

## Tamamlanan işler

- Yerel KAP sorgu önbelleğinden, kaynakları değiştirmeden ve bildirim kimliğiyle tekilleştirerek sermaye, birleşme ve bölünme bildirimleri indekslendi.
- 19 şirket için 183 aday bildirim bulundu. Bu indeks eski sorguların birleşimidir; eksiksiz dönem kapsamı veya diğer şirketlerde işlem yapılmadığı kanıtı değildir.
- Önceki çalışmadan kalan 84 belge bu devam çalışmasında indirildi; 183/183 resmî HTML arşivlendi. Bu indirme turunda HTTP 429 veya 403 alınmadı. PDF ekleri bu sayıya dahil değildir.
- Önceki HTTP 429 sonrasında indirme durdurulmuştu. Toplayıcı yeni hız sınırı yanıtlarında Retry-After bilgisini kaydeder ve belirtilen süre öncesi yeni indirmeye izin vermez.
- 183 dosyanın SHA-256 özeti manifestle karşılaştırıldı; uyuşmazlık yok. 125 belgede sermaye alanları, 58 belgede başlığı ve aritmetik eşitliği kontrol edilen birleşme toplam tablosu ayrıştırıldı. Alanların okunabilmesi, sermaye olayının yürürlüğe girdiğinin veya tüm tarihçenin doğrulandığının kanıtı değildir.
- Birleşme tescil tarihi ayrı tutulur; doğrudan sermaye tescil tarihi yerine geçirilmez. Önceki sürümler ve düzeltme işareti korunur. 99 test ve 107 alt test geçti.
- Mevcut sermaye, hedef sermaye, tescil, hak kullanım başlangıcı, sermaye artırım tarihi, SPK onayı ve pay grubu satırları ayrı tutulur. Başvuru veya hedef sermaye otomatik olarak yürürlükteki sermaye sayılmaz.
- 30 şirket için aday sermaye, KAP bilançosu ve arşivdeki son tescilli bildirim karşılaştırması üretildi.

## Bulgular

Bilanço karşılaştırmasındaki önceki 13 farklılık, 6 sunum hassasiyeti incelemesi ve 7 daha büyük fark olarak ayrıldı. Sunum biriminden küçük fark eşit veya doğrulanmış sayılmaz; kaynak tutar değişmez.

- AEFES: 1452073 numaralı bildirimde 5.921.052.630 TL hedef/tescilli sermaye bulunuyor. Aday tutar bu belgeyle tam eşleşiyor. Tescil 24 Haziran 2025, bedelsiz hak kullanım başlangıcı 26 Haziran 2025; iki tarih birleştirilmedi. Kaynak: https://www.kap.org.tr/tr/Bildirim/1452073
- SASA: 1643990 numaralı bildirimde mevcut sermaye 47.040.878.514,69 TL, hedef sermaye 52.501.931.146,27 TL. Artırım ve tescil tarihleri farklı; eski aday tutar bu kayıtla uyuşmuyor. Kaynak: https://www.kap.org.tr/tr/Bildirim/1643990
- ISCTR: arşivdeki tescilli hedef 25.000.000.000 TL; aday tutar 24.999.970.000 TL. Farkın yanında çok pay gruplu şirket değerlemesi de çözülmeli.
- Migros: 2025 H1 dipnotunda nominal sermaye ve geri alınmış paylar ayrı kalemlerdir. Eski 178.030.000 TL tutarı için tarihsel esas sözleşme kaydı da var; bu nedenle farkın sadece geri alınmış paylardan kaynaklandığı varsayılmaz. Kaynaklar: https://www.kap.org.tr/tr/api/file/download/4028328d98455cf601989f0872c72e3d ve https://www.kap.org.tr/tr/api/file/download/4028328d63530eab0163f9868c214cbe
- SAHOL: 2025 Q3 faaliyet raporunda hukuki pay nominali 1 kuruş olarak açıklanır. Fiyata karşılık gelen nominal birim ayrıca doğrulanmadan hukuki pay adedi piyasa değeri çarpanı olarak kullanılamaz. Kaynak: https://www.kap.org.tr/tr/api/file/download/4028328d998eebe8019a4e9ef3c418a5

Güncellenen arşivde sermaye tescil alanı ve hedef tutarı bulunan 13 şirketin 9'unda aday sermaye, son yayımlanan tescilli hedef gözlemiyle tam eşleşti; ISCTR, SAHOL, SASA ve ULKER farklı. 17 şirket için bu koşulları sağlayan sermaye tescil gözlemi bulunmadı. Birleşme tescil alanları ayrıca saklanır. Bu, tüm zaman aralığındaki pay sayısının doğrulandığı anlamına gelmez. Kaynak tarihleri ve yürürlük kapsamı incelenmeden fiyatla çarpılmaz.

- SAHOL: 1246428 numaralı belgede 15 Ocak 2024 sermaye tescili ve 2.100.375.969,18 TL hedef görülür; aday 1.900.000.000 TL ile farklıdır. Kaynak: https://www.kap.org.tr/tr/Bildirim/1246428
- ULKER: 1190543 numaralı belgede 31 Ağustos 2023 sermaye tescili ve 369.275.855 TL hedef görülür; aday 268.600.000 TL ile farklıdır. Kaynak: https://www.kap.org.tr/tr/Bildirim/1190543

İndekste hiç aday bildirimi bulunmayan 11 şirket: AKBNK, EKGYO, ENKAI, GARAN, KRDMD, MGROS, PETKM, SISE, THYAO, TTKOM, YKBNK. Bu liste bu şirketlerde sermaye işlemi olmadığını göstermez; keşif kapsamı eksikliğini gösterir.

## Hesaplama koruması

Hukuki pay nominali, fiyatın temsil ettiği nominal birim ve şirket/pay grubu kapsamı veri modelinde ayrıldı. VERIFIED kayıtları hem birim hem kapsam kanıtı gerektirir. Tek pay grubu miktarı veya hukuki pay adedi yanlışlıkla tek fiyatlı şirket değeri olarak onaylanamaz. 1 kuruş hukuki pay nominali olan bir şirkette 1 TL kotasyon birimi için 100 kat fazla piyasa değeri üretilmesini önleyen test eklendi.

Hiçbir kayıt bu çalışmada VERIFIED durumuna yükseltilmedi. Kaynak fiyatlar ve pay tarihçesi değiştirilmedi; doğrulanmamış girdiler değerleme rasyolarında bloke edilmeye devam eder.

## Çıktılar ve devam

- outputs/kap_capital_evidence/notice_manifest.csv: 183 bildirim, durum ve kaynak bağlantıları.
- outputs/kap_capital_evidence/notices/: 183 ham HTML, SHA-256 özetleri ve extracted.json kayıtları.
- outputs/kap_capital_evidence/company_reconciliation.csv: 30 şirketin karşılaştırması ve eksik kanıtları.
- scripts/research/collect_kap_capital_evidence.py: --download olmadan çevrimdışı indeksi ve belgeleri işler.
- scripts.research.build_capital_timeline reconcile: karşılaştırma raporunu yeniden üretir.

Kalan işler: önbellek dışındaki başlangıç sermayesini ve birleşmeleri bulmak; hukuki pay/işlem birimi ve grup dağılımını belgelemek; olay tarihlerini eksiksiz bir zaman çizelgesinde birleştirmek. İndekslenen 183 belge içinde indirme eksiği kalmadı; indeks kapsamı eksiksiz arşiv anlamına gelmez. Dönemde yeni işlem olmadığını destekleyen yeterli kapsam kanıtı olmadan verified_through tarihi verilmez.
