# KAP sermaye tarihçesi — 2 Kasım 2026

İnceleme evreni ISCTR, SAHOL, SASA ve ULKER; backtest aralığı 23 Ekim 2025–23 Ekim 2026.

## İndirme sonucu

Önceki 172 eksik aday belgenin 100'ü indirildi. Ardından KAP HTTP 429 döndürdü ve yeni istekler durduruldu. Son durum 191/263 indirildi, 72 eksik. Bu sayılar HTML bildirim gövdeleridir; PDF eklerinin tamamlandığı anlamına gelmez. Mevcut ham dosyalar değiştirilmedi; özetleri manifestle kontrol edildi.

Kalan 72 aday backtest başlangıcından öncedir: SASA 36, ISCTR 22, SAHOL 11, ULKER 3. Backtest penceresine giren 60 aday bildirimin HTML gövdesi artık eksiksiz arşivlidir. Bu, bütün şirket tarihçesinin veya bütün ek belgelerin doğrulandığı anlamına gelmez.

Toplayıcının sonraki denemelerdeki varsayılan istek aralığı 6 saniyeye çıkarıldı. `Retry-After` hem saniye hem HTTP tarihi biçiminde işlenir. Bekleme eşiği geçmeden yeni indirme yapılmaz. Bu turdaki 429 kaydı `outputs/kap_capital_scope/access_status.json` içindedir; yanıtın özgün Retry-After başlığı önceki sürüm tarafından saklanmadığı için bu turda 30 dakikalık varsayılan bekleme kullanılmıştır.

## Sermaye tarihlerinde bulunan düzeltmeler

Üç SASA artırımının tutarı dört ayrı kanıtla uzlaştırıldı: MKK kaydi ihraç, şirket işlemi, tescil ve Borsa endeks düzenlemesi. Başvuru/karar bildirimi yeni sermaye olarak aktifleştirilmedi.

| Yeni sermaye (TL) | MKK kaydi ihraç | Şirketin işlem/tamamlama tarihi | Tescil | BIST endeks pay adedi yürürlüğü |
|---|---|---|---|---|
| 46.255.615.356,80 | 12 Mayıs 2026 | 13 Mayıs 2026 | 3 Haziran 2026 | 25 Mayıs 2026 |
| 47.040.878.514,69 | 9 Haziran 2026 | 10 Haziran 2026 | 22 Haziran 2026 | 12 Haziran 2026 |
| 52.501.931.146,27 | 6 Temmuz 2026 | 6 Temmuz 2026 | 5 Ağustos 2026 | 9 Temmuz 2026 |

MKK kaynakları ve yayımlanma zamanları:

- [1606173](https://www.kap.org.tr/tr/Bildirim/1606173): 12 Mayıs 2026 14:20:21; 2.439.999.996 TL nominal kaydi ihraç.
- [1615470](https://www.kap.org.tr/tr/Bildirim/1615470): 9 Haziran 2026 17:13:18; 785.263.157,89 TL nominal kaydi ihraç.
- [1624883](https://www.kap.org.tr/tr/Bildirim/1624883): 6 Temmuz 2026 15:10:07; 5.461.052.631,58 TL nominal kaydi ihraç.

Her artışta önceki sermaye + MKK ihraç tutarı = yeni sermaye eşitliği tam sağlanır. Yeni sermaye hem şirket/tescil hem Borsa duyurusuyla eşleşir. Borsa kaynakları sırasıyla [1610396](https://www.kap.org.tr/tr/Bildirim/1610396), [1616252](https://www.kap.org.tr/tr/Bildirim/1616252), [1629336](https://www.kap.org.tr/tr/Bildirim/1629336).

**Uygulanan politika:** çıkarılmış pay miktarı için MKK'nın gerçekleşmiş kaydi ihraç günü esas alınır; biliniyor olma anı MKK bildirim yayımıdır. BIST endeksinde yeni pay adedinin kullanılmaya başladığı gün ayrı saklanır ve şirket sermayesinin tarihi yerine geçirilmez. Tescil tarihi de ayrı kalır. MKK'nın önceki tarihli ihraç bilgisini sonradan açıklaması halinde geçmişe bilgi taşınmaz.

Dolayısıyla 9 Haziran saat 17:13:18'den önceki kesim, o MKK bildirimini kullanamaz. Gelecek zamanlı ihraç planı, tamamlanmış ihraç olarak ayrıştırılmaz. Sonraki tescil ve endeks bilgileri yalnızca çevrimdışı uzlaştırma dosyasında birleştirilir; daha erken işlem anına sızmaz.

## Kod ve veri değişiklikleri

- `src/providers/mkk_capital.py`: gerçekleşmiş kaydi ihraç tutarı/ISIN/tarihi ile ayrı BIST endeks tarihini okur; plan, çelişki ve belirsiz çoklu eşleşmeyi kabul etmez.
- `src/providers/capital_timeline.py`: yeni MKK kayıtlarını kaynak türü, yayıncı, SHA-256, ISIN, tutar ve sermaye eşitliğiyle kontrol ederek yükler.
- `config/capital_timeline_reviews.csv`: eski, daha geç yayımlanan şirket tamamlama kaynaklarının yerine üç MKK kaydı bağlandı. Önceki şirket belgeleri silinmedi.
- `scripts.research.build_capital_timeline timeline`: yedi başlangıç/olay kaydı, 52 aylık sermaye gözlemi ve güncellenen aday pay tarihçesini üretir. Yayım gecikmesi listesi boşsa da geçerli başlıklı CSV yazar.
- `scripts.research.build_capital_timeline audit-scope`: belge kapsamını, inceleme durumlarını, ek belge kuyruğunu ve üç artırımın dört kaynak arasındaki tutar/tarih uzlaştırmasını üretir.
- `config/capital_scope_body_reviews.csv`: 20 genel bildirim gövdesi incelendi. Bağlı ortaklık artırımı, ödünç pay iadesi, temettü fiyat düzenlemesi, tahvil ihracı, başvuru ve ihraç belgesi ayrı sınıflandırıldı; bunlardan yeni bir pay artışı uydurulmadı.

## Kalan doğrulamalar

1. 72 eski aday bildirimin indirilmesi: arşivin 263/263 tamamlanması için hâlâ gerekli.
2. Backtest penceresindeki 13 esas sözleşme/esas sözleşme tadili bildiriminin ekleri: HTML indirme, eklerin okunması ve onaylanması anlamına gelmez. Nominal değer ve pay grubu incelemesi bu aşama tamamlanmadan kapatılmaz.
3. Başlangıç sermayesi, tarihsel kotasyon birimi ve pay sınıfı kapsamı için dönemsel kanıtların birleştirilmesi. ISCTR A/B/C toplam modeli korunur; A sınıfı tarihsel ham fiyatı hâlâ yetersizdir.

Üç SASA artırımının tutar ve ayrı tarih türleri uzlaştırıldı. Bütün pay adedi tarihçesi `VERIFIED` yapılmadı. Finansal tablo içeriği ve ham fiyatlar değiştirilmedi; doğrulanmamış girdilerle değerleme rasyosu açılmadı.

## Çıktılar ve kontroller

- `outputs/kap_capital_scope/candidate_manifest.csv`: 191 mevcut, 72 eksik belge.
- `outputs/kap_capital_scope/evidence_review.csv`: belge bazında inceleme sınıfı ve durumu.
- `outputs/kap_capital_scope/attachment_review_queue.csv`: kaynak üst bildirimi ve yayımlanma zamanıyla ek belge listesi.
- `outputs/kap_capital_scope/capital_transition_reconciliation.csv`: MKK/şirket/tescil/endeks zamanları ve kaynak bağlantıları.
- `outputs/kap_capital_scope/audit_summary.json`: güncel kapsam ve açık doğrulamalar.
- `outputs/kap_capital_evidence/capital_timeline.csv`, `monthly_capital_timeline.csv`, `share_count_history_reviewed_candidates.csv`: güncellenmiş olay ve aday tarihçeleri.

127 test ve 112 alt test geçti. Yeni testler MKK tamamlanma/plan ayrımını, ondalık tutarları, endeks tarihinin ayrı tutulmasını, yayımlanma saniyesi sınırını ve HTTP Retry-After biçimlerini kapsar. Makine incelemesi 191 ham belge özetini kontrol eder; üç sermaye geçişinin bağımsız kaynak tutarlarını tam eşitlikle uzlaştırır.

```powershell
python -m scripts.research.collect_kap_capital_evidence scope --offline
python -m scripts.research.build_capital_timeline audit-scope
python -m scripts.research.build_capital_timeline timeline
python -m pytest -q
```

Yeni ağ denemesi, kayıtlı bekleme eşiği geçtikten sonra `python -m scripts.research.collect_kap_capital_evidence scope --request-delay 6` ile yapılabilir. Yeni 403/429 yanıtında tekrar denemeden durur. Bu çalışma tamamlanmış indirme veya tam pay adedi sertifikası olarak sunulmamalıdır.
