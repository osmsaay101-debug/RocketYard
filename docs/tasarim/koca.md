# Koca'nın son hâli (G-58)

**Durum:** Koca'nın kendisi kalıyor. Kol, bilek ve el oranları düzeltiliyor. Aşağıdaki T-pozunu kullanıcı onayladı (2026-12-23, "Modele uygula"); hareket dosyalarına dokunulmaz.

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
- Blender'da dirsek 95 derece bükülüp bakıldı, çökmüyor.
- Gövde ve birinci şahıs kolları `build_prisoners_g54.py` içindeki `LongArms` ile kurulur; el büyüklüğü `hand_g55.py` içindeki `HK`. `HK` değişince `RYHandPoseData.inl` yeniden yazılır ve modül derlenir.
- Kol ve parmak kemikleri boyunu hareketten değil modelden alır: iskelette 44 kemik `Skeleton` kipinde (`import_characters_g50.py lengths`). Tüccarlar aynı iskeleti kullanıyor, onlarda değişiklik yok.
- Hareketler kısa kola göre yapıldı. Uzun kol düşme ve kalkma hareketlerinde yere batmasın diye oyun eli yerin üstünde tutar (`KeepHandsAboveGround`).
- Resim betiği: `sketch_koca_tpose_g58.py`. Motorda alet ve kutu kontrolü: `Tools/UE5/view_fit_g58.py`.

### Unreal'daki sonuç (2026-12-23)
Üstte eski, altta yeni kollar; aynı hareketlerin aynı anı.

![](../img/g58/motor_once_sonra.jpg)

- Kazma, çapa, olta ve fener avuçta duruyor. Yerleri oyundaki formülle hesaplandı.
- 47 hareket Blender'da ölçüldü. Ellerin gövdeye girmesi çoğunda azaldı: balık beklerken 16 yerine 10 cm, yürürken 9 yerine 3 cm.
- Kötüleşen: roket koltuğunda sağ el uyluğa 9 yerine 14 cm giriyor. Düzeltmek hareket dosyasını değiştirmek demek.
- Uzanma ve basma hareketlerinde el eskisinden yaklaşık 10 cm ileri gidiyor.
- Kare süresi değişmedi: 8 mahkûm ve 2 gardiyan yakından 0,71 ms, şimdi 0,65 ms (fark ölçüm oynaması içinde). Üçgen 53.822, şimdi 54.241.
- Denenmedi: oyunun içinde birinci şahıs görünüşü ve ellerin yere batmasını önleyen kod.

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
