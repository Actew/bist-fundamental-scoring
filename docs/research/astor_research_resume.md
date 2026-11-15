# ASTOR araştırmasına devam notu

Kullanıcı 3 Kasım 2026'da ASTOR araştırmasını şimdilik bırakmayı ve eksik veri/skorlama kurallarıyla ilerlemeyi istedi. Araştırma yeniden açıkça istenene kadar devam ettirilmemeli. Yeni aşama: `docs/scoring_rules_v1.md`.

3 Kasım 2026 güncellemesi: dört eski KAP arşivi tamamlandı; aday envanter scripti çalıştırıldı ve yedi adayın kaynak kontrolleri geçti. Yedi adayın tamamı solo kapsamda ve hesaplamaya kapalı. Ayrıntı ve sonraki belge ihtiyaçları: `docs/archive/reports/astor_historical_research_2026-11-03.md`. Aşağıdaki 2 Kasım notları geçmiş çalışma kaydıdır. Son commit sonrasında bu araştırma için yeni commit/push yapılmadı.

Kullanıcının talebiyle 2 Kasım 2026 araştırması burada durduruldu; yarın devam edilecek.

## Geçerli son doğrulanmış durum

- 13 aylık backtest: 2.797 OK, 19 MISSING_INPUT. Kalanların tümü ASTOR'da.
- Eksikler: 7 ROA; 4 net kâr marjı; 4 net borç/FAVÖK; 4 faaliyet nakdi/net kâr.
- Gereken 7 ayrı girdi: 30.06.2024, 30.09.2024 ve 31.03.2025 aynı kapsamlı toplam aktif; 2024 yıllık hasılat, faaliyet kârı, amortisman/itfa ve faaliyet nakit akışı.
- Önceki tamamlanan çalışma ve testler: `docs/archive/reports/remaining_financial_inputs_review_2026-11-02.md`. 157 test / 141 alt test geçmişti. Bu yeni araştırmada henüz üretim hesaplama mantığı değişmedi; yeni rasyo tamamlandığı iddia edilmiyor.

## Bu araştırmada yapılanlar

1. ASTOR resmî mali rapor arşivi indirildi: `outputs/astor_scope_research/issuer_index.html`.
2. 2024 FY ve 2025 Q1 şirket PDF'lerinin kapak/denetim metni internetten kontrol edildi; gerçekten solo raporlar. KAP manifestindeki kapsam bilgisini değiştirmeyi haklı çıkaran bir hata bulunmadı.
3. Dört eski KAP bildiriminin Türkçe ekleri indekslendi ve `config/financial_note_documents.csv` listesine eklendi:
   - 1327939: 2024 H1
   - 1351854: 2024 Q3
   - 1398789: 2024 FY
   - 1432433: 2025 Q1
4. `scripts.collect_financial_notes --download-selected` ile arşivleme başlatıldı. Duraklama sırasında tamamlanan dosyalar korunur. Devamda dosyaların/evidence.json/pages.json varlığını kontrol et; eksikse mevcut indirme scriptiyle tamamla. KAP 403/429 ortak bekleme kaydına uy.
5. Şirketin 2025 Q2 ve Q3 yatırımcı sunumları ve 2025 Q2 faaliyet raporu indirildi. Konum: `outputs/astor_scope_research/`. Kaynaklar ve SHA-256 kayıtları `issuer_research_sources.json` içinde. Q3 sunum HTTP yanıtı Java byte-array sarmalayıcıydı: özgün yanıt `.response.bin` olarak korundu, PDF mevcut doğrulanmış `pdf_payload` yordamıyla çıkarıldı.
6. Sunumlarda bilanço karşılaştırması **31.12.2024–30.06.2025** veya **31.12.2024–30.09.2025**. Bunlar önceki yılın aynı çeyrek aktif bakiyesi yerine kullanılamaz. Nakit akış özetleri 2024 H1 veya Q3; gerekli 2024 FY nakit akışı değil. Tutarlar ayrıca milyon TL'ye yuvarlanmış.
7. Q2 faaliyet raporunda fiziksel sayfa 9, Astor RO'nun 2025'te kurulduğunu ve Asener'in 2025'te devralındığını söylüyor. Sayfa 6 bağlı ortaklıkları gösteriyor. Bunlar kapsam değişikliği açıklaması; geçmiş solo sayıları kendiliğinden konsolide olarak onaylamaz. Belgenin kesin KAP yayımlanma zamanı bu araştırmada henüz doğrulanmadı; hesaplama girdisi olarak kullanılmıyor.
8. Yeni `scripts/research/audit_astor_historical_candidates.py`, yedi gerekli girdinin mevcut solo adaylarını ve kaynak/kapsam engelini CSV'ye dökmek için yazıldı; **henüz çalıştırılmadı/doğrulanmadı**. İlgili PDF arşivleri tamamlanınca çalıştırılmalı. Bu script veri yükleyici değildir, hiçbir kapsam eşdeğerliği onaylamaz.

## Devam sırası

1. Eski dört KAP PDF arşivinin durumunu kontrol et, gerekiyorsa eksikleri indir.
2. PDF kapaklarını, konsolidasyon dipnotlarını ve gereken kalemlerin sayfalarını görsel olarak incele.
3. Aday envanter scriptini çalıştır; yedi tutarın varlığını, tarihini, birimini, PDF/ana bildirim özetlerini doğrula. Yeni scriptin arşiv kontrolüne ana bildirim HTML özetini ve şirket/rapor/dönem kimliği eşleşmelerini de eklemek yararlı olacaktır.
4. Aynı kapsamlı yeniden sunum veya açıkça doğrulanmış karşılaştırılabilirlik kanıtı ara. Yalnız bir satın alma tarihinden hareketle kapsam eşdeğerliği varsayma. TMS 29 sunum tarihlerini ve kesim gününde erişilebilirliği koru.
5. Uygun kaynak bulunursa testlerle bağla. Bulunamazsa incelenen kaynakları, kullanılmama gerekçelerini ve halen gereken belgeleri somut araştırma raporuna yaz; 19 sonucu tahminle kapatma.

## Resmî bağlantılar

- https://astoras.com.tr/mali-tablo-ve-raporlar/
- https://astoras.com.tr/wp-content/uploads/2025/03/2024-Yili-12-Aylik-Finansal-Rapor-31.12.2024.pdf
- https://astoras.com.tr/wp-content/uploads/2025/05/2025-C1-Finansal-Rapor.pdf
- https://astoras.com.tr/wp-content/uploads/2025/08/2025-C2-Yatirimci-Sunumu.pdf
- https://astoras.com.tr/wp-content/uploads/2025/11/2025-C3-Yatirimci-Sunumu.pdf
- https://astoras.com.tr/wp-content/uploads/2025/08/2025-C2-Faaliyet-Raporu.pdf

Git'teki mevcut diğer çalışmalar korunuyor. Bu araştırma için commit/push yapılmadı. `outputs/` Git dışında; kanıt arşivi yerelde korunmalı. Yeni araştırma scripti tamamlanmadan ve çalıştırılmadan doğrulanmış çıktı olarak sunulmamalı.
