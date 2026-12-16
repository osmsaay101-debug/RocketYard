# Rocket Yard — Performans ölçümü (F7-09)

Ölçüm tarihi: 2026-12-17 · Ölçen: Kişi 1 · Harita: `Map_Island_Main` · Hedef: **orta sınıf PC'de 60 FPS (kare başına 16,7 ms)**

## Sonuç

**Hedef tutuyor.** Bir oyuncunun ekranı, 1920×1080 ve Epic (en yüksek) ayarlarda, en yavaş sahnede bile **81 FPS** çiziyor:

| | Değer |
| :--- | :--- |
| En yavaş sahne | Gündüz, iskele ucundan adaya bakış |
| Kare süresi (ortalama) | 12,3 ms |
| Kare süresi (p95) | 12,9 ms |
| 60 FPS sınırına kalan pay | yaklaşık 4 ms |

Gece iskelede 8 kişi ve 8 fener açıkken kare 12,1 ms (83 FPS).

8 oyunculu oturumda host'un oyun iş parçacığı yaklaşık 6,7 ms harcıyor (hesap aşağıda). Bu, 16,7 ms bütçenin yarısından az.

Hedefin altında kalan sistem yok, bu yüzden performans için yeni madde açılmadı. Ölçüm sırasında bir **görsel** sorun bulundu: 8 fener aynı yerde olunca iskele beyaza dönüyordu. Bu **F7-11** maddesi oldu ve düzeltildi. Bu sayfadaki tüm ölçümler düzeltmeden sonra alındı:
- gece pozlamasına alt sınır kondu,
- fenerin gücü 3000 lümenden 1200 lümene indi,
- diğer oyuncuların feneri artık %35 güçle çiziliyor.

## Test makinesi (orta sınıf)

| Parça | Değer |
| :--- | :--- |
| İşlemci | Intel Core i5-12500H (12. nesil, dizüstü) |
| Ekran kartı | NVIDIA GeForce RTX 4050 Laptop |
| Bellek | 16 GB |
| Motor | UE 5.8, Development editör ikilisi, `-game` |
| Ayarlar | 1920×1080, Scalability 3 (Epic), VSync kapalı, `t.MaxFPS 0` |

Ölçüm Development derlemesi ve editör ikilisiyle yapıldı. Shipping paketi bundan biraz daha hızlı olur, yani bu sonuçlar ihtiyatlı.

## 1. Bir oyuncunun ekranı (istemcinin çizdiği)

Betik: `Tools/Tests/f7_09_single_view.py`. Nasıl çalışır:
- Oyun gerçek bir pencerede, listen server olarak açılır.
- Her bölüm 15 saniye ölçülür. Değerler `stat unit` zamanlarından gelir.
- Gece iskele bölümünde diğer 7 oyuncunun yerine aynı karakter sınıfından 7 bot iskeleye konur. Hepsinin el feneri açıktır. Bot fenerleri gölge düşürmez; gerçek uzak oyuncularda da öyle (F7-07).
- Durma noktaları F2-12 / F7-07 gece görüntülerinden alındı (karada, iskelede).
- Oyuncu girdisi kapalıdır. Böylece makinenin gerçek faresi bakış yönünü değiştiremez.

| Bölüm | Sahne | Kare (ort.) | FPS | Kare p95 | Oyun iş parçacığı | Çizim iş parçacığı | GPU (ort. / p95) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gündüz | İskele ucundan adaya bakış | 12,3 ms | 81 | 12,9 ms | 3,5 ms | 12,2 ms | 11,9 / 12,0 ms |
| Gece | İskelenin kıyı ucundan gemilere, fener açık | 11,7 ms | 85 | 12,3 ms | 3,4 ms | 11,6 ms | 11,4 / 11,5 ms |
| Gece iskele | İskele, 8 kişi, 8 fener | 12,1 ms | 83 | 12,8 ms | 3,9 ms | 12,1 ms | 11,7 / 11,8 ms |

Ham çıktı: `docs/test/f7_09/single_view_results.txt`. Görüntüler: `docs/img/f7_09/`.

**Darboğaz GPU'da.** Oyun iş parçacığı karenin dörtte biri kadar (3,4–3,9 ms).

## 2. Sekiz oyunculu oturum (sunucunun yükü)

**Test:** `Tools/Tests/test_f7_09_eight_players.py`. 8 oyunculu bir oturum açılır (host + 7 istemci) ve Unreal Insights izi alınır. Üç bölüm ölçülür, her biri 20 saniye:

| Bölüm | Oyuncular nerede |
| :--- | :--- |
| Gündüz | Adaya dağılmış: iskele (2 kişi), iskele ucu, kıyı ucu, gardiyan iskelesi, roket alanı, maden 1. kat, koğuş koridoru |
| Gece | Aynı yerler, herkesin feneri açık |
| Gece iskele | 8 oyuncu iskelede |

Komut:

```
PIE_PLAYERS=8 PIE_TIMEOUT=900 bash Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_09_eight_players.py "F7_09_*"
```

Sonuç: **7/7 kontrol geçti**: 8 dünya, 8 mahkûm, suda kimse yok, 8 fener açık. Oyun iş parçacığı istatistikleri `docs/test/f7_09/stats_F7_09_*.csv` dosyalarında, rapor `eight_players_report.txt` dosyasında.

Bu ölçüm tek editör sürecinde koşar: 8 dünya ve 8 pencere aynı makinede birlikte işlenir. Bu yüzden toplam kare süresi bir oyuncunun karesi değildir. Ondan alınan şey, **sunucunun ve oyun kodunun bölüm bölüm maliyeti**:

| Ölçülen (kare başına, ortalama) | Gündüz | Gece | Gece iskele |
| :--- | ---: | ---: | ---: |
| Tüm süreç (8 dünya + 8 pencere) | 31,1 ms | 31,4 ms | 33,2 ms |
| Host'un 7 istemciye replikasyonu (`ServerReplicateActors`) | 2,22 ms | 2,34 ms | 1,72 ms |
| Ağ sürücüsü kare sonu (`NetDriver TickFlush`, 8 sürücü toplam) | 2,78 ms | 2,90 ms | 2,32 ms |
| Bir dünyanın Tick'i (`UWorld_Tick`, ortalama) | 1,48 ms | 1,50 ms | 1,61 ms |
| Karakter hareketi (tüm dünyalarda 8 karakter, toplam) | 1,74 ms | 1,79 ms | 1,93 ms |
| Animasyon (bir iskelet, bir kare) | 0,006 ms | 0,006 ms | 0,006 ms |

Yorum:
- Gece gündüzden %1 daha pahalı. Fenerler, gardiyan lambaları ve gemiler sunucuyu yormuyor.
- Replikasyon en pahalı sunucu işi (2,3 ms). Oyuncular iskelede toplanınca azalıyor (1,7 ms).
- 8 kişinin iskelede birbirini görmesi tüm süreci 2 ms yavaşlatıyor. Bunun sebebi 8 pencerenin her birinin 8 karakter çizmesi; tek bir oyuncunun ekranında bu fark bölüm 1'deki gibi küçük.
- Karakter hareketinin bir çağrısı 0,03 ms. Animasyon ihmal edilecek kadar küçük.

**Host tahmini:**

| Kalem | Süre |
| :--- | ---: |
| Kendi oyun iş parçacığı (tablo 1'deki en kötü sahne) | 3,9 ms |
| 7 istemciye replikasyon | 2,3 ms |
| Ağ kare sonu payı | 0,5 ms |
| **Toplam** | **≈ 6,7 ms** |

Bu, 16,7 ms bütçenin altında. Host'un GPU yükü, tablo 1'deki istemciyle aynı.

## Riskler ve notlar

- **Daha zayıf ekran kartı:** Darboğaz GPU. RTX 4050 Laptop'tan zayıf kartlarda Epic ayarı 60'ın altına inebilir. Ayarlar "High" seviyesine indirilince bu pay geri gelir. Ayar menüsü ve varsayılan seviye F8'in işi.
- **Steam ağı:** Ölçüm makine içi bağlantıyla yapıldı. Steam P2P gecikmesi oyuncunun FPS'ini değil, tepki süresini etkiler. 2 makineli Steam testi F6'da yapıldı.
- **Gece görüntüsü (F7-11, düzeltildi):** 8 fenerde iskele beyaza dönüyordu. Önce/sonra görüntüleri `docs/img/f7_11/` klasöründe.
- **Madendeki açık renkli kaya:** Kendi feneri yakından vurunca hâlâ çok parlak görünüyor (alt yarıda yaklaşık %20 neredeyse beyaz piksel; önce %28). Kaya dokusu açık renkli. Bu, F7 çıkış testindeki stil kontrolünde bakılacak bir nokta.

## Ölçümü tekrarlamak

1. Editör modülünü derle (`RocketYardEditor Win64 Development`).
2. Tek ekran ölçümünü çalıştır. Sonuç `Saved/PieTests/f7_09_single_view/results.txt` dosyasına yazılır.

   ```
   UnrealEditor.exe RocketYard.uproject "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -windowed -ResX=1920 -ResY=1080 -nosound "-ExecCmds=py <tam yol>/Tools/Tests/f7_09_single_view.py"
   ```

3. 8 oyunculu ölçümü çalıştır: bölüm 2'deki `run_trace_test.sh` komutu. CSV'ler `Saved/Traces/test_f7_09_eight_players/` klasörüne yazılır.
