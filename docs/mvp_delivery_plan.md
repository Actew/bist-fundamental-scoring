# BIST Scoring — 7 günlük MVP teslim planı

Plan tarihi: 8 Kasım 2026. Teslim hedefi: 15 Kasım 2026.

**21 Kasım ayrı momentum denemesi:** Ana stratejinin ağırlık, finansal filtre
ve varsayılan çalışma profili korunarak `momentum_positive_63_v1` eklendi.
63 seanslık doğrulanabilir brüt temettü dahil getiri > 0 koşulu uygulanır;
eksik/doğrulanmamış pencereler ayrı nedenlerle elenir. Ortak kesit başlangıcı
30 Ocak, ilk işlem 2 Şubat 2026; iki portföy de 1 milyon TL ile başlar.
23 Ekim'e kadar net/brüt ana getiriler −%28,3401/−%28,0553; momentumlu
getiriler −%15,2345/−%15,0856. Dört senaryo da 183 seansı tamamladı.
Net ortalama kapanış nakit ağırlığı %0,74'ten %20,26'ya çıktı; sonuç yalnız
hisse tercihinin etkisi olarak yorumlanmamalı. MGROS temettüsü ve BIMAS
bedelsizinin piyasa/teslim tarihleri iki KAP kaynağıyla tamamlandı; bedelsiz
payları teslim gününe kadar satılamaz. 658 test + 185 alt test geçti,
önceki tam dönem dört stratejinin 79 CSV'si aynı kaldı. Yeni kalıcı dosya
sayısı iki: strateji TOML ve test dosyası. Yerel ayrıntılı rapor
`outputs/momentum_review_20261121/rapor.md`, birleşik görünüm
`comparison_final/report.html`; [kullanım](../README.md#temel-kullanım).

**21 Kasım seçim takvimi değişikliği:** Ağırlık ve filtreler korunarak varsayılan
seçim ayın son işlem günü 23:59:59 İstanbul kesitine taşındı; emirler sonraki
seans açılışında. Yeni günlerde finansal girdilerden 12 kesit/4.680 rasyo sonucu
yeniden üretildi; eski kesitlerin tarihleri değiştirilmedi. Aynı 252 seans ve
sıfır maliyette ana stratejinin net/brüt getirisi %6,2582/%6,8279'dan
−%5,0088/−%4,4670'a geçti. Dört stratejinin sekiz senaryosu tamamlandı.
612 test + 185 alt test geçti; eski takvimin 79 CSV çıktısı birebir aynı.
DB bağlantısı yeniden kuruldu; yerel kaynaklarla 488 rapor, 390 değerleme ve
7.560 fiyatın alan değerleri eşleşti. 23 Ekim 2026 veri sonu ay sonuna
çekilmedi; son yeni seçim 30 Eylül, işlem 1 Ekim. Araştırma statüsü ve kaynak
uyarıları korunur. Karşılaştırma ve ayrıntılı rapor yerel
`outputs/month_end_selection_20261121/rapor.md`, birleşik görünüm aynı klasörün
`month_end_comparison/report.html` dosyasındadır. Yeni rasyo arşivi
`outputs/research_month_end_scores_20261121/`; [güncel kullanım](../README.md#temel-kullanım).

**21 Kasım veri denetimi sadeleştirmesi:** Kapsam envanteri ve rasyo girdisi
incelemesi mevcut `scripts.audit_dataset_coverage` altında `coverage` ve
`inputs` işlemlerinde birleştirildi. Eski girdi denetimi yönlendirmesi kullanıcı
onayıyla kaldırıldı. Şirket gruplama, bağımlılıklar, aylık tarihler, piyasa
adaylarını okuma ve CSV/hash yardımcıları ortaklaştırıldı; iki denetimin farklı
kapsamları korundu. Katalogdaki 13 tanımla çelişen sabit 12 sayımı katalog
uzunluğuna bağlandı; formül ve ağırlıklar değişmedi. 589 test + 185 alt test
geçti; üç denetim çeşidinin 21 çıktısı, eski sabit sayım kontrolü katalogla
uyumlu hale getirilen referansla aynı kaldı. Kontrol edilen 2.507 kaynak
dosyası değişmedi. Sekiz net/brüt strateji senaryosunun 79 CSV ve HTML/JSON
raporları önceki sonuçlarla birebir aynı. Kanıtlar `outputs/input_audit_refactor_20261121/`
altında; [ortak komutlar](../scripts/README.md#veri-kapsamı-ve-rasyo-girdileri-tek-araç)
komut rehberindedir.

**15 Kasım sermaye inceleme sadeleştirmesi:** Dört inceleme uygulaması mevcut
`scripts.research.build_capital_timeline` modülünde `reconcile`, `discrepancies`,
`audit-scope` ve `timeline` alt komutlarında toplandı. Üç yönlendirme dosyası
kullanıcı onayıyla kaldırıldı. 574 test + 185 alt test geçti. 653 gerçek kaynak
dosyası ve 488 raporla eski/yeni karşılaştırmasındaki 15 sermaye çıktısı aynı;
sekiz strateji senaryosunun 79 CSV ve HTML/JSON raporları birebir aynı kaldı.
Kaynak bütünlüğü, geç yayım ve doğrulanmamış sınıf/pay adedi engelleri korundu.
Kanıt ve rapor `outputs/capital_tools_refactor_20261115/` altında; güncel
işlemler [komut rehberinde](../scripts/README.md#sermaye-inceleme-tek-ortak-araç).

**15 Kasım KAP toplama sadeleştirmesi:** Dokuz belge toplama işlemi üç
uygulama dosyasında birleştirildi. Altı eski yönlendirme dosyası kullanıcı
onayıyla kaldırıldı; kullanım örnekleri ve iç importlar ortak komutlara
geçirildi. 560 test + 185 alt test geçti. Dokuz işlemin yerel örneklerle
eski/yeni karşılaştırmasında 91 çıktı aynı kaldı; dört stratejinin sekiz
net/brüt hesabındaki 79 CSV ve birleşik HTML/JSON raporları birebir aynı.
Kaynak belgeleri, config ve hesap kuralları korundu; yeni KAP indirmesi
yapılmadı. Kanıt ve rapor `outputs/kap_collection_refactor_20261115/` altında.
Güncel komutlar [komut rehberinde](../scripts/README.md#kap-toplama-üç-ortak-araç).

**15 Kasım önceki sadeleştirme:** Skor araştırmasının dört uygulaması mevcut tek
komutta toplandı; üç eski yönlendirme dosyası kullanıcı onayıyla kaldırıldı.
37 belge arşiv/öğrenme klasörlerine taşındı; günlük belge klasörü
23 dosyadan 13'e indi ve bağlantılar güncellendi. Yeni kapsam raporları kendi
çıktı klasörüne yazılır. Test keşfi yalnız `tests/` ile sınırlandırıldı;
`outputs/` altındaki eski kurulum kopyaları test olarak taranmaz.
528 test + 185 alt test geçti; sekiz hesap, önceki 79 CSV ve HTML/JSON
raporları aynı kaldı. Sürüm kontrollü yeni tarihli rapor eklenmedi; ayrıntılı
yerel kanıt `outputs/simplification_review_20261115/` ve son kontrol
`outputs/wrapper_retirement_review_20261115/` altında. O aşamada yalnız bu üç
yönlendirme kaldırıldı; kaynak toplama/ertelenmiş araştırma veya DB işlemi başlatılmadı.

**15 Kasım temiz kurulum kontrolü:** Ayrı kaynak kopyası ve yeni Python
ortamında gereksinimler kuruldu. Paket kontrolü, 514 test + 185 alt test ve
dört stratejinin sekiz senaryosu geçti. Önceki 79 CSV ile HTML/JSON raporları
birebir aynı kaldı. Ayrı arşiv kökünde kod eşleştirme kanıtını bulmayı engelleyen
yol aktarımı düzeltildi; kaynak doğrulaması ve hesap kuralları korundu.
Frontend'in kullanıcı tarafından geliştirilmesi ve normal tarayıcıda görsel
son kontrol açık; tarihsel kaynak onayı sınırları sürüyor.
[Kurulum, kapsam ve kanıtlar](installation.md).

**14 Kasım güncellemesi:** Aşağıdaki ilk durum kayıtlarına ek olarak tek
çalıştırma ve birleşik sonuç görünümü tamamlandı. `scripts.compare_strategies`
mevcut motorların ardından `report.html`, `report.json` ve `workflow.json`
üretir. Strateji/ay/şirket incelemesi, ilk beş, net/brüt grafik ve aylık
getiriler, kaynak uyarıları ve CSV erişimi aynı rapordadır. Hesaplama
tamamlanması tarihsel doğrulama onayı anlamına gelmez.
[Uygulama, test ve sonuç koruma raporu](archive/reports/mvp_workflow_2026-11-14.md).

**14 Kasım maliyet kontrolü:** Aynı üç strateji 10 bp komisyon ve 5 bp aleyhe
fiyat kaymasıyla yeniden çalıştırıldı. Altı senaryo da 252 seansı tamamladı;
skorlar ve seçimler korundu. Net getiriler dengeli/kalite/sıkı filtrelide
%5,1020 / %1,6253 / %10,6836 oldu. İlgili 103 test ve bağımsız günlük
hesap kontrolü geçti. Birleşik raporun veri/JS kontrolleri yapıldı; gerçek
tarayıcıda görsel kontrol ve bağımsız temiz kurulum kontrolü açık kaldı.
[Maliyet ve sıfır senaryo karşılaştırması](archive/reports/mvp_cost_comparison_2026-11-14.md).

**14 Kasım ayrı strateji denemesi:** Ana strateji korunarak
`cashflow_screen_demo_v1` dosyasında iki ağırlık ve iki borç filtresi değiştirildi.
Ana + deneme stratejisinin dört senaryosu 252 seansı tamamladı; 8 kesitte
ilk beşin şirketleri değişti. Denemenin net/brüt getirisi −%8,3386 / −%7,8877;
ana stratejinin sonuçları aynı kaldı. 73 ilgili test ve bağımsız hesap geçti.
Frontend geliştirmesi kullanıcıya bırakıldı; yalnız tek sade HTML içinde JSON
okuma ve aylık ilk beşi gösterme örnekleri eklendi.
[Deneme, sonuçlar ve frontend başlangıcı](archive/reports/strategy_trial_2026-11-14.md).

**14 Kasım merkezi sicil:** Şirket kimlik havuzu ile açık sabit BIST 30 listesi
ayrıldı. Yeni şirketler tek ortak ek sektör tarihçesi ve mevcut yedi profille
seçilir; varsayılan hesap evreni büyümez. Tam paket 510 test + 185 alt testle
geçti. Dört stratejinin sekiz senaryosu tamamlandı; 76 finansal CSV aynı kaldı.
Yeni gerçek şirket/veri eklenmedi, DB'ye yazılmadı; kaynak ve yeni evrenli
backtest kapsamı ayrıca doğrulanmalıdır. [Sicil, ekleme ve test raporu](company_registry.md).

## Teslim edilecek akış

Kullanıcı sabit 30 şirketin Ekim 2025–Ekim 2026 dönemindeki aylık rasyo,
finansal kalite skoru ve ilk beş seçimini görebilmeli; bu seçimlerden oluşturulan
portföyün işlem ve maliyet varsayımları açık bir getiri raporunu üretebilmeli.
Veri eksikleri ve doğrulama durumları sonuçların yanında görünmeli.

MVP; her şirketin her rasyosunu tamamlama veya tüm tarihsel kaynak incelemelerini
bitirme koşuluna bağlı değildir. Kaynaktan alınmış araştırma verileri kullanılabilir;
bunlar mevcut doğrulanmış veriyle aynı statüye yükseltilmez.

## Mevcut durum

- Finansal rasyo, tarihsel bilgi seçimi, sektör karşılaştırması, skor ve aylık
  seçim motorları mevcut.
- Son doğrulanmış Ekim 2025 çalışması 16 uygun şirketten beş seçim üretiyor.
  Diğer 12 ay bu son çalışmada yeniden hesaplanmadı.
- DataStore Haziran 2025 örneğinde 589 pay kodu ve yatırım evreninin 30 kodu var.
  Aylık/günlük kaynak aktarımı ve CSV/manifest hattı hazır; mevcut skor motoruna
  veri statüsünü değiştirmeden ayrı tutuluyor. Bu örnek ana araştırma döneminden önce.
- Masaüstü dosyaları ve sonradan paylaşılan iki ZIP'in aktarımıyla PostgreSQL'de
  13 aya ait 390 aylık ve 7.560 günlük kayıt var; Haziran 2025 örnek kayıtları
  kaldırıldı. Eksik ay kalmadı; KOZAL/TRALT eşleştirmesi 24 Kasım 2025 geçiş
  tarihiyle tamamlandı. Her gözlenen tarihte 30 şirket var.
  [Kimlik eşleştirmesi ve güncel veri](archive/reports/datastore_kozal_identity_2026-11-08.md).
- Günlük fiyat adayları var; şirket işlemleriyle birlikte getiri hesabına
  uygunlukları henüz tamamlanmış değil.
- Portföy/getiri motoru 12 Kasım'da mevcut seçimlerden ayrı net/brüt araştırma
  simülasyonu üretecek şekilde tamamlandı. `scripts.run_portfolio` tek komutla
  günlük değer, işlem, temettü ve aylık getiri CSV'lerini üretir. Kullanıcıya
  sunulan birleşik sonuç görünümü ve tarihsel kaynak onayları henüz eksik.
- PostgreSQL, mevcut 13 rasyolu motora bağlandı; net temettü verimi eklendi.
  Kaynak kesiti araştırma hesapları ve tarihsel kullanım kapısı ayrı tutulur.
  [Kullanım ve örnekler](database_ratio_engine.md).
- 13 ayın tamamında ayrı dengeli araştırma stratejisiyle 5.070 rasyo sonucu,
  390 şirket kararı ve 65 seçim üretildi. Ağırlıklar ve filtreler sabit kaldı;
  önceki finansal kalite çıktıları korunur. [Sonuç ve strateji](research_balanced_strategy.md).

## Günlük çalışma sırası

| Gün | İş | Tamamlanma ölçütü |
|---|---|---|
| 1 | DataStore aylık dosya okuyucusu, kaynak/tarih/birim ve eksik değer işlemleri | Mevcut örnek yeniden üretilebilir biçimde okunur; yatırım evreni filtrelenir; hazır oranlar ve araştırma göstergeleri ayrı adlandırılır |
| 2 | Günlük fiyat, işlem takvimi, temettü ve sermaye hareketi kapsamı | Ana dönem için şirket/tarih bazında kullanılabilir ve eksik kayıt listesi çıkar; getiri hesabını durduran eksikler açıkça belirlenir |
| 3 | 13 aylık finansal skor ve seçim çıktısını aynı sürümle üretme | Her ayın adayları, dışlama nedenleri ve kaynak sürümü birlikte kaydedilir; mevcut finansal kalite stratejisinin ağırlıkları değişmez |
| 4 | Portföy ve işlem simülasyonu | İşlem günü, fiyat türü, nakit, maliyet, temettü ve sermaye hareketleri açık kurallarla işlenir; olay temelli testler geçer |
| 5 | Getiri ve risk raporu | Portföy değeri, toplam/dönem getirisi, azami düşüş, işlemler ve maliyetler üretilir; karşılaştırma serisi varsa aynı esasla gösterilir |
| 6 | Tek çalıştırma akışı ve sonuç görünümü | Ay/şirket tabloları, seçimler, portföy grafiği, kaynak durumu ve CSV çıktıları tek yerden erişilir |
| 7 | Uçtan uca kontrol ve teslim | Aynı girdiler aynı sonucu verir; temiz kurulum ve çalıştırma belgelenir; teslim sürümü GitHub'a gönderilir |

## Veri kullanımı

1. KAP mevcut finansal kalite stratejisinin kaynağıdır. DataStore aylık
   değerlemeleri araştırma tablosuna eklenir; ayrı bir strateji tanımlamadan
   finansal kalite skorunun içine yeni oran/ağırlık eklenmez.
2. Aylık dosyanın tarihi korunur. Ay sonu değerleri aynı ayın 23'üne taşınmaz.
   Tarihsel seçimde verinin o anda kullanılabilir olduğu gösterilmelidir.
3. Eksik alan sıfır değildir. Zarar eden şirketin F/K'sı ucuzluk puanı değildir.
   Net kâr/son özkaynak göstergesi ortalama özkaynak kullanan ROE ile karıştırılmaz.
4. DataStore F/K ve kâr verimi aynı bilginin iki gösterimidir; bağımsız puan
   bileşenleri gibi iki kez ağırlıklandırılmaz.
5. Mevcut 30 yatırım şirketi ve beş onaylı emsal korunur. Yeni şirketler yalnız
   dosyada bulunmaları nedeniyle yatırım veya emsal evrenine eklenmez.
6. ASTOR'un ertelenmiş tarihsel araştırması yeniden başlatılmaz.

## İşlem motoru için başlangıç taslağı

Bu taslak 12 Kasım'da [sürümlü portföy motoruna](archive/reports/portfolio_engine_2026-11-12.md)
uygulandı. Temettü sözleşmesi `portfolio_policy.toml`, işlem/maliyet seçenekleri
komut parametreleri ve çıktı manifestinde açıkça saklanır. Genel sermaye
işlemi uygulaması henüz yoktur; elde tutulan payda desteklenmeyen olay hesabı
durdurur.

- Ayın 23'ü gün sonundaki bilgi kesitinden sonraki ilk işlem seansında, o
  seansta erişilebilir bir fiyatla işlem yapılır. Aynı kapanışta gerçekleşme
  varsayılmaz.
- En çok beş seçime eşit hedef pay ayrılır. Beşten az seçim varsa ayrılmayan
  pay nakitte tutulur; bu davranış finansal skorun eksik veri kuralından ayrıdır.
- Maliyetler ve kayma ayarlanabilir, raporda görünür olur. Sıfır maliyetli
  çalıştırma varsa açıkça etiketlenir.
- Fiyatın düzeltme türü ile temettü/sermaye hareketi işlemleri uyumlu olur;
  aynı temettü veya bölünme iki kez hesaba katılmaz.
- Açık pozisyonda fiyat/şirket işlemi eksiği varsa getiri sessizce doldurulmaz.
  Etkilenen hesap durdurulur veya rapor açıkça eksik olarak işaretlenir.
- Karşılaştırma endeksinin fiyat/getiri tanımı açıkça yazılır. Uygun seri
  yoksa endekse göre başarı iddiası üretilmez.
- Son kesitte seçilen hisseler için veri döneminin ötesinde getiri uydurulmaz.

## İlk sürümün dışında

Canlı alım-satım, kullanıcı hesapları, geniş ürün arayüzü, tüm BIST'e yatırım
evrenini genişletme, ağırlık optimizasyonu, gün içi ITCH verisi ve her eksik
finansal dipnotu kapatma ilk sürümün kapsamı değildir.

## Kritik karar noktası ve teslim ölçütü

İkinci gün sonunda günlük fiyat ve şirket işlemleri verisinin yeterliliği
bilinmelidir. Kapsam yetersizse raporlama ve skor akışı üzerinde ilerlenir;
eksik fiyatlar aylık piyasa değerleriyle doldurulmaz. Çözülemeyen getiri
engelleri kullanıcıya o gün bildirilir. Getiri akışı tamamlanmadan asıl MVP
hedefi tamamlandı sayılmaz; yalnız çalışan skor ekranı teslimi kısmi teslimdir.

Tamamlanma ölçütü: yerel veri arşivi ve sürümlü ayarlarla tek girişten
13 aylık skor/seçim, tanımlı dönem için işlem ve getiri raporu, veri kapsamı
raporu ve dışa aktarılabilir sonuç üretilebilmesi. Kaynak arşivleri Git'te
olmadığından kurulum belgesi gerekli yerel girdileri ayrıca tarif etmelidir.

## İlerleme

- [x] Mevcut durum ve teslim kapsamı incelendi; bu plan oluşturuldu.
- [x] DataStore okuyucusu ve araştırma tablosu: yerel kaynak aktarımı ve CSV/manifest çıktıları; [kullanım](datastore_import.md).
- [x] Günlük fiyat/şirket işlemleri kapsamı ve engel listesi: [12 Kasım denetimi](archive/reports/portfolio_data_readiness_2026-11-12.md).
- [x] Yeni dengeli araştırma stratejisinin aynı sürümüyle 13 aylık skor/seçim üretimi.
- [ ] İşlem ve portföy motoru.
- [ ] Getiri/risk raporu.
- [ ] Tek çalıştırma akışı ve sonuç görünümü.
- [ ] Uçtan uca kontrol, kurulum belgesi ve teslim gönderimi.

12 Kasım denetiminde 30 şirket × 252 seansın fiyatları, ham kaynaklar ve
PostgreSQL kayıtları eşleşti. Bu adım veri incelemesini tamamlar; getiri motorunu
tamamlamaz. 30 temettü ve 1 bedelsiz işaretinin uygulanabilir tutar/lot kayıtları,
üç SASA sermaye olayının portföy anlamı ve fiyat düzeltme türü açık. Mevcut
araştırma seçimlerinin olası elde tutma aralıklarında öncelikli 7 temettü var.
Son sinyalin sonraki seansı 26 Ekim 2026, mevcut fiyat arşivinin dışındadır.

12 Kasım takip çalışması: [mevcut seçimleri etkileyen 7 temettünün KAP tutar ve
ödeme takvimleri](archive/reports/cash_dividend_review_2026-11-12.md) kaynak siciline bağlandı.
Seçili elde tutma aralıklarında eksik temettü takvimi kalmadı. Tam evrendeki
diğer 24 olay, fiyat düzeltme türü ve getiri motoru işleri ayrıca açık kaldı.

Aynı günün [fiyat ve temettü politikası incelemesinde](archive/reports/portfolio_price_dividend_policy_2026-11-12.md)
7.560 DataStore OHLC kaydı için `RAW_TRADED` anlamı kaynakla doğrulandı.
Ana senaryo KAP net temettüsü, ayrı karşılaştırma brüt temettü olarak belirlendi;
alacak hak kullanımında, nakit ödeme günü sonunda tanınır. Yeniden kullanım
ödeme tarihinden sonraki ilk planlı dengelemede mümkündür. Fiyat türü engeli
kalktı. Sıradaki iş bu sözleşmeyle portföy motorunu uygulamak; olay kapsamı,
sinyallerin tarihsel kullanılabilirliği ve son sinyalin dönem sonu kuralı açık.

12 Kasım motor teslimi: mevcut 13 sıralı seçim kesiti ve tüm rasyo ağırlıkları
korunarak net ve brüt senaryolar 252 seansı tamamladı. 12 dengeleme, senaryo
başına 73 işlem ve 7 temettü hakkı işlendi. Son sinyal beklemede bırakılıp
mevcut pozisyonlar 23 Ekim kapanışından değerlendi. 413 test ve 185 alt test
geçti; kaynak/işlem defterinden bağımsız tekrar hesaplama da eşleşti.
[Sonuçlar ve devam eden kaynak sınırlamaları](archive/reports/portfolio_engine_2026-11-12.md).

12 Kasım strateji deneyleri: `scripts.compare_strategies` aynı 5.070 rasyo
kesitinde ayrı TOML ağırlık/filtre dosyalarından skor ve ilk beşi yeniden
üretir; ana strateji referans olarak korunur. Örnek üç stratejinin altı
senaryosundan dördü tamamlandı; kalite ağırlıklı iki senaryo eksik GUBRF
temettüsü nedeniyle açık gerekçeyle engellendi. En iyi strateji otomatik
seçilmez. 451 test ve 185 alt test geçti.
[Parametreler, kullanım ve karşılaştırma](archive/reports/strategy_comparison_2026-11-12.md).

13 Kasım GUBRF tamamlaması: 14 Ekim hak kullanımı için pay başına brüt
4,4910179 TL, net 3,8173652 TL ve 16 Ekim ödeme tarihi KAP ihraççı,
Borsa İstanbul ve MKK kayıtlarıyla eşleştirildi. Kalite varyantı 252 seansı
net %2,4940 / brüt %2,9934 getiriyle tamamladı; altı senaryonun tamamı
çalışıyor. Ağırlıklar, filtreler, seçimler ve diğer stratejilerin sonuçları
korundu. 475 test ve 185 alt test geçti. Araştırma niteliği ve tarihsel kaynak
doğrulamasındaki sınırlar sürüyor.
[Kaynaklar, bağımsız kontrol ve güncel sonuçlar](archive/reports/gubrf_dividend_2026-11-13.md).
