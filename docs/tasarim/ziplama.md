# Zıplama yüksekliği ve haritadaki engeller (F3-09)

Karar (Kişi 3, 2026-12-16): zıplama hızı **470 cm/sn**. Normal yer çekimiyle ayaklar **113 cm** yükselir.
Değer `ACH_Prisoner::JumpVelocity` içinde; Blueprint alt sınıfında değiştirilebilir.

Kural: mahkum **kasa, ranza ve tabure yüksekliğindeki** engellere çıkabilir. **Varil, saman arabası, kota kutusu, çit ve kafes** gibi
engeller aşılamaz. Böylece kaçış yolları (çitler, köprü kafesi) zıplamayla atlatılamaz.

## Haritadaki standart engeller

`Map_Island_Main` içindeki mesh'lerin yükseklikleri, 2026-12-16 ölçümü (sınır kutusu yüksekliği):

| Engel | Adet | Yükseklik | 113 cm zıplamayla |
| :--- | ---: | ---: | :--- |
| `SM_Dorm_StoneCluster` (taş öbeği) | 35 | 87–141 cm (ortanca 105) | çoğuna çıkılır |
| `SM_Cave_CrateStack` (mağara kasaları) | 14 | 89–166 cm | tek katlılara çıkılır |
| `SM_TradeCrate` (ticaret kasası) | 4 | 91 cm | çıkılır (testte denendi) |
| `SM_PrisonBed` (ranza) | 8 | 93 cm | çıkılır |
| `SM_Toilet_Chair` | 8 | 96 cm | çıkılır |
| `SM_Cave_Minecart` | 2 | 98–123 cm | alçak olana çıkılır |
| `SM_XRay_FuseBox` | 1 | 108 cm | sınırda çıkılır |
| `SM_GuardDropoffBox` | 1 | 126 cm | çıkılmaz |
| `SM_BurnBarrel` (varil) | 3 | 127 cm | çıkılmaz (testte denendi) |
| `SM_Farm_HayAndCart` | 1 | 134 cm | çıkılmaz |
| `SM_ScrapPile_A/B` | 7 | 139–190 cm | çıkılmaz |
| `SM_QuotaBin` | 1 | 200 cm | çıkılmaz |
| `SM_BridgeCageSection` (köprü kafesi) | 8 | 327 cm | çıkılmaz |

Çevre çitleri büyük birleşik mesh'lerin parçası; hepsi 2 m'nin üstünde.

## Diğer hareket değerleri

| Ayar | Değer |
| :--- | :--- |
| Havada kontrol (`AirControl`) | 0,35 |
| Coyote time | 0,1 sn (sunucu, gelen hamleler toplu işlendiği için 0,2 sn'ye kadar kabul eder) |
| Çömelme | Sol Ctrl basılı tutulur; kapsül 88 → 55 cm, hız 170 cm/sn |
| Çömelince baş yüksekliği | 126 → 93 cm |

## Ölçüm

- Test: `Tools/Tests/test_f3_09_movement.py` (2 oyunculu PIE). Rapor: `docs/test/f3_09/report.txt`.
- Engel ölçüm betiği `Tools/UE5/measure_map_obstacles.py`, haritayı commandlet ile açıp her static mesh'in yüksekliğini yazar. İhtiyaç olursa tekrar çalıştırılabilir.
