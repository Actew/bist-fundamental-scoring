# Nakit akışı ve amortisman TTM incelemesi

**Sonraki güncelleme:** Küçük parasal farkların uyarıyla kabul edildiği 2.3.0 politika / 1.5.0 strateji [tolerans ve skor etkisi raporunda](materiality_policy_impact_2026-11-04.md). Açık TTM kaydı 61'e indi; skor ve seçimler değişmedi. Aşağıdaki 2.2.0 sayıları bu önceki aşamaya aittir.

**Tarih:** 4 Kasım 2026. **Ölçüm politikası:** 2.2.0. **Strateji:** 1.4.0.

## Sonuç

**Açık rapor sayısı 28'den 17'ye, doğrulanmamış TTM metrik/şirket/ay kaydı 159'dan 71'e indi.** 88 ek TTM kaydı hesaplanabilir oldu. Kalan kayıtlar için sayısal değer üretilmiyor; incelemenin tamamı bitmiş değildir.

| Gösterge | Önce | Sonra |
|---|---:|---:|
| Aktif 209 kaynakta tamamen incelenmiş rapor/kapsam | 181 | 192 |
| Kısmen açık rapor/kapsam | 28 | 17 |
| Döviz grubunda nakit akışı yöntemi kabul edilen rapor | 2 | 13 |
| Döviz grubunda D&A sunumu kabul edilen rapor | 2 | 21 |
| Doğrulanmamış TTM metrik/şirket/ay | 159 | 71 |
| Aktif dokuz rasyoda OK sonuç | 3.018 | 3.054 |
| Aktif dokuz rasyoda UNVERIFIED_INPUT | 84 | 48 |
| Stratejiye uygun şirket/ay | 235 | 253 |
| Stratejiden dışlanan şirket/ay | 155 | 137 |

Açılan 88 kayıt: **CFO_TTM 18, D_AND_A_TTM 35, türetilmiş EBITDA_TTM 35**. Şirketlere dağılımı ENKAI 24, EREGL 30, THYAO 22, PGSUS 12. Aktif stratejide faaliyet nakdi/net kâr ve net borç/FAVÖK için 18'er olmak üzere toplam **36 ek rasyo/şirket/ay sonucu** OK oldu. Bunlar yeni rasyo çeşidi sayıları değildir.

Kalan 71 TTM kaydı **CFO 35 + D&A 18 + FAVÖK 18** şeklindedir. Beşli aday üretimi 13 kesimin tamamında sürüyor; toplam seçim kaydı 65. Bazı aylarda ENKAI seçimlere girdi. Bunlar finansal kalite denemesi sonuçlarıdır; getiri veya işlem backtesti değildir.

**211 test ve 161 alt test geçti.** Toplam 1.589 yaprak TTM denklemi yeniden hesaplandı; FAVÖK'ün güncel iki alt girdinin toplamına eşitliği ayrıca kontrol edildi. 13 kabul edilmiş nakit kaynağının cari ve karşılaştırmalı sütunları için **26 nakit mutabakatı sıfır farkla** geçti. Önceki 220 uyarı kontrolü, 113 emsal ham dosyasının bütünlük kontrolü ve KLGYO borç denetimi de geçti. Ana hesaplama ile bağımsız denetim aynı kaynak sicili SHA-256 özetlerine ve aynı 253/137 uygunluk sayılarına sahip.

Geniş altı-metrik envanterinde açık bağımlılık sayısı 26'dır: aktif plandaki 17 kısmi kayda ek olarak eski üç dosya yolunun dokuz tarihsel bağımlılığı. Bu sayı indirilmemiş PDF sayısı değildir. Aktif planın 209 PDF'si yerelde bulunuyor.

## Yapılan çalışma

Önceki aşamada kısmen açık kalan 28 rapor incelendi. Kontrol amacıyla önceki iki onaylı PGSUS yıl sonu raporu da dahil edilerek beş şirketin toplam 30 raporunda aynı kurallar çalıştırıldı. İnceleme mevcut KAP PDF'leri, ham finansal tablo girdileri, gider dipnotları ve dönem karşılaştırmaları üzerinde yapıldı. THYAO 2025 yıl sonu ile PGSUS 2026 ilk çeyrek raporlarının resmî KAP İngilizce ekleri de indirildi; Türkçe belgelerdeki açıkları kendiliğinden kapatan ek bir açıklama bulunmadı.

Her raporda nakit akışı ile amortisman için ayrı onay aranıyor. Gelir tablosunun çevrim yöntemi, tek başına nakit akışını açmıyor. Yayımlanmamış bir döviz kuru tahmin edilmedi; ham tutarlar veya karşılaştırmalı sütunlar değiştirilmedi. Bütün sonuçlar yayımlanmış TL sunumu içindir; sabit kurla veya tek bir kapanış kuruyla yeniden hesaplanmış finansal tablolar değildir.

## Kabul edilen kanıtlar

### Nakit akışı

ENKAI'nin [2025 yıl sonu raporu 1566104](https://www.kap.org.tr/tr/Bildirim/1566104), PDF sayfa 42'de nakit akışının önce USD tablolarla hazırlandığını, ardından ilgili kurlarla TL'ye çevrildiğini açıklıyor. Önceki FY'de aynı açıklama PDF sayfa 41'de bulunuyor.

EREGL'nin [2025 yıl sonu raporu 1557665](https://www.kap.org.tr/tr/Bildirim/1557665), PDF sayfa 42'de nakit akışının fonksiyonel para biriminden sunum para birimine çevrildiğini ve farkların nakit akışında çevrim farkı olarak gösterildiğini açıklıyor. Önceki FY'de karşılığı PDF sayfa 43'tür.

Bu açıklamalar ilgili dönemin cari ve karşılaştırmalı nakit mutabakatıyla birlikte doğrulanıyor:

```text
Dönem sonu nakit
  = dönem başı nakit
  + faaliyet nakdi + yatırım nakdi + finansman nakdi
  + ayrı yayımlanmış kur etkisi
  + varsa ayrı yayımlanmış enflasyon etkisi
```

Fark kalanı tam sıfır olmalı; eksik kur etkisi bir denkleştirme tutarıyla tamamlanmaz. Bütün girdilerin akış dönemleri de kontrol edilir. Nakit politikası bu açıklıkta olmayan bir rapor yalnız toplamı uzlaştı diye onaylanmaz. Bu kontrol, şirketteki her döviz işleminin fiilî kurunu yeniden denetlemek değildir; resmî TL nakit tablosunun yöntemi ve iç tutarlılığına ilişkin kanıttır.

**Yedi ara rapor**, önceki FY'nin nakit politikasına kendi içindeki tarihli politika tutarlılığı beyanıyla bağlandı: ENKAI 2025/6, 2025/9, 2026/3; EREGL 2025/9, 2026/3, 2026/6, 2026/9. Her birinde cari ve karşılaştırmalı nakit mutabakatı ayrıca sağlandı. FY belgesinin cari rapordan önce yayımlandığı ve aynı şirkete/kapsama ait olduğu doğrulandı. Yalnız “FY ile birlikte okuyunuz” ifadesi yeterli sayılmadı.

### Amortisman/itfa

İki ayrı kanıt yolu kullanılıyor:

1. **Gider dipnotuyla sayısal uzlaştırma:** Cari ve karşılaştırmalı D&A tutarı, aynı dosyanın gider tablosunda ayrı ayrı eşleşmeli. YTD ve yalnız çeyrek sütunları tarih başlıklarıyla ayrılır. ENKAI yıl sonu notlarında amortisman ile itfa/tükenme alt toplamlarının genel toplamı da kontrol edilir. Bu yol 14 raporda sağlandı.
2. **Nakit tablosunun tamamına ilişkin çevrim kanıtı:** Ayrı nakit politikası, tarihli devamlılık beyanı gerekiyorsa o beyan ve iki dönemlik nakit mutabakatı birlikte doğrulanmışsa, aynı tablodaki D&A satırının TL sunumu da bu kapsamda kabul edilir. Bu yol yedi ek raporda sağlandı. Bu raporlarda gider dipnotunun aynı tutarı ürettiği iddia edilmez; `DA_CASH_STATEMENT_TRANSLATION_VERIFIED` uyarısı taşınır.

Gider dipnotu yolunda `DA_EXPENSE_RECONCILED` uyarısı bulunur. FAVÖK her zaman doğrulama sonrasındaki faaliyet kârı ve D&A toplamından yeniden üretilir. `APPROXIMATE_EBITDA` ve `CROSS_RELEASE_TTM` uyarıları devam eder. Nakit akışındaki D&A düzeltmesiyle hesaplanan bu yaklaşık FAVÖK, şirketin açıkladığı düzeltilmiş FAVÖK veya EBITDAR olarak sunulmaz.

## Onaylanmayan veya sınırı bulunan durumlar

**PGSUS 2025 ara dönem karşılaştırmaları:** Aynı dosyanın nakit akışı ve gider dipnotunda önceki YTD amortismanı farklı:

| Bildirim / dönem | Nakit akışı karşılaştırması | Gider dipnotu karşılaştırması | Fark |
|---|---:|---:|---:|
| [1477669 / 2025-06](https://www.kap.org.tr/tr/Bildirim/1477669) | 5.584.589.446 TL | 5.584.589.464 TL | 18 TL |
| [1513578 / 2025-09](https://www.kap.org.tr/tr/Bildirim/1513578) | 8.736.670.720 TL | 8.736.728.145 TL | 57.425 TL |

İlk raporda PDF sayfa 10 ve 28 görüntü olarak da karşılaştırıldı. Kaynakta yazılı tutarlar korundu; küçük fark için dahi hayalî düzeltme yapılmadı. Bu durumlar bütün finansal raporun yanlış olduğu şeklinde yorumlanmıyor; iki sunumun neden ayrıştığı doğrulanmadan ilgili eşleştirme onaylanmıyor.

**ENKAI 2026/6:** [1650586](https://www.kap.org.tr/tr/Bildirim/1650586) raporunda PDF sayfa 16'daki politika devamlılığı ifadesi 31 Aralık **2026**'ya, daha sonraki sayfadaki açıklama 31 Aralık **2025**'e atıf yapıyor. İleri tarihli yıl referansı düzeltilmiş varsayılmadı; bu raporda önceki FY nakit politikasını otomatik devralma kapalı kaldı. Aynı şirketin diğer üç ara raporunda bu çelişki bulunmuyor.

**THYAO:** [1565996](https://www.kap.org.tr/tr/Bildirim/1565996), PDF sayfa 35'te nakit ve nakit benzerlerindeki kur farklarının önceki düzeltme satırından ayrı kur etkisi satırına yeniden sınıflandığını açıklıyor. Eski raporlarda, arşivlenmiş tabloda aynı ayrı satır bulunmadığı için yeni sınıflama geriye varsayımla taşınmadı. Altı raporun amortismanı gider dipnotlarıyla doğrulandı; faaliyet nakdi için bütün dönemleri bağlayan çevrim/sınıflama kanıtı halen eksik.

**TAVHL:** Yıllık gider dipnotundaki toplu satır amortisman, itfa ve değer düşüklüğünü birlikte adlandırıyor. Ayrı D&A ve nakit çevrim kanıtı tamamlanmadan bu satır otomatik biçimde saf amortisman sayılmadı. FY'nin tek dosyadan alınmasına ilişkin önceki davranış, bütün ara dönem birleşimlerinin doğrulandığı anlamına gelmez.

**EREGL/ENKAI gider farkları:** Bazı ara raporlarda seçilen gider alt kalemleri, nakit akışındaki D&A düzeltmesine tam eşit değil veya gereken ayrıntı yayımlanmamış. Bu tek başına bir şirket hatası olarak adlandırılmadı. Nakit tablosunun tamamına ilişkin bağımsız kanıt varsa o yol açıkça işaretlenerek kullanılır; yoksa eksik korunur.

Kur etkisinin nakit akışından ayrı ele alınması için [IFRS Foundation'ın resmî IAS 7 metni, paragraf 25–28](https://www.ifrs.org/content/dam/ifrs/publications/pdf-standards/english/2021/issued/part-a/ias-7-statement-of-cash-flows.pdf?bypass=on) kontrol edildi. Bu standart, tek başına bir şirket/dönem için kaynak onayı yerine konulmadı.

## Kalan işlerin kapsamı

Kaynak bazında CFO için 17, D&A için dokuz inceleme açık; aynı rapordaki iki eksik birlikte sayılınca **17 rapor kısmen açık** kalıyor:

| Şirket | CFO açık | D&A açık | Kısmen açık rapor |
|---|---:|---:|---:|
| ENKAI | 1 | 1 | 1 |
| EREGL | 0 | 0 | 0 |
| PGSUS | 4 | 2 | 4 |
| TAVHL | 6 | 6 | 6 |
| THYAO | 6 | 0 | 6 |

Açık kayıtların bildirim kimlikleri:

- ENKAI: **1650586** (2026/6).
- PGSUS: **1477669** (2025/6), **1513578** (2025/9), **1605480** (2026/3), **1648790** (2026/6). İlk ikisinde CFO ve D&A, son ikisinde yalnız CFO açık.
- TAVHL: **1393795** (2024/FY), **1507407** (2025/9), **1558025** (2025/FY), **1597739** (2026/3), **1637970** (2026/6), **1685312** (2026/9). CFO ve D&A açık.
- THYAO: **1396940** (2024/FY), **1472624** (2025/6), **1512543** (2025/9), **1565996** (2025/FY), **1598897** (2026/3), **1643238** (2026/6). Yalnız CFO açık.

Sonraki kaynak ihtiyacı, PGSUS/THYAO'da dönemler arası nakit kur etkisi ve yeniden sınıflamaların uzlaştırılması, TAVHL'de ayrı D&A kapsamı ve nakit çevrim politikası, ENKAI 2026/6'da çelişkili yıl atfının resmî açıklamasıdır. Bilinmeyen kur, tutar veya düzeltme tahmin edilmez.

ROE/ROA ortalama bilanço bazları, ASTOR'un önceki 19 eksik sonucu, fiyat/pay doğrulaması ve getiri backtesti bu çalışma ile tamamlanmış sayılmadı.

## Dosyalar ve tekrar üretim

- `src/providers/cash_flow_evidence.py`: iki dönemlik nakit mutabakatı, tarihli D&A gider satırı ve alt toplam kontrolü.
- `src/providers/fx_measurement.py`: ayrı nakit politikaları, önceki FY'ye tarihli bağlantı, çelişkili yıl ve metrik izin kontrolü.
- `scripts/research/review_fx_ttm_sources.py`: kanıtları kaynak siciline ve dönem bazlı CSV'ye kaydeder.
- `scripts/research/fx_tools.py`: bu aşamanın önceki sonuçlara göre değişimini denetler.
- `outputs/cash_fx_review/`: rapor/kapsam durumları, açılan ve açık kalan TTM kayıtları, toplu sonuç ve görsel kanıtlar.
- `outputs/fx_cash_support/`: KAP'taki iki İngilizce ekin değişmemiş PDF arşivi ve kaynak özetleri.

Önceki aşama `outputs/ttm_measurement_before_cash_fx_review_2026-11-04` ve `outputs/financial_scores_before_cash_fx_review_2026-11-04` altında korundu. Ham PDF, XLS ve finansal CSV'ler değiştirilmedi; veri tabanına yeni tutar yazılmadı. Ağırlıklar, seçim evreni ve onaylı emsal havuzu aynı kaldı.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_fx_ttm_sources
.\.venv\Scripts\python.exe -m scripts.audit_ttm_measurement
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_ttm_source_completion
.\.venv\Scripts\python.exe -m scripts.research.fx_tools audit-cash
.\.venv\Scripts\python.exe -m pytest -q
```
