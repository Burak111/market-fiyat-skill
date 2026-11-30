---
name: market-fiyat
description: Türkiye'deki market fiyatlarını (A101, BİM, ŞOK, Migros, CarrefourSA, Hakmar, Tarım Kredi; İstanbul'da ayrıca File, Mopaş, Happy Center) toplar, haftalık Excel tablosu üretir ve bir alışveriş listesi için hangi üründen hangi marketten alınması gerektiğini birim fiyat ve kaliteye göre önerir. Kullanıcı market fiyatı karşılaştırmak, "nereden alayım", "en ucuz market hangisi", "alışveriş listemi karşılaştır", "bu hafta indirimde ne var", "haftalık market fiyatlarını Excel'e çek", "zincir marketlerde süt/yumurta/kıyma fiyatı" gibi bir şey söylediğinde ya da bir market alışveriş listesi yapıştırdığında bu skill'i kullan; kullanıcı "skill" ya da "Excel" demese bile. Grocery price comparison for Turkish supermarkets.
---

# Market fiyat karşılaştırma

Bu skill üç iş yapar:

1. **Fiyat toplama**: marketlerin kendi sitelerinden ve TÜBİTAK'ın marketfiyati.org.tr sitesinden güncel fiyatları indirir.
2. **Excel**: bütün ürünleri, indirimleri, haftadan haftaya fiyat değişimini ve Tarım ve Orman Bakanlığı'nın taklit-tağşiş listesini tek dosyada toplar.
3. **Alışveriş önerisi**: kullanıcının listesini birim fiyatla (TL/kg, TL/L, TL/adet) karşılaştırır, "tek market", "en ucuz iki market" ve "ana market + bir market" sepetlerini hesaplar.

Kullanıcılar genelde teknik olmayan kişilerdir. Türkçe, sade ve kısa yaz; komut, dosya yolu ve terim göstermemeye çalış. Bir şey çalıştırılacaksa sen çalıştır.

Betikler bu dosyanın yanındaki `scripts/` klasöründedir. Yalnızca Python 3.10+ gerekir; Excel için ek olarak `openpyxl` (`pip install openpyxl`). Toplama ve öneri Python'un kendi kütüphaneleriyle çalışır.

## Veri klasörü

Fiyatlar, Excel ve öneriler skill klasörüne değil, kullanıcının **veri klasörüne** yazılır: varsayılan `~/MarketFiyat` (Windows'ta `C:\Users\<ad>\MarketFiyat`). Başka bir yer istenirse `MARKET_FIYAT_KLASOR` ortam değişkeniyle değiştirilir. Böylece skill güncellenince veriler kaybolmaz.

## 1. İlk kurulum (veri klasöründe `ayarlar.json` yoksa)

`python scripts/kurulum.py --goster` ile ayarların olup olmadığına bak. Yoksa kullanıcıya kısaca sor:

- **Nerede oturuyor?** (semt ya da ilçe yeterli). Enlem-boylamı kendin bul (bilinen ilçe merkezlerini bilirsin; emin değilsen kullanıcıya sor ya da haritadan bakmasını iste). Yarıçap varsayılan 5 km; şehir dışında 10 km olabilir.
- **Hangi marketlere gidebiliyor?** File, Mopaş ve Happy Center yalnızca İstanbul'dadır (Mopaş fiyatı Anadolu yakası mağazasınındır); İstanbul dışındaysa bunları listeden çıkar. Migros ve CarrefourSA zaten aynı kaynaktan geldiği için açık bırakmak zararsızdır.
- **Ana marketi var mı?** Alışverişin çoğunu yaptığı ve tazeye güvendiği market. Yoksa boş bırak; skill listeyi en çok karşılayan marketi seçer.
- **boykot.co hatırlatması** ister mi? Bu, markası boykot.co sitesindeki listede olan ürünlere yalnızca bir not düşer. Varsayılan kapalıdır; kullanıcı açıkça isterse aç. Bu konuda yorum yapma, taraf tutma.

Sonra kaydet:

```
python scripts/kurulum.py --konum-adi "Kadıköy" --enlem 40.9903 --boylam 29.0290 --km 5 \
    --marketler "A101,BİM,ŞOK,Hakmar,Tarım Kredi,Migros,CarrefourSA,File,Mopaş,Happy Center" \
    --ana-market File --no-boykot
```

## 2. Fiyat toplama

```
python scripts/topla.py --hizli     # ilk deneme: her kaynaktan küçük parça, birkaç dakika
python scripts/topla.py             # tam tarama
```

- Tam tarama uzun sürer: marketfiyati.org.tr'deki ~600 alt kategori yüzünden **2,5–3,5 saat**. Site hızlı sorguda erişimi engellediği (HTTP 418) için istekler arasında bekleme var; bunu kısaltma. Uzun komutu arka planda çalıştır ve kullanıcıya ne kadar süreceğini söyle; bilgisayar bu sırada uykuya geçmemeli.
- Yalnızca bir kaynağı yenilemek için: `python scripts/topla.py --sadece Mopaş`.
- İlk kez kuran biri için önce `--hizli` çalıştır; çalıştığını görünce tam taramayı öner.
- Her hafta kendiliğinden çalışsın isteniyorsa `references/zamanlama.md` dosyasındaki adımları uygula (Windows Görev Zamanlayıcı, macOS/Linux cron). Görevi kurmadan önce kullanıcıya ne kuracağını söyle ve onay al.
- Günlük: `<veri klasörü>/logs/topla_YYYY-MM-DD.log`. Bir adım "HATA" verirse günlüğün sonuna bak; kaynakların bilinen sorunları `references/kaynaklar.md` içinde.

## 3. Excel

`topla.py` en sonda Excel'i kendisi üretir. Yalnızca Excel'i yeniden üretmek için: `python scripts/excel.py`.

Çıktı: `<veri klasörü>/Market_Fiyatlari.xlsx` (en güncel) ve `excel/Market_Fiyatlari_YYYY-MM-DD.xlsx` (arşiv). Sayfalar: Özet, Tüm Ürünler, İndirimdekiler, Fiyat Değişimi (ikinci haftadan itibaren dolar), Taklit-Tağşiş. Fiyat geçmişi `data/history/fiyat_gecmisi.csv` dosyasına eklenir; bir indirimin gerçek olup olmadığını anlamak için oraya bakılabilir.

## 4. Alışveriş listesi gelince

Önce verinin tarihine bak (`data/raw/` altındaki en yeni dosyaların tarihi). **Cevabın başında veri tarihini söyle**; 8 günden eskiyse kullanıcıyı uyar ve yeniden toplamayı öner. Veri hiç yoksa önce toplama gerekir.

1. **Kalemleri yorumla.** Liste gündelik dille gelir ("az zeytin", "birkaç domates", "1 paket süt", "labne sütaş"). Miktarı makul tahmin et. Belirsiz bir kalem varsa sor ya da en olası yorumu açıkça belirt.
2. **Liste dosyasını yaz.** Veri klasöründe `listeler/<ad>.json` oluştur. Biçim ve düzenli ifade (regex) ipuçları `references/liste_bicimi.md` içinde; hazır örnek `references/ornek_liste.json` (20 kalemlik tipik bir haftalık liste: buradaki `ara`/`haric` kalıplarını yeniden kullanabilirsin). Kaliteye duyarlı kalemlere (et, tavuk, kıyma, peynir, kaşar, labne, zeytin, taze sebze-meyve, yoğurt) `"kalite": true` ekle: bu kalemler ana marketten alınır.
3. **Çalıştır:** `python scripts/oneri.py <liste.json>` (isteğe bağlı `--ana-market Migros`). Ekranda kısa özet çıkar, ayrıntılı rapor `<veri klasörü>/oneriler/` altına yazılır. Raporu oku. Windows konsolunda Türkçe harfler bozuk görünürse komuttan önce `PYTHONIOENCODING=utf-8` ayarla.
   - Raporda iki toplam vardır: **ihtiyaç kadar** (birim fiyat × ihtiyaç; sepetler buna göre seçilir) ve **kasada** (paket sayısı × paket fiyatı). Kullanıcıya **kasada ödenecek tutarı** söyle; ihtiyaçtan büyük bir paket seçildiyse (ör. 500 g isterken 1 kg peynir) bunu belirt ve küçük paketli alternatifi de ver.
   - Ayarlarda ana market yoksa betik listeyi en çok karşılayan marketi ana market sayar. Bu durumda "önerilen" ikili yerine **en ucuz ikiliyi** ve tek market seçeneğini öne çıkar; uygunsa kullanıcıya bir ana marketi olup olmadığını sor (kurulum.py --ana-market ile kaydedilir).
   - "İkili market seçenekleri" listesindeki toplam, "ÖNERİLEN" sepetten düşük olabilir: önerilen sepette kaliteye duyarlı kalemler ana marketten alınır. Farkı kullanıcıya bir cümleyle açıkla.
4. **Yanlış eşleşmeleri düzelt.** Rapordaki "Kalem bazında adaylar" bölümünde yanlış ürün yakalanmışsa (ör. kaşar aramasında "kaşarlı sandviç", süt aramasında "sütlü çikolata") `haric` kalıbını genişletip yeniden çalıştır. Bu adım önemlidir: tek bir yanlış eşleşme bütün sepet toplamını bozar.
5. **Cevap ver** (bu sırayla, kısa):
   - **Kısa özet:** hangi marketlere gitmeli; öne çıkan ürünler (marka + gramaj + fiyat), indirim oranı, kalite notu.
   - **Yalnızca ana markete giderse:** toplam ve orada bulunmayan kalemler.
   - **İki markete giderse:** önerilen ikili (kaliteye duyarlı ürünler ana marketten) ve "şu kadar TL kazanırsınız".
   - **Kalite notları:** File ürünlerinde içindekiler ve üretici bilgisi gelir (ör. fındık kremasında fındık oranı). Bakanlığın taklit-tağşiş listesinde (`<veri klasörü>/data/kalite/taklit_tagsis_*.csv`, en yeni dosya; `Marka`, `UrunAdi`, `UrunGrupAdi`, `Uygunsuzluk` sütunları) önerdiğin markalardan biri geçiyorsa söyle; en riskli gruplar kaşar, kıyma, sucuk, bal, zeytinyağı, tereyağı.
   - **boykot.co notu:** yalnızca ayar açıksa ve yalnızca bilgi olarak; karar kullanıcının. Gerekçeyi kendi cümlenle kısaca özetle.

### Nasıl öneri yapılır

- Karşılaştırmayı her zaman **birim fiyatla** yap; paket boyları farklı olduğu için raf fiyatı yanıltır.
- Sadece "bunu buradan al" deme; listeye bütün olarak bak: stok ürünü ile taze ürün ayrımı, israf (çok büyük paket), mevsim, kampanyanın gerçekten ucuz olup olmadığı.
- Fiyat ve gramaj birbirine yakınsa daha sağlıklı ya da içeriği daha iyi olanı öner ve nedenini söyle. Örnek: iki fındık kremasından biri %35, diğeri %13 fındık içeriyorsa ve ikincisinde ilk sırada şeker varsa, kilo fiyatı biraz yüksek olsa da birincisi para başına daha çok fındık verir.
- İki market arasındaki fark küçükse (ör. 20-30 TL) ikinci markete gitmenin zahmetine değmeyebileceğini belirt.

## Bilinen tuzaklar

- marketfiyati.org.tr'nin marketler arası ürün eşleştirmesi zayıftır; aynı ürün farklı adla geçebilir. Bu yüzden eşleştirme ürün adı üzerinden düzenli ifadeyle yapılır.
- Mopaş meyve-sebzede fiyatı 500 g için verir (toplayıcı 1 kg'a çevirir).
- Happy Center indirim öncesi fiyatı göstermez.
- File'da `discountedPrice` alanı eski fiyattır (toplayıcı düzeltir).
- Akla yatkın olmayan birim fiyatlar (kg/L için 5–20.000 TL dışı) Excel'de boş bırakılır; ürün adındaki hatalı gramajdan gelir.
- Ayrıntılar ve her kaynağın nasıl çalıştığı: `references/kaynaklar.md`.

## Sorumlu kullanım

Toplayıcılar herkese açık sayfaları ve uygulama arayüzlerini kişisel fiyat karşılaştırması için, istekler arasında bekleyerek okur. Bekleme sürelerini kısaltma, aynı anda birden çok tarama başlatma ve toplanan veriyi ticari amaçla yeniden yayımlama. Bir site erişimi engellerse zorlamak yerine kullanıcıya söyle.
