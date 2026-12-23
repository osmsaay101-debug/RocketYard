# Zargana (G-63)

**Durum:** Konsept onaylandı (2026-12-23). Oyunda: ikinci mahkûm görünümü (`Prisoner_2`), Koca'nın yanında.

**Adlar (2026-12-23, kullanıcı):**
- **Zargana:** çizgili kasketli eski mahkûm modeli (`SK_Prisoner_V3_Clean`).
- **X:** Koca'nın tasarım çizgisi. Aşağıda tarif edildi.

![](../img/g63/zargana_yan_yana.jpg)

## X çizgisi
Koca'nın modelinden çıkarıldı; yeni karakterlerde ölçü budur.

| Konu | X'te nasıl |
| :--- | :--- |
| Oran | Büyük ve ifadeli kafa, belirgin silüet, iri ve düzgün yontulmuş eller |
| Yüz | Abartılı ama yontulmuş: göz torbası, kırışık, yara izi, damar, kirli sakal |
| Saç ve sakal | Tek tek tutamlar, düz kabuk değil |
| Kumaş | Solmuş ve kirli turuncu, görünen dikiş, sıkışan yerde kırışık, yama |
| Malzeme | Kumaş, deri, metal ve ten bir bakışta ayrılıyor |
| Asimetri | Sağ ve sol aynı değil: yama, dövme, sargı, kıvrım |
| Hikâye | Üstündeki eşyalar kim olduğunu anlatıyor (Koca: kilitli zincir, kaşık, anahtarlar) |

Gerçekçilik hedef değil; hedef oyunun kendi stilinde detay.

## Zargana: aynı adam, yeni kalite
**İlk konsept reddedildi (2026-12-23):** gövdeyi inceltmiş, yüzü ve burnu uzatmış, balıkçı eşyaları eklemiştim. Kullanıcı: "çok orantısız, eskisine hiç benzemiyor, eskisinin yeni bir versiyonunu istiyorum."

**Kural:** Oran, yüz ve kıyafet eski modelden ölçülür; X yalnızca detay ve malzeme katar. Yeni eşya ya da hikâye eklenmez.

![](../img/g63/zargana_eski_yeni.jpg)

| Aynı kalan | Yenilenen |
| :--- | :--- |
| Boy, gövde, kafa ve bacak ölçüleri | Dikişli, solmuş, kirli kumaş ve kırışıklar |
| Yana eğik çizgili kasket, iki çıtçıt | Kumaş dokusu, dikişler, tepede halka çizgiler |
| Top burun, düz çatık kaş, yarı kapalı göz, asık ağız | Gözenek, göz torbası, yüz kırışıkları, kirli sakal |
| Saç çizgisi ve favoriler | Tel tel yontulmuş saç ve kaş |
| Yarım açık fermuar, çizgili fanila, cep, boş kart, kemer | Metal fermuar ve toka, deri kemer, dikişli cep |
| Diz yamaları, kıvrık kol ve paça, koyu botlar | Dikişli yama, bağcık, çamurlu taban |

**Bilerek farklı olan:** kollar ve eller Koca ile aynı (kol açıklığı eskisinden yaklaşık 5 cm fazla), böylece aletler ve hareketler ortak kalır.

![](../img/g63/zargana_konsept.jpg)

## Oyunda
![](../img/g63/zargana_oyunda.jpg)

![](../img/g63/zargana_hareketler.jpg)

- Sunucu her yeni oyuncuya en az giyilen görünümü verir; kayıtlı oyuncular eski görünümünde kalır.
- Kendi birinci şahıs kolları var (`SK_Zargana_FPArms`): dövmesiz, kısa turuncu kollu. Hangi görünümün hangi kolları kullandığı tablodadır (`FirstPersonArms`); boş kalırsa Koca'nınki kullanılır.
- Kafa lambası kasketi sarsın diye %11 büyük takılır (`HeadlampScale`, `HeadlampShift`).

## Teknik
- Dış hattın eski modelle örtüşmesi: önden %91, yandan %96. Ölçen betik: `Tools/Blender/compare_zargana_g63.py`.
- Yaklaşık 54.000 üçgen (Koca 54.241), dört uzaklık seviyesi, 4096 doku; iskelet, hareketler ve alet tutuşu Koca ile ortak.
- Çizim süresi: 8 Zargana, 8 Koca'dan pahalı değil (yakında 0,47 ms, Koca 0,52–0,54 ms).
- Bakıldı: 47 hareket Blender'da, 15 hareket ve üç alet motorda. Oyun içinde denenmedi.
- Betikler: `Tools/Blender/build_zargana_g63.py` (model ve kollar), `Tools/Blender/view_zargana_g63.py` (Blender resimleri), `Tools/UE5/import_characters_g50.py` (aktarma), `Tools/UE5/view_zargana_g63.py` (motor resimleri).
