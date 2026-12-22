# Koca'nın son hâli (G-58)

**Durum:** Koca'nın kendisi kalıyor. Kol, bilek ve el oranları düzeltiliyor; aşağıdaki T-pozu kullanıcının onayını bekliyor. Onaydan önce oyundaki model değişmez.

**Karar (2026-12-22, kullanıcı):** istenen gerçekçilik değil, oyunun kendi stilinde detay ve kalite. agy ile üretilen resimler birbirine çok benzediği için konsept yolu değişti.

## Yöntem
1. Oyundaki model taban alınır, üstüne birbirinden farklı kaba fikirler eklenir ve tek sayfada gösterilir.
2. Kullanıcı seçer ya da parçaları karıştırır.
3. Seçilen fikir detaylandırılır, resmi yeniden gösterilir; onaydan sonra oyuna girer.

## Kol, dirsek, bilek ve el (2026-12-23)
![](../img/g58/tpoz_2.jpg)

| Ölçü | Şimdi | Yeni |
| :--- | ---: | ---: |
| Üst kol / ön kol boyu | sol 18 / 20 cm, sağ 20 / 24 cm | iki kolda da 25 / 26,5 cm |
| Kalınlık: pazı, dirsek, ön kol | düz, yaklaşık 20 cm | 22, 16, 19 cm |
| Bilek kalınlığı | 10 cm | 11-12 cm |
| El büyüklüğü | bugünkü | yüzde 20 büyük |

- Dirsek artık belli: pazı ve arka kol, dirsekte incelme, arkada dirsek kemiği, iç tarafta büküm çizgisi. Deri bant dirseğin üstünden ön kola kaydı.
- Blender'da dirsek 95 derece bükülüp bakıldı, çökmüyor. Oyundaki hareketlerle henüz denenmedi.
- Kollar `build_prisoners_g54.py` içinde `LONG_ARMS` ile yontulur; onaya kadar kapalı, oyundaki model değişmez.
- Kemik yerleri değişeceği için hareketlerde ellerin alete, kapıya ve taşınan eşyaya denk gelişi oyuna girmeden kontrol edilmeli.
- Betikler: `sketch_koca_tpose_g58.py`, `sketch_koca_arms58.py`, sonra `sketch_koca_elbow_g58.py`.

## Fikir taslakları (kullanılmıyor)
Kullanıcı beğendi, kıyafet olarak eklenmesi aynı gün iptal edildi.

![](../img/g58/taslak_1.jpg)

| No | Fikir | Parçalar |
| ---: | :--- | :--- |
| 1 | Hurdacı | lastikten omuzluk, kaynakçı gözlüğü, dev anahtar, teneke dizlikler, sakalda somunlar |
| 2 | Eski denizci | bere, omuzdan çapraz halat, can simidi, kanca, mantar şamandıralar, örgülü sakal |
| 3 | Aşçı | tencere başlık, deri önlük, sosis dizisi, sırtta tava, kepçe ve satır |
| 4 | Roketçi | pilot başlığı ve anten, iki tüplü sırt roketi, hortum ve gösterge, paçalarda bant |

- Taslaktır, oyun modeli değildir: parçalar kaba, üçgen sayısı ve hareketlerde durumu bakılmadı.
- Bilinen kusurlar: roketçinin sol askısı isim kartına değiyor, önlüğün boyun askısı belirsiz.
- Kafa lambası alına takılıyor. Başlık seçilirse lambanın yeri ayrıca çözülecek.
- Betikler: `Tools/Blender/sketch_koca_base_g58.py`, sonra `Tools/Blender/sketch_koca_g58.py`.

## Bırakılan yön
Yazılı tariften üretilen üç resim (`docs/img/g58/konsept_A/B/C.png`: stilize, yarı gerçekçi, gerçekçi). Kullanıcı gerçekçilik istemediğini söyledi.
