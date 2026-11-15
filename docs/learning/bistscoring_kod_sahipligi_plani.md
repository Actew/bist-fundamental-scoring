# BistScoring — 2 saatlik çalışma düzeni ve kod sahipliği planı

Tarih: **11 Kasım 2026**. Kullanıcının ayırdığı süre: **haftada 7 gün, günde
2 saat; toplam 14 saat**.

Bu belge, kısa syntax değerlendirmesinden sonra hazırlanmış kişisel öğrenme
planıdır. [MVP yol haritası](mvp_ve_ogrenme_yol_haritasi.md) ürünün teknik iş
listesini korur. Bu belge öğrenme sırasını, çalışma düzenini ve bağımsızlık
ölçütlerini belirler. Önceki plandaki 10–12 oturum tam kod sahipliği süresi değildir.

## 1. İki ayrı tamamlanma koşulu

**Ürün teslimi:** Mevcut rasyo/skor/seçim hattına gerekli veri kontrolleri,
portföy/getiri hesabı, tek çalıştırma, API ve sade sonuç görünümü eklenmiş;
tanımlı kapsam doğrulanmış ve sınırlamalar belgelenmiş olacak.

**Kod sahipliği:** Projeye ait uygulama kodunu gereksinimlerinden yeniden
kurabilecek, tasarım tercihlerini açıklayabilecek, hatasını bulup testle
düzeltebilecek seviyeye ulaşılacak.

MVP'nin çalışır teslimi, bütün ileri yapıların öğrenilmesini beklemez. Öğrenme
MVP tesliminden sonra aynı uygulama üzerinden sürer. Proje ve öğrenmenin
birlikte bitişi, iki koşulun da sağlandığı tarihtir. Bu plan, ikisinin mutlaka
aynı gün biteceğini vaat etmez.

Yeniden yazma, aynı davranışı ve gerekçeleri kendi kodunla kurabilmek demektir.
Kütüphane belgelerine bakmak serbesttir; hazır proje çözümünü kopyalamak
bağımsız yazma sayılmaz. Kullandığımız kütüphanelerin kendi iç kodunu yeniden
üretmek bu hedefin kapsamında değildir. Kütüphaneyi doğru kullanmak ve sistemdeki
sorumluluğunu bilmek kapsam içindedir.

## 2. Başlangıç değerlendirmesi

| Alan | Gözlenen durum | Başlangıç işi |
|---|---|---|
| Değişken, metin/sayı, aritmetik | Okuma doğru; metni `int` ile çevirip toplama bağımsız yazıldı | Kısa tekrar |
| Koşul ve döngü | Verilen örneklerin çıktıları doğru okundu | Sıfırdan küçük filtre yazma |
| Liste ve sözlük | İndeks, `len`, sözlük alanı ve `get` örnekleri doğru okundu | Şirket kayıtları oluşturup işleme |
| Fonksiyon ve `return` | Erken dönüş mantığı açıklanabildi | Girdi/çıktı sözleşmesinden fonksiyon yazma |
| Girinti ve `:` | Yazarken hatalar görüldü | Küçük ve sık yazma alıştırmaları |
| Karşılaştırmalar ve türler | `is None` çalışıldı; metin/sayı sıralama hatasında yardım gerekti | Tür dönüşümü ve hata örnekleri |
| Test, sınıf, ORM, ileri yapılar | Bağımsız uygulama henüz ölçülmedi | Aşağıdaki sırayla öğrenme ve değerlendirme |

Kodu okuyabilmek, aynı davranışı sıfırdan yazabilmenin kanıtı olarak işaretlenmez.
Bu değerlendirme kısa sohbet alıştırmalarına dayanır; genel bir uzmanlık puanı
veya yüzdesi değildir.

## 3. Çalışmanın üç parçası

### A. Ürünü geliştirme

Ben mevcut mimariye uygun büyük işleri, bağlantıları ve gerekli doğrulamaları
yürütürüm. Her işin kullanıcı ihtiyacı, değişen davranışı, test sonucu ve açık
kalan noktası kaydedilir. Sen öğrenme seviyene uygun küçük bir katkı yaparsın.

Senin yazabildiğin parçalar, gerçek ihtiyacı karşılıyor ve kontrolleri geçiyorsa
uygulamaya eklenir. Henüz öğrenmediğin ileri bir yapı gerekiyorsa ürün işi
ilerler; o yapı öğrenme listesinde açık kalır.

### B. Küçük eğitim uygulaması

`learning/` altında küçük bir BistScoring uygulamasını sen adım adım kurarsın.
Bu klasör, ilk ders başladığında oluşturulur; bu plan hazırlanırken çözümler
önceden yazılmadı.

Uygulama önce bir metin/sayı kontrolü olur, sonra şirket listesi, basit rasyo,
dosya okuma, veri modeli, veritabanı, tarih kontrolü, skor, API ve portföy eklenir.
Mevcut üretim kodu karşılaştırma kaynağıdır. Yeniden yazdığın parçanın
olgunluğu doğrulanmadan eski uygulamanın yerine geçirilmez.

### C. Mevcut kodun tamamını devralma

Her modül için görev, girdi/çıktı, kullanılan yapılar, iş kuralları ve testler
çıkarılır. Sonra o modülün davranışı, mevcut çözüm kapalıyken küçük girdilerle
yeniden kurulur. Ertelenmiş araştırmaların kodunu öğrenmek yeni kaynak toplama
işi başlatmaz. Özellikle ASTOR araştırmasının kapsamı bu planla genişlemez.

Dosya bazındaki takip: [Kod sahipliği envanteri](kod_sahipligi_takibi.md).

## 4. Günlük iki saat

### Öğrenme ağırlıklı günler

| Dakika | İş | Beklenen çıktı |
|---|---|---|
| 0–10 | Önceki konuyu çözüme bakmadan tekrar | Küçük bir kod veya açıklama |
| 10–30 | Tek yeni yapı: önce küçük örnek, sonra projedeki karşılığı | Kavram ve kullanım nedeni |
| 30–65 | Kodun senin tarafından yazılması | Çalışan küçük fonksiyon/özellik |
| 65–85 | Test, hata üretme ve düzeltme | En az bir bağımsız beklenen sonuç |
| 85–110 | MVP'deki bir işi geliştirme veya gözden geçirme | Ürün ilerlemesi ve öğrenme bağlantısı |
| 110–120 | Kısa açıklama ve kayıt | Ne yazdın, neden, hangi hata, sonraki görev? |

### Teslim ağırlıklı günler

| Süre | İş |
|---|---|
| 20 dakika | Önceki konudan küçük bağımsız görev |
| 70 dakika | MVP işinin uygulanması ve senin yapabileceğin katkı |
| 20 dakika | İlgili kontrol, değişiklik incelemesi ve açıklama |
| 10 dakika | Ürün/öğrenme kayıtlarını güncelleme |

Bir MVP görevi bu süreye sığmayacaksa çalışır ve incelenebilir küçük parçalara
bölünür. Geliştirme aktif çalışma oturumlarında yürütülür; ayrıca verilmiş bir
çalıştırma olmadan arka planda ilerleme varsayılmaz.

## 5. Haftalık düzen

| Gün | Düzen | Ana amaç |
|---|---|---|
| Pazartesi | Öğrenme ağırlıklı | Haftanın temel yapısını öğren ve yaz |
| Salı | Teslim ağırlıklı | Bir MVP işini ilerlet |
| Çarşamba | Öğrenme ağırlıklı | Aynı yapıyı başka bir BistScoring örneğinde kullan |
| Perşembe | Teslim ağırlıklı | Ürün işini bağla, kontrol et |
| Cuma | Öğrenme ağırlıklı | Gerçek proje kodunu incele ve küçük değişiklik yap |
| Cumartesi | Bağımsız yazma | Çözüm kapalıyken haftanın küçük parçasını yeniden kur |
| Pazar | Tekrar ve kontrol | Önceki haftadan gecikmeli görev, hata incelemesi, ürün ve öğrenme değerlendirmesi |

Başlangıç günü haftanın ortasına denk gelirse günlerin sırası korunabilir.
Takvime yetişmek için anlaşılmayan bir konu tamamlandı sayılmaz.
MVP tesliminden sonra teslim günleri; yeniden kurma, test ve dosya devralma
günlerine dönüşür. Günlük iki saatlik toplam aynı kalır.

## 6. Öğrenme sırası ve projedeki ileri yapılar

Bu sıra dosyaların uzunluğuna göre değil, ön koşullara göre düzenlenmiştir.
Yeni bir kavram gerektiğinde önce küçük örneği, sonra gerçek karşılığı görülür.

| Sıra | Yapılar | Mevcut proje karşılığı | Bağımsız görev |
|---|---|---|---|
| 1 | Fonksiyon, parametre, `return`, girinti, `is None`, dönüşüm | `src/normalization/numbers.py` içindeki giriş kontrolleri | Eksik/sıfır/geçersiz girdi ayrımını yaz |
| 2 | Liste/sözlük/küme/tuple, döngü, metin işlemleri | Kaynak kayıtları, şirket evreni, kalem isimleri | Şirketleri filtrele; tekrarları bul |
| 3 | `try/except`, `raise`, `import`, dosya yolu, CSV/JSON/TOML | Normalizasyon ve ayar okuyucuları | Küçük dosyayı oku; bozuk kaydı gerekçesiyle bildir |
| 4 | `Decimal`, `date`, `datetime`, saat dilimi | Finansal tutarlar ve tarih kontrolleri | Ondalıklı rasyo ve tarih uygunluğu hesabı |
| 5 | `assert`, test fonksiyonu, hata testi, test verisi | `tests/test_number_normalization.py` | Önce elle beklenen sonucu çıkarıp test yaz |
| 6 | Tür açıklamaları, `X | None`, `list[X]`, `*` ile isimli parametre, varsayılan değer | Servis ve sağlayıcı imzaları | Bir fonksiyonun sözleşmesini yaz; açıklamanın tek başına tür kontrolü yapmadığını göster |
| 7 | `class`, nesne, `self`, `__init__`, metot, kalıtım | `RawRatioEngine`, veri sağlayıcıları, modeller | Basit rasyo hesaplayıcı sınıfı |
| 8 | `@dataclass`, `field`, `frozen=True`, `replace`, `__post_init__` | `src/providers/data.py`, `src/ratios/results.py` | Kuralları olan sonuç modeli |
| 9 | `Enum`, `@property`, `@classmethod`, `MappingProxyType` | Rasyo durumları, kataloglar, salt okunur sonuçlar | Durumu ve hesaplanmış özelliği olan model |
| 10 | Comprehension, `sorted(key=...)`, `lambda`, `Counter`, `defaultdict` | Skorlama, gruplama, kaynak seçimi | Aynı sektörde sırala; eşitlik ve eksik veriyi test et |
| 11 | Regex, Unicode normalizasyonu, kaynak dosyası çözümleme | `src/normalization/`, `src/providers/datastore.py` | Belirli sayı/etiket biçimlerini güvenli işle |
| 12 | SQL, anahtarlar, ilişkiler, sorgu, ORM `Mapped` / `mapped_column` | `src/models.py`, `src/datastore_models.py` | Tabloyu SQL ile açıkla; sonra ORM karşılığını yaz |
| 13 | `with`, oturum/transaction, rollback, tekrar aktarım, migration | Aktarım servisleri, `migrations/versions/` | Çakışmada kayıtları koru; tekrarda çoğaltma |
| 14 | `Iterable`, generator / `yield`, `*args` / `**kwargs` kullanılan yerler | Parçalı aktarım ve sağlayıcı çağrıları | Küçük bir parçalı okuyucu ve isimli alan aktarımı |
| 15 | Fonksiyonu parametre verme, `Callable`, `Protocol`, bağımlılığı dışarıdan verme | `src/services/market_data_pipeline.py` | Aynı hesabı gerçek ve sahte sağlayıcıyla çalıştır |
| 16 | `unittest`, parametreli test, `patch`, sahte nesne, SQLite test ortamı | Mevcut testler, piyasa hattı ve aktarım testleri | Dış servise gitmeden hata ve başarıyı test et |
| 17 | Kaynak sürümü, hash, manifest, ayar sürümü, komut satırı | `scripts/build_research_scores.py`, aktarım servisleri | Aynı çalışmayı yeniden üret; değişen girdiyi saptayabil |
| 18 | HTTP/API, parametre doğrulama, JSON yanıtı, durum kodları | MVP'de eklenecek sunum katmanı | Bir şirketin kayıtlı sonucunu sunan uç |
| 19 | Arayüzün API ile veri alışverişi, boş/hatalı sonuç, grafik ve dışa aktarım | MVP'de eklenecek sade sonuç görünümü | Bir alanı servis, sonuç, API ve ekrana taşı |
| 20 | Mimari kararlar, hata izleme, davranış koruyarak düzenleme | Uygulamanın bütün katmanları | Değişikliğin etki alanını bul; testle doğrula |

Bir sınıf dekoratörünü kullanabilmek için dekoratör mekanizmasının tamamını
ilk gün öğrenmek gerekmez. Önce yaptığı iş açıklanır; sınıf/fonksiyon temeli
oturduktan sonra mekanizma incelenir. Kullanılan ileri yapıların gerekçeleri
devralma aşamasında açık kalmaz.

Bu incelemede uygulama için belirlenmiş bir async veya mikroservis gereksinimi
yoktur. Yeni bir teknik eklenirse ön koşullarıyla bu listeye dahil edilir;
yalnız ileri göründüğü için konu eklenmez.

## 7. Python bilgisiyle birlikte öğrenilecek iş kuralları

Syntax doğru olsa da aşağıdaki iş kuralları bozulabilir. Her biri için küçük
elle hesaplanan örnek, doğru davranış ve karşı örnek hazırlanır.

| Konu | Açıklayıp test edebilmen gereken ayrım |
|---|---|
| Eksik veri | `None`, gerçek sıfır, geçersiz değer ve doğrulanmamış değer |
| Birim | Yüzde/ondalık oran, TL/bin TL, para birimi |
| Dönem | Anlık bilanço, kümülatif dönem, çeyrek, son 12 ay |
| Ölçüm | Enflasyon ve kur ölçümü; uyumsuz temelde tutarları karıştırmama |
| Tarih | Rapor dönemi, yayımlanma, kullanılabilirlik, indirme ve işlem tarihi |
| Finansal kapsam | Konsolide/bireysel, şirket toplamı/pay sınıfı, özkaynak tanımı |
| Karşılaştırma | Aynı rapordaki karşılaştırmalı sütun, sürüm ve düzeltme |
| Skor | Sektöre uygulanabilir oran, emsal yeterliliği, yön, ağırlık ve eksik kapsam |
| Strateji | Finansal kalite ile dengeli araştırma stratejisinin ayrı sözleşmeleri |
| Simülasyon | Sinyalden sonraki işlem, nakit, lot, maliyet ve şirket işlemleri |
| Kanıt | Araştırma sonucu ile tarihsel kullanılabilirliği doğrulanmış sonuç |

Bir finansal terimi bilmiyorsan o modülün sınavına geçmeden terim açıklanır.
Finansal gerekçesi anlaşılmayan doğru Python kodu tam sahiplik sayılmaz.

## 8. İlk 16 haftalık taslak

Bu bir ilk planlama çerçevesidir; 16. haftada bütün modüllerde yeterlilik
garantisi değildir. İlk iki haftanın bağımsız yazma/tekrar sonuçlarıyla süreler
yeniden değerlendirilir. Sonraki geçişler takvimle değil, aşağıdaki görevlerle
belirlenir. Tamamlanmayan modüller için ek çalışma blokları açılır.

| Hafta | Öğrenme odağı | Senin ortaya çıkaracağın şey |
|---|---|---|
| 1–2 | Fonksiyon, türler, koleksiyonlar, hata, modül, ilk test | Basit veri kontrolü, şirket filtresi ve küçük rasyo hesabı |
| 3–4 | Dosya, `Decimal`, tarih, sınıf, türler, dataclass ve Enum | Küçük dosya okuyucu ve kuralları olan veri/sonuç modelleri |
| 5–6 | SQL, ORM, ilişkiler, transaction ve migration | Küçük aktarım, sorgu, tekrar aktarım ve rollback testleri |
| 7–9 | Kaynak normalizasyonu, finansal ölçüm, tarihsel seçim, rasyo ve skor | Kontrollü girdilerle çalışan küçük rasyo/skor hattı |
| 10–11 | Sağlayıcı arayüzü, `Protocol`, `Callable`, generator, mock ve bütünleşme | Kaynağı değiştirilebilir ve dış servissiz test edilen akış |
| 12–13 | API/arayüz ve portföy/getiri kodunun devralınması | Bağımsız endpoint, uçtan uca alan, işlem ve getiri testleri |
| 14–16 | Bütün akışı yeniden kurma, tanı scriptleri, ileri ayrıntılar ve kalan modüller | Kendi kurduğun küçük sistem, dosya bazlı kanıtlar ve sahiplik değerlendirmesi |

Bu sırada MVP işlerinin ilerlemesi aşağıdaki bağımsız ürün listesine bağlıdır.
Örneğin API üretimde daha erken tamamlanabilir; API kodunu bağımsız yazma
yeterliliğin öğrenme sırasındaki uygun zamanda değerlendirilir.

## 9. MVP'nin bağımsız iş listesi

| Sıra | Teslim işi | Benim ana sorumluluğum | Senin katkın / sonraki devralma |
|---|---|---|---|
| P1 | Başlangıç ve veri uygunluğu | Mevcut çalışmayı doğrula; fiyat/olay/tarih engellerini çıkar | Bir doğrulama örneğini izle ve küçük kontrol yaz |
| P2 | Portföy çekirdeği | Nakit, pozisyon, maliyet, dengeleme ve olay hesabını bağla | Maliyet fonksiyonunu ve testini yaz |
| P3 | Getiri/risk raporu | Hesapları ve işlem/değerleme izini tamamla | Elle hesaplanan küçük örneği doğrula |
| P4 | Tek çalıştırma | Servisler, ayarlar, çalışma kimliği ve sonuç sözleşmesi | Bir alanın akışını takip et |
| P5 | Salt okunur API ve sade görünüm | Kayıtlı sonuçları ve durumlarını sun | Küçük endpoint/alanı uygun aşamada yaz |
| P6 | Uçtan uca ve yerel teslim | Kurulum, kontroller, veri gereksinimleri ve sınırlamalar | Belgeden çalıştır; açıklama ve bağımsız değişiklik yap |

İlk iki teslim ağırlıklı oturumun sonunda P1 bulguları ve kalan iş büyüklüğüyle
MVP tarihi belirlenir. Mevcut eski 15 Kasım hedefi otomatik olarak geçerli
kabul edilmez. Eksik fiyat/olay verisi giderilmezse etkilenen getiri akışı
blokeli kalır; yalnız skor görünümünü tamamlamak asıl MVP'yi bitirmez.

Strateji ağırlıkları ve araştırma/veri doğrulama kapıları öğrenme kolaylığı için
değiştirilmez. Varsayımlar açıkça sürümlenir; sonucun neyi kanıtladığı raporda
korunur. Uzak depoya gönderme/yayınlama ayrıca kapsam kararı gerektirir.

## 10. Bir modülü devralmanın yöntemi

1. **Sözleşme:** Girdi, çıktı, hata, yan etki ve iş kuralını yaz.
2. **Küçük model:** Gerçek dosyadan küçük bir örnek çıkar; hesabı elle yap.
3. **Yapıları çöz:** Bilmediğin syntax ve tasarım kararlarını tek tek açıkla.
4. **Kendin yaz:** Mevcut çözüm kapalıyken aynı küçük davranışı kur.
5. **Sına:** Normal, sınır, eksik ve hatalı durumları gereksinimden türet.
6. **Karşılaştır:** Gerçek kodu aç; farkların doğruluk, kapsam ve tasarım etkisini anlat.
7. **Değiştir:** Bir gereksinimi değiştir; hangi katmanların etkilendiğini bul.
8. **Gecikmeli tekrar:** En az bir hafta sonra farklı girdilerle yeniden uygula.

Gerekçeli olarak düzeltilen bir tasarım, aynı satırları birebir yazmaktan daha
geçerli bir sahiplik kanıtı olabilir. Karşılaştırma davranış ve gereksinim
üzerinden yapılır. Bilinmeyen davranışlar sessizce basitleştirilmez.

## 11. Ölçme ve yardım düzeni

| Düzey | Kanıt |
|---|---|
| 0 | Henüz değerlendirilmedi |
| 1 | Girdi/çıktı ve amacı kendi cümlelerinle açıklayabildin |
| 2 | Küçük değişikliği ipucuyla yapabildin |
| 3 | Sözleşmeden bağımsız yazdın; anlamlı test ve hata düzeltmesi yaptın |
| 4 | Bir hafta sonra farklı örneğe aktarabildin; tasarım gerekçesini ve bütünleşme etkisini açıklayabildin |

Kod sahipliği hedefi iş mantığı içeren tüm uygulama modüllerinde 4'tür.
Testler için ölçüt gereksinimden beklenen sonucu çıkarıp testi yeniden yazmak;
ayar/göç dosyaları için ölçüt etkisini açıklayıp güvenle değişiklik yapabilmektir.
Paket başlatma gibi küçük dosyalarda görevi ve import etkisini göstermek yeterlidir.
Hangi dosyanın nasıl değerlendirildiği envanterde açıklanır.

Okuma, yazma, test/hata ve gecikmeli tekrar ayrı sütunlarda izlenir. Bir doğru
cevaptan bütün bir modülün tamamlandığı sonucu çıkarılmaz. Henüz ölçülmeyen
alanların ilk değeri 0'dır.

Yardım sırası: önce soru/küçük ipucu; sonra karşı örnek; gerekirse iskelet;
sonunda açıklamalı çözüm. Tam çözümü gördüğün görev daha sonra yeni bir örnekle
yeniden yapılır. Her görevde uzun süre takılmak gerekmez; o konunun daha küçük
bir örneğine dönülür.

## 12. AI kodunu denetleme

Üç ayrı bakış çalışılır:

- **Syntax ve tür:** Girinti, `return`, tür dönüşümü, `None`, geçersiz girdi.
- **İş kuralı:** Gelecek veri, eksik/sıfır karışması, birim, emsal, ağırlık,
  komisyon, şirket işlemi ve çift sayım.
- **Tasarım:** Formülün yanlış katmanda olması, tekrar eden hesap, gizli dış
  bağımlılık, izlenemeyen kaynak veya test edilemeyen bağlantı.

Kasıtlı hatalar eğitim kopyalarında kullanılır. Doğru çalışan uygulamaya hata
eklenmez. Başarı, hatanın hangi girdide neyi bozduğunu gösterip düzeltmek ve
tekrarını yakalayan test eklemektir. Yalnız tüm testlerin yeşil olması, eksik
beklenen davranışların doğru olduğu varsayımını oluşturmaz.

## 13. İlk 14 günün somut görevleri

Takvim, bu plan kabul edilip ilk çalışma başladığında gün 1'den yürür.

| Gün | Senin görevin | Ürün / gerçek kod bağlantısı |
|---|---|---|
| 1 | `puan_artir` ve `veri_durumu` fonksiyonlarını çözümsüz yaz; üçer girdiyi açıkla | `numbers.py` giriş kontrollerini küçük parça halinde oku |
| 2 | Aynı kontrolleri bir şirket kaydına uygula | P1: mevcut çalıştırma ve ilk veri engelleri |
| 3 | Şirket listesini döngüyle filtrele; `None` ile sıfırı ayır | Şirket evreni ve eksik veri politikası |
| 4 | Metin sayısını dönüştür; geçersiz metinde anlaşılır hata üret | P1: veri/işlem uygunluğu kararını incele |
| 5 | Bir sözlükten iki girdi alıp basit rasyo hesapla; paydayı kontrol et | Gerçek formülün aynı iş kuralını bul |
| 6 | Üç küçük fonksiyonu mevcut çözüme bakmadan yeniden yaz | Basit `assert` ile elle beklenen sonuçları doğrula |
| 7 | Haftanın görevi, hata düzeltmesi ve ürün durumunu değerlendir | Gerekli temel konular için tekrar kararı |
| 8 | Fonksiyonları iki dosyaya böl ve import ederek kullan | Gerçek projede import zincirinin küçük bir kısmı |
| 9 | Verilen küçük CSV'den şirket/puan oku | P2: küçük portföy örneği ve maliyet sözleşmesi |
| 10 | Bir dönüşüm fonksiyonu için bağımsız beklenen sonuçlarla test yaz | Mevcut testte girdi/beklenen sonuç ilişkisi |
| 11 | Normal, eksik, sıfır ve hatalı girdi testlerini tamamla | P2: maliyet ve nakit örneğini incele |
| 12 | Küçük kayıtları filtrele ve sırala; uzun biçimi anladıktan sonra kısa yazımı incele | Skor öncesi veri hazırlama |
| 13 | Bu parçaları birleştirerek küçük şirket/rasyo tablosu üret | Eğitim uygulamasının ilk çalışan akışı |
| 14 | Farklı girdilerle bağımsız değerlendirme ve 1. gün konusunun gecikmeli tekrarı | Öğrenme hızı, kalan ürün işleri ve sonraki iki haftayı güncelle |

Bu görevler syntax otomatikleşene kadar küçük kalır. Sınıf, ORM ve `Protocol`
henüz ilk güne yüklenmez. Her gün hazır çözüm dosyası verilmesi yerine o günün
gereksinimi ve örnek girdileri verilir.

## 14. Ortak bitiş değerlendirmesi

Proje ve öğrenme birlikte tamamlandı demeden önce aşağıdakiler gösterilir:

- Kaynaktan ekrana bütün akışı çizip her katmanın girdisini, çıktısını ve hata
  koşullarını açıklayabiliyorsun.
- Her modülde kullanılan ileri yapıların ne yaptığını ve neden seçildiğini
  açıklayabiliyor; uygun alternatifin etkisini tartışabiliyorsun.
- Küçük girdilerden veri okuma → normalizasyon → tarih → rasyo → skor → seçim
  → portföy → rapor → API/görünüm zincirini kendi kodunla kurabiliyorsun.
- Bir alan veya özellik eklediğinde model, kaynak, servis, çıktı, API, görünüm
  ve test etkilerini bulabiliyorsun; gerekmeyen katmanı değiştirmiyorsun.
- Yeni bir veritabanı alanı gerektiğinde göç, mevcut veri ve geri uyum etkisini
  açıklayabiliyor ve kontrol edebiliyorsun.
- Sana verilen hata mesajından sorunu yeniden üretebiliyor, düzeltip ilgili
  testi yazabiliyorsun.
- Görmediğin bir AI hatasını karşı örnekle gösterebiliyorsun.
- Dosya bazlı envanterde açık kalan modüller tamamlanmış gibi gösterilmiyor.
- MVP'nin gerçek veri/işlem/getiri ve teslim kontrolleri sağlanmış durumda.

Takvim dolduğu için bu maddeler işaretlenmez. Hedef, aktif uygulamada neyin neden
çalıştığını bilmen ve gerekli davranışı bağımsız yeniden kurabilmendir.
