# market-fiyat: Claude için market fiyat karşılaştırma skill'i

Türkiye'deki zincir marketlerin fiyatlarını toplar, haftalık bir Excel tablosu hazırlar ve alışveriş listeniz için "hangi ürünü hangi marketten alayım" sorusunu birim fiyat ve kaliteye göre cevaplar.

- **Türkiye geneli:** A101, BİM, ŞOK, Hakmar, Tarım Kredi, Migros, CarrefourSA (TÜBİTAK'ın marketfiyati.org.tr verisi, oturduğunuz yere en yakın şubeler)
- **Yalnızca İstanbul:** File, Mopaş, Happy Center
- **Kalite:** Tarım ve Orman Bakanlığı'nın taklit-tağşiş listesi; File ürünlerinde içindekiler ve üretici
- **İsteğe bağlı:** boykot.co hatırlatması (varsayılan kapalı)

## Gerekenler

- [Claude Code](https://claude.com/claude-code) (masaüstü uygulaması ya da terminal)
- Python 3.10 veya üstü. Excel için: `pip install openpyxl`

## Kurulum

**Yol 1: Klasörü kopyalayarak (en kolay)**

1. Bu sayfada yeşil **Code** düğmesine, sonra **Download ZIP**'e tıklayın ve inen dosyayı açın.
2. İçindeki `skills/market-fiyat` klasörünü kişisel skill klasörünüze kopyalayın:
   - Windows: `C:\Users\<adınız>\.claude\skills\market-fiyat`
   - macOS / Linux: `~/.claude/skills/market-fiyat`
3. Claude Code'u yeniden açın.

**Yol 2: Eklenti (plugin) olarak, bu depo GitHub'daysa**

Claude Code'da:

```
/plugin marketplace add Burak111/market-fiyat-skill
/plugin install market-fiyat@market-fiyat
```

## Kullanım

Claude'a doğal dille yazın, örneğin:

- "Market fiyat skill'ini kur, Kadıköy'de oturuyorum."
- "Bu hafta süt, yumurta, kıyma, domates ve kaşar alacağım. Nereden alayım?"
- "Bu hafta hangi marketlerde ne indirimde?"
- "Her cumartesi fiyatları kendiliğinden toplasın."

İlk seferde Claude konumunuzu ve gittiğiniz marketleri sorar. Fiyatlar, Excel ve öneriler `MarketFiyat` adlı klasörde (kullanıcı klasörünüzün içinde) durur.

Tam fiyat taraması 2,5–3,5 saat sürer (siteyi yormamak için yavaş çalışır). İlk denemede Claude birkaç dakikalık hızlı bir deneme taraması yapar.

## Sorumlu kullanım

Toplayıcılar herkese açık sayfaları kişisel fiyat karşılaştırması için, istekler arasında bekleyerek okur. Bekleme sürelerini kısaltmayın; toplanan veriyi ticari amaçla yeniden yayımlamayın. Sitelerin yapısı değişirse ilgili toplayıcı çalışmayı bırakabilir.
