# Kapanan ortalama bakiye hesaplarının kaynaklarla yeniden açılması

5 Kasım 2026. Son bilgi tarihi 23 Ekim 2026. Sabit yatırım evreni, beş onaylı emsal, dokuz finansal rasyo ve ağırlıklar korunur. Bu çalışma, önceki [kapsam ve ortalama bakiye kontrolünün](balance_scope_review_2026-11-05.md) kapattığı hesaplarda kaynak tamamlamasıdır.

## Sonuç

**195 kapalı rasyo hesabı yeniden açıldı:** 107 ROE ve 88 ROA. Önceden boş olan 61 şirket/ay skoru tekrar üretilebildi. Önceden sayısal olup bu çalışmada boşalan skor veya ham rasyo değeri yok.

| Gösterge | Sıkı kontrol sonrası 1.6.0 | Kaynak tamamlaması 1.7.0 |
|---|---:|---:|
| Uygun şirket/ay | 110 | 171 |
| Dışlanan şirket/ay | 280 | 219 |
| Beş adayın tamamlandığı ay | 6 | 12 |
| Seçim kaydı | 42 | 63 |

390 şirket/ay kararı ve 2.938 uygulanabilir finansal rasyo/skor bileşeni aynı anahtarlarla karşılaştırıldı. 30 kayıtta iki sayısal skor arasında değişim, 61 kayıtta boş skordan sayısal skora geçiş var. Ham rasyo alanında 195 yeniden açılışa ek olarak 21 sayısal değer değişti; aynı raporun doğrudan özkaynak karşılaştırması kullanılınca önceki endeksle dönüştürülmüş değerle küçük farklar oluşabiliyor. 212 bileşenin durumu değişti; bu sayı emsal yeterliliğindeki değişimleri de içerir. Sıralı ilk beş listesi 10 ayda değişti.

Ekim 2025'te üç uygun aday var: GARAN, AKBNK ve ISCTR. Beşinci kontenjana kadar belirsiz hesaplarla doldurma yapılmadı. Diğer 12 ayda beş aday tamamlanıyor. Son kesitte liste KOZAL, AKBNK, GARAN, TUPRS ve ASTOR olarak kaldı.

**231 test ve 165 alt test geçti.** Kaynak veya sayfa metni değişikliği, yanlış kapsam/tarih, mutabakat farkı, bozulmuş inceleme tutarı ve PDF satırının sayısal sayfa numarasıyla karışması test edildi. Mevcut ASTOR'un üç incelemesi gerçek arşivden yeniden çözümlendi ve tutarları korundu. Yeni 35 özkaynak kaydının tamamı kaynak dosyalarından tekrar doğrulandı. Yeni sicil özetleri skor çıktısında kayıtlıdır. `git diff --check` kontrolü de uygulandı.

Strateji sürümü 1.7.0, ortalama bakiye politikası 1.1.0 ve metrik sözlüğü 1.3.0. TTM politikasının formülleri ve 2.3.0 sürümü korunur; yalnız yeni doğrulanmış kaynak sicilleri hesaplamaya açılır.

## Kaynak doğrulaması

34 ek tarihsel KAP finansal raporu arşivlendi. İndirme listesi yalnız ilgili ortalama bakiye girdilerinin mevcut manifestteki tarihsel bildirimlerinden oluşturuldu; bugünün yeni finansal raporları eklenmedi. Mevcut kaynak indirme aracının altı saniyelik beklemesi ve yayımlanma tarihi/kapsam kontrolleri kullanıldı. ASTOR'un ertelenmiş araştırması, piyasa verisi ve sermaye belgesi taraması başlatılmadı.

75 eksik KAP belgesinden 34'ü arşivlendi; KOZAL 1441174 indirmesinde bağlantı sıfırlanınca araç ağ hatasında durma kuralıyla sonlandı. Aynı isteğe otomatik tekrar yapılmadı. Bu hedef listesinde 41 kaynak bekliyor. KAP hedef listesi yalnız sayısal bildirim kimliklerini içerir; DSTKF'nin kısmi ek kaydı tam KAP finansal raporu sayılmaz.

ISCTR 1322414 ve 1353390 raporlarında açıkça tarih verilen TMS 29 uygulanmadığı ifadesi vardı; PDF ayrıştırması `uygulanmam ış` biçiminde kelimeyi bölüyordu. Yalnız bu açık politika fiilindeki bölünme onarıldı. Dönem tarihi ve enflasyon düzeltmesi yapılmadığına ilişkin ikinci koşul korunur; genel bir banka muafiyeti kabulü eklenmedi.

Kaynakla bağlı ölçüm bazı sicili **191'den 225'e** çıktı: 34 kayıt eklendi, eski kabul edilmiş kayıt kaldırılmadı. Aynı rapor içindeki tarihli TÜFE tablolarından doğrulanmış endeks tablosu sayısı **110'dan 134'e** çıktı. Farklı bazlı ham endeks seviyeleri birleştirilmedi ve tutarlılık koşulları gevşetilmedi. Sayıların birimi rapor/sicil kaydıdır; şirket/ay veya açılan rasyo sayısı değildir.

## Aynı raporun özkaynak değişim tablosu

AGHOL, BIMAS, FROTO, KCHOL, KRDMD, MGROS, SAHOL ve ULKER için toplam **35 raporda** cari raporun satın alma gücüyle sunulmuş önceki yıl aynı tarihli ana ortaklık özkaynağı doğrulandı. AGHOL yalnız emsaldir. Bu 35 kaydın tamamı aylık seçimlerde farklı bir sonuç yaratmak zorunda değildir; sicil, arşivdeki uygun rapor sürümlerini kapsar.

Yeni `equity_table_reviews.json` sicilindeki her kullanımda:

- Şirket, bildirim, dönem, konsolide kapsam, para birimi, sunum birimi ve yayımlanma tarihi eşleşir.
- PDF ve ana bildirim dosyalarının SHA-256 özetleri, arşiv kanıtı ve çıkarılmış sayfa metninin özeti doğrulanır.
- Sayfa başlığı özkaynak değişim tablosunu ve cari dönem satın alma gücünü açıkça belirtir. Gelir tablosu karşılaştırması bilanço bakiyesi yerine geçirilmez.
- Kapanış satırlarının tarihleri cari gün ve tam bir yıl önceki aynı gündür. Dönem başı satırı veya başka tarih kullanılmaz.
- Ana ortaklık sütunu, cari bilançonun ana ortaklık tutarıyla eşleşir. Cari ve önceki satırların özkaynak bileşenleri ana ortaklık toplamına tam eşittir. Azınlık ve grup toplamı sütunları varsa iki tarihte de ana ortaklık + azınlık = grup toplamı koşulu aranır.
- Belirsiz sütun, birden çok aday satır veya mutabakat farkı kabul edilmez. Bu iş için tutar toleransı eklenmedi. PDF'deki bileşen çizgileri yalnız toplam kontrolünde sıfır katkı olarak işlenir; eksik ana bilanço girdisine sıfır yazılmaz.
- Eski ASTOR inceleme yolu ve doğrulanmış tutarları aynen korunur; yeni tarama ASTOR'u dışarıda bırakır.

BIMAS 1605794 için PDF'nin fiziksel 6. sayfası görüntü olarak da incelendi: başlık cari satın alma gücünü, sağdaki üç sütun ana ortaklık/azınlık/toplam ayrımını ve iki kapanış tarihini gösteriyor. Görsel kontrol, programdaki sayısal ve kaynak kontrollerine ek olarak yapıldı.

## Devam eden açıklar

DSTKF'nin bilançosundaki boş azınlık satırı sıfıra çevrilmedi. 1636636 raporunun fiziksel 17. sayfasındaki konsolidasyon dipnotu Destek Yatırım Bankası için %99,99 pay ve %0,01 diğer pay gösteriyor. Dolayısıyla yalnız kâr dağılımındaki sıfırdan hareketle bilanço azınlık payının sıfır olduğu sonucuna gidilmedi. Tutarı ayrıca doğrulanmadan ana ortaklık özkaynağı açılmıyor.

Güncel ortalama bakiye kaynak envanteri 282 ayrı rapor/kapsam bağımlılığı içerir: 197 ölçüm bazı doğrulanmış, 85 açık. Açıkların 31'i arşivde belge bulunduğu halde bilanço ölçüm doğrulaması bekler; 54'ü bu arşiv düzeninde tam belge seti bulunmayan kaynaklardır. Bu 54 sayısı, yukarıdaki 41 bekleyen KAP indirmesiyle aynı kapsam değildir; kaynak adı, kısmi ek kayıtlar ve durdurulmuş araştırmalar envanterde ayrıca bulunur. Aynı raporun kendi bilanço karşılaştırması yeterliyse eski rapor, varlık ortalaması için zorunlu bağımlılığa eklenmez.

ENKAI, PGSUS, THYAO ve TAVHL'de nakit akışına özgü eski açıklar ile döviz esaslı bilanço bazları bu çalışmayla otomatik onaylanmadı. Kaynak bulunması ve ölçüm başlığının doğrulanması, bütün kalemlerin muhasebe tanımının doğrulandığı anlamına gelmez.

## Tekrar üretim ve veri arşivi

Yeni skor çıktısı `outputs/financial_scores_recovered_balances_2026-11-05`, karşılaştırma referansı `outputs/financial_scores_balance_review_2026-11-05` klasörüdür. Daha eski 1.5.0 skorları ve 1.6.0 inceleme sonuçları değiştirilmedi. Eski 4 Kasım kapsam raporu tarihsel referanstır.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_measurement_bases
.\.venv\Scripts\python.exe -m scripts.review_price_indices
.\.venv\Scripts\python.exe -m scripts.review_equity_tables
.\.venv\Scripts\python.exe -m scripts.research.source_plans plan-balances
.\.venv\Scripts\python.exe -m scripts.build_financial_scores --output outputs/financial_scores_recovered_balances_2026-11-05
.\.venv\Scripts\python.exe -m scripts.research.analyze_score_sensitivity compare-balances --before outputs/financial_scores_balance_review_2026-11-05 --after outputs/financial_scores_recovered_balances_2026-11-05
```

Bu komutlar mevcut yerel arşivi kullanır. Sicillerin yeniden üretilmesi dosya yazar; yeni bir karşılaştırmadan önce referans çıktılar korunmalıdır. GitHub'a kod, kaynak sicilleri, testler ve bu rapor gider. `outputs/` PDF/CSV arşivi ve skor çıktıları, `.cache`, `.env` ve sanal ortam Git dışında kalır. PostgreSQL güncellenmedi. Getiri veya işlem gerçekleştirme backtesti yapılmadı.
