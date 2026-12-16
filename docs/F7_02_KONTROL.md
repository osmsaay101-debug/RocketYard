# F7-02 kontrol sayfası: fırça izi olan tiling dokular

> **Madde:** F7-02 · **Klasörler:** `MapOverhaul`, `WorkZones`, `DormIsland`, `CaveProps`, `Art/Textures` · **Tarih:** 2026-12-16

Bu klasörlerdeki 54 renk dokusunun (normal haritaları hariç) hepsine bakıldı. 18'inde sürülmüş boya görüntüsü vardı: yumuşak kenarlı, birbirine akan lekeler. Bunlar stil rehberindeki B yönüne göre düzeltildi:
- Lekeler 2–3 düz renge indirildi; pas ve kir net kenarlı yamalar oldu.
- İnce yapı korundu: oluklar, tahta damarı, tuğla derzi.
- Oluklu saclarda oluk gölgesi önce çıkarıldı, sonra her satırda aynı, düzenli bir desen olarak yarı güçte geri kondu. Böylece yamalar oluk ışığını değil boyayı ve pası izliyor.
- Çizgili şiltede her satır ortalama satıra eşitlendi: çizgiler aynı kaldı, lekeler gitti.
- Bütün bulanıklıklar kenardan sarıyor (FFT), dokular döşenebilir kaldı.

Betikler: `Tools/Blender/f7_02_flatten_tiling.py`, `Tools/UE5/f7_02_reimport_tiling.py`. Ölçüm ve içe aktarma kayıtları: `docs/test/f7_02/`.

**Lekelenme ölçüsü:** 128'de bir bulanıklaştırılmış rengin her yama içindeki sapması, yamalar arası sapmaya oranla (0 = düz yamalar). Kalan değerin çoğu korunan oluk, damar ve derz yapısından geliyor.

## Düzeltilenler (sol önce, sağ sonra)

### `T_Cave_DirtySteel_BaseColor` · 1024 px, 2 renk (25%, 75%), lekelenme 0.57 → 0.35
![T_Cave_DirtySteel_BaseColor](img/f7_02/T_Cave_DirtySteel_BaseColor.png)

### `T_Cave_GasTank_BaseColor` · 1024 px, 3 renk (27%, 9%, 64%), lekelenme 0.25 → 0.18
![T_Cave_GasTank_BaseColor](img/f7_02/T_Cave_GasTank_BaseColor.png)

### `T_Cave_Gold_BaseColor` · 1024 px, 2 renk (47%, 53%), lekelenme 0.72 → 0.37
![T_Cave_Gold_BaseColor](img/f7_02/T_Cave_Gold_BaseColor.png)

### `T_Cave_IronOre_BaseColor` · 1024 px, 2 renk (54%, 46%), lekelenme 0.71 → 0.36
![T_Cave_IronOre_BaseColor](img/f7_02/T_Cave_IronOre_BaseColor.png)

### `T_Cave_OilCan_BaseColor` · 1024 px, 2 renk (23%, 77%), lekelenme 0.50 → 0.33
![T_Cave_OilCan_BaseColor](img/f7_02/T_Cave_OilCan_BaseColor.png)

### `T_Cave_RedMetal_BaseColor` · 1024 px, 2 renk (21%, 79%), lekelenme 0.61 → 0.32
![T_Cave_RedMetal_BaseColor](img/f7_02/T_Cave_RedMetal_BaseColor.png)

### `T_Cave_TealMetal_BaseColor` · 1024 px, 2 renk (27%, 73%), lekelenme 0.57 → 0.35
![T_Cave_TealMetal_BaseColor](img/f7_02/T_Cave_TealMetal_BaseColor.png)

### `T_Dorm_ConcretePeeling_BC` · 1024 px, 2 renk (28%, 72%), lekelenme 0.43 → 0.29
![T_Dorm_ConcretePeeling_BC](img/f7_02/T_Dorm_ConcretePeeling_BC.png)

### `T_Dorm_CorrugatedOrg_BC` · 512 px, 2 renk (37%, 63%), lekelenme 0.63 → 0.51
![T_Dorm_CorrugatedOrg_BC](img/f7_02/T_Dorm_CorrugatedOrg_BC.png)

### `T_Dorm_CorrugatedTeal_BC` · 512 px, 2 renk (47%, 53%), lekelenme 0.63 → 0.39
![T_Dorm_CorrugatedTeal_BC](img/f7_02/T_Dorm_CorrugatedTeal_BC.png)

### `T_Dorm_CorrugatedYellow_BC` · 512 px, 2 renk (34%, 66%), lekelenme 0.72 → 0.58
![T_Dorm_CorrugatedYellow_BC](img/f7_02/T_Dorm_CorrugatedYellow_BC.png)

### `T_Dorm_DirtySteel_BC` · 512 px, 2 renk (45%, 55%), lekelenme 1.01 → 0.43
![T_Dorm_DirtySteel_BC](img/f7_02/T_Dorm_DirtySteel_BC.png)

### `T_Dorm_EnamelSink_BC` · 512 px, 2 renk (13%, 87%), lekelenme 0.59 → 0.38
![T_Dorm_EnamelSink_BC](img/f7_02/T_Dorm_EnamelSink_BC.png)

### `T_Dorm_Galvanized_BC` · 512 px, 3 renk (19%, 47%, 33%), lekelenme 0.52 → 0.34
![T_Dorm_Galvanized_BC](img/f7_02/T_Dorm_Galvanized_BC.png)

### `T_Dorm_Mattress_BC` · 512 px, çizgili kumaş: her satır ortalama satır, lekeler gitti
![T_Dorm_Mattress_BC](img/f7_02/T_Dorm_Mattress_BC.png)

### `T_Dorm_RustyIron_BC` · 512 px, 2 renk (67%, 33%), lekelenme 0.47 → 0.32
![T_Dorm_RustyIron_BC](img/f7_02/T_Dorm_RustyIron_BC.png)

### `T_Nature_Bark_BC` · 1024 px, 3 renk (54%, 36%, 10%), lekelenme 0.43 → 0.35
![T_Nature_Bark_BC](img/f7_02/T_Nature_Bark_BC.png)

### `T_Work_RedBarnWood_BC` · 1024 px, 2 renk (42%, 58%), lekelenme 1.25 → 0.50
![T_Work_RedBarnWood_BC](img/f7_02/T_Work_RedBarnWood_BC.png)

## Dokunulmayanlar

Aşağıdaki 36 dokuda sürülmüş boya lekesi yok: düz renk ya da düzenli desen (çimen, kum, tahta, okyanus, mısır, toprak, beton, ağaç kabuğu, ağ). Sıra soldan sağa, yukarıdan aşağı:

![dokunulmayanlar](img/f7_02/_untouched.png)

1. `CaveProps/Textures/T_Cave_Bedrock_BaseColor.png`
2. `CaveProps/Textures/T_Cave_Diamond_BaseColor.png`
3. `CaveProps/Textures/T_Cave_Dirt_BaseColor.png`
4. `CaveProps/Textures/T_Cave_FoolsDiamond_BaseColor.png`
5. `CaveProps/Textures/T_Cave_Rock_BaseColor.png`
6. `DormIsland/Textures/T_Dorm_ConcreteFloor_BC.png`
7. `DormIsland/Textures/T_Dorm_ConcreteWall_BC.png`
8. `DormIsland/Textures/T_Dorm_WoodWorn_BC.png`
9. `DormIsland/Textures/T_Nature_CliffRock_BC.png`
10. `DormIsland/Textures/T_Nature_Foliage_BC.png`
11. `DormIsland/Textures/T_Nature_PalmFrond_BC.png`
12. `DormIsland/Textures/T_Nature_PalmTrunk_BC.png`
13. `MapOverhaul/Farm/Textures/T_Farm_CornGold_BaseColor.png`
14. `MapOverhaul/Farm/Textures/T_Farm_CornGreen_BaseColor.png`
15. `MapOverhaul/Farm/Textures/T_Farm_ExoticBud_BaseColor.png`
16. `MapOverhaul/Farm/Textures/T_Farm_ExoticLeaf_BaseColor.png`
17. `MapOverhaul/Farm/Textures/T_Farm_Pumpkin_BaseColor.png`
18. `MapOverhaul/Farm/Textures/T_Farm_SoilFurrow_BaseColor.png`
19. `MapOverhaul/Textures/T_Map_Beach_BaseColor.png`
20. `MapOverhaul/Textures/T_Map_DirtRoad_BaseColor.png`
21. `MapOverhaul/Textures/T_Map_Grass_BaseColor.png`
22. `MapOverhaul/Textures/T_Map_Timber_BaseColor.png`
23. `MapOverhaul/Textures/T_Map_Volcano_BaseColor.png`
24. `Textures/T_Foliage_Detailed.png`
25. `Textures/T_Grass_Stylized.png`
26. `Textures/T_Ground_MacroNoise.png`
27. `Textures/T_Ocean_Stylized.png`
28. `Textures/T_Rock_Detailed.png`
29. `Textures/T_Sand_Stylized.png`
30. `Textures/T_TreeBark_Detailed.png`
31. `Textures/T_Wood_Planks.png`
32. `WorkZones/Textures/T_Work_CropGreen_BC.png`
33. `WorkZones/Textures/T_Work_CutLogEnd_BC.png`
34. `WorkZones/Textures/T_Work_FishNet_BC.png`
35. `WorkZones/Textures/T_Work_HayStraw_BC.png`
36. `WorkZones/Textures/T_Work_TilledSoil_BC.png`

## Onay

- [ ] Kişi 1 · [ ] Kişi 2 · [ ] Kişi 3: listedeki klasörlerde fırça izi görünen doku kalmadı.
