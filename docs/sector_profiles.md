# BIST Scoring Sektör Profilleri

Sürüm: 1.0.0  
Başlangıç tarihi: 23 Ekim 2025

Bu doküman, sabit BIST 30 aday evrenindeki şirketlerin tarihsel sektör sınıflandırmasını ve çekirdek rasyoların hangi profillerde uygulanacağını açıklar.

14 Kasım 2026 güncellemesi: şirket havuzu ve açık sabit yatırım evreni merkezi
sicilde ayrıldı. Yeni şirketler ortak ek tarihçeye yazılır; mevcut 30 şirketin
kayıtları ve yedi profil kuralı korundu. [Sicil ve ekleme rehberi](company_registry.md).

## Veri yapısı

- `config/company_sector_history.csv`: Şirket, sektör grubu, alt sektör, geçerlilik tarihleri ve KAP kaynak bağlantısını saklar.
- `config/company_registry.toml`: Kimlik/kayıt durumları ve sabit evrenlerin açık üyelik listeleri.
- `config/company_sector_extensions.csv`: Yeni şirketlerin tek ortak tarihçe dosyası; korunmuş geçmişi geçersiz kılamaz.
- `config/sector_ratio_profiles.toml`: Her sektör için açık, kapalı, dikkat gerektiren ve ileride eklenecek rasyoları tanımlar.
- `finance.company_sector_history`: Aynı tarihçeyi PostgreSQL'de point-in-time sorgulanabilir biçimde saklar.
- `finance.companies.sector`: Yalnızca güncel grubu kolay erişim için taşır; tarihsel backtest bu alanı kullanmaz.

Tarih aralıkları `[valid_from, valid_to)` biçimindedir. `valid_to` boşsa kayıt günceldir. Bir şirketin aralıkları çakışamaz ve tam bir açık uçlu güncel kaydı olmak zorundadır.

## Sabit evren dağılımı

| Profil | Adet | Şirketler |
|---|---:|---|
| Banka | 4 | AKBNK, GARAN, ISCTR, YKBNK |
| Banka dışı finansal hizmet | 1 | DSTKF |
| GYO | 1 | EKGYO |
| Yatırım holdingi | 2 | KCHOL, SAHOL |
| Havayolu | 2 | PGSUS, THYAO |
| Genel sanayi ve hizmet | 20 | Diğer sabit evren şirketleri |
| Sigorta | 0 | Profil gelecekteki evrenler için hazırdır |

Şirket adı sınıflandırma kuralı değildir. Bu nedenle PETKM faaliyet şirketi, TAVHL havalimanı işletmecisi ve ENKAI inşaat ağırlıklı faaliyet şirketi olarak `non_financial` grubundadır.

## Çekirdek rasyo uygulanabilirlik matrisi

`✓` uygulanabilir, `—` sektör yapısı nedeniyle `NOT_APPLICABLE` anlamına gelir.

| Rasyo | Genel | Banka | Sigorta | Finansal hizmet | GYO | Holding | Havayolu |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| ROE | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| ROA | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Net kâr marjı | ✓ | — | — | — | ✓ | — | ✓ |
| Hasılat büyümesi | ✓ | — | — | — | ✓ | — | ✓ |
| Net kâr büyümesi | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Cari oran | ✓ | — | — | — | ✓ | — | ✓ |
| Finansal borç/özkaynak | ✓ | — | — | — | ✓ | — | ✓ |
| Net borç/FAVÖK | ✓ | — | — | — | ✓ | — | — |
| Faaliyet nakit akışı/net kâr | ✓ | — | — | — | ✓ | — | ✓ |
| F/K | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PD/DD | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| FD/FAVÖK | ✓ | — | — | — | — | — | — |
| Net temettü verimi | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

Güncel profil dosyası her sektör için 12 çekirdek rasyo ve net temettü verimi dahil 13 rasyonun tamamını açık veya kapalı olarak sınıflandırmak zorundadır. Eksik, mükerrer ya da rasyo kataloğuyla çelişen tanım uygulama başlatılırken hata üretir.

## Durum kodları

- `OK`: Sektör açısından uygulanabilir; veri ve payda kontrolleri yine çalıştırılır.
- `NOT_APPLICABLE`: Sektörün ekonomik yapısı nedeniyle kullanılmaz ve sıfır sayılmaz.
- `MISSING_INPUT`: Uygulanabilir oran için zorunlu veri yoktur.
- `INVALID_DENOMINATOR`: Payda ekonomik veya matematiksel olarak geçersizdir.
- `STALE_DATA`: Kaynak veri izin verilen güncellik sınırını aşmıştır.

`NOT_APPLICABLE` ağırlığı skora girmez. `MISSING_INPUT` ise kapsama oranını düşürür. Profilde hesaplanabilir ağırlık `%70` altına düşerse güvenilir toplam skor üretilmez.

## Sektörel uzantılar

- Banka: PD/DD, ROE ile birlikte okunur; sermaye yeterliliği, NPL, net faiz marjı ve kredi/mevduat ileride eklenir.
- Sigorta: Sermaye yeterliliği, bileşik oran, prim büyümesi ve yatırım getirisi eklenir.
- Faktoring: Özkaynak/aktif, takipteki alacak, net faiz marjı ve fonlama maliyeti eklenir.
- GYO: NAD iskontosu, P/FFO, FFO verimi ve LTV eklenir.
- Holding: Solo net nakit ve holding NAD iskontosu eklenir. Solo kaynak yokken konsolide borç çarpanları çalışmaz.
- Havayolu: Standart borç çarpanlarının yerine kira borcuyla tutarlı Net Borç/EBITDAR ve FD/EBITDAR eklenir. Toplam borçlanma kira yükümlülüğünü zaten içeriyorsa ikinci kez eklenmez.

## İşletim

Önce veritabanına bağlanmadan kayıt ve profil kontrolü yapılabilir:

```powershell
python -m scripts.import_company_sectors --list-registered
python -m scripts.import_company_sectors --validate-only --as-of 2026-10-23
```

Migration sonrasında tarihçeyi idempotent olarak aktarmak için:

```powershell
python -m scripts.import_company_sectors
```

Ana KAP veri seti aktarımı da aynı sektör tarihçesini günceller.
