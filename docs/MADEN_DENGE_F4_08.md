# Maden Dengesi Hesap Tablosu (`F4-08`)

*Güncel fiyatlar, gün uzunluğu ve kotalar: `docs/tasarim/ekonomi_g172.md` (G-172).*

`Content/Data/DT_MineCosts.csv` ve `Content/Data/DT_WorkDrops.csv` tabloları derleme gerektirmeden düzenlenebilir.

## Eski vs Yeni 2. Katman Açılış Maliyeti

| Metrik | Eski Değer (Kodda Sabit) | Yeni Değer (`DT_MineCosts`) |
| :--- | :---: | :---: |
| 1. Katman → 2. Katman için gereken hücre | 81 / 81 | **12 / 81** |
| Hücre başı Odun | 8 | **4** |
| Hücre başı Metal Destek | 4 | **1** |
| Hücre başı İç Yağı (Fener) | 1 | **1** |
| 1. Katman Toplam Odun | 648 | **48** |
| 1. Katman Toplam Metal Destek | 324 (imkânsız) | **12** |
| 1. Katman Toplam İç Yağı | 81 | **12** |
| 1. Katman Demir Cevheri / Blok | 2 | **3** |
| Toplam `[E]` İskelet Kurma Basışı | ~1.053 | **72** |

## 2–3 Oyunculu Ekip İçin 1 Gündüz (12 dk = 720 sn) Süre Bütçesi

1. **Oyuncu 1 (Orman + Balık):** 48 Odun (~16 ağaç × ~10 sn = ~2,5 dk) + 12 İç Yağı (balık/işleme ~3 dk) → **~5,5 dk**.
2. **Oyuncu 2 (Maden Kazı + Eritme):** 12 hücre kazma (~3,5 dk) + 4–5 demir cevheri bloğu (`×3 = 12–15 Demir`) → Fırında 12 `MetalSupport` (~2 dk) → **~5,5 dk**.
3. **Ortak İskelet Kurulumu:** 72 parça yerleştirme (~1,5 dk).
4. **Toplam:** 2–3 oyunculu ekip **~7–9 dakikada** (1 gündüz dolmadan) 2. katman bariyerini açıp derin kazıya başlayabilir.
