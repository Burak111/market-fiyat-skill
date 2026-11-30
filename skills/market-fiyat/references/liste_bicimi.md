# Alışveriş listesi biçimi

Liste bir JSON dizisidir; her kalem bir nesnedir:

| Alan | Zorunlu | Anlamı |
|---|---|---|
| `ad` | evet | Raporda görünen ad ("Labne", "Yarım yağlı süt 1 L (2 adet)") |
| `miktar` | evet | İhtiyaç miktarı (sayı) |
| `birim` | evet | `g`, `kg`, `ml`, `L` ya da `adet` |
| `ara` | evet | Ürün adında aranacak düzenli ifade (büyük-küçük harf duyarsız) |
| `haric` | hayır | Ürün adında geçerse dışlanacak düzenli ifade |
| `icerik` | hayır | İçindekiler metninde yüzdesi aranacak madde (ör. `"fındık"`); yalnızca File verisinde içindekiler var |
| `kalite` | hayır | `true` ise kaliteye duyarlı kalem: sepet önerisinde ana marketten alınır |

Örnek:

```json
[
 {"ad": "Labne", "miktar": 400, "birim": "g", "ara": "labne",
  "haric": "poğaça|börek|açma|simit|kraker|laktozsuz|light", "kalite": true},
 {"ad": "Yumurta (30'lu)", "miktar": 30, "birim": "adet", "ara": "yumurta",
  "haric": "erişte|makarna|çikolata|bıldırcın|mayonez|kek"},
 {"ad": "Fındık kreması", "miktar": 400, "birim": "g",
  "ara": "fındık krem|kakaolu fındık|nutella|sarelle", "haric": "bisküvi|gofret|kek",
  "icerik": "fındık", "kalite": true}
]
```

20 kalemlik tam bir örnek: `ornek_liste.json`. Yaygın kalemlerin (süt, yumurta, beyaz peynir, kıyma, tavuk, kaşar, zeytin, çay, makarna, pirinç, yağ, deterjan) `ara`/`haric` kalıpları orada denenmiş haldedir; yeniden kullan.

## Nasıl çalışır

- Betik ürün adını küçük harfe çevirir (Türkçe İ/I doğru işlenir) ve `ara` ile eşleşip `haric` ile eşleşmeyenleri aday sayar.
- Paket miktarı ürün adından okunur ("3x180 g", "1 L", "30'lu"). `adet` biriminde adet sayısı addaki "30'lu", "10 adet" gibi ifadeden gelir.
- İhtiyacın 2,5 katından büyük paketler önerilmez (israf).
- "İhtiyaç kadar" tutar = birim fiyat × ihtiyaç; farklı paket boyları böylece adil karşılaştırılır.

## İpuçları

- **Dar başla, sonra genişlet.** Önce sade bir `ara` yaz, raporda yakalanan adaylara bak, yanlış olanları `haric`'e ekle.
- Taze ürünlerde paketli/işlenmiş türevleri dışla: domates için `salça|kurutulmuş|çeri`, patates için `cips|dondurulmuş`.
- Tartılı ürünler (meyve, sebze, kasap) çoğunlukla adı "... kg" ile biter ya da birim fiyatı zaten TL/kg'dır; `^domates( kg|$)` gibi başa-sona bağlı kalıplar yanlış eşleşmeyi azaltır.
- Marka isteniyorsa (`"labne sütaş"`) `ara` içine markayı da ekle: `"sütaş.*labne|labne.*sütaş"`.
- JSON içinde ters bölü iki kez yazılır: `"bar\\b"`.
