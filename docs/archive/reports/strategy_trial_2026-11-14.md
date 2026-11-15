# Ayrı strateji dosyasıyla uçtan uca deneme ve frontend örnekleri

14 Kasım 2026

Ana strateji korunarak `cashflow_screen_demo_v1` adlı ayrı bir strateji
oluşturuldu. Ağırlık ve borç filtrelerindeki değişiklikler mevcut skor,
sıralama, ilk beş, portföy ve rapor akışından geçirildi. Dört net/brüt senaryo
da 252 seansı tamamladı. Deneme bu dönemde ana stratejiden daha düşük getiri
üretti; sonuç görüldükten sonra parametreleri değiştirilmedi.

## Strateji dosyası ve değişiklikler

Yeni dosya: `config/strategy_variants/cashflow_screen_demo_v1.toml`.
Kimlik: `cashflow_screen_demo_v1`; sürüm: `1.0.0`.

| Parametre | Ana strateji | Deneme |
|---|---:|---:|
| Faaliyet nakit akışı / net kâr ağırlığı | %10 | **%15** |
| Fiyat / kazanç ağırlığı | %10 | **%5** |
| Finansal borç / özkaynak üst sınırı | 2 | **1,5** |
| Net borç / FAVÖK üst sınırı | 4 | **3** |

Diğer ağırlıklar, pozitif ROE/FK/PD-DD koşulları, %75 asgari veri kapsaması,
sektör uygulanabilirliği, emsal kuralları ve rasyo tanımları aynı kaldı.
Ağırlıklar tam olarak 1'e toplamlanır. Sektöre uygulanmayan borç oranları
bankalara veya sigortalara zorla uygulanmaz; mevcut sektör kuralları sürer.

Bu deneme nakit dönüşümüne daha fazla ağırlık verirken borç sınırlarını
daraltan bir örnektir. Parametrelerin ekonomik olarak en iyi olduğu iddia
edilmiyor. Dosyanın SHA-256 özeti çalışma öncesinde kaydedildi ve sonrasında
aynı kaldı:

`57ef9d4d3cf4d6479eb0c4e32e1c4cd337f2aba796aad0d7e61d31ca1e71f5c8`.

Ana stratejinin SHA-256 özeti de değişmedi:
`164d17031b3dfbf8c3796942d502684002fa4ea2b2032bd407db632fbabc0974`.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_strategies --strategies config/strategy_variants/cashflow_screen_demo_v1.toml --output outputs/strategy_trial_cashflow_20261114
```

Ana strateji otomatik referans olarak eklenir. `--strategies` bu çağrı için
varyant listesini seçer; `config/run_settings.toml` içindeki varsayılan iki
örnek varyant veya ana strateji değiştirilmez. Aynı komutu tekrar çalıştırırken
yeni çıktı klasörü kullanın.

Veri dönemi **23.10.2025–23.10.2026**, başlangıç **1.000.000 TL**. Kullanıcının
maliyet oranını daha sonra düzeltme kararı korundu; mevcut varsayılan
**sıfır komisyon/kayma** her iki stratejiye de aynı uygulandı. Önceki 10/5 bp
maliyet denemesi ayrı arşivde kaldı. Rasyolar yeniden türetilmedi; aynı 5.070
kayıtlı rasyo sonucu iki stratejiyle puanlandı.

## Sonuçlar

| Strateji | Temettü | Getiri | Son portföy değeri | Azami düşüş | İşlem |
|---|---|---:|---:|---:|---:|
| Ana dengeli | Net | **%6,2582** | **1.062.582,40 TL** | −%29,4739 | 73 |
| Ana dengeli | Brüt | **%6,8279** | **1.068.278,54 TL** | −%29,3805 | 73 |
| Nakit akışı denemesi | Net | **−%8,3386** | **916.614,29 TL** | −%37,3840 | 71 |
| Nakit akışı denemesi | Brüt | **−%7,8877** | **921.122,96 TL** | −%37,1932 | 72 |

Net getiri farkı **−14,5968 yüzde puanı**, brüt fark **−14,7156 yüzde puanı**.
Yeni deneme daha iyi seçim sağlayamadı; aynı dönemde daha düşük getiri ve
daha büyük azami düşüş üretti. Ana stratejiye terfi ettirilmedi. Tek dönem
sonucu gelecekteki başarı/başarısızlığı kanıtlamaz.

Her senaryoda 13 sinyal, 12 gerçekleşmiş dengeleme ve 7 temettü hakkı vardır.
Son sinyal mevcut fiyat aralığı dışında kaldığından beklemededir. Denemenin
net/brüt işlem sayılarındaki fark, temettü nakdi ve tam lotlardan kaynaklanan
pozisyon yollarıyla tutarlıdır; seçim listesi her iki senaryoda aynıdır.

## Seçimler nasıl değişti?

13 bilgi kesitinin **8'inde ilk beşin şirket kümesi**, **9'unda sıralaması**
değişti. Her stratejide 65 seçim kaydı üretildi. Bu farklar
`selection_differences.csv` içinde ay bazında gösterilir.

23 Ekim 2025 örneği:

| Sıra | Ana strateji | Yeni deneme |
|---|---|---|
| 1 | GARAN | GARAN |
| 2 | TCELL | TCELL |
| 3 | FROTO | FROTO |
| 4 | ULKER | ASELS |
| 5 | GUBRF | TTKOM |

Bu kesitte ULKER ana stratejide uygundur; yeni denemede
`DEBT_TO_EQUITY:LEVERAGE_LIMIT` nedeniyle dışlanır. GUBRF yeni denemede de
uygundur fakat ilk beşe giremez. Böylece filtreyle dışlanma ve skor sırasından
ilk beş dışında kalma ayrımı görülebilir.

Ağırlıklar ve filtreler birlikte değiştirildiği için getiri farkının ne
kadarının tek başına her bir değişiklikten kaynaklandığı bu koşudan
ayrıştırılamaz. Bu amaçla ayrıca kontrollü tek değişkenli deney gerekir;
bu görevde sonuç odaklı optimizasyon yapılmadı.

## Frontend'i geliştirmek için iki küçük örnek

Frontend uygulamasını kullanıcı geliştirecek. Framework, yeni frontend
projesi, backend API veya ek grafik sistemi kurulmadı. Öğrenme için tek sade
dosyada iki örnek hazırlandı: **`examples/frontend_demo.html`**.

1. Bu HTML dosyasını normal tarayıcıda açın.
2. Dosya seçicisinden
   `outputs/strategy_trial_cashflow_20261114/report.json` dosyasını seçin.
3. İlk örnek bütün net/brüt sonuçları tabloya yazar.
4. İkinci örnekte strateji ve bilgi kesiti değiştirerek aylık ilk beşi görün.

Dosya seçimiyle yerel JSON okunduğu için sunucu veya `fetch` gerekmez. Mevcut
tam rapor değişmedi; bu örnek yalnız HTML/JavaScript öğrenme başlangıcıdır.

### Kullanılan veri alanları

| Alan | Frontend'de kullanım |
|---|---|
| `schema_version` | Beklenen rapor biçimini kontrol etme; mevcut sürüm 1 |
| `comparison` | Strateji ve net/brüt bazında hazır getiri/son değer tablosu |
| `common_cost_settings` | Komisyon, kayma ve başlangıç varsayımlarını gösterme |
| `strategies[].id` | Strateji seçicisinin değeri |
| `strategies[].months[].as_of` | Saat dilimini içeren bilgi kesiti; kimlik olarak tam metni koru |
| `strategies[].selected` | `as_of` ile filtrelenip `rank` ile sıralanan ilk beş kayıtları |
| `strategies[].decisions` | Uygunluk, dışlama, kapsama ve skor ayrıntıları |
| `strategies[].components` | Rasyo değerleri, ağırlık, kaynak kimlikleri ve uyarılar |
| `strategies[].scenarios.NET/GROSS` | Günlük değer, aylık getiri, dengeleme ve engel kayıtları |

Örneğin `%6,2582` olarak gösterilen getiri JSON'da `"0.0625824029255"`
metnidir. Sayıya dönüştürme ve ×100 yalnız görünüm içindir. Para ve hassas
rasyo hesabını JavaScript kayan noktalı aritmetiğiyle tekrar yapmayın;
hesaplama motoru Python/Decimal tarafında kalır. Kaynak veri değiştirilmez.
`null` veya boş değer sıfır değildir. Engellenen senaryoda tam dönem getirisi
gösterilmez. Örnek sayfa bu ayrımı korur ve metni `textContent` ile gösterir.

Bu HTML'deki seçiciler rapor görünümünü değiştirir. Henüz tarayıcıdan TOML
kaydetme veya hesaplama başlatma bağlantısı yoktur. Gerçek strateji değişikliği
yeni TOML ile yukarıdaki komut üzerinden çalıştırılır; grafik/arayüz geliştirmesi
kullanıcıya bırakıldı.

## Doğrulama

| Kontrol | Sonuç |
|---|---|
| Var olan kod, ayar, strateji ve önceki çıktı dosyaları | **267/267 aynı SHA-256** |
| Ana stratejinin skor ve portföy CSV'leri | **19/19 birebir aynı** |
| Ham değer, durum, kaynak, uyarı, emsal ve yüzdelik puan karşılaştırması | **5.070/5.070 bileşende aynı**; yapılandırılmış ağırlık/etkin ağırlık değişebilir |
| İlgili strateji, rapor ve çalışma ayarı testleri | **73 test geçti; 40,88 saniye** |
| Bağımsız günlük ekonomik hesap | **4 senaryo × 252 seans eşleşti** |
| Birleşik raporun JS kontrolleri | 2 strateji / 4 senaryo geçti |
| Sade frontend örneğinin JS kontrolleri | 2 strateji / 26 aylık görünüm; dosya yükleme, sonuç tablosu, ilk beş ve geçersiz dosyada temizleme geçti |
| Çalışma kaydının kaynak/çıktı özetleri | **127 girdi / 55 çıktı doğrulandı** |

Bağımsız günlük kontrol motoru çağırmadan kaynak fiyat ve KAP temettülerinden
nakit/pay/alacak ve toplam değeri tekrar hesapladı; getiriler ve azami düşüşler
eşleşti. Rapor ve örneğin JavaScript mantığı ağ/tarayıcı kullanmayan bağımsız
ortamda kontrol edildi; gerçek tarayıcıda görsel inceleme yapıldığı iddia
edilmiyor. Bu görevde Python motoru değişmedi; tüm test paketi yeniden
çalıştırılmış gibi raporlanmıyor.

Üretim çıktıları `outputs/strategy_trial_cashflow_20261114/`, kaynak koruma,
çalışma öncesi parametre kaydı, test ve bağımsız kontrol kanıtları
`outputs/strategy_trial_review_20261114/` altındadır. Frontend örneği gerçek
çıktıları okur; temsili getiri veya hayalî hisse verisi eklenmedi.

Sonuçlar araştırma simülasyonu statüsünde kalır; tarihsel veri erişilebilirliği
ve şirket işlemi kapsamındaki mevcut onay açıkları sürer. Ana strateji veya
varsayılan çalışma listesi değiştirilmedi. Dosya silinmedi, veritabanına
yazılmadı ve GitHub'a push yapılmadı.
