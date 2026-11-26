# Projenin durumu

BIST 30 için finansal tablo okuma, 13 rasyo hesabı, ağırlıklı sıralama,
ilk beş hisse seçimi ve net/brüt portföy hesabı birlikte çalışıyor.
Ağırlıklar ve filtreler strateji dosyalarından değiştirilebiliyor.

Seçimler ayın son işlem günü gün sonunda yapılır. İşlemler sonraki uygun
seans açılışında uygulanır. Gelecekte yayımlanan finansal raporlar önceki
ayların hesabında kullanılmaz.

BIST 50 ayrı çalışma ayarlarıyla destekleniyor. Yeni 20 şirketin verileri
ayrı tutuluyor; doğrulanmamış girdiler hesaplamaya açılmıyor. Henüz bütün
BIST 50 evreni için doğrulanmış bir getiri sonucu yok.

## Kalan işler

- Yeni şirketlerin tarihsel pay sınıfı, nominal birim ve olay kapsamı
  doğrulamalarını tamamlamak. OYAKC tüm dönem, ALARK son altı aylık seçim,
  HEKTS yalnız dönem sonu incelemesi için doğrulandı.
- Fiyatların düzeltme türünü ve şirket işlemleri kapsamını tamamlamak.
  Düzeltilmiş fiyatta temettü ikinci kez eklenmez.
- Eksik finansal girdileri ve raporların tarihsel kullanılabilirliğini
  tamamlayıp BIST 50 hesabını yeniden çalıştırmak.
- ASTOR'un aynı kapsamlı eski finansal girdileri eksik kalıyor.
  Bu araştırma beklemede; eksikler varsayımla doldurulmuyor.
- Sonuç ekranını geliştirmek. Başlangıç örneği `examples/frontend_demo.html`.

Yeni veri toplamada ForInvest ve KAP kullanılır. BIST 30'un mevcut yerel
kaynakları karşılaştırma için korunur.

## Çalıştırma

Proje kökünde:

```powershell
python -m scripts.compare_strategies --output outputs/sonuc
```

Çıktı klasörü yeni olmalıdır. Sonuç ekranı `report.html`, ayrıntılı veri
`report.json`, işlem adımları ve dosya özetleri `workflow.json` içindedir.
Ağırlık ve filtre değişikliği için ayrı strateji dosyası kullanılır.

[Komutlar](../scripts/README.md) · [Kurulum](installation.md) ·
[Strateji](research_balanced_strategy.md) · [Rasyo tanımları](ratio_methodology.md)
