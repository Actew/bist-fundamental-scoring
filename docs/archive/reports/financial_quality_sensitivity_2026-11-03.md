# Finansal kalite skoru duyarlılık raporu

Sonraki güncelleme: TTM ölçüm bazı koruması ve FAVÖK uyarı aktarımı uygulandı. Güncel sonuçlar `docs/archive/reports/ttm_measurement_validation_2026-11-03.md` içindedir. Aşağıdaki 139 senaryo, bu korumadan önceki sürümün tarihsel incelemesidir; yeni politika altında üretilmiş sonuçlar gibi kullanılmamalıdır.

**İnceleme tarihi:** 3 Kasım 2026. **Dönem:** 23 Ekim 2025–23 Ekim 2026, 13 aylık bilgi kesimi.

Mevcut skor, incelenen küçük ağırlık değişikliklerinde genel sıralamayı büyük ölçüde koruyor; buna rağmen beşinci hisse çevresindeki seçimler değişebiliyor. Daha belirgin bağımlılık veri yönteminde: yaklaşık FAVÖK veya farklı raporlardan kurulan TTM reddedildiğinde kullanılabilir şirket sayısı sert biçimde düşüyor. Bu nedenle ağırlıkları optimize etmekten önce TTM ölçüm bazını doğrulamak daha öncelikli görünüyor.

**139 senaryo** çalıştırıldı. Üretimdeki strateji, ham finansal veriler ve mevcut skor dosyaları değiştirilmedi. Bu çalışma getiri backtesti, en iyi ağırlık seçimi veya yatırım başarısı testi değildir.

## 1. Kapsam ve karşılaştırma yöntemi

- Sabit seçim evreni: 30 şirket. AGHOL, ALARK, DOHOL, KLGYO ve OZKGY yalnız emsal olarak kullanıldı.
- Başlangıç stratejisi: `financial_quality_v1`, dokuz finansal rasyo; değerleme rasyoları kapsam dışında.
- Temel sonuç: 390 şirket/ay kararının 261'i uygun, 129'u dışarıda; toplam 65 seçim kaydı.
- İlk olarak temel hesaplama mevcut üretim çıktısıyla şirket, tarih, durum, skor ve seçim düzeyinde aynen yeniden üretildi.
- Her senaryoda aynı finansal kesimler, raporlar, emsaller, üç geçerli gözlem koşulu ve eksik veri politikası kullanıldı. Dönem sonrasında yayımlanan veri eklenmedi.
- Her şirket ve senaryoda seçili, uygulanabilir oranların tamamı gerekli olmaya devam etti. Bir oran yalnız açıkça tanımlanan “oran çıkarma” senaryosunda bütün şirketler için stratejiden çıkarıldı.

“61/65 seçim korundu” ifadesi, aynı şirketin **aynı ayda** ilk beşte kalmasını ifade eder. 65 farklı hisse olduğu anlamına gelmez. İlk beşteki sıra değişse bile şirket kümesi aynıysa seçim korunmuş sayılır. Ortalama sıra korelasyonu, her ay iki senaryoda da uygun olan şirketlerin skor sıraları üzerinden, eşit skorlara ortalama sıra verilerek hesaplandı. Uygunluk kazanımı/kaybı ayrıca ölçüldü; boş karşılaştırmalara yapay korelasyon verilmedi.

Senaryo dağılımı:

| Grup | Sayı | Amaç |
|---|---:|---|
| Temel strateji | 1 | Üretim sonucunu yeniden üretmek |
| Tek ağırlık ±%25 | 18 | Dokuz ağırlığı tek tek değiştirmek |
| Birlikte ağırlık değişimi | 100 | Birden fazla ağırlığın birlikte değişimini görmek |
| Eşit rasyo / eşit kategori | 2 | Daha farklı ağırlık tasarımlarını kıyaslamak |
| Bir rasyoyu stratejiden çıkarmak | 9 | Her oranın puanlama ve uygunluk etkisini ayırmak |
| FAVÖK/TTM yöntem senaryoları | 9 | Yaklaşım ve kabul politikası bağımlılığını görmek |
| **Toplam** | **139** | **54.210 şirket kararı, 1.807 aylık karşılaştırma** |

Bir ağırlığın ±%25 değişimi göreli değişimdir: örneğin %15 → %11,25 veya %18,75. Diğer ağırlıklar kendi aralarındaki oran korunarak toplamı %100 yapar. Birlikte değişimde her başlangıç ağırlığı 0,75–1,25 arasında önceden belirlenmiş rastgele bir katsayıyla çarpıldı, ardından ağırlıklar normalize edildi. Bu ikinci yöntemde nihai her ağırlığın başlangıca uzaklığı mutlaka ±%25 içinde değildir. Tekrarlanabilirlik tohumu `20261103`; sonuçlara bakarak senaryo veya ağırlık seçilmedi. Decimal ağırlıklar 24 ondalıkta tutulup toplam tam bire tamamlandı.

## 2. Ağırlık hassasiyeti

### Tek ağırlığı değiştirmek

| Değiştirilen rasyo | Ağırlık −%25: korunan seçim | Ağırlık +%25: korunan seçim |
|---|---:|---:|
| ROE | 62/65 | 62/65 |
| ROA | 59/65 | 59/65 |
| Net kâr marjı | 65/65 | 65/65 |
| Hasılat büyümesi | 64/65 | 65/65 |
| Net kâr büyümesi | 59/65 | 59/65 |
| Cari oran | 65/65 | 63/65 |
| Finansal borç/özkaynak | 65/65 | 59/65 |
| Net borç/FAVÖK | 65/65 | 63/65 |
| Faaliyet nakdi/net kâr | 57/65 | 63/65 |

Bu 18 senaryoda uygunluk **261** olarak kaldı. Dolayısıyla seçim değişiklikleri eksik veriden değil, puanların ağırlıklandırılmasından kaynaklandı. En büyük değişim faaliyet nakdi/net kâr ağırlığı azaltıldığında: sekiz seçim kaydı değişti. ROA, net kâr büyümesi ve artırılan borç/özkaynak ağırlığı da belirgin etki yaptı.

Yüksek genel sıra benzerliği, ilk beşin her zaman aynı kalacağını göstermiyor. Bu testlerde tek ayda ilk beşin ikisi değişebildi. Net kâr marjındaki ağırlık değişimi ilk beş kümesini korusa da diğer şirketlerin skor ve sıraları değişti.

### Ağırlıkları birlikte değiştirmek

100 senaryoda:

- Uygunluk yine her senaryoda 261.
- Korunan seçim ortalaması **60,37/65**, yaklaşık **%92,88**.
- Aralık **56/65–65/65**: en fazla dokuz seçim kaydı değişti.
- Ortak uygun şirketlerin aylık sıra korelasyonunun senaryo ortalaması **0,9914**.
- 1.300 senaryo/ay gözleminin 847'sinde beş şirketin tamamı, 443'ünde dördü, 10'unda üçü korundu.
- Yalnız 10 ağırlık senaryosu 13 ayın tamamında aynı ilk beş kümesini korudu.

Bunlar tasarlanmış senaryolardaki gözlemlerdir; gelecekte aynı hisselerin seçilme olasılığı veya beklenen getiri değildir.

Seçilmiş tarihlerindeki dayanıklılığı düşük örnekler:

| Şirket | Temel stratejide seçildiği ay | Bu aylardaki 100 ağırlık denemesinden seçimin korunduğu kayıt |
|---|---:|---:|
| TTKOM | 3 | 109/300 — %36,3 |
| YKBNK | 3 | 201/300 — %67,0 |
| GARAN | 10 | 884/1.000 — %88,4 |
| ASELS | 8 | 749/800 — %93,6 |
| ASTOR | 2 | 195/200 — %97,5 |

KOZAL, ENKAI ve TUPRS temel stratejide seçildikleri ayların bu ağırlık denemelerinde seçimlerini korudu. Bu sonuç şirketlerin mutlak olarak daha güvenli olduğu anlamına gelmez; yalnız bu skorun seçime karşı hassasiyetidir. ASTOR'un diğer tarihlerdeki eksik verileri giderilmiş sayılmadı.

### Seçim eşiğine yakın aylar

Temel stratejide beşinci ve altıncı şirketin skor farkı:

| Kesim | Beşinci | Altıncı | Fark, skor puanı |
|---|---|---|---:|
| Şubat 2026 | TTKOM | ASTOR | 0,4413 |
| Mart 2026 | TTKOM | GARAN | 0,5080 |
| Nisan 2026 | TTKOM | GARAN | 0,5080 |
| Mayıs 2026 | ASELS | ENKAI | 0,6790 |

Küçük puan farkları, genel sıralama benzer kalsa bile ilk beş değişiminin nedenini açıklıyor. Bu farkları daha sonra kullanıcıya “seçim sınırına yakınlık” bilgisi olarak göstermek yararlı olur; bu çalışma yeni bir eşik veya tampon kuralı uygulamadı.

## 3. Daha farklı ağırlık tasarımları ve oran çıkarma

| Tasarım | Uygun şirket/ay | Korunan seçim | Aynı ilk beş kümesinin korunduğu ay |
|---|---:|---:|---:|
| Temel | 261 | 65/65 | 13 |
| Dokuz rasyoya eşit ağırlık | 261 | 58/65 | 8 |
| Beş kategoriye eşit ağırlık | 261 | 54/65 | 2 |
| Net kâr büyümesini çıkarmak | 300 | 46/65 | 0 |
| Faaliyet nakdi/net kârı çıkarmak | 271 | 56/65 | 6 |
| ROA'yı çıkarmak | 264 | 53/65 | 1 |
| Net borç/FAVÖK'ü çıkarmak | 261 | 64/65 | 12 |

Eşit kategori tasarımında kârlılık, büyüme, likidite, borçluluk ve nakit kalitesinin her biri %20 alır; kategori içindeki oranlar eşit bölüşür. Sektöre uygulanmayan oranlar yine çıkarılır. Örneğin banka/holding profilinde mevcut üç oranın temel etkin ağırlıkları 1/3 iken, bu tasarımda ROE ve ROA yaklaşık %28,57'şer, net kâr büyümesi %42,86 olur. Aynı nominal ağırlık değişiminin sektörler üzerindeki etkisi bu nedenle farklıdır.

Net kâr büyümesini çıkarmak 39 ek şirket/ay kararını uygun yapıyor. Burada sadece puan değil, zorunlu geçiş koşulu da kaldırılmış oluyor. “Daha çok şirket geldi, strateji iyileşti” sonucu çıkarılamaz. Bu inceleme önceki dönem zararı ve geçersiz payda politikasının etkisini görünür kılıyor. Oranı çıkarmak, eksik/negatif veriye göre şirket bazında ağırlık dağıtmakla aynı işlem değildir.

Net borç/FAVÖK'ü bütünüyle kaldırmak yalnız bir seçim kaydını değiştiriyor; bu oran mevcut ilk beş üzerinde sınırlı marjinal etkiye sahip. Ancak borç bilgisinin ekonomik olarak gereksiz olduğu veya gelecekte de etkisiz kalacağı kanıtlanmış değil.

## 4. Yaklaşık FAVÖK hassasiyeti

Mevcut motor FAVÖK'ü **TTM faaliyet kârı + TTM amortisman/itfa** olarak yaklaştırıyor. Şirketin raporladığı, dipnotla doğrulanmış özel FAVÖK tanımı olduğu varsayılmadı.

| Senaryo | Uygun şirket/ay | Korunan seçim | Üretilen seçim kaydı | Beş aday bulunamayan ay |
|---|---:|---:|---:|---:|
| Temel | 261 | 65/65 | 65 | 0 |
| Her şirketin FAVÖK'ünü %20 azaltmak | 261 | 65/65 | 65 | 0 |
| Her şirketin FAVÖK'ünü %20 artırmak | 261 | 65/65 | 65 | 0 |
| Temel ilk beşe ters yönde ±%20 stres | 261 | 65/65 | 65 | 0 |
| Temel ilk beşe olumlu yönde ±%20 stres | 261 | 65/65 | 65 | 0 |
| Paydada amortismanı çıkarmak: faaliyet kârı teşhisi | 244 | 65/65 | 65 | 0 |
| Yaklaşık FAVÖK'ü kabul etmemek | 59 | 23/65 | 59 | 6 |

**Ortak ölçek testi matematiksel kontroldür.** Tüm pozitif FAVÖK paydalarını aynı pozitif katsayıyla çarpmak net borç/FAVÖK sırasını korur; negatif oranların skorda sıfıra doygunlaşması da korunur. Bu yüzden ilk iki stresin sıfır etki vermesi FAVÖK'ün doğru olduğuna kanıt değildir.

Şirkete göre farklı streslerde, o tarih için temel ilk beşteki şirketlerin FAVÖK'ü %20 düşürüldü, diğer seçim şirketleri ve karşılaştırma şirketlerininki %20 artırıldı; ters senaryo da çalıştırıldı. Pozitif net borçta ilk durum aleyhte, ikinci durum lehte çalışır. Negatif net borçtaki doygunluk nedeniyle bu adlandırma her şirket için daha kötü/daha iyi ekonomik durum iddiası değildir. Gelecek ayın seçimi veya getirisi kullanılmadı.

Bu iki hedefli streste ilk beş korunurken skorlar değişti; en büyük mutlak değişim sırasıyla yaklaşık **1,47** ve **1,39** puan. Temel ilk beşte net borç/FAVÖK'ün uygulanabildiği 42 şirket/ay gözleminin **28'i net nakitte** ve oranı puanlamada sıfıra doygunlaşıyor. Bu, sınırlı FAVÖK etkisinin bir açıklaması. Kalan 23 seçim kaydında oran sektör profili nedeniyle zaten kullanılmıyor.

Amortismanı çıkarmak gerçek bir alternatif FAVÖK değildir; net borç/faaliyet kârı teşhisidir. Bu sert denemede MGROS'un 13, TOASO'nun dört uygun kesimi geçersiz payda nedeniyle kaybedildi. İlk beşin korunması bu kapsam kaybını gizleyebilirdi; uygunluk sayısı bu yüzden ayrıca raporlandı.

Yaklaşık FAVÖK'ü reddetme senaryosu, net borç/FAVÖK'ü stratejiden çıkarmaz. Oran gerekli kalır, ancak doğrulanmış girdi olmadığı için ilgili şirketler dışlanır. **202 uygun şirket/ay kaydı kaybediliyor.** Hayatta kalan şirketlerin puanlarının aynı kalması, bütün modelin dayanıklı olduğu anlamına gelmiyor; ağırlıkla banka/holding profilleri kalıyor ve altı ayda beş aday bulunamıyor.

## 5. TTM yaklaşımı ve ölçüm bazına bağımlılık

Mevcut TTM yöntemi ara dönemlerde esas olarak:

`Cari YTD + önceki yıl sonu FY − önceki yıl aynı dönem YTD`

şeklinde çalışıyor. Bir dönem eksikse aynı dosyadaki doğrulanmış karşılaştırma veya önceden incelenmiş özel kaynak kullanımları da var. Büyüme oranları bu araştırmada TTM'ye dönüştürülmedi; mevcut aynı dosya YTD karşılaştırmaları korundu.

### Kabul politikasını sıkılaştırmak

| Politika | Uygun şirket/ay | Kaybedilen uygun karar | Üretilen seçim | Beş aday bulunamayan ay |
|---|---:|---:|---:|---:|
| Temel | 261 | 0 | 65 | 0 |
| Farklı raporlardan kurulan TTM'yi reddetmek | 53 | 208 | 15 | 10 |
| Hem bu TTM'yi hem yaklaşık FAVÖK'ü reddetmek | 14 | 247 | 14 | 11 |

TTM reddi senaryosunda on ayda hiç uygun şirket kalmadı. Şubat 2026'da 11, Mart ve Nisan'da 21'er uygun şirket kaldı; yıl sonu raporlarının tek başına FY olarak kullanılabilmesi bu deseni açıklıyor. Her yıl sonu raporunun aynı tarihte yayımlandığı varsayılmadı.

Bu test yalnız farklı raporları birleştiren TTM'yi kısıtlıyor. ROE/ROA'daki farklı raporlardan alınmış ortalama bilanço bakiyeleri için ayrı bir yasak uygulanmadı. Hayatta kalan 53 kararın bütün ölçüm sorunlarından arındırıldığı söylenemez.

Temelde uygun 261 şirket/ay gözleminde ROE ve ROA'nın her birinde **207** farklı rapor TTM bağımlılığı var. Net borç/FAVÖK dahil sanayi/GYO oranlarının uygun 202 gözlemindeki ilgili TTM bağımlılığı **163** gözlemde bulunuyor. Dolayısıyla TTM yaklaşımı yalnız borç oranını etkilemiyor; kârlılık ve nakit kalitesi skorlarının da önemli bir girdisi.

### Önceki YTD için cari dosyadaki karşılaştırmayı öncelemek

Ayrı bir teşhiste, mevcut eski dosya YTD'si yerine tarih/kapsam/kalem/birim bilgisi doğrulanmış cari dosya karşılaştırması önceliklendirildi. Önceki FY yine o tarihte erişilebilir kendi raporundan alındı. Geçerli karşılaştırma yoksa temel değer korundu; veri tahmin edilmedi. Ana ortaklık net kârı ile toplam net kâr aynı işlemde karıştırılmadı.

Sonuç: uygun karar **261 → 257**, korunan seçim **61/65**. Ortak uygun şirketlerde aylık sıra korelasyonu ortalama **0,9887**; en büyük skor değişimi **16,67** puan. EKGYO'nun Kasım 2025–Şubat 2026 arasındaki dört kesimi nakit/kâr emsal sayısı yetersiz kaldığı için dışarı çıktı. Bir şirketin sonucu, kendi oranı değişmese de emsal oranları değiştiğinde etkilenebiliyor.

| Kesim | İlk beşten çıkan | İlk beşe giren |
|---|---|---|
| Ekim 2025 | KCHOL | TTKOM |
| Şubat 2026 | TTKOM | ASTOR |
| Eylül 2026 | ASTOR | GUBRF |
| Ekim 2026 | ASTOR | GUBRF |

Bu senaryo **doğru veya tam enflasyon düzeltilmiş TTM çözümü değildir**. Önceki FY'nin satın alma gücü tarihi hâlâ ayrı olabilir. Farklı sonuçlar enflasyon düzeltmesi, yeniden sınıflandırma veya yeniden sunum gibi nedenlerden kaynaklanabilir; bu çalışma her farkın muhasebesel nedenini tek tek ayırmadı.

IAS 29, uygulandığı tablolarda karşılaştırmalar dahil tutarların raporlama sonundaki ölçüm birimiyle ifade edilmesini öngörüyor. Aynı para biriminin “TRY” olması bu ölçüm birimlerinin eşitliğini tek başına göstermiyor. Bu ilke için [IFRS Foundation'ın resmî IAS 29 açıklaması](https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/) esas alındı. Kaynak kodunda TTM bileşenleri arasında genel bir fiyat endeksiyle ortak baza getirme veya ortak satın alma gücü tarihini doğrulama katmanı bulunmadığı için, bu eksikliği **yöntemsel doğrulama ihtiyacı** olarak değerlendiriyorum. Bu değerlendirme bütün şirketlerin aynı enflasyon muhasebesi kapsamına girdiği varsayımına dayanmıyor; rapor bazında uygulanabilirlik gerekli.

## 6. Tespit edilen uyarı aktarımı eksikliği

Mevcut rasyo motoru `CROSS_RELEASE_TTM` bayrağını doğrudan girdilerin hesaplama bazından üretiyor. Net borç/FAVÖK'te doğrudan FAVÖK girdisinin baz adı `operating_profit_plus_depreciation`; alttaki faaliyet kârı ve amortismanın TTM kaynağı üst seviyede görünmeyebiliyor.

Analiz, bu iki alt girdiyi de izledi. OK durumundaki **220 rasyo/ay kaydında** TTM bağımlılığı vardı ancak doğrudan uyarı yoktu: seçim evreninde 209, emsal şirketlerde 11. Bunların tamamı net borç/FAVÖK kaydıdır. Bu sayı şirket veya benzersiz rapor sayısı değildir; ayrıca başka oranı nedeniyle skordan dışlanan şirketlerin geçerli oranlarını da içerir.

Araştırmadaki sıkı TTM senaryoları bu eksik bayrağa güvenmedi ve alt bağımlılıkları doğrudan kontrol etti. Üretim motorundaki bayrak aktarımı bu görevde değiştirilmedi; sayısal sonuç değişmeden düzeltilebilecek, sonraki iş için somut bir izlenebilirlik eksiği olarak bırakıldı. Tek başına uyarının görünmemesi, sayısal oranın hatalı olduğuna kanıt değildir.

## 7. Önerilen sıra

1. **Önce kaynak ve ölçüm bazını tamamla:** FAVÖK alt bileşenlerinin TTM uyarısını üst rasyoya taşı; her TTM ve ortalama bilanço bileşeninde ölçüm tarihi, enflasyon muhasebesi durumu, para birimi ve yeniden sunum bazını takip et.
2. **TTM'yi aynı baza getiren kuralı doğrula:** Mümkünse aynı dosyada raporlanmış bileşenler; aksi halde o tarihte bilinen, kaynakla doğrulanmış yeniden ifade katsayıları ve yöntem. Sonradan yayımlanmış düzeltmeler geçmişe taşınmamalı. Doğrulanamayan birleşimler ayrıca işaretlenmeli veya seçilmiş sıkı stratejide reddedilmeli.
3. **Aynı 139 senaryoyu tekrar çalıştır:** Yeni yöntem ile mevcut yöntem arasındaki farkı ölç. “Karşılaştırmalı sütun önceliği” denemesini doğrudan üretim düzeltmesi olarak geçirme.
4. **Ağırlıkları şimdilik başlangıç sürümünde koru:** Eşit veya farklı ağırlığın daha çok kazandırdığına ilişkin kanıt yok. Veri yöntemi sabitlenince ilişkili kârlılık/büyüme oranları ve sektör etkin ağırlıkları ayrı incelenebilir.
5. **Fiyat doğrulamasından sonra getiri testi:** İşlem takvimi, masraflar, temettü/sermaye olayları ve portföy kurallarıyla; farklı tarih aralıklarında ayrı değerlendirme yap. Bu 13 ayda en iyi görünen ağırlığı seçip aynı aylarla başarı iddiası kurma.

Finansal kalite sıralaması, bu test edilen ağırlık aralığında genel olarak benzer kalıyor. Seçim sınırları ve veri kabul kuralları ise belirgin etki yapıyor. Şu aşamada daha farklı ağırlık aramak yerine TTM'nin ortak ölçüm bazını doğrulamak daha yararlı bir sonraki iştir.

## 8. Dosyalar, testler ve tekrar çalıştırma

Yeni uygulama dosyaları:

- `src/services/score_sensitivity.py`: araştırma için ayrı snapshot dönüşümleri, ağırlık senaryoları ve karşılaştırma ölçüleri.
- `scripts/research/analyze_score_sensitivity.py`: 139 senaryoyu mevcut KAP arşivinden üretir.
- `scripts/research/analyze_score_sensitivity.py audit`: kaynak/ayar özetleri, matris bütünlüğü, gelecek veri kontrolü, ağırlık senaryolarında değişmeyen uygunluk, seçim evreni ve başarısız skor kontrolleri. Eski yönlendirme dosyası 15 Kasım'da kaldırıldı.
- `tests/test_score_sensitivity.py`: bağımsız sayısal örneklerde ağırlık toplamı, alt TTM bağımlılığı, sıfır/negatif payda korunması, karşılaştırmalı dönem/birim/kapsam/yayımlanma kontrolleri ve karşılaştırma ölçüleri.

**175 test ve 148 alt test geçti.** Çıktı denetimi de geçti: 54.210 kararın tamamı sabit seçim evreninde; dışlanan şirketlere sayısal skor verilmedi; fiyat veya gelecek rapor eklenmedi. Kaynak kodu, manifest ve ayar dosyalarının SHA-256 özetleri kaydedildi. Üretim strateji dosyası başlangıç özetiyle aynı kaldı.

Çıktılar `outputs/score_sensitivity/` altında, pandas ile okunabilir CSV biçimindedir:

| Dosya | İçerik |
|---|---|
| `scenario_summary.csv` | 139 senaryonun toplu etkisi |
| `monthly_comparisons.csv` | Her ay seçim, uygunluk, skor ve sıra farkları |
| `company_decisions.csv` | Her senaryo/tarih/şirket için skor, gerekçe, sıralama ve seçim |
| `company_selection_stability.csv` | 100 birlikte ağırlık değişiminde tarih bazında seçim sıklığı |
| `baseline_top5_boundary.csv` | Beşinci/altıncı şirket ve skor farkı |
| `baseline_metric_inputs.csv` | Temel metrik değerleri, hesaplama bazları ve kaynakları |
| `dependency_audit.csv` | FAVÖK ve TTM bağımlılıkları; seçim/emsal ayrımı |
| `transitive_ttm_flag_gaps.csv` | Eksik üst seviye uyarının 220 ayrıntılı kaydı |
| `changed_metrics.csv`, `changed_ratios.csv` | Yöntem senaryolarının sayısal/durum farkları ve kaynakları |
| `selection_frequency.csv` | Senaryo grubuna göre toplu seçim sıklığı |
| `strategies/` | Her senaryonun ayrı ağırlık ve ayar dosyası |
| `run_manifest.json`, `audit_summary.json` | Tekrarlanabilirlik ve denetim özetleri |

Stresle değiştirilmiş metrikler resmî KAP verisi gibi sunulmaz; dosyalar senaryo kimliği ve araştırma bayrağı taşır. Ham KAP tablolarına yazılmazlar. Çıktı dizini Git dışında tutuluyor; bu rapor ve kodun paylaşılması hesaplama arşivini otomatik paylaşmaz.

```powershell
.\.venv\Scripts\python.exe -m scripts.analyze_score_sensitivity
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity audit
.\.venv\Scripts\python.exe -m pytest -q
```

Sınırlamalar: 13 aylık kesimler birbirinden bağımsız deneyler değildir; bazı aylarda aynı rapor ve seçim tekrar eder. Emsal grupları geniş, bazıları küçüktür. ASTOR'un durdurulan araştırması, değerleme girdilerinin doğrulanması ve DSTKF/havayolu emsal sorunları bu çalışmayla çözülmedi. Seçim koruma oranı kâr, risk, işlem maliyeti veya geleceğe ilişkin güven aralığı değildir.
