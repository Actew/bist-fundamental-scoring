# KLGYO borç dipnotu incelemesi — 3 Kasım 2026

Sonraki güncelleme: TTM ölçüm bazı korumasından sonra bu 14 sonucun dağılımı 7 OK, 5 UNVERIFIED_INPUT ve 2 INVALID_DENOMINATOR oldu. Borç dipnotu toplamları aynı; beş net borç/FAVÖK sonucu yeni ölçüm kontrolünden geçemiyor. Ayrıntılar `docs/archive/reports/ttm_measurement_validation_2026-11-03.md` içinde. Aşağıdaki 8 OK / 6 geçersiz payda dağılımı ilk borç incelemesinin tarihsel sonucudur.

KLGYO'nun yedi aylık kesimde iki borç rasyosunda kalan **14 MISSING_INPUT** sonucu incelendi. Dört resmî KAP raporunun Dipnot 10 tablolarıyla borç sunumu uzlaştırıldı. Eksik borç girdisi kalmadı: **8 sonuç OK**, **6 sonuç INVALID_DENOMINATOR** oldu. Altı geçersiz sonuçta mevcut motorun TTM FAVÖK değeri negatiftir; sayısal rasyo ve emsal puanı üretilmez.

## Kaynak ve tutar kontrolü

Tüm raporlar solo, sunum birimi bin TL'dir. Aşağıdaki borçlar bilançodaki defter değerleridir; kredilerin döviz cinsi ikinci bir kur çevrimi gerektirmez.

| Dönem / KAP | Yayımlanma zamanı, Türkiye | PDF sayfası | Cari borç, bin TL | Uzun vadeli, bin TL | Toplam, bin TL |
|---|---|---:|---:|---:|---:|
| [2025/6 — 1482170](https://www.kap.org.tr/tr/Bildirim/1482170) | 24.08.2025 00:04:46 | 30–31 | 92.498 | 0 | 92.498 |
| [2025/12 — 1573686](https://www.kap.org.tr/tr/Bildirim/1573686) | 18.03.2026 00:02:16 | 35 | 158.005 | 689.262 | 847.267 |
| [2026/3 — 1610800](https://www.kap.org.tr/tr/Bildirim/1610800) | 22.05.2026 19:37:04 | 32 | 162.995 | 733.392 | 896.387 |
| [2026/9 — 1685525](https://www.kap.org.tr/tr/Bildirim/1685525) | 21.10.2026 23:25:02 | 35 | 673.705 | 707.897 | 1.381.602 |

PDF sayfaları dosyanın başından sayılır; basılı sayfa numaraları sırasıyla 27–28, 28, 30 ve 33'tür. Tablolar metinden ve sayfa görüntüsünden incelendi. Cari ve uzun vadeli bileşenler vade/hareket toplamlarıyla karşılaştırıldı.

2025/6 raporunda KAP'ın kısa vadeli borçlanmalar satırı, dipnotta uzun vadeli borçların cari taksitleri olarak açıklanan tutarın tamamını içeriyor. Diğer üç raporda cari borç tutarı doğrudan uzun vadeli borçların kısa vadeli kısmında bulunuyor. Bu nedenle standart üç ayrı satırın mutlaka sayısal olmasını beklemek borç hesaplamasını durduruyordu.

2025/6 uzun vadeli borç değeri ham bilanço CSV'sinde zaten sayısal sıfırdır. Dipnotta uzun vade bulunmaması, vade toplamı ve hareket tablosu da bu sunumu destekliyor. Boş satır sıfıra çevrilmedi. 2026/3 uzun vadeli borç 645.298 + 88.094; 2026/9 cari borç 285.133 + 388.572 olarak ayrıca uzlaştırıldı. Karşılaştırmalı önceki dönemlerin enflasyonla yeniden ifade edilmiş tutarları cari borcun yerine geçirilmedi.

## 14 sonucun durumu

| Aylık kesim | Finansal borç/özkaynak | Net borç/FAVÖK | Kullanılan rapor |
|---|---|---|---|
| 23.10.2025 | OK | OK | 2025/6 |
| 23.03.2026 | OK | Geçersiz payda | 2025/12 |
| 23.04.2026 | OK | Geçersiz payda | 2025/12 |
| 23.05.2026 | OK | Geçersiz payda | 2026/3 |
| 23.06.2026 | OK | Geçersiz payda | 2026/3 |
| 23.07.2026 | OK | Geçersiz payda | 2026/3 |
| 23.10.2026 | OK | Geçersiz payda | 2026/9 |

Mevcut yaklaşık TTM FAVÖK hesapları 2026 Mart/Nisan kesimlerinde −84.297.000 TL, Mayıs/Haziran/Temmuz kesimlerinde −452.856.000 TL, Ekim kesiminde −62.735.000 TL'dir. Borç girdisinin tamamlanması bu paydaları değiştirmez. Önceki `APPROXIMATE_EBITDA` ve diğer açıklama bayrakları korunur. Bu çalışma FAVÖK formülünü veya TTM yaklaşımını yeniden doğruladığı iddiasında değildir.

## Uygulama

- `config/financial_note_documents.csv`: dört resmî PDF bağlantısı eklendi.
- `config/borrowing_note_reviews.toml`: dört rapor için kaynak dosya özetleri, yayımlanma tarihi, dönem, kapsam, birim, sunum şekli ve dipnot bileşenleri kaydedildi. Mevcut borç çözümleyicisi kullanıldı; genel formül gevşetilmedi.
- `scripts/research/collect_financial_notes.py`: ayrı emsal envanterini kabul ediyor; ek bağlantısı dizinini güncellerken önceki kayıtları koruyor.
- `scripts/research/audit_peer_financials.py`: eksikler sıfıra indiğinde eski eksik CSV'sini boş başlıklı tabloyla yeniliyor; eski 14 satır güncel eksik gibi kalmıyor.
- `scripts/research/borrowing_audits.py`: dört kaynak toplamını, 14 sonucun durumunu, kaynak izlerini ve raporun kesimden önce erişilebilir olmasını denetliyor.
- `tests/test_borrowing_notes.py`: kaynakta bulunan sıfır uzun vadeli borç ile eksik uzun vadeli borcun farklı ele alındığını doğrulayan test eklendi.

Ham finansal CSV ve PDF içerikleri değiştirilmedi. İncelenen PDF/bildirim dosyalarının özetleri ve bilanço tutarları her yüklemede kontrol edilir; bir eşleşme bozulursa inceleme sayısal değer sağlayamaz. Kaynaklar yalnız kendi raporuna uygulanır ve yayımlanmadan önce kullanılamaz.

## Skorlama etkisi ve doğrulama

Emsal destekli skorlar yeniden üretildi. Uygun şirket/ay sayısı **260 → 261**, dışlananlar **130 → 129** oldu. EKGYO'nun 23 Ekim 2025 kesimi yeni geçerli borç emsalleriyle uygun duruma geldi. Bu, getiri ölçümü değildir. Seçim evreni hâlâ 30 şirkettir; KLGYO yalnız karşılaştırma havuzundadır.

Arşiv denetimi 113 ham raporun dosya özetini yeniden doğruladı. Onaylı beş emsalin fiyat dışındaki rasyolarında kalan `MISSING_INPUT` sayısı **0**; geçersiz paydalı sonuçlar ayrıca korunuyor. **170 test ve 148 alt test geçti.**

Çıktılar:

- `outputs/peer_financials/klgyo_borrowing_resolution.csv`: 14 sonucun durum, girdi ve kaynak ayrıntıları.
- `outputs/peer_financials/klgyo_borrowing_audit.json`: dört raporun doğrulama özeti.
- `outputs/peer_financials/missing_financial_ratio_inputs.csv`: güncel eksik tablosu; sıfır veri satırı.
- `outputs/financial_notes/KLGYO/<bildirim_id>/`: kaynak PDF, bildirim, dosya özetleri ve dipnot sayfa görüntüleri.
- `outputs/financial_scores_with_peers/`: yeniden üretilen skorlar ve emsal oranları.

Önceki 14 eksik satır `klgyo_missing_before_note_review.csv`, önceki kararlar `company_scores_before_klgyo_notes.csv` adıyla yerel çıktılarda saklandı. Çıktılar Git dışında tutuluyor.

Yeniden doğrulama:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_financial_scores
.\.venv\Scripts\python.exe -m scripts.audit_peer_financials
.\.venv\Scripts\python.exe -m scripts.research.borrowing_audits audit-klgyo
.\.venv\Scripts\python.exe -m pytest -q
```
