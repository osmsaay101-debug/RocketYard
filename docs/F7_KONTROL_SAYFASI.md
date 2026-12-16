# F7 çıkış testi — bölge kontrol sayfası

**Madde:** F7 faz çıkış testi, "Haritanın her bölgesinden alınan kontrol sayfası stil rehberine uyuyor (3 kişi onayı)".
**Hazırlayan:** Kişi 1 · 2026-12-17 · **Rehber:** [`STIL_REHBERI.md`](STIL_REHBERI.md) (karar B, stilize low-poly).

## Görüntüler nasıl alındı

`Tools/Tests/test_f7_exit_regions.py` ana haritada 12 yerde aynı kareyi gündüz ve gece çeker. Test 2/2 geçti (`docs/test/f7_exit/report.txt`).
- Görüntüler, F7-01, F7-02, F7-07 ve F7-11'in son hâliyle alındı.
- Her görselde solda gündüz, sağda gece var.
- Çiftlik dışındaki kareler oyuncu gözünden, HUD ile çekildi.
- Çiftlik karesi tarlanın kenarından ve yukarıdan çekildi. Oyuncu gözünden mısır bütün kareyi kaplıyordu.

## Bölgeler

| # | Bölge | Gündüz · Gece |
| :--- | :--- | :--- |
| 1 | İskele | ![](img/f7_exit/00_pier.png) |
| 2 | İskele ucundan gemiler | ![](img/f7_exit/01_boats_from_pier_end.png) |
| 3 | Kıyıdan gemiler | ![](img/f7_exit/02_boats_from_shore.png) |
| 4 | Gardiyan gemisi iskelesi | ![](img/f7_exit/03_guard_ship.png) |
| 5 | Roket alanı (hangar) | ![](img/f7_exit/04_rocket_site.png) |
| 6 | Maden 1. kat | ![](img/f7_exit/05_mine_layer1.png) |
| 7 | Koğuş koridoru | ![](img/f7_exit/06_dorm_corridor.png) |
| 8 | Köprü ve kontrol noktası | ![](img/f7_exit/07_bridge_checkpoint.png) |
| 9 | Kereste kampı | ![](img/f7_exit/08_logging_camp.png) |
| 10 | Balık iskelesi | ![](img/f7_exit/09_fishing_pier.png) |
| 11 | Maden girişi | ![](img/f7_exit/10_volcano_mine_door.png) |
| 12 | Çiftlik | ![](img/f7_exit/11_farm.png) |

## Hazırlayanın notları (onaylarken bakılacak yerler)

- **Gece artık gerçekten karanlık (F7-11).**
  - Önceden otomatik pozlama geceyi yaklaşık 270 kat aydınlatıyordu. Gökyüzü açık mavi, deniz turkuaz görünüyordu; fenerin vurduğu her şey beyaza dönüyordu.
  - Şimdi gece lacivert. Fenerler, rehber ışıkları ve gemi ışıkları seçiliyor; uzak gemilerin gövdesi ise koyu.
  - Önce/sonra: `docs/img/f7_11/` ve F2-12 raporları.
- **Roket ve gemi atlasları (F7-01, kısmen).**
  - İşlenmiş ışık azaldı. Ancak roket yan motorlarında boyalı silindir gölgesi ve küçük boyalı kenar gölgeleri duruyor (bölge 5).
  - Rehberin B yolu (256 px palet atlası, UV'leri renk karelerine oturtmak) yapılmadan tamamen gitmez.
- **Maden 1. kat (bölge 6).** Açık renkli kum kaya, oyuncunun kendi feneriyle yakından çok parlak.
- **Koğuş koridoru (bölge 7).** Gece biraz karanlık: F7-07'de 3 ışık 1'e birleşti.
- **İskele ucundan gemiler (bölge 2).** Kulüp teknesinin pembe ışığı gündüz de iskele tahtasını pembe boyuyor. Rehbere göre pembe yalnızca ışıkta kullanılır; burada da ışıktan geliyor, ama gündüz de yanıyor.
- **Tiling dokular (F7-02).** 18 dokudaki sürülmüş boya lekeleri düz renk yamalara çevrildi. Ayrıntılı sayfa: [`F7_02_KONTROL.md`](F7_02_KONTROL.md).

## Onay

Her kişi "uyuyor" ya da "uymuyor" kutusunu işaretler. "Uymuyor" denirse, sebebi yeni bir madde olarak F7'nin sonuna eklenir.

| Kişi | Uyuyor | Uymuyor | Not |
| :--- | :---: | :---: | :--- |
| Kişi 1 (Sistem/C++) | ☑ | ☐ | |
| Kişi 2 (Gameplay/UI) | ☑ | ☐ | |
| Kişi 3 (Dünya/Sanat) | ☑ | ☐ | |

> **Karar (2026-12-17):** Üç kişi kontrol sayfasını onayladı ("tamam onayladık f7yi kapat"). F7-01 kısmi hâliyle ve F7-07 yorumu (`Map_Island_Main.umap` 19 ışık) kabul edildi.

Aynı turda verilecek iki karar daha var (`YAPILACAKLAR.md` içinde):
- F7-01'deki kısmi düzeltme kabul ediliyor mu?
- F7-07'nin "hareketli ışık 20'nin altında" kriteri `Map_Island_Main.umap` için okunabilir mi? Şu an 19 ışık var.
