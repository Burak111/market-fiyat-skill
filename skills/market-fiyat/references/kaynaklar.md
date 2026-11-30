# Veri kaynakları ve bilinen sorunlar

| Market | Toplayıcı | Kaynak | Kapsam |
|---|---|---|---|
| A101, BİM, ŞOK, Hakmar, Tarım Kredi, Migros, CarrefourSA | `marketfiyati.py` | marketfiyati.org.tr (TÜBİTAK) | Türkiye geneli; ayarlardaki konumun çevresindeki en yakın şubeler |
| Mopaş | `mopas.py` | mopas.com.tr JSON uçları | ~5.400 ürün, indirimler dahil; sitenin varsayılan mağazası (İstanbul Anadolu yakası) |
| File | `file_market.py` | File Market mobil uygulamasının sunucusu | ~1.950 ürün; içindekiler, menşei, üretici firma dahil; İstanbul |
| Happy Center | `happy_center.py` | happycenter.com.tr (HTML liste sayfaları) | ~9.000 ürün; indirim öncesi fiyat yok; İstanbul |
| Kalite | `taklit_tagsis.py` | guvenilirgida.tarimorman.gov.tr | Bakanlığın taklit-tağşiş listeleri |
| boykot.co hatırlatması (isteğe bağlı) | `boykot.py` | boykot.co kategori ve marka sayfaları | Yalnızca ayar açıksa |

Çıktılar: `<veri klasörü>/data/raw/<kaynak>_YYYY-MM-DD.csv` ve `data/kalite/`. Her toplayıcı tek başına da çalışır ve `--limit N` ile küçük deneme yapılabilir.

## marketfiyati.org.tr

- `POST https://api.marketfiyati.org.tr/api/v2/search`; anahtar gerekmez, `Origin` ve `Referer` başlıkları yeterli.
- Kategori ağacı `GET /api/v3/info/categories` (9 ana, ~590 alt kategori); yakın şubeler `POST /api/v2/nearest`.
- Sayfa başına en fazla 25 ürün; yanıtta birim fiyat, indirim bayrağı, kampanya metni ve veri zamanı var.
- `depots` listesi boş gönderilirse Tarım Kredi sonuçları gelmiyor; toplayıcı yakın şubeleri açıkça gönderir.
- Hızlı sorguda erişim engeli (HTTP 418) veriyor; toplayıcı istekler arasında 1,5 sn bekler ve 418'de 1-3 dakika durur. Bu yüzden tam tarama saatler sürer.
- Marketler arası ürün eşleştirmesi kısmi: aynı ürün farklı zincirlerde farklı adla ayrı kayıt olabilir.
- Konumun yakınında şube yoksa `--km` (ya da `kurulum.py --km`) büyütülmeli.

## Mopaş

- `GET https://mopas.com.tr/search/results?q=%3Arelevance&page=N` (tüm katalog, sayfa başına 24).
- Tartılı ürünlerde fiyat `defaultUnitConversion` kadar gram içindir (ör. meyve-sebzede 500 g); toplayıcı 1 kg'a çevirir.
- Avrupa yakası mağazasında fiyatın farklı olup olmadığı denenmedi.

## File

- Web sitesinde ürün yok; mobil uygulamanın kullandığı `https://api.filemarket.com.tr/v1/` sunucusu girişsiz `categories` ve `categories/{id}/subcategories` uçlarıyla bütün ürünleri ve fiyatları veriyor.
- Uygulamanın gönderdiği sürüm başlıkları (`X-OS`, `X-Version`, `X-Version-Code`) gerekli. Uygulama güncellenip bu uçlar değişirse toplayıcı boş döner; o zaman File geçici olarak ayarlardan çıkarılabilir.
- `productPrice` güncel satış fiyatı, `discountedPrice` (varsa) üstü çizili eski fiyattır.
- Ürün başına içindekiler, menşei ve üretici firma geliyor: kalite karşılaştırması için değerli.

## Happy Center

- 15 alt kategori, HTML liste sayfaları (sayfa başına 26 ürün), ~10 dakika.
- Tartılı ürünlerde (`birim="2"`) fiyat 1 kg içindir.
- İndirim öncesi fiyat yok; kampanyalar ürün adında yazar ("3 Al 2 Öde").
- Site tasarımı değişirse sayfa okuyucu (`CARD_RE`) güncellenmelidir.

## Tarım ve Orman Bakanlığı taklit-tağşiş listesi

- `guvenilirgida.tarimorman.gov.tr/GuvenilirGida/gkd/TaklitVeyaTagsisListe1` (ve `Liste2`); veri `POST /GuvenilirGida/GKD/DataTablesList` ile gelir, form doğrulama anahtarı sayfadan okunur.
- Alanlar: duyuru tarihi, firma, marka, ürün adı, uygunsuzluk, parti no, il/ilçe, ürün grubu.

## boykot.co (isteğe bağlı)

- Ana sayfadaki kategori sayfaları (`/c/...`) okunur; gerekçe marka sayfasından (`/d/...`) ilk kullanıldığında indirilir ve `data/kalite/boykot_gerekce.json` içinde saklanır.
- Eşleştirme yanlış alarmı az tutmak için yalnızca marka alanı ya da ürün adının başıyla yapılır; giyim, teknoloji gibi market dışı kategoriler atlanır.
