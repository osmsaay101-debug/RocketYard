# Rocket Yard — Sanat, Modelleme ve Animasyon Tasarım Dili (Art & Animation Bible)

Bu doküman, 3 geliştiricinin ürettiği tüm 3D modellerin, dokuların, arayüzlerin ve animasyonların **tek bir elden çıkmış gibi tutarlı** görünmesi için zorunlu referans rehberidir.

**Ana Referansımız:** *Hurda-Pop Roket* konsepti + *Schedule 1 / How to Fish / R.E.P.O* enerjisi.

---

## 1. Ana Sanat Kimliği: "Hurda-Pop / Scrapyard DIY"
Oyunumuz karanlık, fotogerçekçi bir hapishane değil; **el yapımı, derme çatma, renkli ve komedik bir ada kaçış dünyasıdır**.
- **Malzeme Dili:** Ezilmiş yağ varilleri, oluklu sac plakalar, perçinli/kaynaklı demir kuşaklar, yeniden kullanılmış sokak tabelaları (*STOP, DINER* gibi), yıpranmış ahşap kalaslar ve plastik okul/bahçe sandalyeleri.
- **Oranlar (Silhouette):** Keskin gerçekçi ince hatlar yerine **tok, hafif abartılı, kalın kenarlı (beveled) ve hafif asimetrik** formlar kullanılır. Hiçbir duvar veya boru cetvel gibi kusursuz düz görünmemelidir.
- **Yasaklar:** Neon/cyberpunk ışıklar, steril bilimkurgu beyaz metalleri ve kasvetli fotogerçekçi korku tonları kullanılmaz.

---

## 2. Ortak Renk Paleti (HEX Kodları)
Tüm binalar, gemiler, tekneler, kıyafetler ve UI elemanları bu ana paletten beslenir:

| Renk Adı | HEX | Kullanım Alanı |
| :--- | :--- | :--- |
| **Roket Turkuazı** | `#3E9B95` | Ana vurgu rengi, boyalı metal saclar, kapsül detayları |
| **Varil Sarısı** | `#E2B82E` | Yağ varilleri, uyarı çizgileri, UI vurguları, altın/ganimet |
| **Dur Kırmızısı** | `#C83228` | Tehlike, dedektör alarmı, paslı boyalı borular, mahkum/tabela detayları |
| **Oluklu Turuncu** | `#D96B27` | Mahkum tulumları, kamp ateşi, sıcak metal aksamlar |
| **Kobalt Mavi** | `#2D5DA1` | Gardiyan üniformaları, gemi gövdesi, boyalı kanat/kaplama |
| **Paslı Demir** | `#5A463B` | Kaynak dikişleri, cıvatalar, kuşaklar, iskelet demirleri |
| **Kirli Çelik** | `#6F7679` | Egzoz nozulları, antenler, dedektör gövdesi |
| **Yıpranmış Beton** | `#7E7B74` | Zemin platformları, rıhtım temelleri, kaya tabanları |

---

## 3. 3D Modelleme ve Doku Kuralları (Hunyuan3D / Blender / UE5)
1. **El Boyaması Stilize PBR:** Düz tek renk plastik görünüm yasaktır. Kenarlarda hafif boya aşınması (*edge wear*), cıvata/kaynak çevresinde hafif pas akıntısı ve mat-saten yüzey pürüzlülüğü (**Roughness: `0.55 – 0.85`**) kullanın.
2. **Üçgen (Polygon) Bütçeleri (Blender'da Optimize Etmeden UE5'e Atma):**
   - Küçük eşya / alet / ganimet: **`1.000 – 5.000`** üçgen
   - Koğuş evi / gece teknesi / maden kayası: **`8.000 – 15.000`** üçgen
   - Gardiyan gemisi / Roket (Hero Asset): **`15.000 – 30.000`** üçgen
   - Karakter (Mahkum / Gardiyan): **`10.000 – 18.000`** üçgen
3. **Pivot ve Ölçek Standardı:**
   - **Ölçek:** UE5 standardı (`1 metre = 100 Unreal Birimi`, karakter boyu `~180 cm`).
   - **Pivot:** Tüm bina, ağaç, tekne ve eşyaların pivotu **taban merkezinde `(0, 0, 0)`** olmalıdır (havada asılı veya yarı gömülü kalmaması için).
   - **Yön:** İleri yön **`+X`** eksenidir.

---

## 4. Ortak Animasyon Dili: "Tok, Sallantılı ve Komedik"
Roketimiz nasıl hurdadan derme çatma yapılmışsa, animasyonlar da **ağır, tepkili ve komik** hissettirmelidir (*R.E.P.O* ve *Schedule 1* enerjisi):

### A. Karakter Animasyonları (1st Person + 3rd Person)
- **Zamanlama Prensibi:** Her harekette kısa **hazırlık (Anticipation)** + hızlı aksiyon + hafif **taşma/oturma (Overshoot & Settle)**. Robotik lineer hareket yok.
- **Yürüme & Koşma:** Hafif abartılı kol sallanması; arkadaşın uzaktan kimin koştuğunu, kimin ağır mal taşıdığını silüetten anlayabilmeli.
- **Eşya Taşıma (`AttachToComponent`):** Büyük kütük veya roket parçası taşırken kollar öne uzanır, gövde hafif geriye yatar.
- **Vurma / İtme (`Server_MeleeShove`):** Tok bir omuz/el itişi; vurulan oyuncu kısa bir geriye sendeleme (*stagger*) yaşarken cebindeki paralar fırlayarak yere saçılır.
- **Kazma / Balta / Olta:** Vuruş anında `1–2 kare` kısa duraksama (*hit-stop*) + kamera hafif sarsıntısı ile ağırlık hissi verilir.

### B. Nesne, Tekne ve Çevre Animasyonları
- **Sarsıntılı Hurda Fiziği:** Roket parçaları takılırken steril şekilde kayıp yerine oturmaz; yaylı bir `EaseOutBack` hareketiyle **"çat!"** diye oturup hafifçe titrer.
- **Gece Tekneleri:** Kıyıda dalgayla yavaşça salınır (*bobbing + roll*); kaptan el kol hareketleriyle pazarlık tepkisi verir (sabır taşınca başını sallar).
- **Dedektör Kapısı:** Kaçak mal yakaladığında kırmızı ışık yanıp söner ve kapı hafifçe zangırdar.
- **Roket Kalkışı:** Önce bütün hurda plakalar titrer, egzozlardan yoğun duman/kıvılcım çıkar, 1 saniyelik sarsıntıdan sonra gökyüzüne fırlar.

---

## 5. Tüm Ekip İçin Tek Tık Google Flow / Hunyuan3D Stil Eki
Google Flow'da görsel üretirken her promptun sonuna **birebir bu stil bloğunu** ekleyin (böylece 3 kişinin ürettiği her model Roketimizle aynı dünyadan çıkar):

```text
Hand-painted stylized indie 3D game asset matching a quirky scrapyard DIY aesthetic (like Schedule 1 and How to Fish), constructed from weathered painted metal, dented oil drums, corrugated sheets, riveted iron straps, and worn timber planks, vibrant muted palette (teal, mustard yellow, faded red, rusty brown, slate steel), subtle edge wear and rust streaks, chunky beveled silhouettes, clean 3/4 view isolated on pure solid #FFFFFF white background, soft even studio lighting, NO ground plane, NO cast shadows, NO text.
```

---

## 6. PR (Birleştirme) Öncesi Ekip Kontrol Listesi
- [ ] Modelin renkleri **Bölüm 2** paletiyle uyumlu mu? (Neon/siyah-gri yok)
- [ ] Üçgen sayısı bütçe içinde mi ve pivot taban merkezinde `(0,0,0)` mi?
- [ ] Animasyonda aşırı yavaş/robotik geçiş yerine kısa hazırlık + tok oturuş var mı?
- [ ] `.uasset` dosyaları `Content/Art/` altında doğru klasöre kondu mu?
