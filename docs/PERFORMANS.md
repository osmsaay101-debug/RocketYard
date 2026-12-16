# Rocket Yard — Performans ölçümü (F7-09)

Ölçüm tarihi: 2026-12-17 · Ölçen: Kişi 1 · Harita: `Map_Island_Main` · Hedef: **orta sınıf PC'de 60 FPS (kare başına 16,7 ms)**

## Sonuç

**Hedef tutuyor.** Bir oyuncunun ekranı, 1920×1080 ve Epic (en yüksek) ayarlarda, en kötü sahnede **76 FPS** çiziyor:
- En kötü sahne: gece, iskele, 8 kişi ve 8 el feneri.
- Kare süresi: ortalama 13,2 ms; en yavaş %5'lik dilim (p95) 13,8 ms.
- 60 FPS sınırına kalan pay: yaklaşık 3 ms.

8 oyunculu oturumda host'un oyun iş parçacığı yaklaşık 7,5 ms harcıyor (aşağıdaki hesap). Bu, 16,7 ms bütçenin yarısının altında.

Hedefin altında kalan sistem yok, bu yüzden performans için yeni madde açılmadı. Ölçüm sırasında bir **görsel** sorun bulundu: 8 fener aynı yerde olunca iskeleyi beyaza boğuyor. Bu ayrı bir madde oldu: **F7-11**.

## Test makinesi (orta sınıf)

| Parça | Değer |
| :--- | :--- |
| İşlemci | Intel Core i5-12500H (12. nesil, dizüstü) |
| Ekran kartı | NVIDIA GeForce RTX 4050 Laptop |
| Bellek | 16 GB |
| Motor | UE 5.8, Development editör ikilisi, `-game` |
| Ayarlar | 1920×1080, Scalability 3 (Epic), VSync kapalı, `t.MaxFPS 0` |

Development derlemesi ve editör ikilisiyle ölçüldü. Shipping paketi bundan biraz daha hızlı olur, yani bu sonuçlar ihtiyatlı.

## 1. Bir oyuncunun ekranı (istemcinin çizdiği)

**Betik:** `Tools/Tests/f7_09_single_view.py`. Oyun gerçek bir pencerede, listen server olarak açılır. Her bölüm 15 saniye ölçülür. Değerler `stat unit` zamanlarından gelir.
- Bot mantığı: diğer 7 oyuncunun yerine aynı karakter sınıfından 7 bot konur. Hepsinin el feneri açıktır.
- Gölge: botların fenerleri gölge düşürmez. Gerçek uzak oyuncularda da öyle (F7-07).

| Bölüm | Sahne | Kare (ort.) | FPS | Kare p95 | Oyun iş parçacığı | Çizim iş parçacığı | GPU (ort. / p95) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gündüz | Koğuş avlusu | 10,2 ms | 98 | 10,8 ms | 3,3 ms | 10,2 ms | 9,9 / 10,3 ms |
| Gece | Koğuş avlusu, fener açık, gemiler limanda | 9,8 ms | 102 | 10,5 ms | 3,2 ms | 9,8 ms | 9,6 / 10,1 ms |
| Gece iskele | İskele, gemilere bakış, 8 kişi, 8 fener | 13,2 ms | 76 | 13,8 ms | 3,9 ms | 13,2 ms | 12,9 / 13,3 ms |

Ham çıktı: `docs/test/f7_09/single_view_results.txt`. Görüntüler: `docs/img/f7_09/`.

Önceki koşularda oyun penceresi bu bilgisayarın gerçek faresini aldı ve bakış kaydı. O koşularda da aynı aralık ölçüldü:
- Gündüz: 10–11,6 ms.
- Gece: 11–12,5 ms.
- Gece iskele: 12,3–13,2 ms.
- En kötü p95: 14,2 ms.

**Darboğaz GPU'da.** Oyun iş parçacığı karenin dörtte biri kadar (3–4 ms). İskelede 8 kişi ve 8 fenerin toplam maliyeti, tek oyuncuya göre yaklaşık +3 ms (GPU).

## 2. Sekiz oyunculu oturum (sunucunun yükü)

**Test:** `Tools/Tests/test_f7_09_eight_players.py`. 8 oyunculu bir oturum açılır (host + 7 istemci). Unreal Insights izi alınır. Üç bölüm ölçülür, her biri 20 saniye:
- **Gündüz:** 8 oyuncu adaya dağılmış.
- **Gece:** herkesin feneri açık.
- **Gece iskele:** 8 oyuncu iskelede.

Komut:

```
PIE_PLAYERS=8 PIE_TIMEOUT=900 bash Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_09_eight_players.py "F7_09_*"
```

Sonuç: **6/6 kontrol geçti** (8 dünya, 8 mahkûm, 8 fener açık). Oyun iş parçacığı istatistikleri `docs/test/f7_09/stats_F7_09_*.csv` dosyalarında, rapor `eight_players_report.txt` dosyasında.

Bu ölçüm tek editör sürecinde koşar: 8 dünya ve 8 pencere aynı makinede birlikte işlenir. Bu yüzden toplam kare süresi tek bir oyuncunun karesi değildir. Ondan alınan şey, **sunucunun bölüm bölüm maliyeti**:

| Ölçülen (kare başına, ortalama) | Gündüz | Gece | Gece iskele |
| :--- | ---: | ---: | ---: |
| Tüm süreç (8 dünya + 8 pencere) | 31,7 ms | 32,1 ms | 32,3 ms |
| Host'un 7 istemciye replikasyonu (`ServerReplicateActors`) | 3,06 ms | 3,14 ms | 1,77 ms |
| Ağ sürücüsü kare sonu (`NetDriver TickFlush`, 8 sürücü toplam) | 3,6 ms | 3,7 ms | 2,4 ms |
| Bir dünyanın Tick'i (`UWorld_Tick`, ortalama) | 1,68 ms | 1,70 ms | 1,62 ms |
| Karakter hareketi (39 bin çağrı / 20 s, bir çağrı) | 0,034 ms | 0,034 ms | 0,034 ms |
| Animasyon (bir iskelet, bir kare) | 0,006 ms | 0,006 ms | 0,006 ms |

Yorum:
- Gece gündüzden yalnızca %1 daha pahalı. Fenerler, gardiyan lambaları ve gemiler sunucuyu yormuyor.
- Replikasyon en pahalı sunucu işi (3,1 ms). Oyuncular iskelede toplandığında azalıyor (1,8 ms), çünkü uzak aktörler daha az sık gönderiliyor.
- Karakter hareketi ve animasyon ihmal edilecek kadar küçük.

**Host tahmini:**

| Kalem | Süre |
| :--- | ---: |
| Kendi oyun iş parçacığı (tablo 1'deki en kötü sahne) | 3,9 ms |
| 7 istemciye replikasyon | 3,1 ms |
| Ağ kare sonu payı | 0,5 ms |
| **Toplam** | **≈ 7,5 ms** |

Bu, 16,7 ms bütçenin altında. Host'un GPU yükü, tablo 1'deki istemciyle aynı.

## Riskler ve notlar

- **Daha zayıf ekran kartı:** Darboğaz GPU. RTX 4050 Laptop'tan zayıf kartlarda, gece iskelede, Epic ayarında 60'ın altına inilebilir. Ayarlar "High" seviyesine indirilince bu pay geri gelir. Ayar menüsü ve varsayılan seviye F8'in işi.
- **Steam ağı:** Ölçüm makine içi bağlantıyla yapıldı. Steam P2P gecikmesi oyuncunun FPS'ini değil, tepki süresini etkiler. 2 makineli Steam testi F6'da yapıldı.
- **Görsel (performans değil):** Gece iskelede 8 fener aynı zemine düşünce yüzeyler ve karakterler beyaza dönüyor (`docs/img/f7_09/single_view_night_pier_8.png`). **F7-11** maddesi olarak açıldı.

## Ölçümü tekrarlamak

1. Editör modülünü derle (`RocketYardEditor Win64 Development`).
2. Tek ekran ölçümünü çalıştır. Sonuç `Saved/PieTests/f7_09_single_view/results.txt` dosyasına yazılır.

   ```
   UnrealEditor.exe RocketYard.uproject "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -windowed -ResX=1920 -ResY=1080 -nosound "-ExecCmds=py <tam yol>/Tools/Tests/f7_09_single_view.py"
   ```

3. 8 oyunculu ölçümü çalıştır: bölüm 2'deki `run_trace_test.sh` komutu. CSV'ler `Saved/Traces/test_f7_09_eight_players/` klasörüne yazılır.
