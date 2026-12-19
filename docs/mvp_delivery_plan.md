# Projenin durumu

BIST 30 için finansal tablo okuma, 13 rasyo hesabı, ağırlıklı sıralama,
ilk beş hisse seçimi ve net/brüt portföy hesabı birlikte çalışıyor.
Ağırlıklar ve filtreler strateji dosyalarından değiştirilebiliyor. Rapor,
stratejileri aynı seanslarda XU100 ile karşılaştırabiliyor.

Seçimler ayın son işlem günü gün sonunda yapılır. İşlemler sonraki uygun
seans açılışında uygulanır. Gelecekte yayımlanan finansal raporlar önceki
ayların hesabında kullanılmaz.

BIST 50 ayrı çalışma ayarlarıyla tam veri setiyle çalışıyor: 50 şirketin
fiyat, değerleme ve finansal rapor girdileri eksiksiz, portföy 252/252
seans tamamlandı. Yeni şirketlerin finansal tabloları KAP'tan, fiyat ve
değerlemeleri DataStore'dan gelir; ForInvest çapraz kontrol için kullanılır.
BIST 30 sonuçları bu genişlemeyle değişmedi.

| Çalışma (23.10.2025–23.10.2026) | Net getiri |
|---|---:|
| BIST 30, dengeli strateji | −5,0% |
| BIST 50, dengeli strateji | +0,9% |
| XU100 fiyat endeksi | +4,8% |

Ayrıntılar: [BIST 50 tam veri seti koşusu](ayrintili_kullanim.md#bist-50-tam-veri-seti-koşusu).

## Bilinen sınırlar

- **TSKB:** Kalkınma bankası, ticari bankalarla aynı grupta karşılaştırılıyor
  ve BIST 50'de her ay seçiliyor. TSKB'siz BIST 50 getirisi +13,2% olurdu.
  Strateji sonuçlar görüldükten sonra değiştirilmedi
  ([TSKB notu](ayrintili_kullanim.md#tskb-notu)).
- **VAKBN, BRSAN, KUYAS, KONTR:** Özsermaye kârlılığı için gereken
  enflasyon muhasebesi esası raporlardan kanıtlanamadığı ya da şirket zarar
  ettiği için çoğu ayda skor dışı kalıyor. VAKBN'ın kalan beş raporu için
  eşleştirme kuralının değişmesi gerekiyor; bu bilerek yapılmadı. BRSAN
  ABD doları fonksiyonel para birimi kullanıyor (EREGL ve ENKAI gibi).
- **MAVI:** Mali yılı Şubat–Ocak. Motor son on iki ayı Ocak–Aralık mali
  yılına göre kuruyor; bu yüzden ara dönemlerde net kâr toplamı
  kurulamıyor ve 12 ayın 9'unda skor dışı kalıyor. Fiyat endeksi kanıtı
  eklemek bunu çözmüyor (denendi); motor değişikliği gerekir.
- **ASTOR:** Ekim 2025–Ocak 2026 aylarında aynı kapsamlı eski finansal
  girdiler eksik; kapsam yetersiz kalıyor. Eksikler varsayımla doldurulmuyor.
- **DataStore değerlemeleri:** Yayım zamanı taşımıyor; bazı aylarda henüz
  kamuya açılmamış rakamlar kullanılmış olabilir.

## Kalan işler

- İsteğe bağlı: Ocak–Aralık dışındaki mali yıllar için son on iki ay
  hesabını desteklemek (MAVI). Bu, rasyo motorunda değişiklik gerektirir.
- Sonuç ekranını geliştirmek. `report.html` stratejileri ve XU100'ü
  karşılaştırıyor; daha geniş bir ekran için başlangıç örneği
  `examples/frontend_demo.html`.

## Çalıştırma

Proje kökünde:

```powershell
python -m scripts.compare_strategies --benchmark data/benchmark_xu100/responses --output outputs/sonuc_bist30
```

```powershell
python -m scripts.compare_strategies --run-settings config/run_settings_bist50_full.toml --benchmark data/benchmark_xu100/responses --output outputs/sonuc_bist50
```

Çıktı klasörü yeni olmalıdır. Sonuç ekranı `report.html`, ayrıntılı veri
`report.json`, işlem adımları ve dosya özetleri `workflow.json` içindedir.
Ağırlık ve filtre değişikliği için ayrı strateji dosyası kullanılır.

[Komutlar](../scripts/README.md) · [Kurulum](installation.md) ·
[Strateji](research_balanced_strategy.md) · [Rasyo tanımları](ratio_methodology.md) ·
[XU100 karşılaştırması](benchmark.md)
