# BistScoring — MVP ve öğrenme yol haritası

Plan tarihi: **11 Kasım 2026**.

**12 Kasım durum notu:** Buradaki başlangıç değerlendirmesi ve öğrenme adımları
tarihsel plan olarak korunuyor. Portföy/getiri motoru ve strateji karşılaştırması
daha sonra eklendi. Güncel uygulama durumu için [teslim planını](../mvp_delivery_plan.md),
çalıştırma için [proje rehberini](../../README.md) kullanın. Başlangıçta eksik görülen
işler bugünün durum listesi değildir.

**Kişisel çalışma düzeni güncellemesi:** Syntax değerlendirmesi ve haftada 7 gün,
günde 2 saat çalışma tercihi sonrasında öğrenme planı
[Kod sahipliği planı](bistscoring_kod_sahipligi_plani.md) ile ayrıntılandırıldı.
Bu belgedeki 10–12 oturum ürün iş sırasını gösterir; bütün ileri yapıları öğrenip
uygulamayı bağımsız yeniden yazabilmenin süresi olarak kullanılmaz. Öğrenme
sırası ve günlük/haftalık düzen için kişisel plan esas alınır.

Bu plan iki sonucu birlikte hedefler: çalışan bir MVP teslim etmek ve proje
sahibinin kodu açıklayabilmesi, küçük değişiklikleri bağımsız yapabilmesi.
Uygulamayı tamamlamak, bütün kodun öğrenilmesini beklemeyecek. Öğrenme görevleri
gerçek teslim işlerinin küçük parçaları olacak.

## 1. Başlangıç durumu ve kanıt sınırı

Bu durum tespiti kaynak kodu, proje belgeleri ve yerel kayıtlı çıktılara dayanır.
Bu plan hazırlanırken canlı PostgreSQL kayıtları yeniden sayılmadı, skorlar
yeniden üretilmedi ve testler yeniden çalıştırılmadı. Önceki test sonuçları
bugünkü doğrulama gibi sunulmaz.

| Alan | İncelemede görülen durum | Yol haritasındaki karşılığı |
|---|---|---|
| KAP / DataStore aktarımı | Okuyucular, modeller ve aktarım servisleri mevcut | Baştan yazmak yerine mevcut hattı doğrula |
| PostgreSQL bağlantısı | SQLAlchemy bağlantısı ve modeller mevcut | Kurulum ve çalıştırma denetimine dahil et |
| Finansal veri işleme | Kalem eşleştirme, sayı normalizasyonu, tarih ve ölçüm kontrolleri mevcut | Öğrenmede tek örnek üzerinden izle |
| Rasyo hesaplama | 13 rasyolu katalog ve hesap motoru mevcut | Yeni API'de aynı motoru kullan |
| Finansal kalite skoru | Ayrı strateji ve testler mevcut | Kurallarını ve önceki sonuçlarını koru |
| Dengeli araştırma skoru | Kayıtlı çıktıda 13 kesit, 5.070 rasyo sonucu, 390 şirket kararı ve 65 seçim var | MVP araştırma akışının mevcut başlangıcı |
| Günlük fiyatlar | Aktarım mevcut; 8 Kasım kaydı 7.560 satır bildiriyor | Satır varlığını işlem/getiri uygunluğu sanma |
| Fiyat / şirket işlemleri uygunluğu | Belgeler tamamlanmamış doğrulamalar gösteriyor | Portföy çalıştırmasının ilk karar noktası |
| Portföy ve getiri motoru | İncelenen uygulamada tamamlanmış akış bulunmadı | Ana geliştirme işi |
| API ve sonuç ekranı | İncelenen uygulamada yok; `main.py` bağlantı kontrolü yapıyor | İnce bir sunum katmanı ekle |
| Testler | Finansal kuralları kapsayan mevcut testler var | Yeni davranışları ve uçtan uca akışı ekle |

Kaynaklar:

- [Önceki teslim planı](../mvp_delivery_plan.md)
- [Dengeli araştırma stratejisi](../research_balanced_strategy.md)
- [Veritabanı bağlantılı rasyo motoru](../database_ratio_engine.md)
- [DataStore kimlik ve kapsam kaydı](../archive/reports/datastore_kozal_identity_2026-11-08.md)
- [Piyasa verisi doğrulama sınırları](../archive/reports/market_validation_report.md)
- Yerel çıktı: `outputs/research_balanced_scores_20261108/summary.json`

Kayıtlı araştırma çıktısı açıkça `research_only=true`,
`historical_validated=false`, `returns_backtest=false` diyor.
**Skor ve seçim üretmek, getiri simülasyonu yapmak ve tarihsel kullanılabilirliği
doğrulamak farklı tamamlanma koşullarıdır.**

## 2. MVP'nin teslim sınırı

### Kullanıcının yapabilecekleri

1. Sabit 30 şirket için Ekim 2025–Ekim 2026 arasındaki 13 seçim kesitini açmak.
2. Ay ve şirket seçerek rasyoları, skoru, veri kapsamını ve seçim durumunu görmek.
3. Bir şirketin neden seçildiğini veya dışlandığını izlemek.
4. İlk beş seçimden kuralları açık bir portföy simülasyonu üretmek.
5. İşlemleri, nakdi, maliyetleri, portföy değerini ve getiriyi incelemek.
6. Kaynak tarihini ve araştırma/doğrulama durumunu sonuçla birlikte görmek.
7. Sonuçları dışa aktarmak ve aynı girdilerle yeniden üretebilmek.

### Teslim biçimi

Yerelde çalışan uygulama: tek çalıştırma girişi, mevcut veritabanı ve yerel
arşivler, salt okunur API, sade bir sonuç ekranı, CSV/JSON raporları ve kurulum
belgesi. İlk sürüm için internetten yayınlama veya kullanıcı hesabı gerekmez.

Araştırma verisi kullanılıyorsa simülasyon da araştırma/senaryo olarak etiketlenir.
İşlem motorunun çalışması, bilinmeyen yayımlanma zamanlarını doğrulamaz.
Tarihsel doğrulanmış mod, gerekli kanıt yoksa uygun sonuç üretmez ve nedenini
gösterir; araştırma moduna sessizce geçmez.

### İlk sürüm dışında

Canlı emir, üyelik, ödeme, mobil uygulama, geniş tasarım çalışması, tüm BIST'e
genişleme, getiriye bakarak ağırlık optimizasyonu ve bütün eksik finansal
dipnotların tamamlanması kapsam dışıdır. ASTOR'un ertelenmiş tarihsel
araştırması bu plan nedeniyle yeniden açılmaz.

## 3. Mimari ve öğrenme sırası

Hedef akış:

```text
KAP / DataStore / belgelenmiş fiyat ve şirket işlemi kaynakları
                         |
            Okuma, kimlik eşleştirme, normalizasyon
                         |
             PostgreSQL / kaynak kayıtları
                         |
       Tarih, birim, kapsam ve kullanılabilirlik kontrolleri
                         |
                Mevcut rasyo motoru
                         |
      +------------------+-----------------------+
      |                                          |
Finansal kalite stratejisi             Dengeli araştırma stratejisi
      |                                          |
      +---------- Ayrı skor ve seçim çıktıları ---+
                         |
           Veri uygunluğu ve işlem kuralları [YENİ]
                         |
          Portföy / işlem / getiri motoru [YENİ]
                         |
       Çalışma kimliğiyle saklanan sonuçlar [GENİŞLETİLECEK]
                         |
              Salt okunur API [YENİ]
                         |
             Sonuç ekranı ve dışa aktarım [YENİ]
```

Her stratejinin sonuçları kendi kimliğiyle korunur. Araştırma değerleri mevcut
finansal kalite stratejisinin içine onaylı veri gibi sokulmaz.

İlk öğrenme, bu yapının tamamının ayrıntılı anlatımıyla başlamaz. Önce bir
şirketin bir ayına ait örnek izlenir. Ardından aynı örneğin sistemde geçtiği
katmanlar öğrenilir.

### Mevcut kodda başlıca duraklar

| Konu | Dosya / klasör |
|---|---|
| Uygulama girişi | `main.py` |
| Veritabanı bağlantısı | `src/database.py` |
| Finansal ve araştırma tabloları | `src/models.py`, `src/datastore_models.py` |
| Kaynakları okuma | `src/providers/` |
| Sayı ve kalem normalizasyonu | `src/normalization/` |
| Rasyo tanımı ve hesapları | `src/ratios/`, `config/ratio_definitions.toml` |
| Veritabanından rasyo üretimi | `src/services/database_ratios.py` |
| Finansal kalite skoru | `src/services/score_companies.py` |
| Araştırma skoru | `src/services/research_scoring.py` |
| Aylık araştırma üretimi | `scripts/build_research_scores.py` |
| İş kuralları | `config/` |
| Davranışın örnekleri | `tests/` |

## 4. İş bölümü ve günlük çalışma

**Benim sorumluluğum:** Büyük bağlantıları, tekrarlı işleri ve hassas hesaplama
parçalarını uygulamak; mevcut davranışı korumak; anlamlı kontrolleri çalıştırmak;
her değişikliğin nedenini ve kalan sınırlarını açıklamak.

**Senin sorumluluğun:** Her aşamada küçük bir gerçek görev yapmak; girdisini ve
çıktısını anlatmak; değişikliği çalıştırmak; ilgili testi yazmak veya tamamlamak;
aldığın hatayı ilk olarak kendin incelemek.

**Birlikte:** Küçük parçayı gözden geçirip çalışan projeye eklemek. Yalnızca
syntax hatalarını düzeltmek yetmez; iş kuralının doğru olup olmadığını konuşmak.

Bir öğrenme oturumu için başlangıç düzeni:

| Süre | Çalışma |
|---|---|
| 10 dakika | O günkü kullanıcı ihtiyacı, girdi ve beklenen sonuç |
| 15–20 dakika | İlgili küçük kod parçasını birlikte okuma |
| 25–35 dakika | Senin küçük değişikliği yazman |
| 15–20 dakika | Test, hata incelemesi ve açıklama |
| 5 dakika | Ne öğrendik, ne teslim ettik, ne açık kaldı? |

İlk benzer görevi ben örnekleyerek yaparım, ikincisinde iskeleti veririm,
üçüncüsünde sen yazarsın ve ben incelerim. Takıldığında önce ipucu veririm.
Bir öğrenme alıştırması uzarsa ana teslimin bağımsız işlerini ilerletiriz;
alıştırmayı daha küçük parçaya böleriz.

## 5. Aşamalar ve tamamlanma ölçütleri

### Aşama 1 — Başlangıcı sabitle ve küçük bir akışı anla

**Tahmin: 1–2 oturum.**

Ürün işleri:

- Mevcut çalıştırma girişlerini ve gerekli yerel girdileri listele.
- Mevcut testlerin o günkü sonucunu kaydet; çalışmayan kurulum adımlarını ayır.
- Kayıtlı 13 aylık çıktıların strateji, tarih ve veri durumunu kontrol et.
- Bir şirket / bir kesit için girdiden skora kadar örnek iz çıkar.
- Yeni çalışmaların eski sonuçları ezmeyeceği çıktı düzenini belirle.

Senin görevin:

- Küçük bir fonksiyonun parametrelerini, dönüşünü ve hata koşulunu anlat.
- Bir test çalıştır; beklenen sonuç ile gerçek sonucu karşılaştır.
- Bir giriş değerini değiştirip sonuç hakkında önce tahminde bulun.

Gerekli Python: fonksiyon, parametre, dönüş değeri, `if`, liste/sözlük, modül
okuma ve temel `Decimal` kullanımı. Konular yalnız ihtiyaç oldukça ele alınır.

**Bitti sayılır:** Mevcut başlangıç yeniden çalıştırılabilir; sen örnek akışta
hangi dosyanın hangi işi yaptığını gösterebilirsin. Mevcut test başarısızlıkları
varsa görünürdür ve ilgili aşamanın planına alınmıştır.

### Aşama 2 — Veri uygunluğu ve simülasyon kurallarını kesinleştir

**Tahmin: 1 oturum; kaynak/kanıt edinme süresi ayrıca.**

Ürün işleri:

- Günlük fiyatları şirket/tarih bazında incele; gözlenen gün sayısını bağımsız
  işlem takvimi kontrolünün yerine koyma.
- Ham / düzeltilmiş fiyat tanımını ve gerekli işlem fiyatının varlığını kontrol et.
- Temettü, bölünme, bedelsiz, bedelli ve kod değişimlerinin dönem içi kapsamını çıkar.
- Eksikleri `hesabı durduran`, `araştırma kısıtı`, `bilgilendirme` olarak ayır.
- Araştırma ve tarihsel doğrulanmış modun kullanabileceği girdileri açıkça belirle.
- İşlem günü, fiyat türü, maliyet, lot, nakit, temettü ve son tarih politikasını
  sürümlü bir ayar dosyasında tanımla.

Senin görevin:

- Kaynak tarihi, yayımlanma zamanı ve sisteme aktarım zamanını ayır.
- Eksik fiyat veya saat dilimi hatasının hangi kontrolde oluştuğunu bul.
- Küçük bir uygunluk kontrolü ve bir başarısızlık testi yaz.

Başlangıç işlem politikası: ayın 23'ü gün sonu sinyalinden sonraki ilk uygun
seans; açılış fiyatı kullanılacaksa doğrulanmış açılış verisi gerekir. Kapanış
kullanımı ayrı ve açık bir varsayım olur. Sinyali üreten aynı kapanışta gerçekleşme
varsayılmaz. Seans ve fiyat uygunluğu kanıtlanamıyorsa etkilenen sonuç blokelenir.

**Karar noktası:** Fiziksel fiyat/olay verisi yeterli değilse motor sentetik
örneklerle geliştirilir; gerçek dönem sonucu eksik/blokeli kalır. Kaynak
kullanılabilirliği belirsizse hesaplanabilen araştırma senaryosu ayrıca etiketlenir.
Skor ekranı çalışması sürer, fakat getiri akışı tamamlanmış sayılmaz.

**Bitti sayılır:** Her engelin şirketi, tarihi, etkisi, ihtiyaç duyduğu kanıt ve
sonraki işi belli; simülasyonun kullanacağı kurallar yazılıdır.

### Aşama 3 — Küçük portföy çekirdeğini kur

**Tahmin: 1–2 oturum.**

Ürün işleri:

- Önce iki hisse ve birkaç günlük sentetik veriyle çalış.
- Nakit, pozisyon adedi, alış, satış, işlem maliyeti ve günlük değerlemeyi kur.
- Para ve adet hassasiyetini, lot/yuvarlama ve nakit yetersizliği kurallarını uygula.
- Alımda maliyetin nakitten düştüğünü; satışta net tutarın nakde döndüğünü doğrula.

Senin görevin:

- İşlem tutarı ve maliyeti hesaplayan küçük fonksiyonu yaz.
- Normal durum, sıfır miktar ve geçersiz negatif girdi için test ekle.
- Para hesabında neden `Decimal` kullandığımızı açıkla.

**Bitti sayılır:** Elle hesaplanmış örnekle nakit, adet ve portföy değeri eşleşir.
Maliyetler dahil nakit eksiye düşmez; borçlanma veya açığa satış örtük oluşmaz.

### Aşama 4 — Aylık seçimleri ve şirket işlemlerini bağla

**Tahmin: 1–2 oturum.**

Ürün işleri:

- Aylık ilk beş seçimden hedef ağırlıkları oluştur.
- Varsayılan olarak her seçim için portföyün beşte birini hedefle; beşten az
  seçimde boş pay nakitte kalsın. Gerçekleşen ağırlıklar lot ve maliyetten etkilenir.
- Mevcut pozisyonları hedefle karşılaştır; gerekli satış ve alımları sırala.
- Fiyat kayması ve işlem maliyetini hem nakitte hem raporda göster.
- Dönemdeki şirket işlemlerini uygun yöntemle işle. Desteklenmeyen olayda hesabı
  açık gerekçeyle durdur; olayı yok sayarak devam etme.
- Ham fiyatla açık olay muhasebesi veya tanımı belgeli düzeltilmiş seri yöntemini
  seç; aynı temettü/bölünmeyi iki kez hesaba katma.
- Hak kazanma, yürürlük ve ödeme günlerini ayır; bedelli olaylar için nakit ve
  rüçhan politikasını gerektiğinde ayrıca uygula.
- Açık pozisyonda eksik fiyat olduğunda sessiz önceki fiyat doldurması yapma.
- Son seçimden sonra veri yoksa yeni getiri aralığı üretme.

Senin görevin:

- Aynı kalan, yeni giren ve çıkan hisseleri ayıran küçük parçayı yaz.
- Hafta sonuna gelen seçim tarihinin işlem gününü örnek üzerinden açıkla.
- Bölünme öncesi/sonrası servetin yalnız olay nedeniyle değişmediği testi incele.

**Bitti sayılır:** Seçimden işlem günlüğüne bağlantı kurulmuş; her işlem sinyal
zamanından sonra; nakit, maliyet ve olay muhasebesi elle doğrulanan örneklerle uyumlu.

### Aşama 5 — Getiri ve risk raporunu üret

**Tahmin: 1 oturum.**

Ürün işleri:

- Günlük portföy değeri ve nakit serisini üret.
- Dönem getirisi, toplam getiri, azami düşüş ve toplam maliyeti hesapla.
- Brüt/net karşılaştırmasını aynı işlemler için açık tanımla üret; farklı
  işlemlerle oluşan iki senaryoyu yalnız maliyet farkı gibi sunma.
- Araştırma statüsünü, veri kapsamını ve eksik dönemleri rapora taşı.
- Uygun karşılaştırma serisi varsa aynı tarih/fiyat-getiri esasıyla ekle.
  Yoksa karşılaştırmalı başarı iddiasını dışarıda bırak.

Senin görevin:

- Küçük bir getiri fonksiyonu ve azami düşüş örneği üzerinde çalış.
- Zarar eden portföy ile veri eksikliği nedeniyle hesaplanamayan sonucu ayır.
- Önceden elle hesapladığın değerleri testte beklenen sonuç olarak kullan.

**Bitti sayılır:** Raporun sayıları nakit/pozisyon/işlem günlüğünden izlenebilir.
Eksik sonuç yüzde sıfır olarak görünmez; tarihler gerçek veri sınırını aşmaz.

### Aşama 6 — Tek çalıştırma ve sonuç sözleşmesini kur

**Tahmin: 1 oturum.**

Ürün işleri:

- Hazırlama, kontrol, rasyo, skor, seçim, simülasyon ve raporu tek girişte birleştir.
- Mevcut formülleri tekrar yazma; mevcut servisleri çağır.
- Her çalışma için ayrı kimlik, ayar kopyası ve girdi manifestosu üret.
- Strateji sürümü, kaynak kimlikleri ve içerik özetleri sonuçla birlikte saklansın.
- Başarılı, kısmi ve blokeli çalışma durumlarını ayır; kullanıcıya kısa hata
  açıklaması, geliştiriciye hangi adımda bozulduğunu gösteren ayrıntı ver.
- Çıktı alanlarının adlarını, birimlerini, boş değerlerini ve anlamını belgele.

Senin görevin:

- Ana girişin servisleri nasıl sıraya koyduğunu anlat.
- Bir çıktı alanını kaynağından CSV/JSON dosyasına kadar takip et.
- Hata çıktısından bozulan adımı bul.

**Bitti sayılır:** Tek girişle yeni bir çıktı klasörü oluşur. Aynı girdiler/ayarlar
aynı iş sonuçlarını verir; çalışma kimliği ve üretim zamanı gibi alanlar bu
karşılaştırmanın dışında tutulur. Önceki çıktıların üzerine yazılmaz.

### Aşama 7 — Küçük salt okunur API'yi yaz

**Tahmin: 1 oturum.**

Önerilen ilk uçlar; bunlar mevcut değil, yapılacak sözleşme taslağıdır:

| Uç | Amaç |
|---|---|
| `GET /health` | Uygulama durumu |
| `GET /runs` | Üretilmiş çalışmalar |
| `GET /runs/{run_id}/scores?as_of=2026-10-23` | Kesitin şirket kararları |
| `GET /runs/{run_id}/companies/{code}?as_of=2026-10-23` | Bir şirketin karar ve rasyo ayrıntısı |
| `GET /runs/{run_id}/portfolio` | İşlemler, değer serisi ve rapor özeti |

API saklanmış sonuçları sunar; her istekte 13 aylık hesap başlatmaz. Şirket
ayrıntısı tam evrenle hesaplanmış aynı çalışmadan okunur; tek şirketle yeniden
emsal sıralaması yapılarak skor değiştirilmez.

Yanıtta çalışma kimliği, strateji, tarih, veri durumu ve araştırma etiketi
korunur. Sayısal hassasiyet ve boş değerlerin JSON gösterimi açıkça belirlenir.
Geçersiz tarih için anlaşılır istemci hatası; olmayan kayıt için bulunamadı
sonucu; sistem hatası için ayrı yanıt üretilir.

Senin görevin:

- İlk küçük ucu sıfırdan yaz; parametreyi al, servis/okuyucuyu çağır, yanıtı dön.
- Bilinen şirket, bilinmeyen şirket ve bozuk tarih için davranışı test et.
- İstek → parametre kontrolü → sonuç okuma → yanıt akışını anlat.

**Bitti sayılır:** İlk ucu yardımla da olsa sen yazmışsın; sonuç dosyası ile API
değerleri aynı; iş formülleri HTTP katmanına taşınmamış.

### Aşama 8 — Sade sonuç ekranı ve ilk bağımsız özellik

**Tahmin: 1 oturum.**

Ürün işleri:

- Çalışma ve ay seçimi, şirket/skor tablosu, ilk beş listesi ekle.
- Şirket ayrıntısında rasyo, kapsam ve dışlanma gerekçelerini göster.
- Portföy grafiği, getiri/maliyet özeti ve işlem tablosunu ekle.
- Kaynak ve araştırma durumunu görünür tut; boş sonuç ve hata durumlarını işle.
- Dışa aktarımı ekle; tablodaki ve indirilen dosyadaki sonuçlar tutarlı olsun.

Senin görevin:

- Bir uçtan uca alan ekle: örneğin `source_age_days` / kaynak kesitinin yaşı.
- Mevcut kaynak tarihini kullanarak servis/çıktı → API → ekran bağlantısını yap.
- Tarih hesabını ve boş kaynak tarihini test et.
- Bu alanın yayımlanma zamanını veya tarihsel kullanılabilirliği kanıtlamadığını
  açıklayabil.

Bu özellik mevcut tarihlerden türetilebiliyorsa yeni veritabanı sütunu açılmaz.
Kalıcı veri gerektiren sonraki bir özellikte model, göç ve aktarım adımları ayrıca
ele alınır.

**Bitti sayılır:** Kullanıcı ay/şirket seçip sonuçları görür; senin eklediğin alan
çalışan akışta görünür ve ilgili testlerle korunur.

### Aşama 9 — Uçtan uca doğrula ve teslim et

**Tahmin: 1–2 oturum.**

Ürün işleri:

- Küçük kontrollü veriyle tüm akışı baştan sona çalıştır.
- Gerçek dönem çalışmasında veri kapılarını ve hesaplanabilir aralığı doğrula.
- Mevcut finansal kuralların testlerini ve yeni akışın gerekli kontrollerini çalıştır.
- Temiz kurulum talimatlarını uygula; kaynak arşivlerinin ayrıca gerektiğini yaz.
- `.env.example`, gerekli komutlar, veri yerleri, sonuç yerleri ve bilinen
  sınırlamaları belgele; gizli bilgileri örnek belgelere koyma.
- API, ekran ve dışa aktarımın aynı çalışmayı gösterdiğini kontrol et.
- Çalışan yerel teslim paketini ve sürüm notunu hazırla. Uzak depoya gönderme veya
  yayınlama bu yol haritasının otomatik parçası değildir.

Senin görevin:

- Projeyi kurulum belgesinden çalıştır.
- Mimariyi 5–10 dakikada anlat.
- Hazır çözümü görmeden küçük endpoint/alan/test değişikliği yap.
- Sana verilen hatalı bir kod parçasının sorununu karşı örnekle göster, düzelt
  ve aynı hatayı yakalayan test ekle.

**Ürün bitti sayılır:** Bölüm 10'daki ürün teslim koşulları sağlanır.
**Öğrenme hedefi bitti sayılır:** Bölüm 11'deki görevler bağımsız yapılır.
Bu iki sonuç ayrı takip edilir; birindeki eksik diğerini tamamlanmış göstermez.

## 6. Önerilen oturum takvimi

Varsayım: günde 60–90 dakika aktif öğrenme ve inceleme. Uygulama/hesaplama ve
veri kontrolü ayrıca zaman gerektirebilir. Aşağıdaki sıra yaklaşık **10–12 çalışma
oturumu** içindir; günlük ilerlersek yaklaşık 2–3 haftalık planlama aralığıdır.
Kaynak/kanıt edinimi beklemeleri bu tahmine dahil değildir.

| Oturum | Ana teslim | Senin somut katkın |
|---|---|---|
| 1 | Başlangıç, kurulum, örnek akış | Fonksiyonun girdi/çıktısını açıklama |
| 2 | Rasyo → skor izleme, mevcut kuralları ayırma | Küçük değişiklik ve ilk test |
| 3 | Fiyat/olay uygunluğu ve engel listesi | Hata mesajından kontrolü bulma |
| 4 | Sentetik veriyle portföy çekirdeği | Maliyet fonksiyonu ve testleri |
| 5 | Aylık dengeleme | Giren/çıkan/aynı kalan hisseleri ayırma |
| 6 | Şirket işlemleri ve eksik veri davranışı | Olay testini açıklama/düzeltme |
| 7 | Getiri ve risk raporu | Küçük hesaplama ve karşı örnek testi |
| 8 | Tek çalıştırma ve sonuç dosyaları | Bir alanın akışını takip etme |
| 9 | Salt okunur API | Bir endpoint'i yazma |
| 10 | Sonuç ekranı ve yeni alan | Alanı akışın tamamına ekleme |
| 11 | Uçtan uca doğrulama, kurulum, teslim | Belgeden bağımsız çalıştırma |
| 12 | Gerekli düzeltmeler ve sahiplik değerlendirmesi | Hatalı AI kodunu bulma, düzeltme, test |

8 Kasım tarihli eski planda **15 Kasım 2026** hedefi var. Bu yeni plan,
o hedefin öğrenme ile birlikte kesin yetişeceği anlamına gelmez. Önce üçüncü
oturumdaki veri uygunluğu sonucu görülür; teslim tarihi bundan sonra kalan
işlerin gerçek büyüklüğüne göre güncellenir. Sadece skor ekranı hazır olması
asıl getiri hedefinin tamamlanması olarak kabul edilmez.

## 7. Yeni kod için önerilen yerleşim

Bu liste taslaktır; mevcut isimler/soyutlamalar uygunsa yeniden kullanılır.
Tek bir görev için gereksiz klasör veya soyutlama eklenmez.

```text
src/
  portfolio/                 # Nakit, pozisyon, işlem ve olay hesapları
  services/
    portfolio_simulation.py  # Seçim, fiyat ve kuralları birleştiren akış
    performance_report.py    # Getiri/risk özetleri
    run_pipeline.py          # Tek çalıştırma düzeni
  api/                       # Parametre, yanıt ve sonuç okuma uçları
config/
  portfolio_policy.toml      # Sürümlü işlem varsayımları
tests/
  test_portfolio_*.py        # Elle doğrulanan davranış örnekleri
  test_performance_*.py
  test_api_*.py
  test_pipeline_*.py
```

Hesaplama çekirdeği HTTP veya ekrana bağımlı olmaz. Kaynak okuma ile iş hesabı
ayrılır; böylece testler gerçek veritabanı veya internet olmadan küçük girdilerle
hesabı sınayabilir. Gerekli bütünleşme kontrolleri ayrıca yapılır.

## 8. Test ve hata ayıklama düzeni

Her test yalnızca uygulamanın satırlarını tekrar etmez; beklenen iş davranışını
bağımsız bir örnek üzerinden doğrular.

| Düzey | Anlamlı kontrol |
|---|---|
| Küçük hesap | 1.000 TL işlem ve %0,1 maliyet için 1 TL maliyet |
| Kural | Beşten az seçimde boş pay nakitte kalır |
| Tarih | Gelecekte yayımlanmış girdi erken kesitte kullanılamaz |
| Olay | Bölünme tek başına portföy servetini değiştirmez |
| Eksik veri | Açık pozisyondaki eksik fiyat sessizce doldurulmaz |
| API | Bozuk tarih, olmayan kayıt ve araştırma etiketi doğru davranır |
| Uçtan uca | Küçük veri setinin işlem günlüğü ve getiri sonucu elle hesapla eşleşir |
| Tekrarlanabilirlik | Aynı girdilerle iş sonuçları aynı kalır |

Hata bulma sırası:

1. Hata türünü ve mesajını oku.
2. Hata izinde projeye ait ilgili satırı bul.
3. Gelen girdiyi ve beklenen tür/birim/tarih/durumu karşılaştır.
4. Sorunu küçük bir örnekte yeniden üret.
5. Düzelt; hatayı yeniden yakalayacak testi ekle.
6. İlgili testleri, ardından etkilenen bütünleşme kontrollerini çalıştır.

## 9. AI kodunu inceleme alıştırmaları

Hatalar küçük, ayrılmış alıştırmalarda verilir; çalışan projeye bilerek hata
eklenmez. Önce normal görünen sonucu sorgulaman beklenir.

| Kasıtlı hata | Beklenen fark etme yöntemi |
|---|---|
| Eksik rasyo için `0` yazmak | Eksik veri ile gerçek sıfır için ayrı örnek |
| Gelecek raporu erken tarihte kullanmak | Tarih sınırı testi |
| Yüzde ile ondalık oranı karıştırmak | `%2,5` ile `0.025` birim kontrolü |
| Komisyonu yalnız rapora yazıp nakitten düşmemek | İşlem sonrası nakit eşitliği |
| Düzeltilmiş fiyatla temettüyü yeniden eklemek | Tek olaylı servet hesabı |
| Tek şirketi yeniden puanlayıp emsal havuzunu değiştirmek | Aynı çalışmanın tablo ve ayrıntı skorunu karşılaştırma |
| Bilinmeyen yayımlanma zamanını doğrulanmış saymak | Veri statüsü ve mod testi |

Başarı: yalnızca "bu yanlış" demek değil; hatayı bozan bir girdi vermek,
beklenen sonucu açıklamak, düzeltmek ve bir testle göstermek.

## 10. Ürün teslim kontrolü

- [ ] Mevcut kod için güncel başlangıç ve test durumu kaydedildi.
- [ ] 13 kesitin 30 şirketi için kararlar ve gerekçeler erişilebilir.
- [ ] Stratejiler ve araştırma/doğrulanmış veri statüleri korunuyor.
- [ ] Fiyat/olay uygunluğu ve engeller raporlanıyor.
- [ ] Tanımlı ve verinin izin verdiği dönem için işlem/portföy motoru çalışıyor.
- [ ] Nakit, maliyet, lot, dengeleme ve şirket işlemleri tutarlı.
- [ ] Getiri/risk sonuçları işlem ve değerleme serisinden izlenebiliyor.
- [ ] Gelecek veri veya dönem sonrasına uydurulmuş getiri yok.
- [ ] Tek girişten yeni çalışma ve çıktı klasörü üretilebiliyor.
- [ ] API, ekran ve dışa aktarım aynı çalışma sonuçlarını sunuyor.
- [ ] Gerekli testler ve uçtan uca doğrulama başarılı.
- [ ] Kurulum, yerel veri gereksinimleri ve sınırlamalar belgelendi.

Günlük fiyat veya gerekli olay verisi eksikleri giderilmezse ilgili getiri
koşulu işaretlenmez. Araştırma senaryosu tamamlanabilir; bunun tarihsel
doğrulanmış getiri başarısı olmadığı teslimde açık kalır.

## 11. Öğrenme ve sahiplik kontrolü

| Hedef | Bağımsız yapılacak görev |
|---|---|
| Mimari ve tüm veri akışı | Kaynaktan ekrana akışı çiz; her katmanın girdi/çıktısını anlat |
| Fonksiyon gerekçesi | Bir fonksiyonun kuralını, alternatifini ve bozulma durumunu açıkla |
| Endpoint | Bir küçük salt okunur ucu yaz; parametre ve hata davranışını göster |
| Yeni alan/özellik | Bir alanı servis/çıktı, API ve ekrana taşı; etkisini test et |
| Hata mesajından teşhis | Verilen hatayı yeniden üret, kaynağına git ve düzelt |
| Unit test | Önce beklenen sonucu hesapla; normal, sınır ve hata durumlarını yaz |
| AI kodunu denetleme | Kasıtlı iş kuralı hatasını bul; karşı örnek, düzeltme ve test üret |

İlerleme düzeyleri: **birlikte yaptım → ipucuyla yaptım → bağımsız yaptım**.
Kodun bütün satırlarını ezberlemek ölçüt değildir. İlgili yeri bulmak, kararın
nedenini açıklamak ve davranışı doğrulamak ölçüttür.

## 12. İlk oturumun somut çıktısı

İlk görev: **Bir şirketin bir ayına ait skor nasıl oluşuyor?**

1. Örnek şirket ve kesiti seç.
2. Kaynak raporu ve kullanılan tarihleri bul.
3. Bir rasyonun girdilerini ve sonucunu izle.
4. Rasyo değerinin sektör sırasına ve skora nasıl girdiğini gör.
5. Şirketin neden seçildiğini veya dışlandığını kontrol et.
6. Sen akışı kendi cümlelerinle anlat.
7. Küçük bir testte tek girdiyi değiştir; önce sonucu tahmin et, sonra çalıştır.

Oturum sonunda üç çıktı: örnek veri akışı, çalışan küçük bir test ve senin
kısa açıklaman. Sonraki ürün işi veri uygunluğu denetimidir; yeni bir genel
Python kursu açmadan gerekli bilgiyi gerçek görevlerde tamamlarız.
