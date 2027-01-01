# Rocket Yard — Yapılacaklar Listesi

> **Aktif faz: G — Sürekli güncellemeler**
> Oyun henüz çıkmayacak; mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Kurallar: [AGENTS.md](../AGENTS.md).

Liste 2026-12-27'de sıfırlandı. Eski maddelerin tamamı [sıfırlamadan önceki sürümde](https://github.com/osmsaay101-debug/RocketYard/blob/bf30c172ed4a336bbf5a8eeec47cdec4f368025b/docs/YAPILACAKLAR.md) duruyor. Kodda ve commit'lerde eski numaralar geçtiği için numaralar baştan başlamaz: bu listenin ilk maddesi **G-194**, ilk acil düzeltmesi **G-H4**.

## Nasıl kullanılır (insanlar ve yapay zeka için)

| İşaret | Anlamı |
| :--- | :--- |
| `- [ ] **F1-03** …` | Açık, kimse almadı |
| `- [ ] **F1-03** … — 🚧 Kişi 1 · 2026-12-16 · feat/k1-f1-03-…` | Üzerinde çalışılıyor; başkası almaz |
| `- [x] **F1-03** … — ✅ 2026-12-17 · Kişi 1 · a1b2c3d · PR #47` | Bitti: main'e merge edildi, "Bitti sayılır" kriterlerinin hepsi doğrulandı |
| `  - ⚠️ Kısmen: …` | Maddenin altında: ne kaldığı |

- **Aktif faz:** maddelerinin hepsi `[x]` olmayan ilk faz. Sadece onun maddelerine başlanır. Başlığında ⏸ **ERTELENDİ** yazan faz atlanır; şu an aktif olan "G — Sürekli güncellemeler".
- **Faz bitişi:** tüm maddeler ve "Faz çıkış testi" `[x]` olunca, faz başlığına `✅ TAMAMLANDI (tarih)` yazılır. En üstteki "Aktif faz" satırı da bir sonraki faza çevrilir.
- **Acil düzeltme:** derlemeyi bozan ya da oyunu çökerten hata, aktif fazın "Acil düzeltmeler" bölümüne `Fn-Hm` diye eklenip hemen yapılır.
- **Roller:**
  - **Kişi 1:** Sistem, Multiplayer, C++.
  - **Kişi 2:** Gameplay, mini oyunlar, UI.
  - **Kişi 3:** Dünya, 3D, sanat, animasyon.
  - Her fazda üç rol için de iş var. Kendi işin bittiyse aynı fazda başka maddeye yardım et ya da PR'ları test et.
- **Boyut:**
  - **S:** birkaç saat.
  - **M:** 1–2 gün.
  - **L:** 3 gün ve üzeri.

---

## G — Sürekli güncellemeler

Oyun henüz çıkmayacak. Bu sürede mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Bu bölümün sonu yok: çıkış testi beklenmez, bölüm kapanmaz.

### Maddeler

G-194…G-213, 2026-12-27'de verilen "Oynanış, UI, Ekonomi & Hata Düzeltme Master Planı"ndan çıkarıldı. "Sorun" satırları o günkü kodla karşılaştırılarak yazıldı. **⚠️ Karar** yazan yerde plan, bugünkü oyunla ya da daha önceki bir istekle çelişiyor; o maddeye başlamadan önce netleşmeli.

Hepsi için geçerli: eşya, para, kota, arama ve masa oyunu sonuçlarını sunucu hesaplar; gizli zula yalnız sahibine gider (`COND_OwnerOnly`). Değişen `DT_*.csv` dosyasının `.uasset`'i de yenilenir.

#### Gardiyan göstergesi

- [ ] **G-194** Sol alttaki gardiyan göstergesi hapishane damgası (stencil) görünümünde olsun — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-194-goz-masa-kantin-agac
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `UI/WBP_GuardEye.*`, `Player/COMP_PrisonerWatch.*`, `UI/WBP_MainHUD_Status.cpp`, `UI/WBP_MainHUD_Pause.cpp`
  - **Sorun:** Göz beş fotoğraf katmanından oluşuyor, rastgele sağa sola bakıyor, kırpıyor, "AFERİN" yazıyor. Duyma için ayrı yazı yok.
  - **Yapılacak:**
    1. Göz için üç temiz resim: kapalı krem, yarı açık amber, tam açık kırmızı ve kesikli kırmızı halka. Kulak için aynı tarzda 1, 2 ve 3 ses dalgası.
    2. Yazı gözün altında düz ve ortalı olsun. "AFERİN" kalksın.
    3. Göz (görme) ve kulak (duyma) ayrı çalışsın: uzakta yazı yok; saklı ve sessiz `SAKLISIN`; görmüyor ama duyuyor (`Noise >= 0.04`) göz kapalı + kulak + `DUYUYOR`; yakın ve sessiz `YAKINDA`; yakın ve sesli kulak + yüksek seste `DUYUYOR`, değilse `YAKINDA`; görüyor `GÖRÜYOR`, sesliyse yanında üç dalgalı kırmızı kulak.
    4. Rastgele bakış, titreme ve sert göz kırpma kalksın. Geçişler yumuşak (`FInterpTo`, 6); yalnız `GÖRÜYOR` halkası yavaşça büyüyüp küçülsün (0.95–1.05, 2.5 Hz).
    5. Ekranda sayı ya da bar olarak şüphe göstergesi kalmasın. Oyun içi ekranda bar bulunamadı; yalnız duraklatma menüsünde yüzde var.
  - **⚠️ Karar:** Referans resim (`prison_crate_stencil_hud_sheet_v2_…jpg`) planı yazanın bilgisayarında, depoda yok. Önce `docs/refs/guard_eye_1a3_stencil_ref.jpg` olarak eklenmeli. Göz 2026-12-26'da yeniden çizildi (eski G-191); bu madde onun yerine geçer.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] Yedi durumun resmi referansla yan yana kondu ve tutuyor.
    - [x] Aynı durumda beklerken gösterge kıpırdamıyor (`GÖRÜYOR` halkası dışında).
  - ⚠️ Kısmen: PR #221. Referans resim Osman'ın bilgisayarında ve depoda yok; çizim plandaki tarife göre yapıldı, referansla karşılaştırılamadı. Sekiz durumun motor resmine bakıldı, düzgün. Oyunda hareket hâlinde denenmedi.

#### Balıkçılık

- [ ] **G-195** Tutulan balıktan bir tane gelsin, kesilen balıktan yağ gelmesin — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-195-kisa-duzeltmeler
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/CaughtSeaActor.cpp`, `WorkStations/FishSurgery.cpp`
  - **Sorun:** Yanında balık tutan biri varken ikinci tokattan sonra fazladan bir balık veriliyor. Bu, birlikte çalışma ödülü olarak konmuştu ama kopya gibi görünüyor. Balık kesilince iç yağı da veriliyor.
  - **Yapılacak:** Fazladan balığı, "+2 tuttun" yazısını ve istatistiğe iki yazılmasını kaldır. `GiveTallow()` çağrısını ve el doluyken yere düşen yağı kaldır.
  - **⚠️ Karar:** Maden iskeletinin kodu her hücre için 1 iç yağı istiyor (`DT_MineCosts`, `VoxelMineGrid`). O iskelet haritada hâlâ kullanılıyorsa ya yağ için yeni bir kaynak gerekir ya da maliyetten yağ çıkar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] İki kişi yan yana balık tutunca herkese bir balık geliyor.
    - [ ] Kesimden sonra elde, çantada ve yerde yağ yok.
  - ⚠️ Kısmen: kod bitti (PR #218), iki kişiyle balık tutma ve kesim oyunda denenmedi. Maden iskeleti hiçbir haritada olmadığı için yağa yeni kaynak konmadı.

- [x] **G-196** Ortalamadan ağır balıktan kesin mücevher çıksın — ✅ 2026-12-27 · Kişi 3 · 7b60a534 · PR #218
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Content/Data/DT_FishGems.*`, `WorkStations/SeaCatch.cpp` (`GemChance`, `RollGems`)
  - **Sorun:** Ortalamanın biraz üstündeki balıkta mücevher şansı %15'ten başlıyor, en çok %95. Çıkanların çoğu gümüş (pay 60).
  - **Yapılacak:** Ağırlık türünün ortalamasını geçince en az bir mücevher kesin çıksın. Gümüşü tablodan çıkar. Paylar: inci 35, altın 30, yakut 20, zümrüt 10, elmas 5.
  - **⚠️ Karar:** Tablodaki altın diş (pay 10,7) planda yok; yalnız beş mücevher istendiği için o da çıkar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Testte ortalamanın üstündeki 1000 balığın hepsinden mücevher çıkıyor, paylar tabloya uyuyor.

- [ ] **G-197** Balık karaya gelince çekişme bitsin, tokatlarken balık bükülmesin — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-197-balikcilik
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `WorkStations/FishFight.*`, `WorkStations/CaughtSeaActor.*`, `Player/COMP_PrisonerTools.cpp`, `FishFightTest.cpp`
  - **Sorun:** Balık kıyıya geldikten sonra çekişme, oyuncu oltayı kaldırana ya da tuşu basılı tutana kadar sürüyor; bu sırada "yukarı bak", "sola yatır" yazıları kalabiliyor. Elde tokatlanan balık garip açılara dönüyor.
  - **Yapılacak:** Balık iskeleye ya da karaya ulaştığı anda çekişme bitsin, yönlendirme yazıları kapansın. Tokatta balık avuç içindeki sabit bir noktadan tutulsun, kısa ve temiz sarsılsın.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.FishFight` testi geçiyor.
    - [ ] Karadaki balıkta çekişme yazısı görünmüyor (iskele ve kıyı ayrı ayrı).
    - [x] Tokat resimlerinde balık elde düzgün duruyor (küçük ve büyük balık).
  - ⚠️ Kısmen: kod ve resimler tamam (PR #220); iskelede ve kıyıda yazının kapandığı oyunda henüz denenmedi.

- [ ] **G-198** Orkinos sırta iple asılsın, kotada 4 balık sayılsın — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-197-balikcilik
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Player/CH_Prisoner.*`, `WorkStations/CaughtSeaActor.*`, `WorkStations/FishScale.*`, `WorkStations/QuotaDropoffActor.*`, `Content/Data/DT_SeaCatch.*`
  - **Sorun:** Orkinos sepete zaten sığmıyor ama elde taşınıyor. Kotada 3 balık sayılıyor.
  - **Yapılacak:** Bayıltılan orkinos iple sırta asılsın, eli meşgul etmesin; diğer oyuncular ve gölge de görsün. Tartıda ve kotada 4 sayılsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] İki oyuncuda da orkinos sırtta görünüyor, eller boş kalıyor.
    - [ ] Teslim edince kota 4 artıyor.
    - [ ] Bayılma, tuk tuk, yüzme ve oyundan çıkma sırasında orkinos kaybolmuyor ya da çoğalmıyor.
  - ⚠️ Kısmen: orkinos sırtta asılıyor, tabloda 4 sayılıyor, resimlerde düzgün (PR #220); iki oyuncuyla, teslimde, bayılmada, tuk tukta, yüzerken ve oyundan çıkarken denenmedi.

- [ ] **G-199** Balıkçı kulübesinin yanına yem öğütücü — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-197-balikcilik
  - **Sahip rolü:** Kişi 3 (model ve yer), Kişi 2 (kod) · **Boyut:** M · **Dosyalar:** `WorkStations/BaitGrinder.*` (yeni), `Map_Island_Main.umap`
  - **Sorun:** Mundar balık kotaya geçmiyor, hiçbir işe yaramıyor ve yerde birikiyor.
  - **Yapılacak:** Etkileşimli bir öğütücü. Mundar balık `[E]` ile atılınca kısa ses ve efekt oynasın, oyuncu $3–$8 alsın. Yem verilmez. Tutar tablodan okunur, sunucu verir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] Mundar balık kabul ediliyor, sağlam balık edilmiyor; para bir kez veriliyor.
    - [ ] Misafir de makineyi çalışırken görüyor ve duyuyor.
  - ⚠️ Kısmen: öğütücü kulübenin yanında, resimlerde balığı öğütüyor (PR #220); parayı bir kez verdiği ve misafirin gördüğü oyunda denenmedi.

- [x] **G-200** İskeledeki ipler kalksın — ✅ 2026-12-27 · Kişi 3 · ff6d3a9d · PR #220
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Map_Island_Main.umap`, iskele modelleri, `Tools/UE5/dorm_pier_layout_g28.json`
  - **Yapılacak:** Ana adanın iskelesindeki ipleri kaldır: ayrı nesneyse haritadan sil, modelin parçasıysa modelden temizleyip yeniden içe aktar.
  - **⚠️ Karar:** Plan hangi iskele olduğunu yazmıyor; balıkçı iskelesi varsayıldı. Koğuş adasının iskelesinde de ip var (`SM_Dorm_Pier_RopeCoil`).
  - **Bitti sayılır:**
    - [x] Önce ve sonra resminde ip kalmadı, iskelede boşluk ya da görünmez engel yok.

#### Ekonomi

Hedef: 4 kişiyle yaklaşık 3 saatlik dengeli bir oyun. Sıra: G-201, G-202, G-203, G-204.

- [x] **G-201** Mal fiyatları dört kademeye insin — ✅ 2026-12-27 · Kişi 3 · 021a1f97 · PR #219
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Content/Data/DT_TradeGoods.*`, `DT_Economy.*`, `DT_WorkDrops.*`, `Core/RYEconomy.*`, `EconomyTest.cpp`
  - **Sorun:** En ucuz ot 25, zümrüt 650; alıcı zümrüte 1300 veriyor.
  - **Yapılacak:**
    1. Yasal gelir: günlük kota ödülü $40–$65, küçük ek gelirler. (Bugün 40 ve 60, zaten aralıkta.)
    2. Düşük risk (ot, altın, inci): $45–$95.
    3. Orta risk (yakut, Mor Sis, Altın Reçine): $110–$180.
    4. Nadir (zümrüt, elmas): $240–$380.
  - **⚠️ Karar:** Volkan elması (350), altın saat, altın kolye, kaçak rom, altın diş ve gümüş planda yok; en yakın kademeye konmalı.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Economy` testleri geçiyor.
    - [x] Hiçbir malın fiyatı kademesinin dışında değil; `DT_WorkDrops` ile `DT_TradeGoods` birbirini tutuyor.
  - **Karar:** Gümüş, altın diş, rom ve altın saat düşük; altın kolye orta; volkan elması nadir kademede. Sahte elmas şaka olduğu için kademesiz (2 $). `DT_CaveLuck` da yeni fiyatlara çekildi.

- [x] **G-202** Gece alıcıları en çok 1,5 kat ödesin — ✅ 2026-12-27 · Kişi 3 · 021a1f97 · PR #219
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `Content/Data/DT_TradeGoods.*` (`BuyerPrices`), `DT_Haggle.*`, `Core/RYTrade.*`, `AI_And_Events/COMP_Trader.cpp`
  - **Sorun:** En iyi alıcı malın değerinin yaklaşık 2 katını, ikincisi 1,4 katını veriyor. Pazarlıkla bunun da üstü istenebiliyor.
  - **Yapılacak:** Alıcı fiyatı değerin 1,25–1,50 katı olsun. Pazarlıkla varılan fiyat 1,70 katı geçmesin.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Economy.Haggling` testi geçiyor.
    - [x] Testte hiçbir alıcı 1,70 katın üstüne çıkmıyor.
  - **Not:** 1,70 sınırı malın düz değerine göre; en iyi alıcıda pazarlık payı bu yüzden en çok yaklaşık %13. `DT_Haggle.MostTimesValue` ile ayarlanır.

- [x] **G-203** Alet yükseltmeleri üç seviye: $150, $350, $650 — ✅ 2026-12-27 · Kişi 3 · 021a1f97 · PR #219
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Content/Data/DT_ToolUpgrades.*`, `DT_QuotaDayScaling.*`, `Player/COMP_PrisonerTools.*`
  - **Sorun:** Bugün ilk seviyenin üstünde dört yükseltme var: 100, 250, 500, 900.
  - **Yapılacak:** Kazma, balta, olta ve sepet için üç yükseltme. Her biri hızda ya da kapasitede hissedilir bir sıçrama versin ve artan kotaya yetişsin.
  - **⚠️ Karar:** En üst seviyenin gücü bugünkü 5. seviyeye mi, 4. seviyeye mi denk gelecek? Eski kayıtlardaki 5. seviye alet de yeni sınıra çekilmeli.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.ToolBench`, `RocketYard.QuotaDays` testleri geçiyor.
    - [x] Eski kayıt açılınca alet seviyesi bozulmuyor.
  - **Karar:** En üst (4.) seviye bugünkü 5. seviye kadar güçlü; eski kayıttaki 5. seviye 4 olur. Fener de üç yükseltmeye indi. Oyunda gözle denenmedi.

- [x] **G-204** Kota ve roket fiyatları yeni oyuncu sayısı formülüyle büyüsün — ✅ 2026-12-27 · Kişi 3 · 021a1f97 · PR #219
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Core/RYEconomy.*`, `Core/RocketYardScaling.cpp`, `Content/Data/DT_Economy.*`, `DT_DailyQuotas.*`, `DT_RocketParts.*`, `EconomyTest.cpp`
  - **Sorun:** Bugün elle yazılmış sayılar kullanılıyor: 1 kişi 0,4 · 2 kişi 0,65 · 4 kişi 1,0 · 8 kişi 1,65.
  - **Yapılacak:** `1 + 0,65 × (oyuncu − 1)`: 1 kişi 1,0 · 2 kişi 1,65 · 4 kişi 2,95 · 8 kişi 5,55.
  - **⚠️ Karar:** Bugünkü kota ve roket fiyatları 4 kişiye göre yazılı. Formül olduğu gibi konursa 4 kişinin kotası ve roketi neredeyse 3 katına çıkar. Bu yüzden tablodaki sayılar da tek kişilik değere indirilmeli.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Economy.Team` testi geçiyor.
    - [x] 1, 2, 4 ve 8 kişi için kota ve toplam roket maliyeti tablo olarak PR'a yazıldı.
  - **Karar:** Kota (20/10/16/7) ve roket (toplam 3.185) tek kişilik değere indirildi; 4 kişi eskisiyle aynı kaldı. Tablo `docs/tasarim/ekonomi_g172.md` bölüm 7.

#### X-Ray araması

- [x] **G-205** X-Ray'e yakalanınca kaçağı saklama mini oyunu (kurallar ve sunucu) — ✅ 2026-12-27 · Kişi 3 · 24fb8046 · PR #222
  - **Sahip rolü:** Kişi 1 · **Boyut:** L · **Dosyalar:** `AI_And_Events/BridgeDetectorGate.*`, `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/XRayFuseBox.*`, yeni `XRaySearchMinigame.*` ve testi
  - **Sorun:** Sigorta açıkken kaçakla geçen oyuncunun eşyasına anında el konuyor, yapabileceği bir şey yok.
  - **Yapılacak:**
    1. Kaçakla geçince alarm çalsın, geçiş kilitlensin, gardiyan gelip el dedektörüyle göğüsten bele, bacağa tarasın.
    2. Oyuncu ceplerindeki kaçakları görsün. Dedektör o bölgeye girdiği dar anda `Sol Tık` ya da `E` basılı tutarak eşyayı saklasın.
    3. 1 kaçakta tek geçiş ve kurtulmak mümkün; 3 ve üstünde tarama hızlı, pencere dar.
    4. Başarılıysa eşya kalsın, yol açılsın. Başarısızsa el konsun ve bugünkü ceza uygulansın. Zamanı ve sonucu sunucu hesaplasın.
  - **Not:** Plan `CheckpointWall` dosyalarını gösteriyor ama el koyma `BridgeDetectorGate.cpp` içinde. X-Ray korumalı çanta ve sigorta kapalıyken yapılan elle arama (`SearchAtGate`) bugünkü gibi kalır.
  - **⚠️ Karar:** Kapıda gardiyan yoksa ne olacağı planda yok. Öneri: bugünkü gibi anında el koyma.
  - **Bitti sayılır:**
    - [x] Derleme, `RocketYard.Checkpoint` ve yeni arama testi geçiyor.
    - [x] İki oyunculu testte başarı ve başarısızlık misafirde de doğru işliyor.
    - [x] Arama sırasında bağlantı kopması, bayılma ya da gardiyanın engellenmesi kapıyı kilitli bırakmıyor.
  - **Karar:** Kapının 15 m yakınında boşta gardiyan yoksa, geceyse ya da oyuncu araçtaysa bugünkü gibi anında el konur. `Esc`, uzaklaşma, bayılma, oyundan çıkma ve gardiyanın devre dışı kalması yakalanmak sayılır.
  - **Kurallar:** 1 parça tek cepte, 2 parça iki cepte, 3 ve üstü üç cepte; 3'ten sonra tarama hızlanır, pencere 0,55 sn'den 0,36 sn'ye iner, dedektör aldatmaca yapar. Erken basış bir kez affedilir. Ayarlar `DT_GuardRules` (`XRay…`).
  - **Denenen:** `RocketYard.XRaySearch` (1.800 oyunluk kural denemesi ve sekiz ayrı yarıda kesilme), `Tools/Tests/test_g205_xray_search.py` iki oyuncuyla 20/20. Gerçek ağ kopması iki makineyle denenmedi; oyuncunun kontrolü kaybolarak denendi.

- [x] **G-206** X-Ray aramasının animasyonları ve sesleri — ✅ 2026-12-27 · Kişi 3 · 24fb8046 · PR #222
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** gardiyan animasyonları, `Player/RYFirstPersonHands.*`, el dedektörü modeli, sesler · **Önce:** G-205
  - **Yapılacak:**
    1. Gardiyan: üç aşamalı tarama, yaklaşma, el koyma ve "geç" işareti; elinde 3D dedektör.
    2. Oyuncu: sol el kadraja girip eşyayı kaydırsın, kamera hafif eğilsin, kumaş hışırtısı duyulsun.
    3. Dedektör yaklaştıkça hızlanan bip; yakalanınca uzun bip. Başarılıysa gardiyan "Temiz, yürü git koğuşa" desin.
  - **Bitti sayılır:**
    - [x] Resimlerde dedektör elde düzgün duruyor, gövdeye girmiyor.
    - [x] Diğer oyuncular da aramayı görüyor.
  - **Not:** "Temiz, yürü git koğuşa" ekranda yazı olarak çıkar, seslendirme yok; ana adaya doğru gidene yalnızca "Temiz, yürü git" der. Sesler üretildi ama kulakla dinlenmedi. Resimler `test_g205_xray_search.py` ile çekilir.

#### Okey ve pişti masası

Çay, oralet, küllük ve sigara (eski G-182) masada kalır, elin altında ve tıklanabilir olur. Bu, üç madde için de geçerli.

- [x] **G-207** Masada doğal oturma açısı ve tek tuşla tepeden bakış — ✅ 2026-12-27 · Kişi 3 · b032a422 · PR #221
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/SeatedGameTable.*`, `Activities/OkeyTable.cpp`, `Activities/PistiTable.cpp`, `OkeyOpenedTest.cpp`, `PistiTest.cpp`
  - **Sorun:** Oyuncu masaya 46° aşağı bakarak oturuyor.
  - **Yapılacak:** Otururken 32–38°; ıstaka ekranın alt üçte birinde, karşıdakiler, çay ve küllük görünür. Tuş basılıyken 0,2 saniyede yaklaşık 70° tepeden bakış; bırakınca geri dönüş.
  - **⚠️ Karar:** Planın önerdiği iki tuş da dolu. `Sağ Tık` basılıyken bakışı çeviriyor (kullanıcı istemişti), okeyde ayrıca taş diziyor. `Tab` puan kartını açıyor; o kart G-209 ile kalkıyor. Öneri: `Tab` tepeden bakış olsun, `Sağ Tık` bugünkü gibi kalsın.
  - **Bitti sayılır:**
    - [x] Derleme, `RocketYard.Okey` ve `RocketYard.Pisti` testleri geçiyor.
    - [x] Dört sandalyeden alınan resimde ıstaka, karşıdakiler ve çay kadrajda.
    - [x] Tepeden bakışta ortadaki perler ve dört köşedeki taşlar okunuyor.
  - Not: Karar: tepeden bakış `Tab`, sağ tık eskisi gibi. Karşıdakilerin kadraja girdiğini test ölçüyor. Oyunda elle denenmedi.

- [x] **G-208** Atılan taşlar ve açılan perler üst üste binmesin, herkes okusun — ✅ 2026-12-27 · Kişi 3 · b032a422 · PR #221
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/OkeyTable.*`, `OkeyTableTest.cpp`, `OkeyOpenedTest.cpp`
  - **Yapılacak:**
    1. Her oyuncunun sağ köşesinde düz ve iri atık taş alanı; son atılan en üstte, dört sandalyeden okunur.
    2. Ortada ayrı bir per alanı: satır satır, 10° eğimli; çay, küllük ve atık alanlarıyla çakışmaz.
    3. Fare perin üstüne gelince per hafifçe kalksın, "Mavi 7-8-9" gibi yazsın.
  - **Bitti sayılır:**
    - [x] Derleme ve okey testleri geçiyor.
    - [x] En kalabalık açılışta hiçbir taş başka bir taşa, çaya ya da küllüğe değmiyor.
  - Not: `RocketYard.Okey.Opened` 84 açık taş ve dört dolu atık yığınıyla çakışma arıyor. Oyunda elle denenmedi.

- [x] **G-209** Taş ve kartlar kolay okunsun, ekran sadeleşsin — ✅ 2026-12-27 · Kişi 3 · b032a422 · PR #221
  - **Sahip rolü:** Kişi 2 (ekran), Kişi 3 (malzeme) · **Boyut:** M · **Dosyalar:** `Activities/OkeyTable.*`, `Activities/PistiTable.*`, `Activities/SeatedGameTable.*`, taş ve kart malzemeleri, `Animation/SeatGrips.cpp`
  - **Yapılacak:**
    1. Taşları %20–25 büyüt, ıstakada 15–20° geriye yatır, parlamayı bitir (pürüzlülük en az 0,65), sayıları koyu ve net yap.
    2. Farenin üstündeki taş ya da kart 1,5 cm kalkıp öne eğilsin.
    3. Sağdaki büyük bilgi kartı kalksın. Istakanın üstünde ince bir durum satırı ile `Renk Diz` ve `Seri Diz` düğmeleri kalsın; kurallar yalnız `H` ile açılsın.
  - **⚠️ Karar:** Bugün seri ve çift diziliş var, renk dizilişi yok. `Renk Diz` eklenince `Çift Diz` kalsın mı?
  - **Bitti sayılır:**
    - [x] Derleme, okey ve pişti testleri geçiyor.
    - [x] Gece ışığında alınan resimde ıstakadaki bütün sayılar okunuyor.
    - [x] Büyüyen taşlar ıstakaya sığıyor (21 taşlı oyun dâhil).
  - Not: Karar: `Çift Diz` de kaldı. Istakada sırada 15 yerine 14 yer var (toplam 28), büyüyen ıstaka çayla küllüğün arasına ancak böyle sığıyor. Oyunda elle denenmedi.

#### Kantin

- [x] **G-210** Kantinde işaret parmağı bakılan ürünü göstersin — ✅ 2026-12-27 · Kişi 3 · b032a422 · PR #221
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Activities/DormCanteen.*`, `Player/RYFirstPersonHands.*`, `CanteenTest.cpp`
  - **Sorun:** Ürüne bakarken el görünmüyor; yalnız satın alırken uzanıp alıyor.
  - **Yapılacak:** Tezgâhta ürüne bakınca sağ el kalksın, işaret parmağı ürünü yumuşakça izlesin. Ürün vurgulansın, adı ve fiyatı yazsın. `Sol Tık` ya da `E` gösterilen ürünü alsın.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Canteen` testi geçiyor.
    - [x] Resimlerde parmak raftaki en uçtaki ürünleri de doğru gösteriyor.
    - [x] Elde içecek ya da sigara varken eller iç içe geçmiyor.
  - Not: PR #221. Elde içecek, sigara, alet ya da taşınan eşya varken parmak kalkmıyor. `RocketYard.Canteen` geçti, 13 ürünün resmi çekildi. Oyunda elle denenmedi.

#### Odunculuk

- [ ] **G-211** Ağaçtan yalnız odun çıksın — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-195-kisa-duzeltmeler
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/ChoppableTree.cpp` (`Fell`), `WorkStations/TreeDebris.*`, `Content/Data/DT_Economy.*` (`WatchChance`), `DT_WorkDrops.*` (`WoodGoldWatch`)
  - **Sorun:** Devrilen ağaçtan %6 olasılıkla kaçak altın saat çıkıyor.
  - **Yapılacak:** Ağaçtan değerli eşya ve kaçak çıkmasını kaldır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] Testte kesilen 200 ağaçtan yalnız odun çıkıyor.
  - ⚠️ Kısmen: kod bitti (PR #218), ağaç kesme oyunda denenmedi.

- [ ] **G-212** Ağaç vurulan yöne devrilsin, altında kalan yere düşsün — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-194-goz-masa-kantin-agac
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `WorkStations/ChoppableTree.*`, `Player/CH_Prisoner.*`
  - **Sorun:** Ağaç zaten son vuruşun yönüne devriliyor, altındakini de ileri fırlatıp "AĞAÇ ÜSTÜNE DÜŞTÜ!" yazıyor. Eksikler: yalnız son vuruşa bakıyor, fırlatma gövdenin gerçek yerine değil sabit bir dikdörtgene göre, oyuncu yere düşmüyor.
  - **Yapılacak:**
    1. Yön bütün vuruşların ağırlıklı ortalamasından çıksın, son vuruş daha çok saysın.
    2. Sunucu devrilen gövdeyi gerçek yeriyle taratsın; çarptığı oyuncuyu yana fırlatsın.
    3. Oyuncu 1,5–2 saniye yerde sersemlesin, sonra kalksın. Can ya da hasar yok.
    4. Kesen kişi yalnız gerçekten gövdenin yolundaysa etkilensin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [ ] İki oyunculu testte gövdenin altındaki düşüyor, yanındaki ve arkasındaki düşmüyor; misafir de aynısını görüyor.
    - [ ] Düşen oyuncu duvarın, suyun ya da başka bir ağacın içinde kalmıyor.
  - ⚠️ Kısmen: PR #221. `RocketYard.TreeFall` geçti (yön, kimin altında kaldığı, duvar dibinde düşen oyuncu); iki oyunculu deneme yapılmadı. Son vuruş 3 vuruş fazla sayıyor, yerde yaklaşık 1,8 sn; sayılar `ChoppableTree.h` içinde.

#### Kapanış

- [x] **G-213** Planın toplu denemesi ve raporu — ✅ 2026-12-27 · Kişi 3 · e772c8a4 · PR #223
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Önce:** G-194…G-212
  - **Yapılacak:** Tam derleme. Şu testler: `RocketYard.Economy`, `Checkpoint`, `Okey`, `Pisti`, `Canteen`, `FishFight`, `IslandSea`. Değişen her sistem için kısa Türkçe özet ve editörde gözle bakılacak yerlerin listesi.
  - **Bitti sayılır:**
    - [x] Derleme hatasız, testlerin hepsi geçiyor.
    - [x] Özet ve bakılacaklar listesi yazıldı.
  - Not: 22 test geçti. Özet ve bakılacaklar listesi: [docs/test/g213/OZET.md](test/g213/OZET.md). Planda elle denenmemiş yerler orada kutucuk olarak duruyor.

- [x] **G-214** Okey ve kart masası büyüsün, oyun alanı ferahlasın — ✅ 2026-12-27 · Kişi 3 · e772c8a4 · PR #223
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/SeatedGameTable.*`, `OkeyTable.*`, `PistiTable.*`
  - **Sorun:** Kullanıcı oynadı: düzen çok sıkışık, taşlar masaya göre büyük, ıstakalar yamuk duruyor. Alttaki ipucu şeridi ıstakanın alt sırasını kapatıyor.
  - **Yapılacak:** İki masa da büyüsün. Taşlar, ıstakalar ve kartlar masayla orantılı dursun. Bakışta öncelik masada ve oyunda olsun. Sağ tıkla döndürme ve `Tab` aynen kalsın.
  - **Bitti sayılır:**
    - [x] Derleme, `RocketYard.Okey` ve `RocketYard.Pisti` testleri geçiyor.
    - [x] Resimlerde ıstakalar düz ve ortalı, ipucu şeridi hiçbir taşı kapatmıyor.
    - [x] Köşelere atılan taşlar dört sandalyeden de okunuyor.
    - [x] Bütün taşlar aynı boyda (kullanıcının sonraki isteği).
    - [x] Dizme düğmeleri yok, kısa sağ tık sırayla diziyor (kullanıcının sonraki isteği).
    - [x] 101'de herkesin açtığı ayrı duruyor (kullanıcının sonraki isteği).
  - Not: Boy `TileScale`, yerler `MeldPlaces` (`OkeyTable.cpp`); masa ve bakış `SeatedGameTable.h`. İki oyuncuyla denendi, dört gerçek oyuncuyla elle oynanmadı.

- [ ] **G-215** Yeni arayüz: tuş eşyanın üstünde, 3B görünümlü çanta, ticaret, menü ve pencereler — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-215-yeni-arayuz
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `UI/RYKit.*`, `UI/RYKeyMark.*`, `UI/RocketYardUIBuilder.*`, `UI/WBP_MainHUD_*`, `UI/WBP_TradeWindow*`, `UI/WBP_MainMenuBase.*`, `Tools/Blender/make_ui_kit_g215.py`
  - **Sorun:** Etkileşim yazıları ekranın altında ve üstünde uzun uzun duruyor. Çanta, ticaret, menü ve pencereler düz kutulardan oluşuyor.
  - **Yapılacak:** Onaylanan son konsept uygulanacak. Tuş eşyanın üstünde görünecek, yazı yalnızca gerektiğinde çıkacak. Çanta, ticaret, ana menü ve kalan pencereler 3B görünümlü parçalarla yapılacak. Oyun ekranının düzeni aynı kalacak.
  - **Bitti sayılır:**
    - [x] Derleme hatasız.
    - [x] Tuş, oyundan alınan resimde bakılan eşyanın üstünde duruyor; alttaki etkileşim şeridi yok.
    - [x] Çanta, ticaret ve ana menü resimleri onaylanan konseptle aynı düzende.
    - [x] Kalan pencerelerin resimlerinde taşan ya da kapanan yazı yok.
    - [ ] Kullanıcı oyunda denedi.
  - ⚠️ Kısmen: yalnızca kullanıcının oyunda denemesi kaldı. Basılı tutma halkası, basılan tuşun sarıya dönmesi ve iki oyunculu oyun resimle denenmedi.
  - Not: Görünüm `RYKit.cpp`, tuşun yazıları `RYKeyMark.cpp`, parçalar `Tools/Blender/make_ui_kit_g215.py` ile `Tools/UE5/import_ui_kit_g215.py`.

#### Roket: parça taşıma ve elle takma

Kullanıcının isteği (2026-12-27): satın alınan parça görünmeden envantere gelmesin; siparişten sonraki gece helikopter yanardağın deliğinden bıraksın, oyuncular parçaları tek tek taşıyıp iskeleden rokete taksın, her parçanın takma oyunu kendine özgü ve 3B olsun.

- [x] **G-216** Roket mağarası temizlensin, roketin çevresine çıkılabilir iskele kurulsun — ✅ 2026-12-27 · Kişi 3 · dbdd3c47 · PR #225
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Map_Island_Main`, `Content/Art/RocketSilo`, `Escape/RocketScaffold.*`
  - **Bitti sayılır:**
    - [x] Mağaradaki eski iskeleler ve işe yaramayan eşyalar kalktı.
    - [x] İskelenin her katına, elde parça varken de yürüyerek çıkılıyor; her parçanın yerine kol uzanıyor.
    - [x] Roket kalkarken iskele yolu kapatmıyor.
  - Not: Kat, merdiven ve köprü ölçüleri `RocketScaffold.cpp`, model `build_rocket_delivery_g216.py`. İki oyuncuyla otomatik denendi; elle oynanmadı.
- [x] **G-217** Sipariş, helikopter ve yanardağdan gece bırakma — ✅ 2026-12-27 · Kişi 3 · dbdd3c47 · PR #225
  - **Sahip rolü:** Kişi 1 · **Boyut:** L · **Dosyalar:** `Escape/RocketDelivery.*`, `BlackMarketShipBase.*`, `GS_IslandState.*`, `RY_SaveGame.*`
  - **Bitti sayılır:**
    - [x] Kara Borsa'dan alınan parça hemen gelmiyor, sipariş oluyor; sonraki gece helikopter getiriyor.
    - [x] Yük yanardağın deliğinden iniyor, sunucu ve istemci aynı şeyi görüyor.
    - [x] Sipariş ve inmiş ama takılmamış parçalar kayıttan geri geliyor; eski kayıtlardaki parçalar kaybolmuyor.
  - Not: Uçuş süreleri `FRocketDropPlan` (`RocketDelivery.h`). Satın alma, kayıt, yükleme ve gece uçuşu `test_g216_orders.py` ile denendi; elle oynanmadı.
- [x] **G-218** Parçalar yükten alınıp elde taşınsın, yerine konsun — ✅ 2026-12-27 · Kişi 3 · dbdd3c47 · PR #225
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Escape/RocketCargo.*`, `Player/COMP_PrisonerCarry.*`
  - **Bitti sayılır:**
    - [x] Bir oyuncu bir seferde bir parça taşıyor; diğerleri elinde görüyor.
    - [x] Parça yalnız kendi yerine takılıyor, yer dünyada belli oluyor.
    - [x] Kaybolabilecek yere bırakılan parça geri geliyor.
  - Not: Taşıma hızı `HeldPace`, ekrandaki yeri `HeldTop` (`RocketCargo.cpp`). Elle oynanmadı.
- [x] **G-219** Eski roket mini oyunları kalksın, her parçaya özgü 3B takma oyunu gelsin — ✅ 2026-12-27 · Kişi 3 · dbdd3c47 · PR #225
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `Escape/RocketFit*.*`, `DT_RocketParts`
  - **Bitti sayılır:**
    - [x] Eski tezgâh ve 11 görev kodu yok.
    - [x] 12 parçanın 12 ayrı oyunu var, hepsi parçanın kendi yerinde oynanıyor; sonucu sunucu veriyor.
    - [x] Yarım kalan iş kaybolmuyor, iki oyunculu PIE denemesi geçiyor.
  - Not: Kurallar `RocketFitRules.cpp`, görüntü `RocketFitView.cpp`. On ikisini de istemcide test botu bitirdi (8–36 sn); zorluğu gerçek oyuncuyla denenmedi.

#### Arayüz düzeltmeleri

- [ ] **G-220** Etkileşim tuşu tek ve doğru yerde dursun; balık tutma ekranı konseptteki gibi olsun — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-220-tus-yeri-balik
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Core/InteractableInterface.h`, `UI/RYKeyMark.*`, `UI/WBP_MainHUD_Tick.cpp`, `UI/WBP_TactileHud.*`, `Player/COMP_PrisonerTools.cpp`
  - **Sorun:** Tuş, bakışın değdiği noktaya konuyor. Büyük ya da çok parçalı eşyada bakış oynadıkça yer değiştiriyor, bazen boşlukta duruyor. Balık tutarken eski karton panel ve uzun yazılar çıkıyor.
  - **Yapılacak:** Her eşyanın tuşu tek ve sabit bir noktada olacak. Aynı anda tek tuş işareti görünecek. Balık tutarken panel yerine fare işareti, yön oku ve dolan halka çıkacak
  - **Bitti sayılır:**
    - [x] Derleme hatasız.
    - [x] Aynı eşyaya dört yandan bakınca tuş eşyanın aynı noktasında duruyor.
    - [x] Ekranda aynı anda tek etkileşim işareti var.
    - [x] Balık tutarken karton panel yok; atma, vurma, sağa sola çekme ve sarma fare işaretiyle gösteriliyor.
    - [ ] Kullanıcı oyunda denedi.

- [x] **G-221** Açılış menüsünün arka planı oyunun kendi sahnelerinden hareketli olsun, her açılışta rastgele biri gelsin — ✅ 2026-12-27 · Kişi 3 · f912e4fc · PR #227
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `UI/WBP_MainMenuBase.cpp`, `Content/Movies/`, `Content/UI/MainMenu/`
  - **Sorun:** Menünün arkasında eski karakterli bir video dönüyor.
  - **Yapılacak:** Oyundan kaydedilmiş dört sahne: gün batımında iskele, gece gelen gemi, mağaradaki roket, sabah ada. Kamera sabit, ortam hareketli.
  - **Bitti sayılır:**
    - [x] Derleme hatasız.
    - [x] Dört sahne Full HD, döngü başa sararken atlama yok.
    - [x] Menü her açıldığında dörtten biri geliyor, üst üste aynısı gelmiyor.
    - [x] Video açılana kadar aynı sahnenin ilk karesi görünüyor.

- [ ] **G-222** Koğuş radyosunda telifsiz müzik: anonim türkünün ana ezgisi, kendi düzenlememiz — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-222-radyo-muzigi
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Audio/Environment/SFX_DormRadio_Track.uasset`, `Tools/Audio/`
  - **Sorun:** Radyoda bir şarkıcının kaydı çalıyor; hem ses kaydı hem düzenlemesi telifli.
  - **Yapılacak:** Yalnız türkünün ana ezgisi notaya dökülür. Giriş, ritim ve eşlik yeniden yazılır, saz sesi hesapla üretilir. Kullanıcı beğenirse radyoya konur.
  - **Bitti sayılır:**
    - [ ] Yeni kayıtta eski kayıttan ses ya da eşlik yok; üreten betik ve notalar depoda.
    - [ ] Kayıt döngüde başa sararken atlama yok.
    - [ ] Kullanıcı kaydı beğendi.
    - [ ] Radyo oyunda yeni kaydı çalıyor.

- [ ] **G-223** X-Ray aramasında oyuncu ne yapacağını ilk bakışta anlasın — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-223-xray-anlasilir
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `AI_And_Events/XRaySearchMinigame.*`, `AI_And_Events/XRaySearchRules.h`, `UI/WBP_TactileHud.*`
  - **Sorun:** Oyuncu aramada ne yapması gerektiğini anlamıyor: basacağı an, bırakacağı an ve eşyanın yeri belli değil.
  - **Yapılacak:** Basma ve bırakma anı eşyanın üstünde işaretle gösterilir. İlk cepte oyuncu öğrenene kadar dedektör bekler. Kurallar buna göre sadeleşir.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.XRaySearch` geçiyor.
    - [x] Oyundan resimlerde eşya, dedektör ve basma işareti aynı anda net görünüyor.
    - [ ] Kullanıcı oyunda denedi, ne yapacağını anladı.
  - Not: Kamera dışarıdan bakıyor; eşyanın çevresinde halka, yanında "Bekle / Basılı tut / Bırakma / Bırak". Erken basma cezası kalktı, el en fazla bir cep boyu tutulabiliyor. Süreler `DT_GuardRules` içinde (`XRayWindow`, `XRayCross`), kamera `XRaySearchMinigame.cpp` başında (`ViewFrom`). İki oyunculu test 20/20; basma zorluğu elle denenmedi.
  - ⚠️ Kısmen: yalnız kullanıcının denemesi kaldı.

#### X-Ray araması ve şüphe

- [ ] **G-224** X-Ray: başında hep bir gardiyan olsun, arama cebin içinde oynansın — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-224-xray-cep
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `AI_And_Events/XRaySearchMinigame.*`, `AI_And_Events/XRaySearchRules.h`, `AI_And_Events/BridgeDetectorGate.*`, `AI_And_Events/AI_GuardPatrol*.cpp`
  - **Sorun:** Köprü gardiyanı molaya gidiyor. O yokken X-Ray kaçağı kendi kendine alıyor. Basılı tutmalı arama oyunu beğenilmedi.
  - **Yapılacak:**
    1. Köprü gardiyanı hep köprüde ileri geri yürür; oyuncu X-Ray'e yaklaşınca başına gelir.
    2. Aramada cepler sırayla açılır. Oyuncu cebin içindeki malı fareyle tutup dedektörden kaçırır.
    3. İlk kaptırmada yalnız o cepteki mal gider. İkincide arama biter, hepsi alınır, elektroşok ve hücre gelir.
    4. Gardiyan yokken alarm çalar ama hiçbir şey alınmaz. Kapıdan atılan malı gardiyan yürüyüp alır.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.XRaySearch` geçiyor.
    - [x] Gardiyan gündüz köprüden ayrılmıyor, oyuncu yaklaşınca X-Ray'e geliyor.
    - [x] Gardiyan yokken kaçakla geçince mal oyuncuda kalıyor.
    - [x] Bir kaptırmada yalnız o cep, ikincide hepsi gidiyor; ikincide şok ve hücre geliyor.
    - [x] İki oyunculu denemede arama ev sahibinde ve misafirde çalışıyor.
    - [ ] Kullanıcı oyunda denedi.
  - Not: G-223'teki basılı tutmalı oyunun yerini aldı. Üçten çok mal ceplere bohça olarak dağılır. Arama sürerken geri çekilen ya da kaçan oyuncu iki kez kaptırmış sayılır. Süre, hız ve tolerans `DT_GuardRules` içinde (`PocketSeconds`, `PocketSpeed`, `PocketFaster`, `PocketAlarm`), gardiyanın geldiği mesafe `ArchRange`. İki oyunculu deneme `Tools/Tests/test_g205_xray_search.py` 23/23; malı fareyle sürükleme elle denenmedi, denemede sürükleyen bottu.
  - ⚠️ Kısmen: yalnız kullanıcının denemesi kaldı.

- [ ] **G-225** Şüphe seviyesi oyundan kalksın — 🚧 Kişi 3 · 2026-12-27 · feat/k3-g-224-xray-cep
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerStash.*`, `Player/COMP_PrisonerWatch.*`, `AI_And_Events/AI_GuardPatrol*.cpp`, `AI_And_Events/GuardRules.*`, `Core/GM_PrisonIsland.cpp`
  - **Sorun:** Ekrandaki göz gardiyanın görüp görmediğini zaten gösteriyor. Ayrı bir şüphe yüzdesi gereksiz ve anlaşılmıyor.
  - **Yapılacak:** Şüphe puanı, onu artıran ve azaltan her şey ve yazıları kalkar. Gardiyan yalnız gördüğüne ve duyduğuna göre davranır.
  - **Bitti sayılır:**
    - [x] Derleme hatasız; kodda ve ekrandaki yazılarda şüphe puanı kalmadı.
    - [x] Gece görülen oyuncunun peşine hâlâ düşülüyor.
    - [ ] Eski kayıt sorunsuz açılıyor.
  - Not: Admin panelindeki düğme "GARDİYAN GÖRMESİN" oldu. Sigortayı gardiyanın gözü önünde indirene gardiyan gelip üstünü arar.
  - ⚠️ Kısmen: eski bir kaydın açılışı denenmedi.

- [x] **G-226** Ana menüdeki ahşap tabelalar küçülsün — ✅ 2026-12-27 · Kişi 3 · 64626bd5 · PR #229
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `UI/WBP_MainMenuBase.cpp`
  - **Sorun:** Tuşların arkasındaki ahşap çok büyük, arkadaki sahneyi kapatıyor.
  - **Yapılacak:** Tabelalar yazıya göre küçülür, direk incelir.
  - **Bitti sayılır:**
    - [x] Oyundan alınan resimde tabelalar küçük, yazılar rahat okunuyor.

#### Maden, roket, gardiyan, okey ve balık planı (2026-12-27)

G-227…G-235, kullanıcının verdiği "Nihai Master Prompt"tan çıkarıldı. Hepsinde sonucu sunucu hesaplar.

- [x] **G-227** Madende kazı yüzdesi kalksın, derine indikçe zenginleşsin — ✅ 2026-12-27 · Kişi 3 · 0b5fc9c3 · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `WorkStations/DailyCave*.*`, `DT_DailyCave`, `DT_CaveDays`, `DT_CaveTeam`, `DT_CaveLuck`
  - **Sorun:** Ekranda "toprağın %X'i kazıldı" yazıyor, büyük ödül yüzdeye bağlı. Girişte de değerli maden çıkıyor.
  - **Yapılacak:** Yüzde yazısı ve yüzdeye bağlı ödül kalkar. İlk %25 düz taş ve az gümüş (kotanın en fazla %30–40'ı), %25–65 gümüş, altın ve küçük garip eşyalar, %65–100 elmas, zümrüt ve en dipteki gizli odada Altın Klozet. Eski duvar fenerleri, gizli odaya 4 m kala boşluk sesi, kafa fenerinde kristal parıltısı. Raya engel konmaz, yaratık çıkmaz.
  - **Bitti sayılır:**
    - [x] Derleme ve maden testleri geçiyor.
    - [x] Ekranda kazı yüzdesi yok.
    - [x] Girişte altın, elmas, zümrüt ve garip eşya çıkmıyor; girişteki taş kotanın %40'ını geçmiyor.
    - [x] Ray hattında engel, madende yaratık yok.
- [x] **G-228** Maden yatakları görünüşünden anlaşılsın; elmas ve zümrüt etrafından soyulsun — ✅ 2026-12-27 · Kişi 3 · 1c2527df · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `WorkStations/RockVein.*`, `WorkStations/RYRockChips.*`, `WorkStations/DailyCave.*`, `Content/Art/DailyCave`
  - **Sorun:** Kaya kırılmadan içinde ne olduğu anlaşılmıyor.
  - **Yapılacak:** Düz taş, gümüş, altın, elmas ve zümrüt yatağının görünüşü ayrı olur. Elmas ve zümrütte kristale değil çevresindeki parlayan çatlaklara vurulur; temiz soyulan taş tam değer verir, kristale vurulursa çatlar ve ucuzlar.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.RockVein` geçiyor.
    - [x] Beş yatağın oyun resmi yan yana ayırt ediliyor.
    - [x] Hassas ve hoyrat kırma testleri geçiyor.
- [x] **G-229** Gazlı günde gaz yavaşça yayılsın ve bitsin — ✅ 2026-12-27 · Kişi 3 · dc36a904 · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Cave/CaveGasZone.*`, `WorkStations/DailyCave.*`
  - **Sorun:** Gaz bir anda doluyor.
  - **Yapılacak:** Zayıf cebe vurulunca tıslama ve jet başlar; bulut 6–10 saniyede 5–7 m'ye yayılır, 25–35 saniyede dağılır. Soluyanda ses ve hız etkisi 35–45 saniye sürer.
  - **Bitti sayılır:**
    - [x] Derleme ve gaz testi geçiyor.
    - [x] Bulut sunucuda ve istemcide aynı büyüyor, sonra kayboluyor.
- [x] **G-230** Vagon doldukça ağırlaşsın, %75'ten sonra iki kişi itsin — ✅ 2026-12-27 · Kişi 3 · 1ee2852a · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/BrakeCart.*`, `WorkStations/BrakeCartRules.h`
  - **Sorun:** Dolu vagonu da tek kişi itebiliyor.
  - **Yapılacak:** %40'a kadar normal, %40–74 giderek yavaş ve gıcırtılı. %75'ten sonra tek kişiyle kımıldamaz, iki kişiyle yürür; oyunda tek oyuncu varsa çok yavaş gider. Ekrana yazı çıkmaz.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.BrakeCart` geçiyor.
    - [x] %30, %75+ (bir ve iki kişi) ve tek oyunculu testler geçiyor.
    - [x] Ekranda "iki kişi itin" gibi yazı yok.
- [x] **G-231** Roket takarken görüş açık olsun, gürültü ve gardiyan baskını kalksın — ✅ 2026-12-27 · Kişi 3 · 99fe9039 · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Escape/RocketFit*.*`, `Escape/RocketHush.*`, `Escape/RocketCrew.cpp`, `UI/WBP_TactileHud.*`, `DT_Watch`
  - **Sorun:** Elindeki alet, çekiç ve büyük panel parçayı kapatıyor; eldiven havada duruyor; gürültü gardiyanı çağırıyor.
  - **Yapılacak:** Roket gürültüsü kapanır. Oyuna girince eldeki alet saklanır, çıkınca geri gelir. Çekiç sağ altta bekler, yalnız vururken gelir. Panel yerine altta ince şerit ve 2–3 kelimelik ipuçları. Eldiven, bilek ve tulum koluyla ekranın kenarından uzanır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun resimlerinde hedef nokta açık, elde alet yok, altta ince şerit var.
    - [x] Roket yaparken gardiyan gürültüye gelmiyor.
- [x] **G-232** 12 roket oyunu gerçek tamire benzesin, tekrar azalsın — ✅ 2026-12-27 · Kişi 3 · 8434f186 · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `Escape/RocketFitRules.*`, `Escape/RocketFitView.*`, `Escape/RocketFitTest.cpp`
  - **Sorun:** Aynı hareket üç dört kez tekrarlanıyor, bazı oyunlar gerçek işe benzemiyor.
  - **Yapılacak:** Ayaklar 2 pim, kapı 2 cam, yalıtım 2 kaçak; yakıt hatları ve ana motor aynı. Kuyruk: kaynak dikişi. Eşik: terazi ve cırcır. Gövde: sacı kapat, 4 perçin. Burun: tek koni ve kelepçe. Yan tank: tek tank, kayış, hortum. Kumanda: çipi oturt, 4 lehim, tek tur dalga ayarı. İticiler: 3 kablo ve basınç testi.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, `RocketYard.RocketFit` 12/12.
    - [x] Her oyunun oyun resmine bakıldı.
    - [x] İki oyunculu denemede on ikisi de bitiyor.
- [x] **G-233** Gardiyan ayak sesini duysun, Ctrl ile yürüyen hiç duyulmasın — ✅ 2026-12-27 · Kişi 3 · ebeb1c9c · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol*.cpp`, `Player/COMP_PrisonerWatch.cpp`, `DT_Watch`, `DT_GuardRules`
  - **Sorun:** Yürüme ve koşmanın duyulduğu mesafe net değil; eğilen de duyulabiliyor.
  - **Yapılacak:** Eğilen oyuncu hiç duyulmaz. Yürüyeni 450–500 cm'den duyup başını ve fenerini çevirir. Koşanı 1100–1300 cm'den duyup sesin yerine bakmaya gider. Sol alttaki kulak aynı eşiklerle çalışır.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Guard` geçiyor.
    - [x] Eğilme, yürüme ve koşma mesafeleri testle doğrulandı.
    - [x] Kulak göstergesi aynı sayıları kullanıyor.
- [x] **G-234** Okeyde ortaya tıklayıp el açma, ortaya veya yana atıp bitirme — ✅ 2026-12-27 · Kişi 3 · 37007dcc · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/OkeyTable.*`, `Activities/OkeyRules.*`
  - **Sorun:** El açmak ve bitirmek için doğru yere denk getirmek gerekiyor; bitiş taşı normal atış sayılabiliyor.
  - **Yapılacak:** 101'de açılabilir el varken masanın ortasına tıklayınca el açılır. Kalan taşlar bitiş eliyse son taş ortaya da yana da atılsa el biter.
  - **Bitti sayılır:**
    - [x] Derleme ve `RocketYard.Okey` geçiyor.
    - [x] Yana atarak bitirme ve ortaya tıklayıp açma testleri geçiyor.
- [x] **G-235** Eldeki canlı balık titremesin, tokat net görünsün — ✅ 2026-12-27 · Kişi 3 · 26f96d64 · PR #230
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/CaughtSeaActor.*`, `WorkStations/FishSlap.h`, `Player/RYFirstPersonHands.*`
  - **Sorun:** Balık eldeyken titriyor, garip açılara dönüyor.
  - **Yapılacak:** Eldeyken fizik, çarpışma ve konum eşitlemesi kapanır; balık avuca kilitli durur, kuyruğunu yumuşak çırpar. Her tokat kısa ve net; bayılınca çırpınma yumuşakça durur.
  - **Bitti sayılır:**
    - [x] Derleme ve balık testleri geçiyor.
    - [x] Eldeki balığın konumu ardışık karelerde sıçramıyor (sunucu ve istemci).

- [x] **G-236** Denize atılan eşya ve balık iskeleye geri gelmesin — ✅ 2026-12-28 · Kişi 3 · d0834225 · PR #231
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/CaveOddity*.*`
  - **Sorun:** Denize atılan eşya, atanın durduğu yere geri konuyor.
  - **Yapılacak:** Oyuncunun attığı ya da bıraktığı eşya suya girince şapırdar, batar ve kaybolur. Diz boyu suda yerde kalır, alınabilir. Sepet, satın alınan alet ve kazayla düşen eşya eskisi gibi geri gelir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İki oyunculu denemede sunucunun ve istemcinin denize attığı eşya iki makinede de kayboluyor, geri gelmiyor.
    - [x] İskeleye atılan eşya yerinde kalıyor.

#### Arayüz, çanta ve karaborsa (2026-12-28)

- [x] **G-237** Arayüz tek tasarım olsun, grisi yumuşasın, tuşun üstünde nesnenin adı yazsın — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `UI/*`, `/Game/UI/Theme/Kit`
  - **Sorun:** Pencereler teneke görünümde, oyun ekranı ve bazı paneller eski yarı saydam görünümde. Gri çok koyu. Bakılan nesnenin adı yazmıyor.
  - **Yapılacak:** Bütün paneller aynı parçalardan yapılır, yerleri değişmez. Gri açılır. Etkileşim tuşunun üstünde nesnenin adı yazar (Elmas, Kırık Elmas gibi).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun içi ekran görüntülerinde eski yarı saydam panel kalmadı.
    - [x] Yerdeki elmas ve kırık elmasın adı tuşun üstünde yazıyor.

- [x] **G-238** Çanta 4 gözlü olsun, tezgâhta gelişsin, TAB penceresi küçülsün — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerStash.*`, `Player/COMP_PrisonerTools.*`, `UI/WBP_MainHUD_Inventory.cpp`, `UI/WBP_MainHUD_Upgrade.cpp`, `DT_ToolUpgrades`
  - **Sorun:** Çanta her türden sınırsız alıyor, geliştirilemiyor. TAB penceresi ekranı kaplıyor.
  - **Yapılacak:** Başta 4 göz, her gözde 1 parça. Tezgâhta geliştirdikçe göz başına parça artar. Pencere küçülür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İlk seviyede beşinci parça çantaya girmiyor, geliştirince giriyor (sunucuda).
    - [x] Eski kayıttaki eşya kaybolmuyor.
    - [x] TAB penceresi ekranın yarısından küçük.

- [x] **G-239** Karaborsa şartları: önce kendi aletini geliştir, gecede en çok 3 roket parçası — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `AI_And_Events/BlackMarketShipBase.*`, `Core/GS_IslandState.*`, `DT_BlackMarket`
  - **Sorun:** Güçlü aletler ve X-Ray çantası şartsız alınıyor. Bir gecede sınırsız roket parçası alınıyor.
  - **Yapılacak:** Toprak süpürgesi son seviye kazma, testere son seviye balta, balık ağı son seviye olta ister. X-Ray çantası son seviye çanta ister. Takım gecede en çok 3 roket parçası alır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Şart yokken sunucu satmıyor, pencerede neden yazıyor.
    - [x] Aynı gece dördüncü roket parçası satılmıyor, ertesi gece satılıyor.

- [x] **G-240** Karaborsaya yeni eşyalar — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `DT_BlackMarket`, `Player/*`, `AI_And_Events/*`
  - **Sorun:** Karaborsada alacak az şey var.
  - **Yapılacak:** Oyundaki sistemlere bağlı yeni eşyalar eklenir. Can ve hasar yok.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her yeni eşya satın alınıyor ve işini yapıyor (sunucuda).

- [x] **G-241** Madendeki altın klozet satılabilsin — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `WorkStations/CaveOddity*`, `WorkStations/BrakeCart.*`
  - **Sorun:** Klozet madenin dibinde çıkıyor, satış yerine götürmek çok zor.
  - **Yapılacak:** Klozet madenden satış yerine kolayca ve komik biçimde götürülür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Klozet madenin dibinden satış yerine götürülüp satılıyor.

- [x] **G-242** Roket oyunlarında kol görünmesin — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Escape/RocketFitView.*`
  - **Sorun:** Kol yukarı uzayınca kötü duruyor.
  - **Yapılacak:** El ve kol çizilmez, yalnız alet ve parça görünür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] 12 oyunun görüntülerinde el ve kol yok.

- [x] **G-243** Olta halkası akıcı dolsun, tarladaki otların adı anlaşılsın — ✅ 2026-12-28 · Kişi 3 · 2a79b173 · PR #232
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/RYKit.*`, `UI/WBP_TactileHud.cpp`, `WorkStations/FarmCropPlot.cpp`, `DT_TradeGoods`, `DT_WorkDrops`
  - **Sorun:** Oltayı gererken halka atlayarak doluyor. Otların adından ne olduğu anlaşılmıyor.
  - **Yapılacak:** Halka kare kare değil sürekli dolar. Otların adları Şifalı Bitki ve Tütün gibi olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Halka her karede dolu payına göre çiziliyor.
    - [x] Otların yeni adları toplarken, çantada ve satışta yazıyor.

- [x] **G-244** Tezgâhta çanta geliştirilebilsin — ✅ 2026-12-28 · Kişi 3 · f2279627 · PR #233
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Player/COMP_PrisonerTools.cpp`
  - **Sorun:** Oyun çantayı "Sende yok" sayıyor. Tezgâhta kararık duruyor ve yükseltilemiyor.
  - **Yapılacak:** Çanta da sepet gibi baştan herkeste sayılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunun başında tezgâhta çanta görünüyor.
    - [x] Sunucuda parası ödenen çanta yükseliyor ve göz başına aldığı artıyor.

- [x] **G-245** Ses ayarları ayrı ayrı ayarlansın — ✅ 2026-12-28 · Kişi 3 · ca42d4f0 · PR #235
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Audio/`, `UI/WBP_SettingsPanel.cpp`, `Content/Audio`
  - **Sorun:** Ayarlarda tek bir "Ana Ses" var. Etraf sesi ile oyuncuların sesi ayrı kısılamıyor.
  - **Yapılacak:** Ana ses, etraf sesi, efektler, ayak sesleri, müzik, oyuncuların konuşması ve kendi mikrofonun ayrı ayrı ayarlanır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her kaydırıcı yalnızca kendi ses grubunu değiştiriyor.
    - [x] Değerler kaydediliyor ve yeni bölümde de geçerli kalıyor.

- [x] **G-246** Tuşlar ayarlardan değiştirilebilsin — ✅ 2026-12-28 · Kişi 3 · ca42d4f0 · PR #235
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `Core/RYKeys`, `Player/RYPlayerInput`, `UI/WBP_SettingsPanel.cpp`, `UI/RYKeyMark.cpp`
  - **Sorun:** Tuşlar koda yazılı, ayarlarda yalnızca listeleniyor.
  - **Yapılacak:** Oyuncu satıra tıklar, yeni tuşa basar. Kullanılan bir tuş seçilirse iki tuş yer değiştirir. Ekrandaki işaretler yeni tuşu gösterir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Değiştirilen tuş oyunda işi yapıyor, eski tuş yapmıyor.
    - [x] Oyundaki tuş işaretleri yeni tuşu gösteriyor.
    - [x] Tuşlar kaydediliyor ve "Varsayılan" ile geri dönüyor.

- [x] **G-247** Pencereler ahşap üstüne çakılmış hafif paslı metal gibi görünsün — ✅ 2026-12-28 · Kişi 3 · ca42d4f0 · PR #235
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/make_ui_kit_g215.py`, `Content/UI/Theme/Kit`, `UI/RocketYardUIBuilder`, `UI/WBP_SettingsPanel.cpp`
  - **Sorun:** Pencerelerin grisi soğuk duruyor, üstündeki yazılar yeterince keskin değil.
  - **Yapılacak:** Ahşap zemin, üstüne çakılmış hafif paslı metal, daha yumuşak ve sıcak renk, keskin yazı.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ayarlar penceresi yeni görünümde ve yazılar okunaklı.
    - [x] Aynı parçaları kullanan diğer pencerelerde bozulma yok.

- [x] **G-248** Gardiyan gemisi ve iskelesi, top atış çizgisi, arayüzün arkasındaki gri yapı kalksın — ✅ 2026-12-28 · Kişi 3 · 8e0da50f · PR #234
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/GuardShipBase.*`, `Core/GM_PrisonIsland.cpp`, `Map_Island_Main`, `Props/SportsBall.*`, `Sports/COMP_Sports.*`, `UI/WBP_MainHUD*`
  - **Sorun:** Kullanıcı bunları oyunda istemiyor.
  - **Yapılacak:** Gemi, iskelesi ve oradaki ışık, çarpışma gibi parçaları kaldırılır. Top atarken ve vururken çizgi çıkmaz. Oyun ekranında öndeki tasarımın arkasında kalan gri köşeli yapı kaldırılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor.
    - [x] Resimde gemi ve iskelesi yok, yerinde boşta duran parça kalmadı.
    - [x] Top atarken önizleme çıkmıyor.
    - [x] Oyun ekranının görüntüsünde arkada gri yapı yok.

#### Ada düzeltmeleri (2026-12-28)

- [ ] **G-249** Tuvalette otururken ve yatakta yatarken kendi vücudumuz görünsün — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-249-260-ada
  - ⚠️ Kısmen: PR #237 ile girdi; iki oyuncuyla denenmedi; sunucudaki oturma yeri değişmedi.
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Player/CH_Prisoner.cpp`, `Player/COMP_Avatar.cpp`, `Activities/DormFixture.*`
  - **Sorun:** Oturunca ya da yatınca kamera dışarıdan gösteriyor ama oyuncu kendi vücudunu göremiyor, orası boş duruyor.
  - **Yapılacak:** Kamera dışarıdan bakarken kendi vücudumuz, kıyafetler ve takılar görünür. Kalkınca birinci şahıs görünüm eskisi gibi olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tuvalette ve yatakta kendi karakterimiz görünüyor.
    - [x] Kalkınca ekranın içinde kafa ya da gövde kalmıyor.
    - [ ] Diğer oyuncular da bizi doğru yerde görüyor.

- [x] **G-250** Balık iskelesindeki tabela direklerinin ve iskeleye giden küçük direklerin içinden geçilmesin — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/UE5/fix_map_collisions.py`, balık iskelesi modelleri, `Map_Island_Main`
  - **Sorun:** Tabelanın direklerinin ve iskeleye giden yoldaki küçük direklerin içinden yürünebiliyor.
  - **Yapılacak:** İki yerdeki direklere kendi biçimlerine uyan çarpışma verilir. Görünmez geniş kutu konmaz.
  - **Bitti sayılır:**
    - [x] Tabela direklerinin içinden geçilmiyor.
    - [x] İskeleye giden küçük direklerin içinden geçilmiyor.
    - [x] Direklerin arasından ve iskeleden rahatça yürünüyor.

- [x] **G-251** Balık iskelesindeki kulübenin içi dolsun, yer dokusu düzelsin — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** balıkçı kulübesi modeli ve malzemesi (`Tools/Blender/build_fish_station_g163.py`), `Map_Island_Main`
  - **Sorun:** Kulübenin içi bomboş, yer dokusu bozuk duruyor.
  - **Yapılacak:** Yer dokusu düzeltilir. İçerisi eski kayık parçalarıyla doldurulur.
  - **Bitti sayılır:**
    - [x] Yer dokusu düzgün görünüyor.
    - [x] İçeride eski kayık parçaları var, yürünecek yer kalıyor.
    - [x] Yeni modeller detaylı ve ucuz; kare hızı düşmüyor.

- [ ] **G-252** Mısır yalnız çitli tarlanın içinde çıksın, ortadaki boşluk da dolsun — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-249-260-ada
  - ⚠️ Kısmen: PR #237 ile girdi; ortadaki mısır elle toplanmadı, iki oyuncuyla bakılmadı.
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/FarmCropPlot.*`, `Tools/UE5/setup_dense_cornfield.py`
  - **Sorun:** Mısır kayaların üstünde de çıkıyor. Tarlanın ortasında boş bir alan var.
  - **Yapılacak:** Çitin dışına ve kayaların üstüne mısır konmaz. Ortadaki boş alan da mısırla dolar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çitin dışında ve kayaların üstünde mısır yok.
    - [x] Tarlanın ortası dolu.
    - [ ] Ortadaki mısırlar da toplanıyor ve iki oyuncuda aynı görünüyor.

- [x] **G-253** Ağaç gövdeleri gölgede simsiyah olmasın — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** ağaç gövdesi malzemeleri, `Environment/IslandAtmosphereController.*`
  - **Sorun:** Gövdelerin gölgede kalan yüzü simsiyah oluyor.
  - **Yapılacak:** Sebep bulunur (malzeme, normal ya da gölge ayarı) ve gövdenin gölge tarafında ağaç dokusu görünür hâle gelir.
  - **Bitti sayılır:**
    - [x] Gündüz ve akşam gövdenin gölge yüzünde doku seçiliyor.
    - [x] Güneş alan yüz bozulmadı.

- [ ] **G-254** Ağaçlar uzaktan düzgün görünsün, yanına gidince geç yüklenmesin — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-249-260-ada
  - ⚠️ Kısmen: PR #237 ile girdi; yakın modele geçiş mesafesi uzatıldı ama ağaca yürüyerek bakılmadı.
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** ağaç modelleri ve uzak görünümleri (LOD), `Tools/UE5/f7_05_auto_lods.py`
  - **Sorun:** Ağacın dibine gidince bile dallar ve gövde geç geliyor. Uzaktan ince çizgiler gibi duruyor.
  - **Yapılacak:** Uzak görünümler gövdeyi ve dal kalınlığını korur. Yakın görünüme daha erken geçilir.
  - **Bitti sayılır:**
    - [x] Uzaktan ağaç ağaç gibi görünüyor, çizgi gibi değil.
    - [ ] Yanına yürürken gözle görülür bir geç yüklenme yok.
    - [x] Kare hızı öncesi ve sonrası ölçüldü, belirgin düşmedi.

- [x] **G-255** Futbol kalesinin arkasındaki ve kantinin solundaki ağaçların çarpışması düzelsin — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** bu iki ağacın modeli, `Map_Island_Main`
  - **Sorun:** Bu iki ağacın çarpışma alanı gövdeye uymuyor.
  - **Yapılacak:** Çarpışma yalnız gövdeye uyar.
  - **Bitti sayılır:**
    - [x] Kalenin arkasındaki ağaçta gövdeye çarpılıyor, yanından geçiliyor.
    - [x] Kantinin solundaki ağaçta gövdeye çarpılıyor, yanından geçiliyor.
    - [x] Top bu ağaçların yanında görünmez bir şeye çarpmıyor.

- [x] **G-256** X-Ray’in yanındaki masanın üstünden geçilemesin — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/BridgeDetectorGate.*`, `Map_Island_Main`
  - **Sorun:** X-Ray’in yanındaki masanın üstünden atlanıp aramadan kaçılabiliyor.
  - **Yapılacak:** Masanın üstü kapanır. Tek geçiş X-Ray’in içinden olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Masaya zıplayarak, koşarak ya da eğilerek karşıya geçilemiyor.
    - [x] Masanın üstünden eşya da atılamıyor.
    - [x] X-Ray’in içinden geçiş ve gardiyanın yeri bozulmadı.

- [x] **G-257** Küçük çalılara insan da çarpmasın — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** küçük çalı modelleri, `Map_Island_Main`
  - **Sorun:** Tuktuk küçük çalılardan geçiyor ama oyuncu takılıyor.
  - **Yapılacak:** Küçük çalıların oyuncuyla çarpışması kapatılır.
  - **Bitti sayılır:**
    - [x] Oyuncu küçük çalıların içinden takılmadan yürüyor.
    - [x] Büyük ağaç ve kayalarda çarpışma duruyor.

- [x] **G-258** Kota görsellerinde bitki yerine mısır olsun — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/WBP_MainHUD*`, `Content/UI`
  - **Sorun:** Kota göstergesinde tarla ürünü yeşil bir bitki olarak çiziliyor, oysa toplanan mısır.
  - **Yapılacak:** Kotanın göründüğü her yerde bitki resmi mısır resmiyle değişir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekrandaki kota şeridinde mısır var.
    - [x] Kota teslim yerinde ve diğer kota ekranlarında da mısır var.

- [ ] **G-259** Sarhoş gemisi kalksın — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-249-260-ada
  - ⚠️ Kısmen: PR #237 ile girdi; eski bir kayıt açılıp denenmedi; kayıt dosyasında tekne bilgisi tutulmuyor.
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/PirateBoatBase.cpp`, `AI_And_Events/ShipShellTest.cpp`, `Core/GM_PrisonIsland.cpp`
  - **Sorun:** Kullanıcı "Alkolik Teknesi"ni (`Drunkard`) oyunda istemiyor.
  - **Yapılacak:** Tekne, satıcısı ve gece sırasındaki yeri kaldırılır. Eski kayıtlar yine açılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Gece teknesi olarak hiç gelmiyor.
    - [x] Diğer gece tekneleri eskisi gibi geliyor.
    - [ ] Bu tekneyi içeren eski kayıt sorunsuz açılıyor.

- [x] **G-260** Şamandıra hattı uzasın, adayı tamamen çevirsin — ✅ 2026-12-29 · Kişi 3 · e50ec150 · PR #237
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/UE5/import_and_place_dorm_security.py`, `SM_SeaBuoy`, `SM_BuoyWireSpan`, `Map_Island_Main`
  - **Sorun:** Şamandıralar adanın yalnız bir bölümünde duruyor.
  - **Yapılacak:** Koydaki şamandıra hattı uzatılır ve adanın çevresini boydan boya dolaşır.
  - **Bitti sayılır:**
    - [x] Hat adanın çevresinde kesintisiz dönüyor.
    - [x] Hat kayaların, iskelelerin içinden geçmiyor.
    - [x] Gece tekneleri iskelelerine takılmadan geliyor.
    - [x] Kare hızı belirgin düşmedi.

#### Maden ve roket mağarası düzeni (2026-12-28)

- [x] **G-261** Mağara girişinin üstüne kadar dağ uzansın — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Cave/CaveEntrancePortalActor.*`, giriş kayası modelleri, `Map_Island_Main`
  - **Sorun:** Girişin üst tarafı çok açık kalıyor.
  - **Yapılacak:** Dağ, girişin üstüne kadar uzatılır; giriş dağın içine açılıyormuş gibi durur.
  - **Bitti sayılır:**
    - [x] Girişe önden ve yandan bakınca üstte açıklık yok.
    - [x] Oyuncu ve tuktuk girişten takılmadan geçiyor.

- [x] **G-262** Maden kararacaksa daha girerken kararsın — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Cave/CaveEntrancePortalActor.*`, `WorkStations/DailyCave.*`
  - **Sorun:** Işık, madene girdikten sonra bir yerde birden kararıyor.
  - **Yapılacak:** Kararma en başta, girişte başlar ve yumuşak olur. İçeride ikinci bir ani kararma olmaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kararma girişte başlıyor.
    - [x] İçeride yürürken ışık birden değişmiyor.
    - [x] Çıkarken ışık aynı şekilde geri geliyor.

- [x] **G-263** Madenin arkasındaki ocakla etkileşime girilmesin — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `WorkStations/SmeltingFurnace.*`, `UI/RYKeyNames.cpp`, `UI/RYKeyPlaces.cpp`
  - **Sorun:** Arkadaki ocakta demir etkileşimi çıkıyor.
  - **Yapılacak:** Ocak yerinde kalır, ateşi yanar. Tuş işareti ve demir eritme kalkar. Demir isteyen başka bir şey varsa o da buna göre düzenlenir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ocağa bakınca tuş işareti çıkmıyor.
    - [x] Ocak ve ateşi yerinde duruyor.
    - [x] Demir çubuk olmadan yapılamayan bir iş kalmadı.

- [x] **G-264** İlk maden holü ferahlasın: asansör yana, iki kat geniş; tuktuk geçebilsin — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/MineElevator.*`, `WorkStations/BrakeCart.*`, `Tools/UE5/import_cave_elevator_g45.py`, maden holü
  - **Sorun:** Asansör holün ortasında ve küçük kalıyor. Sütunlar da ortada olduğu için çevresi boş görünüyor, tuktukla ileri gidilemiyor.
  - **Yapılacak:**
    1. Asansör holün yanına alınır.
    2. Asansör enine %100 büyür; vagon ortasına gelecek genişlikte olur.
    3. Sütunlar ortadan alınır, eşyalar holün kenarlarına dağıtılır.
    4. Tuktukla holden geçip ileri gidilebilecek bir yol açılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Asansör yanda ve eskisinin iki katı genişliğinde.
    - [x] Vagon asansörün ortasına sığıyor, inip çıkarken takılmıyor.
    - [x] Tuktuk holden ileriye geçebiliyor.
    - [x] İki oyuncu birlikte asansöre binebiliyor.
    - [x] Halatlar kafesin tavanına ve kancaya değiyor (kullanıcı isteği, 2026-12-29).

- [x] **G-265** Madende kota teslimi olmasın; vagonun üstü tuktukla kota yerine götürülsün — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 1 · **Boyut:** L · **Dosyalar:** `WorkStations/BrakeCart.*`, `WorkStations/Tuktuk*`, `WorkStations/QuotaDropoffActor.*`
  - **Sorun:** Maden kotası ilk holde teslim ediliyor.
  - **Yapılacak:** Holdeki kota teslim yeri kalkar. Vagonun üstü (kasası) cevherle birlikte tuktuka yüklenir, dışarıdaki kota teslim yerine götürülür ve orada boşaltılır. Mesafeyi, yükü ve kotayı sunucu kontrol eder.
  - **Not:** G-264 ile birlikte yapılırsa asansör ve vagon ölçüsü bir kez ayarlanır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Madendeki hollerde kota teslim edilemiyor.
    - [x] Vagonun kasası tuktuka yükleniyor ve yolda düşmüyor.
    - [x] Kasa kota yerinde boşalınca cevher kotaya bir kez sayılıyor.
    - [x] Sunucu ve istemci iki oyuncuyla denendi.

- [x] **G-266** Kazma ve kafa lambası asansörün olduğu ilk holden alınsın — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `WorkStations/ToolStand.*`, `DT_ToolStands`
  - **Sorun:** Kazma ve ışık madenin ağzındaki askıdan alınıyor.
  - **Yapılacak:** Askı, asansörün olduğu ilk hole taşınır. Yeni yeri G-264’teki düzene göre seçilir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Madenin ağzında askı yok.
    - [x] İlk holde kazma ve lamba alınabiliyor.

- [x] **G-267** Roketten önceki hol, eski mahkûmların gizli atölyesi olsun — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/ToolBench.*`, `Core/GM_PrisonIsland.cpp`, roket öncesi hol
  - **Sorun:** Roketten önceki maden holünde yalnız cevherler var.
  - **Yapılacak:**
    1. Cevherler kalkar.
    2. Yükseltme masası buraya taşınır.
    3. Duvarlara bizden önceki mahkûmların roket çizimleri ve kaçış planları asılır.
    4. Yer gaz lambalarıyla loş aydınlanan, derme çatma bir atölye ve dinlenme köşesi olur. Örnek: Iron Man 1’de ilk zırhın yapıldığı mağara.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Holde cevher yok.
    - [x] Yükseltme masası burada çalışıyor, eski yerinde masa kalmadı.
    - [x] Duvarda roket çizimleri ve kaçış planları asılı.
    - [x] Işık loş ama yol ve masa görülüyor.
    - [x] Kare hızı ve ışık bütçesi ölçüldü.

- [x] **G-268** Maden holünden gizli atölyeye giden yol kapalı başlasın — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Cave/CaveRubbleBlocker.*`, `Cave/CaveSecretDoor.*`
  - **Sorun:** Maden holünden roket tarafına yol baştan açık.
  - **Yapılacak:** Aradaki yolu taşlar kapatır; oyuncular önce taşları kırar. Arkasında gizli kapı olur, kapının öbür tarafı G-267’deki atölyedir.
  - **⚠️ Karar:** Kullanıcı "taş ya da gizli kapı" dedi, sonra gizli kapıyı ayrıca istedi; bu yüzden ikisi birlikte yazıldı. Yükseltme masası bu yolun arkasında kalacağı için taşların başlangıç kazmasıyla kırılması gerekir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun başında yol kapalı.
    - [x] Taşlar kazmayla kırılıyor ve yol herkeste açılıyor.
    - [x] Sonradan katılan ve kayıttan dönen oyuncu yolu doğru görüyor.
    - [x] Tuktuk ve oyuncu açılan yoldan geçiyor.

- [x] **G-269** Roket paneli detaylı olsun, etkileşime girilmesin — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Escape/RocketSiteBase.*`, `Escape/RocketLaunchButton.*`, roket paneli modeli
  - **Sorun:** Roketin yanındaki panel çok az detaylı duruyor.
  - **Yapılacak:** Panel daha detaylı yeniden yapılır. Panelin tuş işareti kalkar. Roketin içindeki kırmızı kalkış düğmesi aynı kalır. Panelde bugün yapılabilen bir iş varsa başka yere taşınır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yeni panel yakından bakınca da detaylı duruyor.
    - [x] Panele bakınca tuş işareti çıkmıyor.
    - [x] Roket panelsiz de tamamlanıp kaldırılabiliyor.

- [x] **G-270** Roket iskelesindeki demirlerin çarpışması düzelsin — ✅ 2026-12-29 · Kişi 3 · f7d22a08 · PR #239
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Escape/RocketScaffold.cpp`, iskele modeli
  - **Sorun:** İskelenin demirlerinde çarpışma alanı demirlere uymuyor.
  - **Yapılacak:** Çarpışma demirlerin kendi biçimine uyar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Demirlerin içinden geçilmiyor, boşlukta görünmez engel yok.
    - [x] Elinde parça taşıyan oyuncu merdiven ve katlarda takılmıyor.

- [x] **G-271** Kumsaldan denize geçiş yumuşasın, küçük dalgalar kıyıya vursun — ✅ 2026-12-29 · Kişi 3 · b84b28dc · PR #236
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `M_Map_StylizedOcean`, iki adanın kumsal malzemesi, `Tools/UE5/`
  - **Sorun:** Kum bir çizgide bitiyor, deniz birden başlıyor.
  - **Yapılacak:** Su kıyıda sığlaşır, altındaki kum görünür. Küçük dalgalar yavaşça gelir, kuma vurur, geri çekilir ve ıslak iz bırakır.
  - **Bitti sayılır:**
    - [x] İki adanın kumsalında kum ile deniz arasında keskin çizgi yok.
    - [x] Dalgalar yavaşça kıyıya geliyor ve kumdan geri çekiliyor.
    - [x] Çizim süresi ölçüldü, belirgin artmadı.

- [ ] **G-272** Gemilerin ve gemideki eşyaların çarpışması göründüğü gibi olsun — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-272-gemi-dansoz
  - ⚠️ Kısmen: PR #238 ile girdi; beş geminin kutuları Blender'da iki yönlü ölçüldü (görünmez engel 59,5 → 9,6 m³, içinden geçilen yüzey 330 → 202 m²; kalanın çoğu gövde altı, bitki, kumaş ve halat). Oyunda gezilmedi. Çatıya basamak olmasın diye casino tabelası, kara borsa bacası ve Stoner tentesinin kutusu görünenden büyük bırakıldı.
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `SourceArt/Art/Ships/G50/*.json`, `Tools/Blender/*g169*.py`, gemi modelleri, `Tools/UE5/import_ships_g50.py`
  - **Sorun:** (2026-12-29, kullanıcı) "gemilerin ve gemideki bileşenlerin hitboxlarını düzelt". G-169'dan kalan ölçüm: mobilya ve bazı parçaların içinden geçiliyor; bazı çatı kutuları görünenden yüksek.
  - **Yapılacak:** Her gemide hem içinden geçilen parçaları hem boşlukta duran görünmez engelleri ölç, çarpışma şekillerini görünen modele uydur. Kalkacak olan sarhoş gemisi (G-259) hariç.
  - **Bitti sayılır:**
    - [ ] Derleme geçiyor.
    - [ ] Gövde, çatı, duvar, tezgâh, masa, koltuk ve korkulukların içinden geçilmiyor.
    - [ ] Görünen parçadan belirgin taşan görünmez engel yok.
    - [x] İskeleden gemiye, tezgâha, koltuklara ve oyun masalarına yürünebiliyor. (Blender'da 65 yol ve kulüpteki 33 koltuk hesaplandı.)
    - [ ] Oyunda denendi.

- [ ] **G-273** Dansöz baştan: gerçek bir manken gibi, dansöz kıyafetiyle — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-272-gemi-dansoz
  - ⚠️ Kısmen: PR #238 ile girdi; sahnede ve kendi ışıklarında resmi alındı (`docs/test/g273/`), direğin yanı ve perde oyunda görülmedi; kullanıcı henüz bakmadı.
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `SK_Club_Dancer`, `Anim_Club_Dancer_*`, dokuları, `Tools/Blender/`
  - **Sorun:** (2026-12-29, kullanıcı) "dansözü baştan victoria secret modeli gibi bi şey tasarla gerçek bir model ve dansöze benzesin". Bugünkü dansöz oyuncak bebek gibi: iri kafa, kısa bacak, bol şalvar.
  - **Yapılacak:** Uzun boylu, gerçek insan oranlarında yetişkin bir manken; işlemeli dansöz kıyafeti, pullu kemer ve uzun etek. Kimseye benzetilmez. Beş hareketi (dans, sıkılma, yürüme, teşekkür, küsme) yeni bedende düzgün oynar.
  - **Bitti sayılır:**
    - [x] Motor resminde yüz, saç, el ve kıyafet düzgün; beş harekette beden kıyafetten çıkmıyor.
    - [ ] Gemide direğin yanında, perdede ve sahnede doğru yerde duruyor.
    - [ ] Kullanıcı görünüşü beğendi.

- [x] **G-274** Dayı, oyundaki karakterlerle aynı tasarım dilinde olsun — ✅ 2026-12-29 · Kişi 3 · 65146ded · PR #238
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `SK_Club_Dayi`, `DT_AvatarParts`, `DT_AvatarPresets`, `Activities/ClubStage.*`
  - **Sorun:** (2026-12-29, kullanıcı) "dayıyı da karakterlerimizle aynı tasarım diline sahip bir şekilde revize et". Dayının yüzü ve bedeni ortak bedenden değil, ayrı bir model.
  - **Yapılacak:** Dayı ortak beden ve parçalarla kurulsun. Lekeli atlet, çizgili pijama, pullu kemer, terlik ve pala bıyık kalsın.
  - **Bitti sayılır:**
    - [x] Motor resminde diğer karakterlerin yanında aynı elden çıkmış gibi duruyor.
    - [x] Dört hareketi (dans, selam, teşekkür, yürüme) düzgün oynuyor.

- [x] **G-275** Hitbox ve doku hataları oyunda taransın, raporlansın — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/UE5/`, `docs/test/g275/`
  - **Sorun:** (2026-12-29, kullanıcı) "oyundaki hitbox ve texture hatalarını deneyerek raporla".
  - **Yapılacak:** İki adayı, koğuşu, köprüyü ve binaları oyun içinde ölçerek ve resim çekerek tara. Gemiler G-272'de, maden ve roket iskelesi G-261…G-270'te.
  - **Bitti sayılır:**
    - [x] İçinden geçilen parçalar ve görünmez engeller ölçüldü.
    - [x] Doku ve malzeme hataları tarandı.
    - [x] Rapor `docs/test/g275/RAPOR.md` dosyasında, her hatanın yeri yazılı.

- [x] **G-276** Rapordaki hitbox hataları düzelsin — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** ilgili modeller, `Tools/UE5/`
  - **Sorun:** G-275 raporundaki çarpışma hataları.
  - **Yapılacak:** Çarpışma şekilleri görünen modele uydurulur.
  - **Bitti sayılır:**
    - [x] Raporda düzeltilecek denen her hitbox hatası düzeldi, tarama yeniden çalıştırıldı.
    - [x] Oyuncunun yürüdüğü yollar açık kaldı.

- [x] **G-277** Rapordaki doku hataları düzelsin — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** ilgili malzemeler ve dokular
  - **Sorun:** G-275 raporundaki doku hataları.
  - **Yapılacak:** Hatalı dokular ve malzemeler düzeltilir, görünüm değişmez.
  - **Bitti sayılır:**
    - [x] Raporda düzeltilecek denen her doku hatası düzeldi.
    - [x] Oyunun içinden önce ve sonra resimleri alındı.

- [x] **G-278** Gölgeler düzgün görünsün — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Config/DefaultEngine.ini`, `IslandAtmosphereController.*`
  - **Sorun:** (2026-12-29, kullanıcı) "oyunun gölgelendirme mekaniğini düzelt".
  - **Yapılacak:** Gölgelerin titremesi, kopması, kenar kalitesi ve uzakta kaybolması ölçülüp düzeltilir.
  - **Bitti sayılır:**
    - [x] Yakındaki ve uzaktaki gölgeler oyun resimlerinde düzgün.
    - [x] Gün dönerken gölge zıplamıyor.
    - [x] Çizim süresi ölçüldü, belirgin artmadı.

- [x] **G-279** Işıklandırma düzenlensin — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `IslandAtmosphereController.*`, haritadaki lambalar
  - **Sorun:** (2026-12-29, kullanıcı) "ışıklandırmaları düzenle".
  - **Yapılacak:** Gündüz, akşam, gece ve iç mekânlarda patlayan, zifirî kalan ya da rengi tutmayan yerler ayarlanır. Bilerek karanlık olan yerler (maden, koğuşun arkası) karanlık kalır.
  - **Bitti sayılır:**
    - [x] Gündüz, akşam ve gece resimlerinde yol ve yüzler seçiliyor, parlak yer patlamıyor.
    - [x] Çizim süresi ölçüldü, belirgin artmadı.

- [x] **G-280** Karakter hareketleri düzgün olsun — ✅ 2026-12-29 · Kişi 3 · dc646270 · PR #240
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/`, `Animation/`
  - **Sorun:** (2026-12-29, kullanıcı) "karakter hareketlerini düzenle".
  - **Yapılacak:** Yürüme, koşma, zıplama, eğilme, dönme ve yüzme hem hissiyat hem animasyon olarak düzeltilir: ayak kayması, ani başlama ve durma, geçiş atlamaları.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yürürken ve koşarken ayaklar kaymıyor.
    - [x] Başlama, durma, dönme ve inişte atlama yok.
    - [x] İki oyuncuda da düzgün görünüyor.

- [x] **G-281** Roket mağarasının yarısı siyah görünmesin — ✅ 2026-12-29 · Kişi 3 · fd897127 · PR #241
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Map_Island_Main` (betikle), `Tools/UE5/`
  - **Sorun:** (2026-12-29, kullanıcı) Açılış ekranındaki roket sahnesinde arka taraf simsiyah, mağara yarım görünüyor. Silonun duvarları ışıksız, tünelin ucu da kâğıt gibi ince bitiyor.
  - **Yapılacak:** Silonun duvarları seçilecek kadar aydınlatılır, tünelin ucundaki ince kenar kapatılır.
  - **Bitti sayılır:**
    - [x] Roket sahnesinde kayanın devamı her yerde görünüyor, simsiyah boşluk yok.
    - [x] Tünelin silo tarafındaki ucunda kâğıt gibi ince kenar yok.
    - [x] Çizim süresi ölçüldü, belirgin artmadı.

- [x] **G-282** İskele roketi kapatmasın — ✅ 2026-12-29 · Kişi 3 · fd897127 · PR #241
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Tools/Blender/build_rocket_delivery_g216.py`, `Escape/RocketScaffold.cpp`, `Escape/RocketFitSpot.cpp`
  - **Sorun:** (2026-12-29, kullanıcı) İskele roketin etrafını çepeçevre sarıyor, roket görünmüyor.
  - **Yapılacak:** İskele daha açık ve hafif olacak şekilde yeniden yapılır; roketin önü açık kalır. On iki parçanın takıldığı yerlere yine ulaşılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Girişten ve menü açısından bakınca roketin gövdesi ve burnu görünüyor.
    - [x] On iki parçanın her birinin yerine yürünerek ulaşılıyor.
    - [x] Görünen her korkuluk katı, görünmeyen engel yok.

- [x] **G-283** Açılış ekranındaki roket görüntüsü yenilensin — ✅ 2026-12-29 · Kişi 3 · fd897127 · PR #241
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Movies/Menu_Rocket.mp4`, `Content/UI/MainMenu/T_MenuScene_Rocket`
  - **Sorun:** (2026-12-29, kullanıcı) Açılış ekranında iskele roketi kapatıyor, arka taraf siyah.
  - **Yapılacak:** G-281 ve G-282 bitince sahne oyunun içinden yeniden çekilir, roket öne çıkar.
  - **Bitti sayılır:**
    - [x] Menüde roket açıkça görünüyor, siyah boşluk yok, yazılar okunuyor.
    - [x] Görüntü başa dönerken sıçramıyor.

- [ ] **G-284** Dansöz oyunun kendi tarzında yeniden yapılsın: dansöz kostümü, akıcı göbek dansı ve gece kulübü müziği — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-284-kulup-dansozu
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `SK_Club_Dancer`, `Anim_Club_Dancer_*`, `MUS_Club_Dancer_Loop`, `Tools/Blender/*dancer*g284.py`, `Tools/UE5/*dancer*g284.py`
  - **Sorun:** (2026-12-29, kullanıcı) Dans ve animasyonlar kötü. Gerçekçi model oyunun çizgisinden çıkıyor: "Bize oyunun içinden ... bir dansöz karakteri lazım", "meyhane kostümü değil dansöz kostümü", "gerçek dansöz gibi dans etsin".
  - **Yapılacak:** Onaylanan taslaktan (mor) oyun modeli kurulur: pullu üst, altın püsküllü kemer, yırtmaçlı uzun etek, altın topuklular, kızıl bukleler. Beş hareket silinip baştan yapılır; dans 120 vuruşluk kulüp ritmine akıcı bir göbek dansı olur. Müzik gece kulübü müziği olur (kullanıcı: "türkücü" gibi olmasın). Etek kumaş hesabıyla dalgalanır, tek parça gibi sallanmaz. Çene kafayla birlikte döner, yamulmaz. Etek tül olur: dizin biraz üstüne kadar astarlı, altı transparan (kullanıcı isteği üzerine, astar kalır).
  - **Bitti sayılır:**
    - [x] Motor resminde kıyafet düzgün; beş harekette beden kıyafetten çıkmıyor.
    - [ ] Dans müziğin temposuna oturuyor; müzik başa sararken kesilmiyor.
    - [x] Kullanıcı görünüşü, dansı ve müziği onayladı.
  - ⚠️ Kısmen: Müzik ölçüldü (32 sn, 120 vuruş, ek yeri pürüzsüz) ve dansla birlikte videoda görüldü; oyunun içinde dinlenmedi.

- [x] **G-285** Oyun, Steam'deki coop oyuncularının gözüyle baştan sona oynansın — ✅ 2026-12-29 · Kişi 3 · d3edf598 · PR #242
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `docs/test/g285/`
  - **Sorun:** (2026-12-29, kullanıcı) Benzer coop oyunların yorumlarından bir oyuncu karakteri çıkarılsın; bu karakter oyunu baştan sona oynayıp beğenmediklerini ve eksik bulduklarını not alsın.
  - **Yapılacak:** Yorumlar okunur, karakter yazılır, oyun onun gözüyle oynanır, notlar ve puan yazılır. Oyunda hiçbir şey değiştirilmez.
  - **Bitti sayılır:**
    - [x] Karakter ve dayandığı yorumlar yazıldı.
    - [x] Oyun menüden roketle kaçışa kadar oynandı; komutla geçilen yerler açıkça yazıldı.
    - [x] Eleştiriler önem sırasıyla, resimleriyle not edildi.

#### Oyuncu notlarından çıkan işler (2026-12-29)

> Kaynak: `docs/test/g285/OYUNCU_NOTLARI.md` ve ekibin kendi listesi. Sahipleri yok, sırayla alınabilir.

##### Kurallar ve denge

- [x] **G-286** Hücreye düşmek oyunu bitirmesin, herkes kendi hücresine kapatılsın — ✅ 2026-12-29 · Kişi 3 · adb9bd9a · PR #244
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Core/GM_PrisonIsland.cpp` (`CheckAllInSolitary`), `Core/RY_PersistTypes.h`, `Activities/SolitaryCell.*`
  - **Sorun:** (2026-12-29, ekip) İki kişiden itibaren herkes aynı anda hücredeyse oyun kaybediliyor ve kayıt siliniyor. Yakalanan herkes 8. odadaki tek hücreye atılıyor.
  - **Yapılacak:** Hücreye düşmekle kaybetme kalkar, kayıt silinmez. Yakalanan oyuncu 8. odaya değil, kendi odasına kapatılır; kapı ve kilit oyunu orada çalışır. Oda ile oyuncu eşleşmesi yoksa eklenir, sekiz oyuncuya yeter.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İki oyuncu aynı anda hücredeyken oyun sürüyor, kayıt duruyor.
    - [x] Her oyuncu kendi odasında kapalı kalıyor, süre bitince ya da kilidi açınca çıkıyor.
    - [x] Sonradan katılan ve kayıttan dönen oyuncunun da kendi odası var.

- [x] **G-287** İlk gece gemi gelmesin, sonra her gece farklı iki gemi gelsin — ✅ 2026-12-29 · Kişi 3 · adb9bd9a · PR #244
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `Core/GM_PrisonIsland.cpp` (`PickNightBoats`), `DT_NightBoats`
  - **Sorun:** (2026-12-29, ekip) Gemiler ilk geceden geliyor, hangi gece kimin geleceği belli değil. Kara Borsa gelmeyince roket parçası ve sandalye alınamıyor.
  - **Yapılacak:** 1. gece iskele boş kalır. 2. geceden başlayarak her gece birbirinden farklı iki gemi gelir, aynı ikili üst üste gelmez. Kara Borsa iki gecede bir kesin gelir (2., 4., 6. gece).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] 1. gece hiç gemi yok.
    - [x] 20 gecelik denemede her gece iki farklı gemi var, Kara Borsa hiç aksamıyor, öteki gemilerin hepsi geliyor.
    - [x] Kayıttan dönünce sıra bozulmuyor.

- [x] **G-288** Gün süresi kısalsın, bir günün döngüsü hesaplansın — ✅ 2026-12-29 · Kişi 3 · 28f31903 · PR #247
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Core/GM_PrisonIsland.h`, `Core/GS_IslandState.h`, `Core/RYEconomy.h`
  - **Sorun:** (2026-12-29, ekip) Bir gün 51 dakika sürüyor: gündüz 36, köprü kontrolü 1, gece 14 dakika. Süreler üç ayrı dosyada yazılı.
  - **Yapılacak:** Yol, iş, kota ve gece süreleri hesaplanır, yeni gündüz ve gece süresi önerilir. Onaydan sonra uygulanır; süreler tek yerden okunur. Kota (G-289) ve kazanç yeni süreye göre ayarlanır.
  - **Bitti sayılır:**
    - [x] Hesap yazıldı, yeni süreleri kullanıcı onayladı.
    - [x] Derleme geçiyor, süreler tek yerden okunuyor.
    - [x] Işık, gemi, gardiyan ve sayaç yeni sürelere uyuyor.

- [x] **G-289** Kota oynayan kişi sayısına göre ayarlansın — ✅ 2026-12-29 · Kişi 3 · adb9bd9a · PR #244
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `Core/RYEconomy.h`, `DT_DailyQuotas`, `DT_QuotaDayScaling`
  - **Sorun:** (2026-12-29, ekip) Tek kişiye 1. gün 20 odun, 10 taş, 16 mısır, 7 balık düşüyor, yetişmiyor. Her ek kişi kotayı %65 artırıyor; kota beşinci güne kadar iki katına çıkıyor.
  - **Yapılacak:** 1'den 8'e kadar her kişi sayısı için bir günde yapılabilecek iş hesaplanır, kota ona göre ayarlanır. Tek kişi de rahatça bitirebilir. Gün süresi (G-288) belli olunca yapılır.
  - **Bitti sayılır:**
    - [x] 1–8 kişi için kota tablosu yazıldı ve gün süresine sığıyor.
    - [x] Oyuncu gün içinde katılınca ya da çıkınca kota doğru değişiyor.
    - [x] Derleme geçiyor.

- [x] **G-290** Gardiyanın düşmesi çok zor olsun — ✅ 2026-12-29 · Kişi 3 · b6cd0f68 · PR #248
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.cpp`, `DT_GuardRules`
  - **Sorun:** (2026-12-29, ekip) Kovalayan gardiyan çok sık tökezliyor: her kovalamada ilk seferinde kesin düşüyor, sonra birkaç saniyede bir %45 ihtimalle yine düşüyor.
  - **Yapılacak:** Kendiliğinden düşme çok ender olur; ihtimal ve aralık tablodan okunur. Oyuncunun kurduğu tuzakların etkisi ayrıca gözden geçirilir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] On kovalamada gardiyan en çok bir kez kendiliğinden düşüyor.
  - **Karar:** (2026-12-29, kullanıcı) Kendiliğinden düşme tamamen kalktı; 15 tam kovalamada hiç düşmedi. Oyuncunun yaptıkları yine düşürür.

- [x] **G-305** Çanta 3 parçayla başlasın, sonuna kadar geliştirince 7, X-Ray çantasıyla 8 parça alsın — ✅ 2026-12-29 · Kişi 3 · adb9bd9a · PR #244
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerStash.*`, `DT_ToolUpgrades`, `UI/` (çanta), `Core/RY_PersistTypes.h`
  - **Sorun:** (2026-12-29, kullanıcı) Çanta hep 4 gözlü; geliştirince göz sayısı değil, bir göze sığan aynı eşya artıyor (1, 2, 3, 5). X-Ray çantası yer eklemiyor.
  - **Yapılacak:** Çanta 3 gözle başlar, her göz bir parça alır. Tezgâhta geliştirdikçe göz artar, son seviyede 7 olur. X-Ray Korumalı Çanta bir göz daha ekler: tam gelişmiş çantayla 8. Sayılar tablodan okunur. Eski kayıtta fazla eşya varsa silinmez, yalnız yenisi girmez.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çanta 3 parçayla başlıyor, son seviyede 7, X-Ray çantasıyla 8 parça alıyor.
    - [x] Çanta penceresi 3'ten 8'e kadar her sayıda düzgün görünüyor.
    - [x] Eski kayıt açılınca eşya kaybolmuyor; misafir oyuncuda da aynı.

##### Anlatma ve tuşlar

- [x] **G-291** İlk oyunda sağ üstte öğretici, Caps Lock ile kapansın — ✅ 2026-12-29 · Kişi 3 · b18067d8 · PR #243
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `UI/`, `Core/RYKeys.cpp`, `Core/RY_SaveGame.h`
  - **Sorun:** (2026-12-29, ekip) Oyun ne yapılacağını söylemiyor: roket, kota, gece çıkışı ve sandalye anlatılmıyor.
  - **Yapılacak:** Oyuna ilk başlayan, yaptığı işe göre sağ üstte kısa yönlendirme görür (yürüme, iş, kota teslimi, kaçak eşya, gece çıkışı, Kara Borsa, roket, sandalye). İsteyen Caps Lock ile kapatıp geçer. Tuş ayarlardan değişebilir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her adım, o iş yapılınca kendiliğinden geçiyor.
    - [x] Caps Lock kapatıyor; kapatan oyuncuya bir daha çıkmıyor.
    - [x] İki oyuncuda her biri kendi adımını görüyor.

- [x] **G-292** Kara Borsa'da her eşyanın ne işe yaradığı yazsın — ✅ 2026-12-29 · Kişi 3 · b18067d8 · PR #243
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `DT_BlackMarket`, `UI/WBP_TradeWindow*`
  - **Sorun:** (2026-12-29, ekip) Pencerede yalnız ad ve fiyat var; sandalyenin roket için olduğu ancak alınca yazıyor.
  - **Yapılacak:** Seçilen eşyanın altında tek cümlelik bilgi durur. Metin tablodan gelir.
  - **Bitti sayılır:**
    - [x] Bütün eşyaların ve roket parçalarının kısa açıklaması var, yazılar kesilmiyor.
    - [x] Yazılan her şey eşyanın gerçekten yaptığı iş.
    - [x] Derleme geçiyor.

- [x] **G-293** Aynı etkileşim aynı tuşla yapılsın — ✅ 2026-12-29 · Kişi 3 · b18067d8 · PR #243
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Core/RYKeys.cpp`, `UI/RYKeyPlaces.cpp`, `Activities/`, `Tactile/`
  - **Sorun:** (2026-12-29, ekip) Kütük [E], sepet [F]; poster [E], okey masası [F]. Fare tuşları bir yerde "Sol Tık", bir yerde "LMB".
  - **Yapılacak:** Bütün etkileşimler bir tabloya dökülür: almak, bırakmak, oturmak, binmek, kullanmak, masadan kalkmak için birer tuş seçilir ve her yerde o kullanılır. Yazılar tek biçim ve Türkçe olur.
  - **Bitti sayılır:**
    - [x] Tablo yazıldı, aynı işi yapan iki farklı tuş kalmadı.
    - [x] Ekranda "LMB", "RMB", "Mouse" yazısı yok.
    - [x] Tuş ayarlardan değişince yazılar da değişiyor.
    - [x] Derleme geçiyor.

- [x] **G-294** Kesilen yazılar düzelsin — ✅ 2026-12-29 · Kişi 3 · b18067d8 · PR #243
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/`
  - **Sorun:** (2026-12-29, ekip) Alarm yazısının sonu kesik ("GEÇİŞ KİLİTLENDİ, GARDİYAN.."), sonuç tablosunda oyuncu adları kesiliyor.
  - **Yapılacak:** Alarm yazısı sığacak biçimde düzenlenir, sonuç tablosunda ad sütunu genişler.
  - **Bitti sayılır:**
    - [x] Alarm yazısının tamamı okunuyor.
    - [x] Uzun Steam adları sonuç tablosunda okunuyor.

- [x] **G-306** "Ana menüye dön" düğmesi "Kaydet ve menüye dön" olsun — ✅ 2026-12-29 · Kişi 3 · b18067d8 · PR #243
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/WBP_MainHUD_Pause.cpp`
  - **Sorun:** (2026-12-29, kullanıcı) Düğme ev sahibinde zaten kaydediyor, ama üstünde yazmıyor; oyuncu ilerlemesi gidecek sanıyor.
  - **Yapılacak:** Duraklatma menüsündeki düğmenin yazısı "KAYDET VE MENÜYE DÖN" olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, yazı düğmeye sığıyor.
    - [x] Düğmeye basıp "Kayıtlı Oyunlar"dan dönünce kalınan yer duruyor.

##### Karakterler ve ışık

- [x] **G-295** Dansöz bizim karakter tarzımıza uysun, güzel kalsın — ✅ 2026-12-29 · Kişi 3 · db84ab6a · PR #251
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `SK_Club_Dancer`, `Tools/Blender/*dancer*g273.py`
  - **Sorun:** (2026-12-29, ekip) "dansöz çok iyi olmuş ama bizim karakter tiplemesine uymuyor". Yüzü ve bedeni gerçekçi, ötekiler karikatür.
  - **Yapılacak:** Yüz, oranlar ve boyama öteki karakterlerin tarzına getirilir, güzelliği korunur. G-284 (kıyafet, dans, müzik) bitince üstüne yapılır; modellemeden önce erken resim gösterilir.
  - **Bitti sayılır:**
    - [x] Satıcılarla yan yana motor resminde aynı oyundan görünüyor.
    - [x] Danslar yeni bedende bozulmuyor.
    - [x] Kullanıcı görünüşü onayladı.

- [x] **G-296** Satıcıların yüzü ışıktan patlamasın, kafa lambası yakın duvarı bembeyaz yapmasın — ✅ 2026-12-29 · Kişi 3 · 0afeed3e · PR #246
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** gemilerdeki lambalar, `Player/` (kafa lambası)
  - **Sorun:** (2026-12-29, ekip) Hippi, Kara Borsa ve dansöz gemisinde satıcının yüzü bembeyaz. Kafa lambası yakındaki duvarda aynı şeyi yapıyor.
  - **Yapılacak:** Tezgâh ışıkları ve kafa lambasının yakın mesafedeki parlaklığı ayarlanır.
  - **Bitti sayılır:**
    - [x] Her satıcının yüzü tezgâhın önünden seçiliyor.
    - [x] Duvarın dibinde kaya dokusu görünüyor, uzağı da hâlâ aydınlatıyor.

- [x] **G-297** Gökyüzü: ayrıntılı yıldızlar, tek güneş, düzgün deniz kenarı — ✅ 2026-12-29 · Kişi 3 · 0afeed3e · PR #246
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Environment/IslandAtmosphereController.*`, `Escape/RocketFlightView.cpp`
  - **Sorun:** (2026-12-29, ekip) Yıldızlar düz beyaz kare. Gökte iki güneş var, alttaki fazla. Akşam "Multiple directional lights…" uyarısı çıkıyor. Uzaya çıkarken denizin kenarı düz çizgi.
  - **Yapılacak:** Yıldızlar parıltılı ve farklı boyda olur. Alttaki güneş kalkar, tepedeki kalır. Güneş ve ay ışığının önceliği ayrılır, uyarı kalkar. Kaçış sahnesinde ufuk yumuşar.
  - **Bitti sayılır:**
    - [x] Gece ve kaçış resimlerinde yıldızlar kare değil.
    - [x] Günün hiçbir saatinde iki güneş görünmüyor.
    - [x] Akşam uyarısı çıkmıyor, gölgeler ve ışık geçişi bozulmadı.
    - [x] Kaçışta denizin kenarı düz çizgi gibi durmuyor.

##### Yerler ve eşyalar

- [x] **G-298** Mısır kulübesinin içi aydınlansın — ✅ 2026-12-29 · Kişi 3 · 209fa124 · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Map_Island_Main` (betikle), `Tools/Blender/build_workzones_g35_farm.py`
  - **Sorun:** (2026-12-29, ekip) Mısır kulübesinin içi çok karanlık.
  - **Yapılacak:** İçeriye uygun bir ışık konur.
  - **Bitti sayılır:**
    - [x] Gündüz ve akşam resminde içerideki eşyalar seçiliyor.
    - [x] Çizim süresi belirgin artmadı.

- [x] **G-299** Hippi teknesinde otların yerine hippi süsleri — ✅ 2026-12-29 · Kişi 3 · adf20dab · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/build_ship_stoner_g50.py`
  - **Sorun:** (2026-12-29, ekip) Teknenin içinde otlar duruyor.
  - **Yapılacak:** Otlar kalkar, yerlerine hippi sembolleri gelir (barış işareti, çiçekler, batik kumaş gibi).
  - **Bitti sayılır:**
    - [x] Teknede ot kalmadı, yerleri boş durmuyor.
    - [x] Yeni süsler ayrıntılı ve öteki eşyalarla aynı tarzda.

- [x] **G-300** Havada kalan eşyalar: soba borusu, balık kulübesindeki toplar, hücre koridoru — ✅ 2026-12-29 · Kişi 3 · c7c38b26 · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_workshop_props_g267.py`, `Tools/Blender/build_workzones_g35_fish.py`, `Map_Island_Main` (betikle)
  - **Sorun:** (2026-12-29, ekip) Mancave'de (gizli atölye) sobanın borusu duvara girmiyor, havada bitiyor. Balık kulübesinde teknenin üstündeki toplar havada. Hücre koridorunda havada halter gibi gri bir şey var.
  - **Yapılacak:** Boru duvara bağlanır, toplar yerine oturur, koridordaki nesne bulunup düzeltilir ya da kaldırılır.
  - **Bitti sayılır:**
    - [x] Üç yerin yakın resminde havada duran bir şey yok.

- [x] **G-301** Hücre kapısı ayrıntılansın — ✅ 2026-12-29 · Kişi 3 · d3288c45 · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** tek kişilik hücrenin kapı modeli
  - **Sorun:** (2026-12-29, ekip) Kapı düz gri, üstünde boş bir sarı plaka var.
  - **Yapılacak:** Kapı yanındaki odalarla aynı kaliteye getirilir, boş plaka kalkar. Kapının nerede kullanılacağı G-286'ya bağlı, ondan sonra yapılır.
  - **Bitti sayılır:**
    - [x] Yakın resimde kapı yandaki odaların kapısıyla aynı kalitede, boş plaka yok.

- [x] **G-302** Helikopterin bıraktığı yükün dokusu düzelsin — ✅ 2026-12-29 · Kişi 3 · 97b05b7a · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_rocket_delivery_g216.py`
  - **Sorun:** (2026-12-29, ekip) Yükün örtüsünde simsiyah bir kare var.
  - **Yapılacak:** Örtünün dokusu onarılır.
  - **Bitti sayılır:**
    - [x] Yükün dört yanından resimde siyah kare ya da bozuk doku yok.

- [x] **G-303** Kantindeki sigaralar uydurma marka taşısın — ✅ 2026-12-29 · Kişi 3 · 1bacee85 · PR #245
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_dorm_canteen_g115.py`, `build_dorm_canteen_g125.py`, `build_smoking_g126.py`, kantin adları
  - **Sorun:** (2026-12-29, ekip) "Samsun" ve "Maltepe" gerçek marka adı.
  - **Yapılacak:** Dünyada hiçbir yerde olmayan, tercihen Türkçe parodi adlar konur. Adlar internetten aranarak kontrol edilir. Paketin resmi de gerçek pakete benzemez.
  - **Bitti sayılır:**
    - [x] Pakette, rafta ve ekranda gerçek marka adı kalmadı.
    - [x] Yeni adların her biri arandı, aynı adda marka bulunmadı.

- [ ] **G-307** Koğuş radyosunun müziği değişsin — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-307-radyo-muzigi
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `SFX_DormRadio_Track`, `Tools/UE5/import_dorm_radio_assets.py`
  - **Sorun:** (2026-12-29, kullanıcı) Radyoda bir şarkıcının kaydı çalıyor, telif sorunu çıkarır.
  - **Yapılacak:** Kullanıcının verdiği yeni parça radyoya konur, başa sararken takılmaz, sesi eskisi kadar olur.
  - **Bitti sayılır:**
    - [x] Oyundaki dosya yeni parça; döngü ölçü başında, ses seviyesi eskisiyle aynı.
    - [ ] Kullanıcı oyunda dinleyip beğendi.
    - [ ] Yayından önce parçanın ticari kullanım hakkı belli (Suno'dan üyeyken indirilmiş dosya).
  - ⚠️ Kısmen: parça oyunda; kullanıcının dinlemesi ve üyeyken indirilmiş dosya bekleniyor (şimdiki, ekran kaydından alınmış).

- [ ] **G-308** Futbolda top sürme kalksın — 🚧 Kişi 3 · 2026-12-29 · feat/k3-g-308-top-surme-kalksin
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Props/SportsBall`, `Sports/COMP_Sports`, `Player/COMP_PrisonerInteraction.cpp`
  - **Sorun:** (2026-12-29, kullanıcı) "futbolda top sürme kalksın". Top koşanın ayağına yapışıyor, sağ tık da topu öne sürüyor (G-188).
  - **Yapılacak:** Top ayağa yapışmaz. Sağ tık yalnız takım arkadaşına pas verir, yanında kimse yoksa bir şey yapmaz. Topa yürüyünce eskisi gibi yuvarlanır.
  - **Bitti sayılır:**
    - [x] Ayağa yapışma ve sağ tıkla sürme kodda ve ekrandaki yazıda yok.
    - [x] Derleme geçiyor.
    - [ ] Kullanıcı oyunda denedi.
  - ⚠️ Kısmen: main'de; oyunda denenmedi, kullanıcının denemesi bekleniyor.

##### Başlangıç ve son (2026-12-29, kullanıcı)

- [x] **G-309** Oyun, adaya gelişin sinematiğiyle başlasın — ✅ 2026-12-29 · Kişi 3 · 44c57ac1 · PR #252
  - **Sahip rolü:** Kişi 1 · **Boyut:** L · **Dosyalar:** yeni `Intro/`, `Core/GM_PrisonIsland.cpp`, `Core/COMP_PreGame`, `Environment/IslandAtmosphereController`
  - **Sorun:** (2026-12-29, kullanıcı) Oyun başlayınca oyuncu neden adada olduğunu, ne yapacağını bilmiyor.
  - **Yapılacak:** Akşamüstü gemiyle sahile gelinir, kaç oyuncu varsa o kadar mahkum indirilir. Gardiyan altyazıyla anlatır (sesi yok): suçları yüzünden buradalar, her gün mısır, odun, balık ve kaya toplayacaklar, değerli eşyaları teslim edecekler. Sonra sırayla X-ray'den geçilir, köprüden avluya yürünür, hücrelere konulur. Bu sırada oyuncular yürümez, yalnız izler.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İki oyuncuyla: ikisi de aynı anda aynı sahneyi görüyor, sahnede iki mahkum var, sonunda herkes kendi hücresinde.
    - [x] Her bölümün resmi: gemi, sahil, X-ray, köprü, avlu, hücre.
    - [x] Kayıttan dönünce ve sonradan katılınca sahne oynamıyor, oyun başlıyor.

- [x] **G-310** Hücrede mektup ve maymuncuk, ilk iş kilidi açmak — ✅ 2026-12-29 · Kişi 3 · 44c57ac1 · PR #252
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** yeni `Intro/CellLetter`, `Activities/SolitaryCell.*`, `Core/PS_Prisoner.h`, `Core/RY_PersistTypes.h`
  - **Sorun:** (2026-12-29, kullanıcı) Kilit oyunu ancak ceza yiyince görülüyor, oyunun başında kimse öğretmiyor.
  - **Yapılacak:** Herkesin hücresinde küçük bir mektup durur, içinden maymuncuk çıkar. Maymuncuk ele alınmaz, kilit açma öğrenilmiş sayılır ve bir daha gerekmez. İlk iş, hücrenin kilidini kilit oyunuyla açmaktır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Mektup okunmadan kilit açılamıyor, okununca açılıyor; sonraki cezalarda mektup gerekmiyor, kayıttan sonra da.
    - [x] Mektubun yazısı ekrana sığıyor, kullanıcının metni aynen duruyor.

- [x] **G-311** Gizli atölyede tahtanın yanında ikinci not — ✅ 2026-12-29 · Kişi 3 · 44c57ac1 · PR #252
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** yeni `Intro/CellLetter`, gizli atölye haritası (betikle)
  - **Sorun:** (2026-12-29, kullanıcı) Gemilerin gece geldiğini ve roketin nasıl yapılacağını kimse söylemiyor.
  - **Yapılacak:** Planların asılı olduğu tahtanın yanında bir not bulunur: gece gemiler gelir, ağır balıklar hazine yutmuş olabilir, tarlada şifalı otlar, madende elmaslar var; bunlar X-ray'den gizlice geçirilip gece satılır, roket yapılır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Not atölyede görünüyor, [E] ile okunuyor.

- [x] **G-312** Kaçışın iki sonu olsun — ✅ 2026-12-29 · Kişi 3 · 44c57ac1 · PR #252
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Escape/RocketFlight.*`, `Escape/RocketFlightView.*`, `Escape/RocketSiteBase.*`, `UI/WBP_MatchEndBase`
  - **Sorun:** (2026-12-29, kullanıcı) Kaçış tek türlü bitiyor, arkada adam bırakmanın bir sonucu yok.
  - **Yapılacak:** Herkes roketteyse roket uzaya çıkar, yıldızların arasından süzülür, hızlanır, uyarı sesi verir ve aya çakılır. Bir kişi bile binmediyse biraz yükselir ve infilak eder.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İki oyuncuyla: ikisi de binince ay sonu, biri kalınca infilak sonu oynuyor; iki makine de aynı sonu görüyor.
    - [x] İki sonun resimleri: uzay, uyarı, ay, çakılma, infilak.

- [x] **G-313** F10 panelinde "ROKETİ KUR" tuşu geri gelsin — ✅ 2026-12-30 · Kişi 3 · a7507f25 · PR #253
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/WBP_AdminPanel.cpp`
  - **Sorun:** (2026-12-30, kullanıcı) Tuş kaybolmuş. Yerinde duruyor ama üstünde "ZAMANI DURDUR" yazıyor: G-225'te bir tuş kalkınca sıra kaydı, zaman yazısı roket tuşuna yazılıyor.
  - **Yapılacak:** Yazı sıra numarasına göre değil, tuşun işine göre seçilsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Panelde "ROKETİ KUR" yazıyor, basınca roket tamamlanıyor.
    - [x] "ZAMANI DURDUR" basınca "ZAMANI BAŞLAT" oluyor.

- [x] **G-314** Geliş sahnesinde X-ray'in içinden geçsinler, bankın üstüne çıkmasınlar — ✅ 2026-12-30 · Kişi 3 · 7cb806ff · PR #254
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Intro/IntroScene.cpp`
  - **Sorun:** (2026-12-30, kullanıcı) Sahnedeki figürler X-ray'in içinden değil üstünden geçiyor, avluda da bankın üstüne çıkıp iniyor.
  - **Yapılacak:** Yol X-ray kapısının içinden geçsin, bankın yanındaki boş yoldan gitsin. Figürler eşyanın üstüne çıkamasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] X-ray'in içinden, yerden yürüyorlar.
    - [x] Avluda ve öteki yerlerde hiçbir eşyanın üstüne çıkmıyor, içinden geçmiyorlar.

- [x] **G-315** Geliş sahnesinde mahkumlar gemiye sığsın, koğuşa kadar kelepçeli yürüsünler — ✅ 2026-12-30 · Kişi 3 · cefc873f · PR #255
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Intro/IntroScene.cpp`, `Intro/IntroPuppet.*`, `Content/Art/Props/Handcuffs/`
  - **Sorun:** (2026-12-30, kullanıcı) Gemideki kişi sayısı artınca modeller geminin dışına taşıyor. Mahkumlar gemiden elleri serbest iniyor.
  - **Yapılacak:**
    - Ön güvertedeki yerler geminin gerçek ölçülerine göre yeniden dizilir: küpeşteye, su topuna ve ırgata değmeden sekiz kişi.
    - Mahkumların elleri önde kelepçeli olur; gemide, iskelede, konuşmada, X-ray'de, köprüde, avluda ve hücrelerine girene kadar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Sekiz mahkumla kimse gemiden taşmıyor, gemideki eşyaların içinden geçmiyor.
    - [x] Bütün sahnede eller kelepçeli, zayıf ve şişman bedende de düzgün duruyor.

- [x] **G-316** Temel ve doku denetimi: ölü kod, kullanılmayan varlıklar, ilk haftalardan kalan dokular — ✅ 2026-12-30 · Kişi 3 · 2607cf8a · PR #256
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Source/RocketYard/Cave/`, `WorkStations/*Mine*`, `UI/WBP_*MiniGame*`, `Core/`, `Player/`, `Content/Art/`, `Tools/UE5/asset_audit_g316.py`
  - **Sorun:** (2026-12-30, kullanıcı) Oyunun temeli ve haritası ilk günlerde atıldı, çoğu şey sonradan yenilendi ama eskiden kalanlar duruyor. Tarama (`Tools/UE5/asset_audit_g316.py`, çalışan oyunda malzeme sayımı ve üç kod denetimi) şunu gösterdi:
    - 4429 varlığın 417'si (815 MB) hiçbir yerden kullanılmıyor.
    - Eski maden ve mağara sınıfları (yaklaşık 13.000 satır) ile eski 2B iş pencereleri (yaklaşık 2.300 satır) hâlâ derleniyor ama oyunda yok; lekeli eski dokuların çoğu yalnız bu koddan geliyor.
    - Oyunda hâlâ görünen eski dokular: zar masası, kıyıya vuran fıçı, tuvalet sandalyesi, avlu boyası, tarla ürünleri, el feneri, kontrol konsolu.
    - Kodda küçük hatalar: taşıma RPC'leri korumasız, bayılma sunucuda uygulanmıyor, duraklatma menüsünden çıkınca oda açık kalıyor, bağlantı kopunca host menüye düşebiliyor, host gündüz dün gecenin teknelerini görüyor, kota malı oyuncu sayısı değişince kayboluyor.
  - **Yapılacak:**
    - Oyunda olmayan eski sınıflar, onlara bağlı RPC'ler, test haritaları, tablolar ve varlıklar silinir.
    - Kullanılmayan varlıklar silinir; tarama betiği depoda kalır.
    - Oyunda görünen eski dokular oyunun bugünkü tarzında yenilenir; gereksiz büyük dokular küçültülür.
    - Denetimde doğrulanan kod hataları düzeltilir. F10 yönetici paneli herkese açık kalır (G-104 kararı).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ada ekransız açılıyor; günlükte yüklenemeyen varlık ya da derlenmeyen malzeme yok.
    - [x] Tarama yeniden çalışınca kullanılmayan varlık kalmıyor (bilerek bırakılanlar raporda yazılı).
    - [x] Yenilenen dokuların önce/sonra resimleri `docs/test/g316/` içinde.

- [x] **G-317** Misafir istemcisine karşı üç koruma: eller yukarı engeli, RPC sıklık sınırı, kasa mesafesi — ✅ 2026-12-30 · Kişi 3 · 9ca23369 · PR #257
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Player/COMP_PrisonerInteraction.cpp`, `Player/COMP_PrisonerTools.cpp`, `Player/COMP_PrisonerStash.cpp`, `Core/PC_PrisonerController.cpp`
  - **Sorun:** (2026-12-30, G-316 denetimi) Değiştirilmiş bir istemci eller yukarıdayken etkileşebiliyor, itebiliyor, alet sallayıp değiştirebiliyor; `Server_TryInteract` ve `Server_BuyBlackMarketItem` istenen sıklıkta çağrılabiliyor; ortak kasaya her yerden para yatırılabiliyor.
  - **Yapılacak:** Sunucu bu dört RPC'de eller yukarıyı reddeder; etkileşim ve kara borsa alımına sunucuda bekleme süresi konur; kasaya yatırmada sunucu kendi ölçtüğü mesafeye bakar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ada ekransız açılıyor, günlükte yeni hata yok.
    - [x] Tek oyuncuda etkileşim, alet ve kasaya yatırma eskisi gibi çalışıyor.
  - Not: teknede kasaya yatırmayı kullanıcı denedi (2026-12-30), çalışıyor. Eller yukarı engeli bir aramada denenmedi.

- [ ] **G-318** Oyunun sesleri yenilensin: dinleme sayfasındaki seçimler oyuna — 🚧 Kişi 3 · 2026-12-30 · feat/k3-g-318-sesler
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `SourceArt/Audio/`, `Content/Audio/`, `Tools/Audio/`, `Environment/IslandAmbienceDirector.*`
  - **Sorun:** (2026-12-30, kullanıcı) "oyundaki bütün sesleri yenilememiz lazım". 101 ses bir dinleme sayfasında hazır paketlerden seçeneklerle dinlendi; kullanıcı 55 ses için seçenek seçti, 22 ses kalsın dedi, 22 sesin seçeneklerini beğenmedi, orman rüzgârı ile gece böceklerinin kaldırılmasını istedi.
  - **Yapılacak:** Seçilen kayıtlar aynı dosya adlarıyla, eski dosyanın uzunluğuna ve ses düzeyine uyacak biçimde kesilip oyuna alınır; kaynakları `SourceArt/Audio/CREDITS.md` içine yazılır. Rüzgâr ve böcek sesi oyundan kaldırılır. Beğenilmeyenler için dinleme sayfasına yeni seçenekler konur (yapay zekâ örneği yok, yalnız hazır paket).
  - ⚠️ Kısmen: sesler oyuna alındı (maden asansörü artık yürürken seçilen vinç sesini çalıyor; eskiden yapay bir tıkırtı vardı). İkinci tur: 22 sesi kullanıcı kendisi bulup gönderiyor; kum adımı, asansör zili, çekiç vuruşu, balık vurması, köstebek çıkması, akşam sireni, sigara (çakmak, çekme, üfleme), küçük kazanma, büyük ikramiye, doldurma, bozuk para, toprak süpürgesi roket çakılması ve dansöz ile dayı müzikleri (dansları parçaların temposuna uyduruldu) alındı; beklenen son 7 ses G-345 ile gerçek kayıtlardan kondu. Gönderilenlerin kaynak sayfası `CREDITS.md` içinde eksik. Kalan bir de oyunda dinleme.
  - **Bitti sayılır:**
    - [x] Seçilen 55 sesin dosyaları değişti, kaynakları yazıldı.
    - [x] Orman rüzgârı ve gece böcekleri oyunda çalmıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
    - [x] Beğenilmeyen seslere yeni seçenekler dinleme sayfasında.
    - [ ] Kullanıcı yeni sesleri oyunda dinledi.

- [ ] **G-319** Oyunun sesleri çok yüksek: genel seviye düşsün — 🚧 Kişi 3 · 2026-12-30 · feat/k3-g-319-ses-seviyesi
  - ⚠️ Kısmen: seviye 1,0'dan 0,3'e indi (`Tools/UE5/set_sound_level_g319.py` içindeki LEVEL). Kalan: kullanıcının oyunda dinlemesi.
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Audio/Classes/`, `Core/RYSettingsTest.cpp`
  - **Sorun:** (2026-12-30, kullanıcı) "mevcut seslerin de seviyesini oyunda azalt böyle çok fazla".
  - **Yapılacak:** Ortam, efekt, adım ve müzik ses sınıflarının ana seviyesi düşürülür; ayarlardaki sürgüler aynı kalır. Oyuncuların konuşma sesi değişmez.
  - **Bitti sayılır:**
    - [x] Dört ses sınıfının seviyesi düştü, ayar sürgüleri bunun üstünde çalışıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
    - [ ] Kullanıcı oyunda dinledi, seviye uygun.

- [ ] **G-320** Çalar saatin zili duyulmuyor — 🚧 Kişi 3 · 2026-12-30 · feat/k3-g-318-sesler-2
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/CaveOddityShop.cpp`
  - **Sorun:** (2026-12-30, G-318 sırasında bulundu) Çalar saat zili, olmayan `/Game/Audio/Mine/` klasöründe arıyordu; saat çalarken ses çıkmıyordu.
  - **Yapılacak:** Yol, zilin gerçek yerine (`/Game/Audio/Environment/`) çevrilir.
  - **Bitti sayılır:**
    - [x] Koddaki bütün ses yolları var olan dosyalara gidiyor, derleme geçiyor.
    - [ ] Oyunda çalar saat çalarken zil duyuluyor.

##### Kullanıcının listesi (2026-12-31)

Sesler, yerler, gemiler ve gardiyanlar üzerine istekler. Hiçbirine henüz başlanmadı.

- [x] **G-321** Su sesi yalnız kıyıda duyulsun ve her yerde kısılsın — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Environment/IslandAmbienceDirector.*`
  - **Sorun:** (2026-12-31, kullanıcı) "avluda su sesi geliyor gelmesin", "roketin olduğu yerde de su sesi geliyor, alanını düzelt", "su sesi çok fazla, her yerde kıs". Kodda deniz sesi açık havada hiç sıfıra inmiyor: `UpdateTargets` her yerde en az 0,15 veriyor, 40 m ötedeki su da sayılıyor.
  - **Yapılacak:** Alt sınır kalkar, ses gerçekten kıyıya yakınken başlar. Avluda, koğuşta ve roketin olduğu yerde sıfır olur. Kıyıdaki ve iskeledeki seviye de düşer.
  - **Bitti sayılır:**
    - [x] Avluda, koğuşta ve roketin yanında su sesi yok.
    - [x] Kıyıda ve iskelede eskisinden belirgin biçimde kısık.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-322** Kum adımı sesi kullanıcının gönderdiği kayda benzesin — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-321-ada-ses
  - ⚠️ Kısmen (PR #267): beş adım kayıttan yeniden kesildi, perde oynaması azaltıldı. Kullanıcının oyunda dinlemesi kaldı.
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Audio/build_chosen_sounds_g318.py`, `Content/Audio/Player/Footsteps/`
  - **Sorun:** (2026-12-31, kullanıcı) "Kum adımı sesi çok kötü olmuş, attığım ses ile alakası yok". Kayıttan beş kısa parça (0,32 s) kesildi, düzeyi çok yükseltildi; oyunda ayrıca perde her adımda değişiyor. Hangisinin sesi bozduğu henüz bilinmiyor.
  - **Yapılacak:** Kayıt ve oyundaki hâli yan yana karşılaştırılır. Adımlar bütün hâliyle, doğal uzunluğunda ve temiz yerlerden yeniden kesilir; perde oynaması kumda azaltılır.
  - **Bitti sayılır:**
    - [ ] Kullanıcı kayıtla oyundaki adımı dinledi, benziyor dedi.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-323** Koğuştaki bağlama çalınabilsin — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-330-gemiler-calgilar
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/`, `Tools/Blender/build_dorm_cell_decor_g47.py`
  - **Sorun:** (2026-12-31, kullanıcı) "bağlama çalınabilir olacak". Bağlama hücrede yalnız süs, hücrenin eşya modeliyle birleşik.
  - **Yapılacak:** Bağlama ayrı bir eşya olur. [E] ile alınıp oturularak ya da ayakta çalınır; tuşlar notaları verir, tel sesi gerçekçi olur. Çalınanı yakındaki oyuncular duyar, çalan karakterin eli hareket eder. Nota isteği sunucudan geçer (sahiplik, mesafe, sıklık).
  - ⚠️ Kısmen: gerçek bağlama kaydı oyunda (fcerim, CC0), notalar iki oyuncuda da çalışıyor. Kalan: sesin oyunda kulakla dinlenmesi.
  - **Bitti sayılır:**
    - [x] Bağlama alınıp çalınıyor, bırakılınca yerine dönüyor.
    - [ ] İki oyuncuda: öteki oyuncu sesi duyuyor, hareketi görüyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-324** Koğuştaki dart oynanabilsin — ✅ 2026-12-31 · Kişi 3 · 942bb171 · PR #269
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/`, `Tools/Blender/build_dorm_cell_decor_new_g60.py`
  - **Sorun:** (2026-12-31, kullanıcı) "koğuştaki dart oynanabilir olsun". Dart tahtası hücrede duvar süsü.
  - **Yapılacak:** Tahtanın önünde [E] ile oyuna girilir. Nişan ve atış elle yapılır, oklar tahtada saplı kalır, puan tahtanın yanında görünür. Birkaç oyuncu sırayla oynar. Atışı ve puanı sunucu hesaplar.
  - **Bitti sayılır:**
    - [x] Ok atılıyor, saplandığı yer ve puan doğru.
    - [x] İki oyuncu sırayla oynadı, ikisi de aynı oku ve puanı gördü.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-325** Dağa rüzgâr türbini: adanın elektriği oradan gelsin — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** yeni `Tools/Blender/` modeli, ada haritası (betikle), `SM_PowerPole`
  - **Sorun:** (2026-12-31, kullanıcı) "dağda bir yere rüzgâr türbini ekle, elektrik oradan gelsin, elektrik direklerine bağla kabloyu".
  - **Yapılacak:** Dağın görünen bir yerine kanatları dönen, oyunun tarzında ayrıntılı bir türbin konur. Kablo türbinden en yakın direğe iner, direkler arasındaki hat kesintisiz olur.
  - **Bitti sayılır:**
    - [x] Türbin dağda duruyor, kanatları dönüyor, içinden geçilmiyor.
    - [x] Kablo türbinden direklere havada kopmadan gidiyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-326** Gözetleme kulesi ayrıntılansın, dönen ışık projektörün kendisinden çıksın — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `SM_GuardWatchtower`, `Tools/Blender/build_roadside_g36_posts.py`, `Environment/IslandAtmosphereController.*`
  - **Sorun:** (2026-12-31, kullanıcı) "modelini detaylandır, giriş kısmı falan yok; üstündeki dönen ışıkta ışık kaynaktan gelmiyor, ışık kaynağı da dönmüyor, sadece ışık hareket ediyor". Kodda yalnız ışık dönüyor, projektörün modeli kulenin sabit parçası.
  - **Yapılacak:** Kuleye merdiven, kapı, korkuluk ve iç ayrıntı eklenir. Projektör ayrı bir parça olur; ışık onun camından çıkar ve ikisi birlikte döner.
  - **Bitti sayılır:**
    - [x] Kulenin girişi ve ayrıntıları var.
    - [x] Gece ışık projektörün camından çıkıyor, projektör ışıkla birlikte dönüyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-327** Adadaki yön tabelası kalksın — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** ada haritası (betikle), `SM_RoadSignpost`
  - **Sorun:** (2026-12-31, kullanıcı) "adadaki yön tabelasını kaldır".
  - **Yapılacak:** Yön tabelaları haritadan kaldırılır, başka yerde kullanılmıyorsa modeli de silinir.
  - **Bitti sayılır:**
    - [x] Adada yön tabelası yok, yerinde boşluk ya da görünmez engel kalmadı.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-328** Koğuşun betonundaki yarım sıra çizgileri kalksın — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-321-ada-ses
  - ⚠️ Kısmen (PR #267): avludaki sarı yarım sıra çizgileri (`Dorm_Yard_Markings`) kaldırıldı, avlu resminde yok. Koğuşun içindeki zemin ve duvarlar resimlenmedi; kullanıcı başka bir çizgiyi kastettiyse söylemeli.
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_dorm_surfaces_g47.py`, `Content/Art/DormIsland/`
  - **Sorun:** (2026-12-31, kullanıcı) "koğuş betonunda yarım sıra çizgileri var, kalksın". Çizgilerin hangi yüzeyde olduğuna oyunda bakılacak.
  - **Yapılacak:** Çizginin dokudan mı modelden mi geldiği bulunur, beton düz ve tek parça görünür.
  - **Bitti sayılır:**
    - [ ] Koğuşun zemininden ve duvarlarından alınan resimlerde yarım kalan çizgi yok.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-329** Hücre kapısı açılınca kaybolmasın, kızakta kayarak açılıp kapansın — ✅ 2026-12-31 · Kişi 3 · d403fc22 · PR #266
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/SolitaryCell.*`, hücre kapısı modeli
  - **Sorun:** (2026-12-31, kullanıcı) "hücre kapıları açıldıktan sonra kayboluyor; kızaklı açılır kapanır ver, kaybolmayan kapı modelle". Kapı bugün 130 cm kayıp sonra bilerek gizleniyor (`SolitaryCell.cpp`, G-62).
  - **Yapılacak:** Üst ray, tekerlek ve alt kızakla yeni kapı modellenir. Açılınca yandaki sabit parmaklığın önünde görünür durur, kapanırken aynı yoldan geri gelir. Çarpışması da kapıyla birlikte kayar.
  - **Bitti sayılır:**
    - [x] Kapı açıkken görünüyor, titreme ya da iç içe geçme yok.
    - [x] Açılıp kapanırken iki oyuncuda aynı görünüyor, yol kapanmıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-330** Karaborsa gemisi: dümen odası doğru yöne baksın, koltuk ve dürbün gibi eşyalar kullanılsın — ✅ 2026-12-31 · Kişi 3 · 942bb171 · PR #269
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/build_ship_blackmarket_g50.py`, `AI_And_Events/BlackMarketShipBase.*`
  - **Sorun:** (2026-12-31, kullanıcı) "karaborsa gemisinin dümen odası ters tarafa bakıyor, düzenle; koltuk, dürbün gibi eşyalara etkileşim ekle".
  - **Yapılacak:** Dümen odası geminin gidiş yönüne çevrilir, çarpışması ve tüccarın yolu ona göre düzelir. Koltuklara oturulur, dürbünle uzağa bakılır.
  - **Bitti sayılır:**
    - [x] Dümen ve camlar geminin önüne bakıyor.
    - [x] Koltuğa oturulup kalkılıyor, dürbünden bakılıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-331** Mafya gemisi: koltuklara oturulsun, masadaki paralar kalksın — ✅ 2026-12-31 · Kişi 3 · 942bb171 · PR #269
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/build_ship_mafia_g50.py`, `AI_And_Events/PirateBoatBase.*`
  - **Sorun:** (2026-12-31, kullanıcı) "mafya gemisine de etkileşim ekle, koltuklara oturulabilsin, masa üstünde duran paralar kalksın".
  - **Yapılacak:** Koltuklara oturma eklenir, gemideki uygun eşyalar kullanılabilir olur. Masanın üstündeki paralar modelden çıkarılır.
  - **Bitti sayılır:**
    - [x] Koltuklara oturulup kalkılıyor.
    - [x] Masada para yok.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-332** Kumar gemisindeki koltuklara oturulsun — ✅ 2026-12-31 · Kişi 3 · 942bb171 · PR #269
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `AI_And_Events/CasinoShipBase.*`, `Tools/Blender/build_ship_casino_g50.py`
  - **Sorun:** (2026-12-31, kullanıcı) "kumar gemisindeki koltuklar oturulabilir olsun".
  - **Yapılacak:** Oyun masalarının dışındaki bütün koltuk ve kanepelere oturma eklenir; öteki gemilerle aynı ortak parça kullanılır.
  - **Bitti sayılır:**
    - [x] Koltukların hepsine oturulup kalkılıyor, iki oyuncu aynı yere oturamıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-333** Kumar gemisindeki piyano çalınsın — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-330-gemiler-calgilar
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Activities/`, `Tools/Blender/build_ship_casino_g50.py`
  - **Sorun:** (2026-12-31, kullanıcı) "piyano çalınabilir olsun, piyano sesleri gerçekçi olsun".
  - **Yapılacak:** [E] ile piyanonun başına oturulur, tuşlar notaları çalar, basılan tuş modelde iner. Sesler gerçek piyano kaydından alınır. Yakındakiler duyar. Bağlama ile aynı çalma sistemi kullanılır (G-323).
  - ⚠️ Kısmen: gerçek piyano kaydı oyunda (VSCO 2, CC0), notalar iki oyuncuda da çalışıyor. Kalan: sesin oyunda kulakla dinlenmesi.
  - **Bitti sayılır:**
    - [x] Piyano çalınıyor, sesler gerçek kayıttan, kaynağı `CREDITS.md` içinde.
    - [ ] İki oyuncuda: öteki oyuncu çalınanı duyuyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-334** Kumar gemisine müzik
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/CasinoShipBase.*`, `Content/Audio/Casino/`
  - **Sorun:** (2026-12-31, kullanıcı) "kumar gemisine müzik eklenecek, ben sana atarım". ⏳ Parçayı kullanıcı gönderecek.
  - **Yapılacak:** Gelen parça döngüye kesilir, gemide mekânın içinden gelir. Piyano çalınırken kısılır.
  - **Bitti sayılır:**
    - [ ] Müzik gemide çalıyor, uzaklaşınca kesiliyor, başa sararken takılmıyor.
    - [ ] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-335** İskeledeki kamp ateşi kalksın — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** ada haritası (betikle)
  - **Sorun:** (2026-12-31, kullanıcı) "iskeledeki kamp ateşi kalksın".
  - **Yapılacak:** Ateş; modeli, ışığı, dumanı, sesi ve çarpışmasıyla birlikte kaldırılır.
  - **Bitti sayılır:**
    - [x] İskelede ateş, ışığı ve çıtırtısı yok.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-336** Gardiyanın ışığı duvardan geçmesin, duvarın arkasındakini görmesin — ✅ 2026-12-31 · Kişi 3 · PR #270
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `AI_And_Events/AI_GuardPatrol*.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "gardiyan duvarın arkasına ışık tutabiliyor ve ışığı duvardan geçebiliyor". Fenerin gölgesi hız için kapatılmış (F7-07), bu yüzden ışık duvarı tanımıyor.
  - **Yapılacak:** Işık duvarda kesilir: yalnız oyuncuya yakın gardiyanın fenerine gölge verilir ya da ışığın boyu önündeki engele göre kısalır. Gardiyan duvarın arkasındaki oyuncuya dönüp ışık tutmaz.
  - **Bitti sayılır:**
    - [x] Duvarın arkasına ışık geçmiyor.
    - [x] Gardiyan duvarın arkasındaki oyuncuya tepki vermiyor.
    - [x] Gece hızı önce ve sonra ölçüldü, belirgin düşmedi.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
  - **Ölçüm:** Gece avluda kare süresi önce 9,3 ms, sonra 9,3 ms. En yakın gardiyanın feneri gölgeli; ötekilerin ışığı önündeki engelde bitiyor.

- [x] **G-337** Gardiyanların rotaları ve tepkileri yenilensin — ✅ 2026-12-31 · Kişi 3 · PR #270
  - **Sahip rolü:** Kişi 1 · **Boyut:** L · **Dosyalar:** `AI_And_Events/AI_GuardPatrol*.cpp`, `GuardWays`, `GuardRules`, `RYGuardDirectorSubsystem`
  - **Sorun:** (2026-12-31, kullanıcı) "gardiyanların rotaları ve tepkileri düzeltilecek, yenilenecek". Hangi davranışların bozuk olduğu tek tek yazılmadı.
  - **Yapılacak:** Önce bütün rotalar ve tepkiler oyunda izlenip kısa bir liste çıkarılır: takılma, boş yere dönme, geç ya da haksız tepki. Rotalar avlu, koğuş, köprü ve ada için yeniden çizilir; görme, duyma, uyarma, kovalama ve vazgeçme adımları anlaşılır olur.
  - **Bitti sayılır:**
    - [x] Bulunan sorunların listesi maddeye yazıldı, hepsi düzeldi.
    - [x] Gardiyan bir tam gün ve gece boyunca takılmadan dolaştı.
    - [x] İki oyuncuyla uyarma, kovalama ve vazgeçme denendi.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
  - **Bulunan sorunlar (hepsi düzeldi):**
    1. Ana adada tek gardiyan vardı, gününün %38'i yolda ve uzaktaki molada geçiyordu. Artık üç kişiler: tarla, iskele, odunluk ile maden girişi. Aynı anda yalnız biri molada.
    2. Yollar eski adaya göreydi; çit, kaya ve dağ yolu kesiyordu. Yollar bugünkü araziye göre yeniden çizildi, engel varsa ulaşabildiği yoldan gidiyor.
    3. Geceleri üç nokta arasında dönüyordu. Artık her birinin gündüz, akşam ve gece için ayrı turu var.
    4. Kovalarken oyuncunun yerini duvar arkasından da biliyordu. Artık son gördüğü yere koşuyor, orada arıyor, bulamazsa vazgeçiyor.
    5. Adımı, cebin sesini ve yakındakini duvardan duyuyordu; üst aramasını duvarın arkasından yapıyordu.
    6. Eğilen oyuncuya bakarken başının üstüne bakıyordu.
    7. Bir anda dönüyordu. Artık önce başı, sonra gövdesi dönüyor; yürürken sağa sola bakıyor.
    8. Birini görünce tek başınaydı. Artık düdük çalıp yakındaki bir gardiyanı çağırıyor.
  - **Ölçüm (bir tam gün, bir gardiyanın 30 m yakında olduğu süre, önce → sonra):** odunluk %35 → %95, tarla %22 → %49, iskele %33 → %85, maden girişi %13 → %58.

- [ ] **G-338** Dağın dokusu ve mağarada roketin olduğu bölümün duvarları ayrıntılansın — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-321-ada-ses
  - ⚠️ Kısmen (PR #267): dokular yenilendi, resimlere bakıldı. Hız önce ve sonra ölçülmedi.
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** dağ ve mağara malzemeleri, `Tools/Blender/`
  - **Sorun:** (2026-12-31, kullanıcı) "dağ texture detaylanacak, mağara içi de, roketin bulunduğu kısmın duvarları da".
  - **Yapılacak:** Kaya dokusu yakından da ayrıntılı olur: katman, çatlak, yosun ve ton farkı; uzaktan tekrar eden desen görünmez. Hız önce ve sonra ölçülür.
  - **Bitti sayılır:**
    - [x] Dağ yakından ve uzaktan, roket bölümünün duvarları içeriden resimlendi; ayrıntılı ve tekrarsız.
    - [ ] Hız belirgin düşmedi.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-339** Mancave kapısındaki kayalar: bozuk doku düzelsin, üstten boşluğa düşülmesin — ✅ 2026-12-31 · Kişi 3 · 7a35d049 · PR #267
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_workshop_rock_g268.py`, gizli atölye haritası (betikle)
  - **Sorun:** (2026-12-31, kullanıcı) "mancave kapısının orada kayalarda texture bozuk, kapının üzerinde düz görünüyor, üstten boşluğa düşülüyor". Mancave, madendeki gizli atölye.
  - **Yapılacak:** Kapının üstündeki ve yanındaki kayalar yeniden örülür, dokusu gerilmez. Üstündeki açıklık kapanır, çarpışması tam olur.
  - **Bitti sayılır:**
    - [x] Kapının çevresindeki kayalarda gerilmiş ya da düz doku yok.
    - [x] Kapının üstünden boşluğa düşülemiyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-340** Tuktuk X-Ray'den geçip adaya giremesin — ✅ 2026-12-31 · Kişi 3 · d403fc22 · PR #266
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `WorkStations/Tuktuk.*`, `AI_And_Events/CheckpointWall.*`, `AI_And_Events/BridgeDetectorGate.*`
  - **Sorun:** (2026-12-31, kullanıcı) "tuktuk xrayden adaya doğru geçemesin".
  - **Yapılacak:** X-Ray'in geçidinde tuktuku durduran, yürüyen oyuncuyu geçiren bir engel olur (dar geçit ya da kısa babalar). Engeli sunucu da uygular. Tuktukla taşınan kota yükünün yolu bozulmaz.
  - **Bitti sayılır:**
    - [x] Tuktuk iki yönden de X-Ray'den geçemiyor, yürüyen oyuncu geçiyor.
    - [x] Tuktuk engelde sıkışıp kalmıyor, geri çıkabiliyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

##### Kullanıcının seçtiği iş eğlenceleri (2026-12-31)

- [x] **G-341** Mısır: köstebek koçanı alttan çeksin, onunla çekişilsin — ✅ 2026-12-31 · Kişi 3 · 8fd5bbad · PR #268
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `WorkStations/CornPull.*`, `WorkStations/FarmCropPlot.*`, `DT_CornPull`
  - **Sorun:** (2026-12-31, kullanıcı) Mısır toplamak balık kadar eğlenceli değil. "mısırda karşı koyanı ekle".
  - **Yapılacak:** Bazı koçanlar çekilince geri çeker: alttan köstebek asılmıştır. Oyuncu kazanırsa köstebek koçanla birlikte eline gelir, tokatlanır ve o gün çaldıklarını tükürür. Kaybederse köstebek koçanı alıp kaçar. Sayılar `DT_CornPull` tablosunda, sonucu sunucu hesaplar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çekişme kazanılıyor ve kaybediliyor; kazanınca köstebek tokatlanıyor ve çaldıklarını veriyor.
    - [x] İki oyuncuda da aynı görünüyor.

- [x] **G-342** Odun: ağaçta arı kovanı; arılar kovalasın, kovan fırlatılsın — ✅ 2026-12-31 · Kişi 3 · 8fd5bbad · PR #268
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `WorkStations/ChoppableTree.*`, `WorkStations/CaveOddity*`, yeni kovan sınıfı ve modeli
  - **Sorun:** (2026-12-31, kullanıcı) Odun kesmek balık kadar eğlenceli değil. "odunda sürpriz ve birine kullanımı ekle".
  - **Yapılacak:** Bazı ağaçlarda kesmeden önce görülen bir arı kovanı olur. Dikkatli kesilirse sağlam düşer ve alınır; sert davranılırsa arılar çıkar, oyuncuyu kovalar, suya girince bırakır. Alınan kovan gardiyana ya da başka bir oyuncuya fırlatılır. Kimsenin canı yanmaz. Kovan satılmaz (G-211). Sayılar tabloda, sonucu sunucu hesaplar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kovan ağaçta görünüyor; dikkatli kesince sağlam düşüyor, sert kesince arılar çıkıyor.
    - [x] Arılar kovalıyor, suda ve süre bitince bırakıyor.
    - [x] Fırlatılan kovan gardiyanda ve oyuncuda işe yarıyor; iki oyuncuda da aynı görünüyor.
  - Not: arılar şimdilik sessiz; G-345 gereği gerçek kayıt bekleniyor (`SourceArt/Audio/Environment/SFX_Bee_Swarm_Loop.wav`, `SFX_Bee_Hum.wav`, sonra `Tools/UE5/import_beehive_g342.py`).

- [x] **G-343** Hücre cezası 2 dakika 30 saniye — ✅ 2026-12-31 · Kişi 3 · d403fc22 · PR #266
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `Activities/SolitaryCell.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "hücrede bekleme süresi 2dk 30 saniye olsun". Şu an 60 saniye.
  - **Yapılacak:** Yakalanınca verilen ceza 150 saniye olsun. Oyuna ilk gelişteki hücre beklemesi (3 dakika) ayrı, ona dokunulmaz. Süre yazıları dakika ve saniye göstersin.
  - **Bitti sayılır:**
    - [x] Yakalanan mahkumun cezası 2 dakika 30 saniye, ekrandaki yazılar da öyle.
    - [x] Derleme geçiyor.

- [x] **G-344** X-ray'deki sigorta kutusu kalksın — ✅ 2026-12-31 · Kişi 3 · d403fc22 · PR #266
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `AI_And_Events/XRayFuseBox.*`, `BridgeDetectorGate.*`, `RYGuardDirectorSubsystem.*`, `GuardRules.*`
  - **Sorun:** (2026-12-31, kullanıcı) "xraydeki sigorta kutusu kalksın".
  - **Yapılacak:** Kutu oyunda görünmesin, kullanılmasın. X-ray'in elektriğini kesme numarası ve gardiyanın kutuyu yoklaması da koddan çıksın. Haritadaki oyuncu nesnesi oyun açılınca kendini siler; haritanın sahibi onu sonra siler.
  - **Bitti sayılır:**
    - [x] X-ray'de kutu yok, basılacak tuş yazısı çıkmıyor.
    - [x] Derleme geçiyor, ada hatasız açılıyor.

- [ ] **G-345** Oyunda kodla yapılmış ses kalmasın: hepsi gerçek kayıt olsun — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-345-gercek-kayitlar
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `SourceArt/Audio/`, `Content/Audio/`, `Tools/Audio/`, `Tactile/RYTactileFX.*`, `WorkStations/CaveOddity.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "oyunda yapay zeka ile üretilen ses veya efekt olmasını istemiyorum". 28 ses dosyası kodla sentezlenmiş (birinde yalnız bir bölümü); 16 efekt de oyun çalışırken kodda hesaplanıyor (mini oyunların tık, çatlama, güm, hışırtı sesleri).
  - **Yapılacak:** Hepsi hazır paketlerdeki gerçek kayıtlarla değişir, düzeyleri aynı kalır, kaynakları `SourceArt/Audio/CREDITS.md` içine yazılır. Kodda ses hesaplayan bölümler silinir. Kullanıcının kendi hazırladığı müziklere (koğuş radyosu, dansöz, dayı) dokunulmaz.
  - ⚠️ Kısmen: sesler oyunda. Kalan: kullanıcının oyunda dinlemesi; `balığı çıkarma.mp3` dosyasının kaynak sayfası.
  - **Bitti sayılır:**
    - [x] 28 dosya gerçek kayıtla değişti, kaynakları yazıldı.
    - [x] Kodda ses hesaplayan bölüm kalmadı, 16 efekt kayıttan çalıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
    - [ ] Kullanıcı oyunda dinledi, sesler uygun.

- [x] **G-346** Gece adaya dönmeyeni 30 saniye sonra gardiyan mutlaka yakalasın — ✅ 2026-12-31 · Kişi 3 · PR #270
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `AI_And_Events/Curfew.*`, `AI_And_Events/AI_GuardPatrol_Hunt.cpp`, `AI_And_Events/DormBridgeGate.cpp`, `Core/GM_PrisonIsland.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "adaya eğer gece girmezsek 30 saniye sonra mutlak bir şekilde ne olursa olsun gardiyan bizi yakalasın". Gece başında dışarıda kalana kimse gelmiyor.
  - **Yapılacak:** Gece başlayınca koğuş adasında olmayan herkese 30 saniye geri sayılır, bu sürede kapı açık kalır. Süre bitince madende, denizde, teknede ya da sisin içinde de olsa gardiyan gelir ve onu hücresine götürür. Vaktinde dönüp sonra gizlice çıkan için bugünkü gece kuralları geçerlidir.
  - **Bitti sayılır:**
    - [x] Süre bitince karada, denizde ve madende kalan oyuncu hücresinde.
    - [x] Süre içinde dönene bir şey olmuyor, kapı ardından kilitleniyor.
    - [x] İki oyuncuyla denendi, geri sayımı her oyuncu yalnız kendisi için görüyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-347** Türbinin kablosu kendisinden çıksın, hat ağaçların içinden geçmesin — ✅ 2026-12-31 · Kişi 3 · 1f2c4ca4 · PR #272
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_roadside_g36_posts.py`, `roadside_g36.json`, `SM_WindTurbine`, `SM_PowerWires`, `Map_Island_Main`
  - **Sorun:** (2026-12-31, kullanıcı) "rüzgar türbininden çıkan kablolar türbinin içinde çakışan bir direkten çıkmış, olmamış; kablolar ormanda ağaçların içinden geçiyor, düzelt".
  - **Yapılacak:** Kablolar türbinin gövdesinden düzgün bir bağlantıyla çıkar, gövdeye giren direk kalkar. Hat ağaçların arasından açık yerden geçer; gereken yerde direk yeri değişir.
  - **Bitti sayılır:**
    - [x] Kablo türbinin kendisinden çıkıyor, gövdenin içine giren parça yok.
    - [x] Hattın hiçbir yeri ağaca, kayaya ya da binaya girmiyor.
    - [x] Direkler yolu kapatmıyor, ada hatasız açılıyor.

- [x] **G-348** Maden gardiyanı bakınırken iki nokta arasında gidip gelmesin — ✅ 2026-12-31 · Kişi 3 · PR #274
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol_Turns.cpp`
  - **Sorun:** (2026-12-31, öteki oturumun ölçümü, G-337'den kalan) Gardiyan bir yere bakmaya gelince 1,5 m aralıklı iki nokta arasında gidip geliyor; bir gün ve gecede 71 kez.
  - **Yapılacak:** Az önce durduğu yere hemen dönmesin, durduğu yerde daha uzun baksın.
  - **Bitti sayılır:**
    - [x] Bir tam gün ve gece ölçüldü, iki nokta arasında gidip gelmiyor.
    - [x] Derleme geçiyor, gardiyan testleri geçiyor.

- [x] **G-349** Kayıtlı oyunlar listesinden istenen oyun silinsin — ✅ 2026-12-31 · Kişi 3 · PR #275
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `UI/WBP_SavedGames.*`, `Core/RY_SaveSubsystem.*`, `UI/WBP_MainMenuBase.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "Hâlâ kayıtlı oyunlarda istediğim oyunları silemiyorum." Pencerede yalnız OYNA tuşu var.
  - **Yapılacak:** Her satıra SİL tuşu. İlk basışta emin misin diye sorar, ikincisinde o kaydın dosyasını siler; öteki kayıtlara dokunmaz.
  - **Bitti sayılır:**
    - [x] Seçilen kayıt siliniyor, ötekiler duruyor, menüdeki liste yenileniyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-350** Mancave'de roket günlüğü, koğuştaki ilk mektup yeniden yazılsın — ✅ 2026-12-31 · Kişi 3 · PR #275
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** `Intro/CellLetter.*`, `UI/WBP_Letter.*`, yeni günlük
  - **Sorun:** (2026-12-31, kullanıcı) Roketin nasıl yapılacağı ve neyin nereden alınacağı oyunda bir arada yazmıyor. İlk mektup, özellikle baştaki cümlesi, beğenilmiyor.
  - **Yapılacak:** Mancave'de masada duran, sayfaları çevrilen bir günlük: para nereden, parça nereden, nasıl taşınır ve takılır, 12 parça ve fiyatları (tablodan, takılanlar işaretli), sandalye ve kalkış. Mektubun metni yenilenir.
  - **Bitti sayılır:**
    - [x] Günlük mancave'de okunuyor, sayfaları dönüyor, yazanlar oyunun kurallarıyla aynı.
    - [x] Mektubun yeni metni kâğıda sığıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [x] **G-351** Mısırların arasında yürürken çıkan rahatsız edici ses kalksın — ✅ 2026-12-31 · Kişi 3 · PR #275
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/FarmCropPlot.cpp`, `Content/Audio/Tactile/`
  - **Sorun:** (2026-12-31, kullanıcı) Tarlada gezerken "Minecraft örümceği" gibi bir ses çıkıyor. Yürüyen oyuncunun çevresinde yarım saniyede bir çalan kısa yaprak hışırtısı.
  - **Yapılacak:** Yürürken çalan hışırtı kalkar. Köstebeğin ve ötekilerin kullandığı hışırtı daha yumuşak bir gerçek kayıtla değişir.
  - **Bitti sayılır:**
    - [x] Tarlada yürürken ve koşarken hışırtı çalmıyor.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.

- [ ] **G-352** Kum adımı temiz bir kayıttan yeniden yapılsın — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-349-kayit-gunluk-ses
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Audio/build_real_sounds_g345.py`, `Content/Audio/Player/Footsteps/`
  - **Sorun:** (2026-12-31, kullanıcı) "Kum sesi hâlâ kötü" (G-322'den sonra). Ölçüldü: gönderilen kayıt çok kısık (−52 dB), 30 dB yükseltilince dip gürültüsü adıma karışıyor; tok kısmı da yok.
  - **Yapılacak:** Temiz, gerçek kum adımı kayıtlarından beş yeni adım; tizleri yumuşak, çim adımından yüksek değil.
  - **Bitti sayılır:**
    - [x] Yeni adımlar oyunda çalıyor, dip gürültüsü ve ses düzeyi ölçüldü.
    - [ ] Kullanıcı oyunda dinledi, tamam dedi.
    - [x] Derleme geçiyor, ada ekransız açılıyor, günlükte yeni hata yok.
  - ⚠️ Kısmen: PR #275 ile oyunda; kullanıcının dinlemesi kaldı.

- [x] **G-353** Bağlama düzgün tutulsun, parmaklar perdeye bassın; çalgılar az tuşla çalınsın — ✅ 2026-12-31 · Kişi 3 · db72e785 · PR #276
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/Instrument.*`, `Animation/`, `Player/RYHandRig.*`, `docs/TUSLAR.md`
  - **Sorun:** (2026-12-31, kullanıcı) Bağlama elde acayip duruyor, dışarıdan da öyle; parmaklar perdelere basmıyor. İki çalgıda da 29 nota tuşu var, karışık: "temel notalar olsa, basit şeyler çalınabilecek kadar yeter".
  - **Yapılacak:** Gövde sağ kalçanın önünde, sap sola ve hafif yukarı; sol el sapı arkadan kavrar, çalınan notanın parmağı kendi perdesine basar, sağ el tellere vurur; aynısı öteki oyuncularda da görünür. İki çalgıda sekiz nota: 1–8 = Do Re Mi Fa Sol La Si Do.
  - **Bitti sayılır:**
    - [x] Bağlama kendi görüşünde ve dışarıdan düzgün tutuluyor, resimlerle bakıldı.
    - [x] Her notada bir parmak kendi perdesine basıyor, sağ el tele vuruyor.
    - [x] Bağlama ve piyano 1–8 ile çalınıyor, ekrandaki yazı bunu anlatıyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [x] **G-354** Maden: azgın matkap; sert taşı delerken zapt edilsin, kaçarsa yakalansın — ✅ 2026-12-31 · Kişi 3 · e0383310 · PR #278
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `WorkStations/CaveOddity*`, `WorkStations/DailyCave.*`, yeni matkap kuralları ve modeli
  - **Sorun:** (2026-12-31, kullanıcı) Maden balık kadar eğlenceli değil. "Balık gibi mücadele" istedi, önerilen matkabı seçti: "Matkabı yap".
  - **Yapılacak:** Madende eski, ağır, iki kollu bir kaya matkabı durur. Kazmanın zor kırdığı bazı büyük taşlar onunla delinir. Matkap teper ve kayar, oyuncu fareyle ters yöne bastırıp ucu parlayan çatlakta tutar. Arada azar: gaz kesilip sıkı tutulur, sakinleşince yeniden yüklenilir. Ekranda çubuk olmaz, hepsi titremeden, dumandan ve sesten anlaşılır. Kazanınca taş yarılır, fazladan maden çıkar. Kaybedince matkap elden kurtulur, tünelde zıplayarak kaçar, üstüne gidilip yakalanır. İki kişi tutunca kolaylaşır, tek başına da kazanılır. Kimsenin canı yanmaz, vagon raylarına girmez, kota kazmayla eskisi gibi dolar. Sayılar tabloda, sonucu sunucu hesaplar. Ses yalnız gerçek kayıttan olur (G-345).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çekişme kazanılıyor ve kaybediliyor; kazanınca taş yarılıp fazladan maden veriyor.
    - [x] Kaybedince matkap kaçıyor, yakalanıyor, raylara girmiyor.
    - [x] İki oyuncu birlikte tutabiliyor, ikisinde de aynı görünüyor.

- [x] **G-355** Kumar gemisindeki kurpiyerler yenilensin, elleri düzgün olsun — ✅ 2026-12-31 · Kişi 3 · PR #280
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/avatar_*`, `Content/Art/Characters/`, `AI_And_Events/DockNpc.*`
  - **Sorun:** (2026-12-31, kullanıcı) "kumar gemisinde kurpiyerlerin elleri yamuk yumuk ve kurpiyer modeli de kötü eskiden kalmış yenile elleri de çarpık olmasın".
  - **Yapılacak:** Kurpiyerin yüzü, saçı ve kıyafeti öteki karakterlerin yeni kalitesinde yeniden yapılır. Eller masada doğal durur, parmaklar birbirine ve kartlara girmez; bütün masalarda aynı.
  - **Bitti sayılır:**
    - [x] Üç masadaki kurpiyere oyunda yakından bakıldı: model yeni, eller düzgün.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [x] **G-356** Bağlama aynada havada durmasın, kendi görüşünde ekranı kaplamasın — ✅ 2026-12-31 · Kişi 3 · 2e6e1db1 · PR #277
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Activities/Instrument.*`
  - **Sorun:** (2026-12-31, kullanıcı) G-353'ten sonra: aynada bağlama yüzün önünde, havada duruyor; sapı yukarı bakıyor; kendi görüşünde ekranı kaplıyor. "Biraz gözükse yeter".
  - **Yapılacak:** Ayna gövdedeki bağlamayı gösterir, göz önündeki yalnız oyuncunun kendi görüşünde çizilir. Sap daha yatık. Kendi görüşünde bağlama ekranın altında, az görünür.
  - **Bitti sayılır:**
    - [x] Aynada ve dışarıdan bağlama kucakta, eller üstünde; resimlerle bakıldı.
    - [x] Kendi görüşünde ekranın alt kısmında kalıyor, ortayı kapatmıyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [x] **G-357** Açılış ekranı: roket görüntüsü yeni mağarayla yeniden çekilsin, kamera hareket etsin — ✅ 2026-12-31 · Kişi 3 · 6462a33d · PR #279
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Movies/Menu_Rocket.mp4`, `Content/UI/MainMenu/T_MenuScene_Rocket.*`, `Tools/Menu/`
  - **Sorun:** (2026-12-31, kullanıcı) Roket mağarasının duvarları yenilendi ama açılış ekranında hâlâ eski kayıt var. Görüntü de sabit duruyor: "biraz hareket ekle görüntü sabit olmasın".
  - **Yapılacak:** Sahne bugünkü mağarada yeniden çekilir. Kamera roketin önünde yavaşça süzülür ve başladığı yere döner, böylece kayıt başa sararken atlama olmaz. İlk kare resmi de yenilenir.
  - **Bitti sayılır:**
    - [x] Kayıtta yeni duvarlar görünüyor, roket bütünüyle görünüyor.
    - [x] Kamera hareket ediyor, başa sararken atlama yok.
    - [x] Yeni kayıt oyunun açılış ekranında oynuyor, resme bakıldı.

- [x] **G-358** Bağlamanın telleri karşıya baksın, bilek bükülmesin; eldeyken yürünsün, istenen yere bırakılsın — ✅ 2026-12-31 · Kişi 3 · e38c09d2 · PR #282
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/Instrument.*`, `Animation/RYCharacterAnimInstance.*`, `Player/RYFirstPersonHands.*`, `Player/COMP_PrisonerInteraction.*`, `docs/TUSLAR.md`
  - **Sorun:** (2026-12-31, kullanıcı) Bağlama eldeyken klavye yukarı bakıyor, bilek bu yüzden defalarca bükülüyor. Bağlamayı alınca yürünmüyor, yalnız alındığı yere dönüyor.
  - **Yapılacak:** Klavye ve teller karşıya bakar, ön kol, bilek ve el tek çizgiye yakın durur (kendi görüşü, ayna, dışarısı). Bağlama eldeyken yürünür. [Q] bağlamayı bakılan yere yatırır ya da duvara dayar; yeri sunucu seçer.
  - **Bitti sayılır:**
    - [x] Kendi görüşünde, aynada ve dışarıdan teller karşıya bakıyor, bilek doğal; resimlerle bakıldı.
    - [x] Bağlama eldeyken yürünüyor; başka oyuncuda da kucakta kalıyor.
    - [x] Yere ve duvara bırakılıyor, oradan yeniden alınıyor; iki makinede de aynı yerde.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [x] **G-359** Maden gardiyanı asansörün arkasında sıkışmasın — ✅ 2026-12-31 · Kişi 3 · eeba4b98 · PR #281
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol_Turns.cpp`, `WorkStations/DailyCave.cpp`
  - **Sorun:** (2026-12-31, kullanıcı) "madendeki gardiyan asansörün arkasında hapsoluyor hareket edemiyor". Oyun kaydında da görünüyor: gürültüye gidince kabinin arkasına geçiyor, oradan tünele ve mola yerine dönemiyor.
  - **Yapılacak:** Salondayken kabinin çevresinden dolaşan bir yol izler. Yine de ilerleyemezse kimse bakmazken yoluna geri konur.
  - **Bitti sayılır:**
    - [x] Kabinin arkasına konan gardiyan her yerden kendi yürüyerek tünele dönüyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [x] **G-360** Azgın matkap "Darbeli Matkap" olsun, delerken ucu taşın içine ilerlesin — ✅ 2026-12-31 · Kişi 3 · PR #283
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Data/DT_CaveOddities.*`, `WorkStations/RockDrill.*`
  - **Sorun:** (2026-12-31, kullanıcı) "azgın matkap güzel ama ismi darbeli matkap olsun ve taşı delerken matkabın ucu da delinen yere doğru hareket etsin bir taraftan". Uç taşa giriyor ama göz matkapla birlikte ilerlediği için görünmüyor.
  - **Yapılacak:** Ad değişir. Çatlak büyüdükçe uç gözle görülür biçimde deliğe girer; gaz varken uç ileri geri vurur.
  - **Bitti sayılır:**
    - [x] Matkabın adı her yerde "Darbeli Matkap".
    - [x] Delerken ucun deliğe ilerlediği kendi görüşünde ve dışarıdan görülüyor; resimlerle bakıldı.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [ ] **G-361** Kütüğün üstünde yürüyerek odun taşıma — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-361-kutuk-yurume
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** yeni `WorkStations/RollingLog.*`, `WorkStations/ChoppableTree.*`, `WorkStations/QuotaDropoffActor.*`, yeni `Content/Data/DT_RollingLog`
  - **Sorun:** (2026-12-31, kullanıcı) "kütüğün üstünde yürüme fikri hoşuma gitti, bu mekaniği elde taşımaya eğlenceli bir alternatif olarak oyuna koyalım". Bugün odun yalnız elde ve tuktukla taşınıyor.
  - **Yapılacak:** Kesilen ağacın odunu istenirse elde, istenirse tek kütük hâlinde yuvarlanarak gider. Oyuncu kütüğün üstüne çıkar, yürüyüşü kütüğü döndürür, yana yatması yön verir. Yokuş hızlandırır, taş zıplatır; düşülürse kütük kendi başına yuvarlanır. İki kişi aynı adımla daha hızlı gider. Sonucu sunucu hesaplar, sayılar tabloda.
  - **Bitti sayılır:**
    - [x] Tek kişi kütüğü ormandan teslim yerine götürüyor, odun sayılıyor.
    - [ ] Düşünce kütük yuvarlanıp duruyor ya da denize gidiyor; duran kütüğe yeniden çıkılıyor.
    - [x] İki kişi birlikte yürüyor, iki ekranda aynı görünüyor.
    - [x] Elde taşıma eskisi gibi.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.
  - ⚠️ Kısmen: düşünce kütük yuvarlanıp duruyor ve üstüne yeniden çıkılıyor (denendi); denize gitmesi tek denemede görülmedi, nedeni bakılmadı. Tuşla uzun yolculuk ve sesler oyuncuyla denenmedi. Sayılar `DT_RollingLog`.
  - ⚠️ 2027-01-01: kullanıcının isteğiyle oyundan çıkarıldı (G-367); kalan kutu artık yapılmayacak.

- [x] **G-362** Tarla: koçan sıyıran araba; mısırı püskürtsün, sepete ve tuktuka atılsın — ✅ 2026-12-31 · Kişi 3 · 7c5ec1e2 · PR #285
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** yeni mısır arabası kuralları ve modeli, `WorkStations/FarmCropPlot.*`
  - **Sorun:** (2026-12-31, kullanıcı) Mısır toplama hep aynı. Önerilen mısır arabasını beğendi, ama biçilen mısırın ertesi gün yeniden boy atması saçma olurdu: "Böyle yap. Koçan sıyıran arabayı yapar, dener ve ana koda alırım".
  - **Yapılacak:** Tarlanın kenarında itmeli bir araba durur. Mısır biçmez, yalnızca koçan sıyırır; saplar eğilip yeniden doğrulur. Koçanlar tel kafeste birikir, sol tıkla namludan püskürtülür. Sepete ya da tuktuka giren sayılır, ıskalayan yerde kalır. Kafes fazla dolarsa patlar. Köstebek yutulup fırlatılır, taş sıkışırsa tekmelenir, altın koçan parlayarak uçar, vurulan gardiyan peşe düşer. Sıyrılan sıra ertesi güne kadar koçan vermez. Elle toplama aynen kalır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Araba sürülüyor, koçan sıyırıyor; püskürtülen koçan sepete ve tuktuka giriyor.
    - [x] Kafes dolunca patlıyor; sıyrılan yer o gün boş, ertesi gün yeniden dolu.
    - [x] İki oyuncuda da aynı görünüyor.
    - [x] Elle mısır toplama eskisi gibi çalışıyor.

- [ ] **G-363** Dansöz gemisi: podyum ring olsun, dans ve dövüş sırayla gelsin — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-363-podyum-ring
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/ClubStage.*`, yeni maç kuralları ve tablosu, `Tools/Blender/build_ship_club_g50.py`
  - **Sorun:** (2026-12-31, kullanıcı) "dövüş ringini dansöz gemisine koysak iki konsepti nasıl birleştirebiliriz". Üç yoldan "Podyum ring olsun" seçildi.
  - **Yapılacak:** Önce 3B taslak gösterilir, kullanıcı onaylamadan oyuna bir şey konmaz. Onaydan sonra: iki oyuncu sahne kenarındaki eldivenleri alınca müzik kesilir, dansöz kenara çekilir, podyumun çevresine ipler iner. Dayı hakemdir. Podyumdan düşen ya da yere serilip kalkamayan raundu kaybeder, iki raundu alan kazanır; can yok. Raunt arasında dansöz raunt tabelasıyla dolaşır. Seyircinin attığı para birikir, kazanan alır. Rakip yoksa dayı dövüşür. Sonucu sunucu hesaplar, sayılar tabloda.
  - **Bitti sayılır:**
    - [x] Taslak gösterildi, kullanıcı onayladı.
    - [ ] İki oyuncu dövüşüyor, düşen kaybediyor, ortadaki para kazanana geçiyor; iki ekranda aynı görünüyor.
    - [x] Tek oyuncu dayıyla dövüşebiliyor.
    - [ ] Maç bitince dans, para atma, oturma ve bar eskisi gibi.
    - [ ] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.
  - Onayda istenen değişiklik: ring taslaktakinden büyük; direkler ve ipler podyumun altından çıkıyor. Podyumun kendisi aynı boyda.
  - ⚠️ Kısmen: `RocketYard.ClubRing` denemesinde tek makinede iki oyuncu ve dayı maçı baştan sona geçti. Kalan: iki ayrı bilgisayarda aynı görünmesi, maçtan sonra oturma ve bar, adanın açılışı, gong sesinin dinlenmesi. Denemeyi kullanıcı yapacak (2026-12-31).

- [x] **G-364** Yükleme ekranı: oyun donmasın, mahkûm çetelesi (4 dikey 1 yatay çizgi) zaman çubuğu olsun — ✅ 2026-12-31 · Kişi 3 · 8d569d55 · PR #284
  - **Sahip rolü:** Kişi 2 · **Boyut:** M · **Dosyalar:** yeni `UI/RYLoadingScreen.*`, yeni `Content/UI/Loading/`, `RocketYard.Build.cs`
  - **Sorun:** (2026-12-31, kullanıcı) "şu anda bir yükleme ekranı yok, tuşlara basınca donuyor. Donmasın, yükleme ekranına geçsin; yükleme ekranında da zaman çubuğu olarak 4 dikey 1 yatay çizgi animasyonu olsun". Mahkûmların gün sayarken çizdiği çetele eskiden mini oyun aşamalarında kullanılmıştı.
  - **Yapılacak:** Harita değişirken hücre duvarı görünür, çentikler duvara kazınır. Dört dikey çizgi yükleme süresince ilerler, yatay çizgi ancak yükleme gerçekten bitince çekilir, sonra ekran açılır. Süre her haritanın bir önceki yüklemesinden öğrenilir. Yeni oyun, kayıtlı oyun, odaya katılma, menüye dönüş ve yeniden oynamada çalışır.
  - **Bitti sayılır:**
    - [x] Menüden oyuna girerken ve menüye dönerken ekran donmuyor, çentikler yükleme sürerken ilerliyor.
    - [x] Yatay çizgi yükleme bitince çekiliyor, ekran yumuşakça açılıyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

- [ ] **G-365** Slot makineleri oturarak oynansın — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-365-slotta-oturma
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Activities/SlotMachine.*`, `Animation/SeatGrips.cpp`, `Player/CH_Prisoner.cpp`, yeni `SM_Casino_SlotStool`
  - **Sorun:** (2026-12-31, kullanıcı) "slot makinelerini oynarken oturulsun dışardan da oturulur gözüksün". Makinelerin önünde tabure var ama oyuncu ayakta oynuyor.
  - **Yapılacak:** [E] ile oyuncu makinenin taburesine oturur, bırakınca kalkar. Diğer oyuncular onu oturur ve kolu çekerken görür. Kasa odasındaki makineye de tabure konur.
  - **Bitti sayılır:**
    - [x] Oynayan oturuyor, bırakınca taburenin yanında ayağa kalkıyor.
    - [x] Dışarıdan bakan onu taburede oturur görüyor, kol çekilirken eli kolda.
    - [ ] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.
  - ⚠️ Kısmen: `RocketYard.SlotSeat` denemesi ve resimleriyle tek makinede bakıldı, derleme geçiyor. Kalan: adanın açılışı, ikinci bilgisayardan görünüş, gemi kalkarken otomatik kalkma.

- [ ] **G-366** Kule ışıkları açıklıkları tarasın, ışığa yakalananı gardiyan fark etsin — 🚧 Kişi 3 · 2026-12-31 · feat/k3-g-366-kule-isigi
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Environment/IslandAtmosphereController.*`, yeni `AI_And_Events/TowerWatch.*`, `AI_And_Events/AI_GuardPatrol*`, yeni `Content/Data/DT_TowerWatch`
  - **Sorun:** (2026-12-31, kullanıcı) "adadaki kulelerin ışıkları ormana saçma sapan yerlere bakıyor açıklık ve oyuncuların olduğu yerlere baksın ve o ışık oyuncunun üstüne gelirse gardiyan onun orada olduğunu farketsin".
  - **Yapılacak:** Işık sabit bir yönde sallanmak yerine yolları, iş yerlerini ve açıklıkları sırayla tarar. Gece ışığın içinde kalan oyuncuyu sunucu belirler ve en yakın gardiyan oraya gelir.
  - **Bitti sayılır:**
    - [x] İki kulenin ışığı ağaçlara değil açık yerlere ve yollara düşüyor, bütün oyuncular aynı yerde görüyor.
    - [ ] Gece ışığa yakalanan oyuncuya bir gardiyan geliyor; duvar ya da ağaç arkasındaki yakalanmıyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.
  - ⚠️ Kısmen: ışığa yakalanana gardiyan geldi (39 m uzaktan 7,5 saniyede). Duvar ya da ağaç arkasında saklananın yakalanmadığı oyunda denenmedi.

- [x] **G-367** Kütüğün üstüne çıkıp döndürme oyundan çıksın — ✅ 2027-01-01 · Kişi 3 · 830bef2a · PR #291
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `WorkStations/RollingLog.*`, `WorkStations/ChoppableTree.cpp`, `Player/*`, `docs/TUSLAR.md`
  - **Sorun:** (2027-01-01, kullanıcı) "kütüğün üstüne çıkıp döndürmeyi kaldır".
  - **Yapılacak:** G-361 ile gelen her şey geri alınır. Devrilen ağaç eskisi gibi odunlarını yere bırakır.
  - **Bitti sayılır:**
    - [x] Oyunda ve kodda üstüne çıkılan kütük kalmadı, devrilen ağaç odunlarını yere bırakıyor.
    - [x] Derleme geçiyor, ada açılıyor, günlükte yeni hata yok.

##### Bunlar bitince hatırlatılacak

- [ ] **G-304** Odun ve mısır toplama daha eğlenceli olsun — ⏸ ertelendi (2026-12-29, kullanıcı: "şimdilik değişim olmayacak")
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `WorkStations/`
  - **Sorun:** (2026-12-29, ekip) Odun ve mısır hep aynı biçimde: vur, taşı. "odun ve mısır toplama mekaniğini geliştirelim sonrasında hatırlat".
  - **Yapılacak:** Bu bölümün öteki maddeleri bitince kullanıcıya hatırlatılır. Önce birkaç fikir sunulur, seçilen yapılır.
  - **Bitti sayılır:**
    - [ ] Fikirler sunuldu, kullanıcı seçti.
    - [ ] Seçilen mekanik iki oyuncuyla denendi.
    - [ ] Derleme geçiyor.

### Acil düzeltmeler
<!-- G-Hm biçiminde eklenir -->
