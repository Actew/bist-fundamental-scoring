# Dosya düzenlemesi ve silme adayları

**Sonraki işlem:** Kullanıcı onayıyla 9 eski araç yönlendirmesi kaldırıldı ve
ortak araçlara geçildi. [Güncel birleştirme ve test sonucu](arac_birlestirme_2026-11-12.md).
Aşağıdaki dosya taşıma ve önbellek bilgileri ilk düzenleme aşamasının kaydıdır.

Çalışma 11 Kasım'da başladı, 12 Kasım 2026'da tamamlandı. Bu işlemde dosya
silinmedi, veritabanına veri yazılmadı, indirme veya ertelenmiş araştırma başlatılmadı.

## Son düzen

- `scripts/`: 12 rutin aktarım, rasyo/skor ve kapsam kontrolü aracı; ayrıca paket başlatıcısı.
- `scripts/research/`: 36 özel kaynak toplama, araştırma ve ayrıntılı denetim aracı;
  ayrıca paket başlatıcısı. Araştırma aracı olması kullanılmadığı anlamına gelmez.
- `docs/`: kullanım/yöntem rehberleri ve çalışma/öğrenme planları.
- `docs/research/`: 23 kaynak inceleme ve geçmiş sonuç raporu.
- `README.md`, `scripts/README.md`, `docs/README.md`: nereden başlanacağını açıklayan rehberler.

Kaynak toplamak veya tek bir şirketteki geçmiş sorunu araştırmak rutin hesaplama
işinden ayrıldı. Tarihli denetim raporları korunarak araştırma klasörüne taşındı.
Öğrenme takibi ve çalışma planlarındaki dosya bağlantıları yeni konumlara güncellendi;
öğrenme değerlendirmeleri ve kişisel çalışma içeriği korunmuştur.

## Uyumluluk

Eski `python -m scripts.<ad>` komutları ve `from scripts.<ad> import ...`
ifadeleri çalışmaya devam eder. Paket arama yolu araştırma klasörünü de içerir;
36 kopya başlatıcı dosya eklenmedi. Yeni açık komut biçimi
`python -m scripts.research.<ad>` şeklindedir. İç importlarda mevcut eski adlar
korunmuştur. Komutlar proje kökünden çalıştırılır.

Taşınan araçların proje kökünü bulan ifadeleri bir klasör daha derine uygun
hale getirildi. Veri kapsamı raporu üreticisi yeni belge klasörüne yönlendirildi.
Markdown bağlantıları yeni konumlara güncellendi. Geçmiş duyarlılık manifestleri
eski script yolunu içeriyorsa denetçi yeni dosya konumunu bulur; SHA-256 eşleşme
şartı gevşetilmez. Önceki çalışmaya ait hashler değiştirilmedi. Kaynak kodu
değiştiğinden eski kaynak hashinin tutmaması doğru bir uyarıdır; yeni manifest
yalnız yeniden hesaplanmış çalışmadan üretilmelidir.

`src/`, `config/`, mevcut testler, migrationlar, `main.py` ve bağımlılık
dosyalarından 128 dosyanın içerik özetleri taşımadan önce/sonra eşleştirildi;
tamamı aynı. Ham finansal veriler ve kayıtlı skor sonuçları değiştirilmedi.

Özgün script ve belge içerikleriyle eski/yeni dosya eşleme listesi yerelde
`outputs/layout_backup_20261111/` altında saklanıyor. Bu klasör Git'e dahil
değildir ve geri dönüş için korunmalıdır. Script taşımaları Git durumunda
eski yolda silinmiş/yeni yolda eklenmiş görünebilir; içerikler yeni konumda mevcuttur.

## Silme için onay bekleyenler

Denetim anında 12 önbellek klasöründe 190 dosya, yaklaşık 1,92 MiB bulundu.
Test çalıştırıldıkça bu sayı değişebilir. Hiçbiri silinmedi.

| Aday | Neden aday? | Etki |
|---|---|---|
| `.pytest_cache/` | Önceki test çalıştırmalarının önbelleği | Test geçmişi/önbelleği temizlenir; testte yeniden oluşur |
| `src/`, `scripts/`, `tests/`, `migrations/` altındaki `__pycache__/` klasörleri | Python'un ürettiği `.pyc` dosyaları | İlk importta yeniden oluşur |

Tam aday listesi yerel `outputs/layout_backup_20261111/deletion_candidates.json`
dosyasındadır. Liste yalnız proje kodunun altını ve `.pytest_cache` klasörünü
kapsar; sanal ortamı veya kaynak arşivlerini kapsamaz. Silme için kullanıcı onayı gerekir.

**Güvenle kaldırılabileceği kanıtlanmış bir uygulama/araştırma kaynak dosyası
belirlenmedi.** Bazı araştırma araçlarından testler veya başka araçlar yardımcı
fonksiyon alıyor. Yalnız günlük akışta bulunmadığı için bu araçlar silinmemeli.

Korunacaklar: `.cache/` (kaynak/hız sınırı kayıtları olabilir), `outputs/` içindeki
kanıt ve karşılaştırma arşivleri, ZIP veri seti, `.venv/`, `.env`, `.idea/`,
migration geçmişi ve kaynak doğrulama sicilleri. ZIP'in yerel veriyle birebir
aynı ve başka yerde yedekli olduğu ayrıca kanıtlanmadı; silme adayı yapılmadı.

## Doğrulama

- Düzenleme öncesi: 280 test, 179 alt test geçti.
- Eski/yeni araştırma modüllerinin bulunması, proje kökleri ve altı CLI yardım
  çağrısı için yerleşim testleri eklendi.
- İlk test çalıştırmasında geçici dizin izni hatası görüldü; yeni ve proje içindeki
  bir `--basetemp` diziniyle çalıştırıldığında önceki testler tamamen geçti.
- Kaynak ve sonuç dosyalarının yerleri uyarlanırken finansal formüller,
  uygulanabilirlik ve strateji ağırlıkları değiştirilmedi.

Son çalışma: **292 test ve 179 alt test geçti.** Taşınan 59 dosyanın yeni
konumda mevcut olduğu, scriptlerin sözdizimi ve değişen belgelerde yeni kırık
bağlantı oluşmadığı ayrıca kontrol edildi. Finansal skorlar yeniden üretilmedi;
bu işlem dosya yerleşimi ve komut uyumluluğunun düzenlenmesidir.
