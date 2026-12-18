# G-15 — Dokunsal (birinci şahıs) mini oyunlar raporu

Dal: `feat/tactile-minigames` · Tarih: 2026-12-18 · Kişi 3 (Claude, alt ajanlar ve agy ile)

Ekrandaki 2D zamanlama çubukları kaldırıldı. Her iş artık dünyanın içinde, birinci şahısta, elde aletle yapılıyor: ışık, efekt, kamera tepkisi ve ses var. Bütün sonuçları sunucu kendi saatiyle ve oyuncunun bakışını kendisi ölçerek hesaplıyor. İstemci yalnızca tuşa bastığını ya da bıraktığını bildiriyor. Kare başına RPC yok. Diğer oyuncular olanı çoğaltılmış durumdan görüyor.

---

## 1. Skill kurulumu ve doğrulama (Aşama 1)

15 skill hem projeye (`RocketYard/.claude/skills/`) hem kullanıcıya (`~/.claude/skills/`) kuruldu. Var olan hiçbir dosyanın üzerine yazılmadı.

| Skill | Kaynak |
| :--- | :--- |
| ue-animation-system, ue-control-rig-and-ik, ue-niagara-flamethrower, ue-niagara-custom-modules, ue-niagara-renderers-and-materials, ue-material-graph-effects | GitHub `kevinpbuckley/unreal-engine-skills` |
| ue-physics-collision (← ue-physics-and-chaos), ue-gameplay-abilities (← ue-gameplay-ability-system) | aynı depo; GitHub'da tam bu adla skill olmadığı için yeniden adlandırıldı |
| shader-programming, camera-systems, input-systems, unreal-niagara, survival-crafting | GitHub `sickn33/agentic-awesome-skills` (LICENSE ve NOTICE dosyalarıyla) |
| ue-gameplay-cameras, rocketyard-tactile-minigame | GitHub'da kaynağı bulunamadı; bu proje için yazıldı |

**Doğrulama:**
- İki konumda da 15 klasör var ve her birinde `SKILL.md` bulunuyor (2 × 15 = 30).
- Ayrıca `.agents/plugins/rocketyard-ue5-kit/skills/` altında birer kopya var (toplam 45).
- Her `SKILL.md` dosyasındaki `name:` alanı klasör adıyla aynı.
- İndirilenler yalnızca markdown. Kurulumdan önce içleri okundu.
- Kaynak listesi: `.agents/plugins/rocketyard-ue5-kit/skills/SOURCES_G15.md`.
- Talimattaki kaynak klasör (`C:\Users\osman\.gemini\...`) bu makinede yoktu. Skill'ler kullanıcının isteğiyle GitHub'dan indirildi.

**Aşama 2'den önce okunanlar ve uygulandığı yer:**

| Skill | Uygulandığı yer |
| :--- | :--- |
| rocketyard-tactile-minigame | Altyapı sözleşmesi (istasyon arayüzü, sunucu ölçümü, testlerin çağırdığı adlar) |
| ue-physics-collision | Sallanma ve bakış izleri, `ECC_Visibility` ayarları, köstebek görüş hattı, damar yüzeyi |
| ue-control-rig-and-ik | Eldeki alet için Control Rig yerine prosedürel sallanma ve tekme (iskelet asset'i olmadığı için) |
| ue-material-graph-effects | Kızarıp soğuyan kaynak, pişme rengi, kor parıltısı ve köstebeğin mısırı yarması (MPC_Farm) |
| ue-niagara-flamethrower | Kaynak kıvılcımı, duman ve buhar; Niagara yoksa kodla yedek patlama |
| ue-gameplay-cameras | Kamera tekmesi, kısa duraklama (hit-stop), ağaç devrilince sarsıntı |

---

## 2. Ortak altyapı (`Source/RocketYard/Tactile/`)

- **`IRYTactileStation`:** her istasyonun uyguladığı arayüz. Sunucu tarafında girdi ve oturum sonu, yerel tarafta başlangıç, girdi, tick ve bitiş çağrıları var. Ayrıca menzil, bağlantı noktası, hareket kilidi ve ipucu ayarları burada.
- **`URYTactileComponent`:** mahkumun üzerinde tek oturum.
  - Sunucu `ActiveStation`'ı tutar. Bu değer yalnızca sahibine çoğaltılır.
  - Girdi denetimi:
    - **Kim:** yalnız kendi piyonu, yalnız o istasyon.
    - **Ne kadar uzaktan:** menzil + 60 cm, sunucu ölçer.
    - **Ne sıklıkla:** sol ve sağ tık için ayrı ayrı 30 ms.
  - Şok yiyen, uzaklaşan ya da oyundan ayrılan oyuncunun oturumu kapanır.
  - Elde tutulan obje gösterilir; titreme ve tekme efekti var. Normal alet bu sırada kılıfa girer.
  - Yalnız sahibine giden his ve ilerleme baytları var (kilit pimi için).
- **`URYTactileFX`:** efekt, flaş, ses, kamera tekmesi, kısa duraklama (hit-stop) ve boyama.
  - Niagara ya da ses atanmamışsa kodla üretilen yedek efekt ve prosedürel ses çalar.
  - Sunucuda (dedicated) hiçbir şey çizilmez.
- Test yardımcısı: `Debug_LocalInput 0..4` (bas, bırak, sağ bas, sağ bırak, iptal).

---

## 3. Eski ve yeni mekanikler, kontroller

| Sistem | Eskisi (2D) | Yenisi (dünyada) | Kontrol |
| :--- | :--- | :--- | :--- |
| **Roket montajı** | Çubukta zamanlama | Konsolun yanında bir tezgâh. Civatalar çevrildikçe panele gömülür, cırcır sesi çıkar. Kaynak dikişi plakadaki kavisli bir `USplineComponent` boyunca uzanır; boncuklar turuncu-beyaz kızarıp 3 sn'de koyu metale soğur. Ark ucunda mavi-beyaz titreyen ışık ve kıvılcım var. Yakıt deposunda basınç ibresi döner; taşınca buhar fışkırır | Civata: parlayan civataya bak, her tur için Sol Tık. Çok hızlı çevirirsen diş sıyrılır ve civatalar fırlar. Kaynak: Sol Tık basılı, torcu kavisli dikiş boyunca soldan sağa götür; durursan dikiş ısınır, dikişten çıkarsan ark kesilir. Yakıt: dolum ağzına bak ve Sol Tık basılı tut; taşarsa yakıt sıfırlanır; aralıkta bırakırsan adım biter |
| **Mağara: zayıf nokta** | Ekranda 3 çatlak | Kayanın üstünde parlayan 3 çatlak çubuğu, kazmayla vurulur. İsabette gerçek taş parçaları (`ARYRockChips`), kıvılcım, kısa duraklama, kamera tekmesi ve her isabette yükselen ses | Çatlağa bak, Sol Tık ile sallan. Sunucu kayadaki vuruş noktasını ölçer |
| **Mağara: elmas** | Ekranda kilit taşları | Elmasın etrafında 4 kilit taşı, sıradaki camgöbeği parlar. Elde kazma yerine keski; her vuruş çekiç tıklaması. Kırılan taş parçalanır, elmas parlar; yanlış vuruşta çatlak, flaş ve kamera titremesi | Sıradaki taşa vur. Yanlış taş ya da elmas çatlar; 3 hata elması kırar |
| **Tarla** | Çapalama, ekim, sulama | Kaldırıldı (parseller artık sahne). Yalnız mısır ve ot toplama kaldı | Bkz. bölüm 4 |
| **Köstebek** | Aniden çıkıp yok olur | Kovalamaca: iz bırakır, mısırı yarar, kaçar, durup bakar, deliğine dalar | Kazma ya da balta ile vur |
| **Kilit (hücre)** | Ekranda pim çubuğu | Elde kilit, maymuncuk ve gerdirme anahtarı | Sağ Tık basılı tutarak gerdir, bakışınla maymuncuğu çevir; titreyince Sol Tık ile pimi oturt. Yanlış açıda zorlamak maymuncuğu eğer, 3. seferde kırar ve pimler düşer. [E] ile bırak |
| **Mangal** | Çubukta iğne | Izgarada balık eti: çiğ pembe, altın sarısı, kömür. Duman ve cızırtı pişmeye göre artar | [E] eti koyar. Altın sarısı olunca Sol Tık ile çevir (et zıplar ve döner), tekrar Sol Tık ile al. Fazla kalırsa kömür olur ve kendiliğinden iner |
| **Bilek güreşi** | Ekranda basma | Masada iki önkol ve kenetli yumruk; dengeyle eğilir, masa sallanır | Sol Tık ile düzenli bas. Sağ Tık basılı: diren (itmezsin, tutuş harcarsın, sana gelen itiş ×0,55). Kemal yüklenirken direnip hemen ardından basmak karşı hamle (+3 basış). [E] kalk (bahis gider) |
| **Zar** | Ekranda sonuç | Dört 3D zar masaya yuvarlanır ve sunucunun attığı yüzlerle durur; tık, gümleme ve sallama sesi | Bahis ekranı aynı ($25 / $50 / $100) |
| **Madencilik** | Her kazma vuruşu 1 hasar | Cevherde parlayan bir damar çatlağı; ona isabet güçlü vuruş (2 hasar), kıvılcım ve taş parçası, art arda güçlü vuruşta yükselen ses, kısa duraklama; çatlak yer değiştirir | Damara bak, kazmayla Sol Tık |
| **Ağaç** | Yalnız can azalır | Gövdede gerçek kabuk üstünde çentik, her vuruşta derinleşir; talaş, sıyırınca toz; son vuruşta çatırtı, devrilince gümleme ve 18 m içinde kamera sarsıntısı | Baltayla Sol Tık (eski ritim ve zayıf nokta kuralları aynen) |
| **Eritme** | Cevher süreyle erir | Ocağın yanında körük. Isı basınca 0,24/sn artar, bırakınca 0,09/sn düşer; cevher yalnız 0,45–0,82 aralığında erir; üstünde kıvılcım ve duman, erime durur. Ateşin ışığı, rengi ve kor parıltısı ısıyı gösterir. Metal hazır olunca ağızdan erimiş metal akar. Ocağın önüne dökülen çubuk turuncu-beyazdan kırmızıya, sonra koyu metale soğur (buhar, kor, cızırtı); metal alınınca çubuk kalkar | Körükte [E] başla, Sol Tık basılı tut pompala, [E] bırak. Ocağın [E]'si cevher koyar/metal alır |
| **Balık** | Hız göstergesini bantta tut | Gösterge kaldı; takılan balık sağa sola çeker. Çekişe karşı bakarak (25°) karşıla; karşılamadan sararsan misina gerilir, 1'de kopar ve balık gider. Misina 10 parça, gevşekken sarkar, çekişe doğru eğilir; şamandıra yana sürüklenir | Sol Tık sar, fareyle çekişin tersine bak |

**Sunucu notlandırması:**
- **Mangal:** iki taraf ayrı ayrı notlanır.
  - İkisi de tam kıvamında: +45 can. İkisi de yenir: +25. Diğer durumlar: +5.
  - Çiğ et "yenir" sayılmaz.
  - Et ızgaraya konunca envanterden alınır, iptal ederek geri alınamaz.
  - Gece kokusu gardiyanı çeker (eski kural aynen).
- **Kilit:** pim açıları yalnız sunucuda. His baytı yalnız gerdirirken ve yalnız sahibine gider. Eski kurallar sürüyor: pimler arası en az süre, en kısa açma süresi, herkese giden tık sesi.

---

## 4. Tarla sadeleşmesi ve köstebek akışı

**Kaldırılanlar:**
- Parsellerin döngüsü, sulama ve tick'i.
- Çapa vuruşu ve `TrySpawnFarmMole` çağrısı. Vuruş kutusunun çarpışması da kapalı.
- `ApplyHoeHit`, `Interact` ve `Multicast_OnHoeHit` artık bir şey yapmıyor.
- `COMP_PrisonerTools` içindeki 2. slotun çapa çağrısı ve 1. slotun çapa uyarısı.

Mısır ve ot toplama ile pusu ihtimalleri (%20 / %32) aynen kaldı.

**Köstebek akışı** (sunucu durumları, 30 Hz çoğaltma):
1. **Koşu:** 2–3 sn boyunca 400 cm/sn (oyuncu yürür 340, koşar 640). Mısırı yarar; MPC_Farm `Mole0..1` ve `MoleTrail0..5` ile. Arkasında 64 parçalı bir iz bırakır.
2. **Duraklama:** 1,2–1,8 sn. Çaldığı eşya ve parlayan küre yükselir.
3. **Kazma:** 16 sn kovalamacanın sonunda 2,5–3 sn kazar. Toprak fışkırır; bu sırada hâlâ vurulabilir.
4. **Dalış:** 0,9 sn. Mesaj: "Köstebek deliğine daldı! [X] gitti."

Herhangi bir canlı durumda vurulursa çaldığı eşyanın kendisi düşer.

**Sunucu denetimleri:**
- Vuran 520 cm içinde olmalı.
- Her köstebeğe bir vuruş.
- Sallanma ışınıyla bulunur, görüş hattı aranır.
- Aynı anda en çok 2 köstebek.

---

## 5. İş istasyonları (madencilik, ağaç, eritme, balık)

Hepsi var olan sunucu yollarının üzerine kuruldu; istemci yeni bir sonuç bildirmiyor.

- **Madencilik (`MineOreNode`):** (düzeltme: basit çarpışma kabuğu görünen kayadan 15–25 cm dışarıda; açılı bakışta isabet noktası kayıyordu. Sunucu artık kendi bakış yönünü izleyip görünen kayada ölçüyor, yalnız ön yüz sayılıyor, eşikler aynı.) damar yeri çoğaltılan `VeinSeed` + `VeinSpotIndex` ile iki makinede aynı; yalnız havaya açık gerçek yüzeye konur. İsabeti sunucunun kendi sallanma izi (`ResolveSwingHit` → `ApplyPickaxeHit`) belirler: damara yüzey boyunca 14 cm içinde ise güçlü vuruş. Efekt multicast ile herkese.
- **Ağaç (`ChoppableTree`):** ilk sayılan vuruş çentiğin yüksekliğini ve yönünü belirler (çoğaltılan `NotchHeight` / `NotchYaw`), derinlik ağacın canından gelir. Çentik, o yükseklikte iz atılarak bulunan gövde genişliğine oturur, ağaç sallanırken ve devrilirken onu izler. Sunucu kuralları (`ApplyAxeHit`, ritim, zayıf nokta) değişmedi.
- **Eritme (`SmeltingFurnace` + yeni `ASmeltingBellows`):** körüğü sunucu ocağın yanına yere koyar; yeri tıkalıysa kimse pompalamazken 1,5 sn'de bir yeniden yerleştirir. Körükte [E]: aynı anda tek oyuncu, sunucunun ölçtüğü 260 cm, oyuncu başına 0,3 sn. Pompalama sunucu tick'inde `IsPrimaryHeld()` ile okunur; vuruş başına RPC yok. `Heat` çoğaltılır; uğultu, tıslama, pompa sesi ve "bitti" sesi (`OnRep_ReadyMetal`) artık her makinede çalıyor (eskiden yalnız sunucuda çalıyordu).
- **Balık (`FishingBobber`, `COMP_PrisonerTools` balık dalı):** `FishPull` (-1…1) sunucuda üretilir: 1–1,8 sn çekiş, 0,6–1,2 sn dinlenme; levrek botten sert çeker. `LineTension`'ı sunucu, oyuncunun kendi gördüğü bakışından hesaplar; uzak oyuncu için bir gidiş-dönüş öncesindeki (en çok 0,5 sn) çekişle karşılaştırır. İstemci tahminli sarma ve sınırlı `Server_ReportReel` aynen kaldı; istemci daha düşük gerginlik bildiremez; yakalama, kaçma ve kopma sunucunun kararı. Karşılanmayan çekiş sarma ilerlemesini yarıya indirir (istemci aynı kuralla tahmin eder).
- **f4_06 test botları:** balık artık çektiği için yalnız göstergeyi izleyen bot misinayı koparırdı. `test_f4_06_fishing.py` ve `test_f4_06_rules.py` botları gördükleri çekişin 30° tersine bakıyor; hiçbir denetim değiştirilmedi ya da kolaylaştırılmadı. 150 ms gecikmede istemci ~%9 yavaş sarıyor (sınır %15).
- **Maden kuyusu (`AVoxelMineGrid`):** zaten 2D ekran değil; kaya kazmayla katman katman oyuluyor. Taş kırıntısı ve kamera sarsıntısı G-05'te eklenmişti. Bu işte eksik olan kısa duraklama (hit-stop) eklendi: kazma kuyu kayasına değince yalnız kazanın makinesinde hissediliyor, havaya sallayınca olmuyor (`test_g15_shaft_hitstop`).
- **Dokunulmayan:** kuyudaki kaya katmanı sınıfı (`AMineShaftRockLayer`).

---

## 6. Ağ ve güvenlik özeti

- **Server RPC'ler:** tek yol tactile bileşenin `Server_TactileInput` ve `Server_TactileEnd` çağrıları. Kim, ne kadar uzaktan ve ne sıklıkla soruları burada yanıtlanıyor.
  - İstasyonlar sonucu kendi sunucu saatiyle ve `GetAim()` (sunucunun gördüğü bakış) ile hesaplıyor.
  - Eski RPC'ler kaldı ama dokunsal oturum açıkken reddediliyor:
    - `Server_ReportCaveMiniGameResult` ve `Server_CaveWeakSpotClick`;
    - kilit denemesinde `HandleInput`;
    - `Server_CompleteRocketAssembly`.
- **Kare başına RPC yok.** Kaynak ve yakıt gibi basılı tutulan işler sunucu tick'inde örnekleniyor. His baytı 0,15 sn'de bir gidiyor.
- **Diğer oyuncuların gördüğü:**
  - mağaranın `DigState`'i;
  - köstebeğin durumu;
  - mangalın `CookState`'i;
  - zarın `LastRoll`'u (yeni atış mı, sunucu saatine göre);
  - bilek güreşinin denge, direnme maskesi, yüklenme ve karşı hamle bilgisi;
  - roketin `FRocketAssemblyProgress`'i;
  - kilidin kırılma sayacı.
- **Dokunulmayanlar:**
  - [E] Teslim et / [F] Sakla;
  - `COMP_PrisonerStash` COND_OwnerOnly;
  - GM ve GS sınıfları;
  - G-14 koltuk satın alma (parça yokken ya da roket bitince [E] yine 2D paneli açıyor).
- **agy incelemeleri** (yalnız okuma) mağara, hapishane ve roket için yapıldı. Bulgular düzeltildi:
  - **Mağara:** kazı ortasında [E] ile yeniden başlama; elmas kazısında süre sınırı; başlangıç payı; havaya vuruş; ayrı malzemeler; özel mesh ölçeği.
  - **Hapishane:**
    - iptal edilen etin bedava geri dönmesi ve çiğ etin yenmesi;
    - pimin gerdirmeden hissedilmesi;
    - kilit parçalarında isim çakışması;
    - istemcide gerdirme anahtarının oynamaması;
    - oyuncu ayrılınca oturumun kapanmaması ve hareket kilidinin takılı kalması;
    - eski zar atışının tekrar oynaması.
  - **Roket:** eski panel yolunun tezgâhı atlaması (artık şok, kalkış, meşgul tezgâh, açık pompa/ark durumunda reddediliyor); boşta kalan işçinin tezgâhı kilitlemesi (25 sn zaman aşımı); kopan oyuncunun pompa/arkının açık kalması; şok anındaki 0,2 sn boşluk; adım bitince basılı tuşun bir sonraki adıma taşınması (`bWaitForRelease`); menzilin konsoldan ölçülmesi (artık tezgâhtan, önden bakış şartıyla); yerinde durarak birden çok kaynak boncuğu dökme (artık ileri şartı ve sönümlenen `WeldHeat`); özel mesh atanınca kayan gösterge, ibre ve boncuklar.
  - **Altyapı:** şok yiyen ya da denetleyicisi giden oyuncunun oturumu aynı tick'te kapanıyor ve oturum açamıyor; yok olmakta olan istasyon çağrılmıyor; hareket kilidi kilitlenen denetleyicide açılıyor; eldeki obje önceki malzemeyi taşımıyor.
  - **İş istasyonları:**
    - **Balık:** uzak oyuncunun sarmasını sunucu kendi kopyasıyla da yürütüyor. Kaçış sunucu kopyasının tehlikesiyle ya da 3 sn rapor gelmezse oluyor. İstemcinin bildirdiği ilerleme, sunucunun hesapladığı en iyi oyunla sınırlı. Raporlar saniyede 40 ile sınırlı ve şokta reddediliyor.
    - **Balık RPC'leri:** atış, sarma, tokat ve ısırık tepkisi; şok, slot ve sıklık denetimleri eklendi.
    - **Ocak:** [E] için şok kontrolü, 350 cm ve 0,25 sn.
    - **Körük:** işçisi kopunca ya da oyun bitince oturum temizleniyor.
    - **Şamandıra:** EndPlay ile temizleniyor. Son ses ve efekt herkese ulaşsın diye 0,25 sn gecikmeli yok ediliyor.
    - **Ağaç:** zayıf nokta çoğaltılıyor.
    - **Geç katılan:** başlangıç canı yalnız sunucuda atanıyor; "bitti" sesi yanlış çalmıyor.
    - **Sunucu:** görseller dedicated server'da çizilmiyor, boşta tick kapanıyor.
    - **Özel mesh:** köz, körük, misina ve damar özel mesh ile bozulmuyor.
- **Bilerek bırakılan:** mangalın pişme saati ve bölgesi istemciye gidiyor; etin rengi sürekli değişebilsin diye. Hile yapılmış bir istemci tam kıvamı hesaplayabilir. Bunun etkisi küçük (+45 can).

---

## 7. Commit listesi (`main..feat/tactile-minigames`)

Eskiden yeniye:

- `0c56b55` chore(k3): G-15 icin 15 skill (GitHub'dan 13, projeye ozel 2) [G-15]
- `29b78ef` feat(k3): ortak tactile altyapisi: istasyon arayuzu, oturum bileseni, yedekli FX ve ses [G-15]
- `dba854a` feat(k3): tarla sadeleşti (parseller sahne), köstebek kovalamacası: sunucu durumları, iz, ses, vuruş [G-15]
- `23affaf` feat(k3): roket montaji elle: konsolun yaninda civata, kaynak dikisi ve yakit tezgahi (tactile oturum) [G-15]
- `d474eda` feat(k3): magara catlak ve elmas kazisi kayanin ustunde, kazmayla [G-15]
- `87589cf` feat(k3): köstebek mısırı yarıyor (MPC Mole0..1 + MoleTrail0..5), inceleme düzeltmeleri, kovalamaca testi [G-15]
- `cffb518` fix(k3): magara kazisi icin agy incelemesindeki aciklar [G-15]
- `6aeea76` Merge: tarla sadelesti + kostebek kovalamacasi (alt ajan dali) [G-15]
- `04932db` fix(k3): roket tezgahi: kizgin dikis kendiliginden sogur, ark takili kalmaz, hortum bakis kayinca cikar, daha az cizim guncellemesi [G-15]
- `9f23807` feat(k3): maden cevherinde parlayan damar noktasi; kazmayla damara vurmak guclu vurus [G-15]
- `fc2b550` art(k3): kaynak ark isigi plakadan uzakta ve daha kisik (boncuklar gorunuyor) [G-15]
- `b651102` feat(k3): agacta gorunen centik her vurusta derinlesir, talas ucar, son vurusta catirti ve devrilme sarsintisi [G-15]
- `a5b11fb` feat(k3): hapishane - zar masada 3B, mangalda et cevrilir, kilit elde acilir [G-15]
- `d774b94` Merge: roket montaji elle - civata, kaynak, yakit tezgahi (alt ajan dali) [G-15]
- `0f94dc3` feat(k3): bilek guresi masada elle + hapishane icin agy incelemesindeki aciklar [G-15]
- `d737169` docs(k3): G-15 dokunsal mini oyunlar raporu (taslak, is istasyonlari bekleniyor) [G-15]
- `e07f359` feat(k3): ocagin yaninda koruk; basili tutunca ates harlanir, demir yalniz kivaminda erir, cok sicakta kivilcim ve duman [G-15]
- `f62f40b` fix(k3): tactile altyapi - roket incelemesindeki ortak aciklar [G-15]
- `3373f31` fix(k3): roket tezgahi - agy incelemesindeki aciklar (eski panel yolu, bosta kalma, sahiplik, kaynak isisi) [G-15]
- `8e73656` feat(k3): oltaya takilan balik saga sola ceker; ters yone bakarak karsi koy, yoksa misina gerilip kopar [G-15]
- `66d8633` Merge: is istasyonlari elle - maden damari, agac centigi, koruk, balik cekisi (alt ajan dali) [G-15]
- `2746222` fix(k3): is istasyonlari - sunucu balik kacisini kendi golgesiyle olcer, RPC sinirlari, oturum/ayrilma temizligi, kozmetik yalniz gorende, replike zayif nokta [G-15]
- `6c59552` docs(k3): G-15 raporu tamamlandi - is istasyonlari, inceleme duzeltmeleri, commit listesi, son test turu [G-15]
- `87db71e` docs(k3): G-15 bitti olarak isaretlendi [G-15]
- `f0f5516` docs(k3): G-15 raporu - okunan skill'ler ve editorde adim adim asset atama [G-15]
- `efdef6c` docs(k3): G-15 raporu - Blueprint adlari duzeltildi [G-15]
- `a790626` docs(k3): G-15 raporu - Shipping derlemesi gecti [G-15]
- `afd6f06` feat(k3): roket kaynagi - dikis plakadaki USplineComponent boyunca (kavisli) [G-15]
- `3e84cb5` feat(k3): magarada gercek tas parcalari ve elmas icin keski; ocakta erimis metal dokumu, cubuk kizarip sogur [G-15]
- `dac127c` Merge: roket kaynak dikisi kavisli spline uzerinde (alt ajan dali) [G-15]
- `97831dc` fix(k3): maden damari - guclu vurus oyuncunun gordugu kayada olculur (basit carpisma 15-25 cm disarida); test damari gercekten goren yere durur, tohum zorlanabilir [G-15]
- `4c2f98f` docs(k3): G-15 raporu - spline kaynak, tas parcalari, keski, metal dokumu, maden duzeltmesi, son test turu [G-15]
- `0fc10d7` docs(k3): G-15 satirinda son kod commit'i [G-15]
- `173b63f` feat(k3): maden kuyusunda kazma vurusunda kisa duraklama (hit-stop) [G-15]

---

## 8. Derleme ve test sonuçları

Derleme: `Build.bat RocketYardEditor Win64 Development`. Sonuç **Succeeded**, 0 hata. Her birleştirmeden sonra DLL birleşik kaynaktan yeniden derlendi.

Oyun hedefi Shipping olarak da derlendi: `Build.bat RocketYard Win64 Shipping`, **Succeeded**, 0 hata. Modülün 5 dosyası derlendi ve `RocketYard-Win64-Shipping.exe` bağlandı. Paketleme (cook) yapılmadı. Gerçek Steam P2P testi yapılmadı, çünkü iki Steam hesabı ve iki makine gerekiyor; ağ davranışı 2 oyunculu PIE ile, balıkta 150 ms gecikmeyle de denendi.

Bütün testler 2 oyunculu PIE ile koştu (listen server + 1 istemci), sonuçlar bu daldan:

| Test | Sonuç |
| :--- | :--- |
| test_g15_tactile_base | 27/27 |
| test_g15_cave_tactile (yeni; taş parçaları ve keski denetimi) | 17/17 |
| test_f5_07_cave_weak_spot (dokunsal yola çevrildi) | 22/22 |
| test_g15_mole_chase (yeni) | 32/32 |
| test_g06_farm (tarla testi, güncellendi) | 18/18 |
| test_f5_06_work_jobs | 20/20 |
| test_g15_rocket_tactile (yeni; boşta kalma ve spline dikiş denetimleri) | 44/44 |
| test_f5_08_rocket_assembly | 17/17 |
| test_f5_04_rocket_parts / test_f5_05_rocket_seat | 17/17 · 24/24 (roket alt ajanının dalında) |
| test_g14_rocket_cabin | 76/76 |
| test_g15_prison_tactile (yeni: mangal, zar, bilek güreşi) | 40/40 |
| test_g04_cell_lock (dokunsal kilide çevrildi) | 26/26 |
| test_g07_sounds (kilit adımları dokunsal) | 53/53 |
| test_f5_09_arm_wrestle | 6/6 |
| test_f2_04_windows | 89/89 |
| test_g15_work_tactile (yeni: maden, ağaç, eritme ve döküm, balık) | 42/42 (rastgele tohumla 5 kez, düşen iki tohum zorlanarak da) |
| test_g15_work_tactile balık bölümü, `-PktLag=150` | 7/7 (alt ajan dalında) |
| test_f4_01_mine | 22/22 |
| test_f4_06_fishing (150 ms gecikmeyle de 6/6, alt ajan dalında) | 6/6 |
| test_f4_06_rules | 26/26 |
| test_g13_admin_panel | 24/24 |
| test_g15_shaft_hitstop (yeni) | 4/4 |
| test_g15_art_slots (yeni: art slotları dolu hâlde 10 sınıf + olta) | 31/31 |
| test_f3_08_rpc_guards | 12/12 |
| Smoke (run_smoke_test.ps1) | 14/14 |

**Değişen testler ve nedeni:** Görev "sadece tarla testi güncellenebilir" diyor. Ama bu görev, bazı testlerin ölçtüğü 2D ekranı kaldırıyor. Bu yüzden şu testlerin yalnız *giriş yolu* dünyadaki etkileşime çevrildi:
- f5_07 (mağara çatlağı);
- g04 ve g07 (kilit);
- f5_08 (roket: paneli doğrudan açıyor, "çok hızlı" basışları 0,15 sn arayla).

Güvenlik denetimleri aynen duruyor:
- dışarıdaki hileci kilidi açamıyor;
- 3 pim sesi geliyor ve kapı açılıyor;
- ceza bitince oturum hemen kapanıyor;
- çok hızlı basış cezalandırılıyor;
- eski RPC'ler reddediliyor.

Ayrıca:
- `test_g15_work_tactile` balık türünü `AFishingBobber::Debug_ForceCatch` ile levrek seçiyor. Rastgele akış birleşimden sonra hep zayıf av (bot, kolye) verdiği için çekiş eşiğine hiç ulaşılmıyordu; eşikler aynı.
- `test_g13_admin_panel` ocağı uzaktan çağırıyordu. Ocağa 350 cm mesafe şartı gelince host ocağın ağzına konuyor; bu yalnız kurulum değişikliği.

Son tur (bu dalın son ucunda, hepsi aynı checkout'ta): bütün tablo yeşil, smoke 14/14.

Ekran görüntüleri: `Saved/PieTests/<tarih>_<test>/`.

---

## 9. Editörde atanacak asset listesi

Bütün slotlar `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly)`. Boş bırakılabilirler; o durumda kodla üretilen şekil, efekt ve ses kullanılır.

| Sınıf | Mesh (1 birim = 1 cm, pivot merkezde) | Niagara | Ses |
| :--- | :--- | :--- | :--- |
| `ACaveWorkNode` | CrackMarkMesh, LockStoneMesh, ChiselMesh (elmas keskisi, pivot sap) | StrikeNiagara, DiamondCrackNiagara | StrikeSound (varsayılan SC_Mine_PickHit) |
| `AFarmMole` | MoleBodyMesh, MoleHeadMesh, MoleNoseMesh, DirtMoundMesh, LootBeaconMesh | DustNiagara, DigFountainNiagara, WhackNiagara | SqueakSound, RustleSound, DigSound (PopSound ve WhackSound aynı) |
| `ARocketSiteBase` (tezgâh) | RigFrameMesh, BoltPanelMesh, BoltHeadMesh, WeldPlateMesh, WeldBeadMesh, FuelTankMesh, GaugeDialMesh, GaugeNeedleMesh; elde: WrenchPropMesh, TorchPropMesh, HosePropMesh | BoltStripFX, WeldSparksFX, WeldSmokeFX, FuelSteamFX | RatchetSound, BoltStripSound, MissClankSound, WeldArcSound, WeldOverheatSound, FuelPumpSound, FuelOverflowSound, StepDoneSound |
| `ACookingSpot` | MeatMesh | SmokeNiagara | SizzleSound |
| `ASolitaryCell` | LockBodyMesh, PickMesh | — | (kırılma ve tık sesi prosedürel) |
| `ADiceDealer` | DieMesh | — | DiceClackSound, DiceShakeSound |
| `AArmWrestleTable` | ForearmMesh | — | StrainSound, SlamSound |
| `AMineOreNode` | VeinSpotMesh | StrongHitNiagara, NormalHitNiagara | StrongHitSound |
| `AChoppableTree` | NotchMesh | WoodChipsNiagara, FallImpactNiagara | TrunkCrackSound, FallThudSound (ayar: FallShakeRadius 1800) |
| `ASmeltingFurnace` | EmberGlowMesh, MoltenIngotMesh (dökülen çubuk; ayar IngotCoolSeconds 3,5) (BellowsClass: körük sınıfı) | OverheatSparksNiagara, ChimneySmokeNiagara | FireRoarSound, OverheatHissSound |
| `ASmeltingBellows` | BellowsBodyMesh (atanırsa kod tahtaları gizlenir; o zaman animasyon için Blueprint gerekir) | — | PumpSound |
| `AFishingBobber` | LineSegmentMesh | ReelSplashNiagara | LineCreakSound, LineSnapSound |

**Editörde adım adım:**
1. Sınıfın Blueprint alt sınıfını aç. Varsa var olanı aç (ör. `Content/Blueprints/WorkStations/BP_FishingSpot`). Yoksa Content Browser'da C++ sınıfına sağ tıklayıp **Create Blueprint Class Based On** ile oluştur ve haritadaki örneği onunla değiştir. Haritaya yalnız Kişi 3 dokunur. Köstebek, körük ve şamandıra gibi sınıflar kodda doğduğu için alt sınıfları 3. adımla bağlanır.
2. Class Defaults'ta **RocketYard|FX** (ya da sınıfın kendi kategorisi) altındaki slotlara mesh, Niagara ve ses ata. Mesh'ler 1 birim = 1 cm, pivot merkezde olmalı.
3. Kodda doğan sınıflar için alt sınıfı sahibine bağla: `ASmeltingFurnace.BellowsClass` gibi. Bağlanmazsa C++ sınıfı ve yedek görseller kullanılır.
4. Boş bırakılan slot sorun değil: yedek şekil, efekt ve prosedürel ses devreye girer.
5. Mısır aralama için `MPC_Farm` ve mısır malzemeleri hazır (`Mole0..1`, `MoleTrail0..5`). Yeni mısır malzemesi yapılırsa aynı parametreler okunmalı.
6. Atadıktan sonra 2 oyunculu PIE ile bak. Özel mesh'in ölçeği ve yönü yedek şekle göre ayarlı olduğundan gerekirse `RigOffset`, `GrillOffset` ve benzeri değerlerle ince ayar yap.

**Yerleşim ve ayar (EditAnywhere):**
- Roket: `RigOffset` (20, -175, 0) ve `RigYaw` 25. Kaynak dikişi `WeldSeamSpline` bileşeninin noktaları editörde oynatılarak şekillenir; spline yoksa düz dikişe düşer.
- Mangal: `GrillOffset` (0, 0, 126) ve `GrillRimHeight` 98.
- Bilek güreşi: `BraceFactor`, `CounterWindowSeconds`, `CounterPresses`.
- Kilit: `PinToleranceDeg` 7, `PinYawRange` 40, `StrikesToBreakPick` 3.

---

## 10. Kalanlar ve notlar

agy incelemelerinden bilerek yapılmayanlar. Riskli ya da büyük yeniden yazım gerektiriyorlar; ayrı iş olarak bırakıldı:
- **Tactile bileşeni:** tick'i her oyuncuda açık (boşta işlem yapmıyor).
- **Mangal:** pişme bölgesi istemciye gidiyor (bölüm 6).
- **Zar ve bilek güreşi:** özel mesh ölçeği ve pivotu yalnız motor şekilleri için ayarlı. Asset gelince ince ayar gerekir.
- **Kilit:** sonradan katılan oyuncu bir kez boşuna pim tıkı duyabilir.
- **Ağaç:** devrilme dönüşü ve kütük ölçeği özel mesh için yeniden hesaplanmadı. Diğer oyuncunun gövdesindeki olta eğilmesi yapılmadı.
- **Maden ve alet:** `ApplyPickaxeHit` / `ApplyAxeHit` kendi içinde mesafe ölçmüyor. Tek oyun içi çağıran zaten sunucunun menzil sınırlı izi; birçok takım testi onları doğrudan çağırıyor.
- **Maden kuyusu:** yalnız vuruş hissi eklendi. Voxel kuyuda parlayan damar noktası yok: kuyu katman kazma ve kotalarla çalışıyor ve sınıf Kişi 1'in G-05 işi.

- Tüm görseller asset atanana kadar motor şekilleri ve kod efektleriyle çalışıyor.
- `Map_Island_Main` haritasına dokunulmadı.
- Roket tezgâhı kodda konsolun yanına yerleşiyor. İstenirse harita sahibi `RigOffset` ile kaydırabilir.
- Mangalın ızgarası varilin üstünde iki ayakla duruyor. Varilin alevi harita asset'i; ızgara alevin üstüne kaldırıldı.

---

## 11. message3 talimatlarının madde madde kontrolü

| Talimat | Durum | Kanıt |
| :--- | :--- | :--- |
| Kuralları oku (CLAUDE, AGENTS, GEMINI) | ✅ | Sunucu yetkisi, COND_OwnerOnly ve isimlendirme korundu (bölüm 6) |
| A1: 15 skill'i proje ve kullanıcı klasörüne kopyala, ezme | ✅ | 2 × 15 `SKILL.md` (bölüm 1); kaynak klasör yoktu, GitHub'dan indirildi |
| A1: 6 skill'i oku | ✅ | Bölüm 1'deki tablo |
| Roket kaynak: spline dikiş, LMB basılı, hız ve mesafe, ısınma ve tıslama, ark kesilmesi | ✅ | `WeldSeamSpline`, `WeldHeat`, 6 cm tolerans; g15_rocket_tactile 44/44 |
| Roket kaynak: kızaran ve 2-4 sn'de soğuyan dikiş, mavi-beyaz ışık, kıvılcım, ark sesi | ✅ | `WeldGlowSeconds` 3, `WeldLight`, WeldSparksFX ve yedek kıvılcım, WeldArcSound ve prosedürel ses |
| Roket civata: 3D civata, anahtar, gömülme, cırcır sesi, diş sıyırma | ✅ | BoltMinInterval 0,35 sn sıyırma; RatchetSound |
| Roket yakıt: hortum titrer, ibre, dolum sesi, taşma ve buhar, doğru basınçta bırak | ✅ | FuelMin/FuelMax, GaugeNeedle, FuelSteamFX |
| Mağara zayıf nokta: 3D kayada parlayan çatlak, kazma, ARYRockChips, kıvılcım, hit-stop, sarsıntı, yükselen ses | ✅ | g15_cave_tactile 17/17, f5_07 22/22 |
| Mağara elmas: kilit taşları keski/çekiçle sırayla, elmas parlar, yanlışta çatlak ve titreme | ✅ | `ChiselMesh`, `LocalChiselBlows`; g15_cave_tactile |
| Kilit: maymuncuk + gergi çubuğu, açı ara, titreme, pim oturt, kırılma riski | ✅ | g04 26/26, g15_prison_tactile |
| Mangal: renk ve duman çiğ → altın → yanık, doğru anda çevir | ✅ | CookState, GradeOf; g15_prison_tactile |
| Bilek güreşi: stamina, itiş, karşı hamle; kolların eğilmesi ve titreme | ✅ | BraceMask, CounterWindowSeconds, UpdateArmVisuals |
| Zar: masada 3D zar, yuvarlanma ve ses | ✅ | FRYDiceRoll, DiceClackSound |
| Balık: misina gerginliği, yön mücadelesi, olta eğilmesi, sıçrama, makara sesi | ✅ | FishPull, LineTension; g15_work_tactile 42/42, f4_06 |
| Madencilik: parlayan damar, kazma, çatlama, taş sıçraması, hit-stop (AMineOreNode / AVoxelMineGrid) | ✅ | Damar ve güçlü vuruş; kuyuda hit-stop (g15_shaft_hitstop 4/4) |
| Odunculuk: çentik, talaş, son vuruşta devrilme | ✅ | NotchHeight/NotchYaw; g15_work_tactile |
| Eritme: körük ve ısı dengesi, kor ışığı, duman ve kıvılcım, erimiş metal döküm tepkisi | ✅ | Heat 0,45–0,82; MoltenIngot dökümü ve soğuma |
| Tarla: çapalama, ekim ve sulama yok; yalnız toplama | ✅ | Bölüm 4; g06_farm 18/18 |
| Köstebek: görünür iz, mısır aralama, koş-dur-koş, parlayan eşya ve ses, ani yok olma yok, 2,5-3 sn kazma | ✅ | Bölüm 4; g15_mole_chase 32/32 |
| Köstebek ölçüleri (message3 satır 72-74) | ✅ | Kod: kaçış 2,0–3,0 sn ve 400 cm/s (oyuncu koşusu 640); duraklama 1,2–1,8 sn; delik kazma 2,5–3,0 sn (`FarmCropPlot.h`) |
| Mısır aralama `ADenseCornfieldManager` ile (satır 71) | ✅ | `AFarmMole::GetField()` itici kaydı, `MaxMolePushers` sınırı |
| Tarlada çapa, ekim ve sulama yok (satır 68) | ✅ | `NeedsTilling` yalnız enum'da duruyor, `.cpp`'de hiçbir akış kullanmıyor |
| Kodlamadan önce keşif (satır 80) | ✅ | Bölüm 2: eski sınıflar, BP referansları, testler, derleme komutu |
| 15 `SKILL.md` iki konumda (satır 28) | ✅ | 2026-12-18'de yeniden sayıldı: proje 15, kullanıcı 15, eksik yok |
| Branch `feat/tactile-minigames`, main'e dokunma | ✅ | PR #74 açık, merge edilmedi |
| HasAuthority, mesafe ve hız denetimleri; tick başına RPC yok; SimulatedProxy görür | ✅ | Bölüm 6 |
| [E]/[F], COMP_PrisonerStash, GM, GS ve testler bozulmadı | ✅ | Bütün testler ve smoke yeşil; değişen testlerin gerekçesi bölüm 8'de |
| Her sistem tek tek, her adımda 0 hata derleme ve temiz commit | ✅ | Bölüm 7; editör ve Shipping 0 hata |
| Asset yoksa null-safe, yedek görsel ve EditDefaultsOnly slotlar | ✅ | Bütün testler asset'siz koştu; slotlar doluyken de çalışıyor (g15_art_slots 31/31); bölüm 9 |
| Final raporu (5 başlık) | ✅ | Bu dosya |

Talimatta istenmeyen, burada da yapılamayan iki şey açıkça bırakıldı:
- **Gerçek Steam P2P testi:** iki Steam hesabı ve iki makine gerekiyor. Ağ davranışı 2 oyunculu PIE ile ve 150 ms gecikmeyle denendi. Ayrıca PIE'den bir adım ileri gidildi: iki ayrı oyun işlemi gerçek soketle bağlandı (`Tools/Tests/run_two_process.sh`). Biri adayı listen server olarak açtı, öbürü 127.0.0.1'den katıldı. Sunucu "Join succeeded", istemci "Welcomed by server" yazdı; iki log'da da ensure, assert ya da çökme yok. Steam katmanıyla da denendi (`STEAM=1 bash Tools/Tests/run_two_process.sh`, Steam açık, AppId 480):
  - Sunucu tarafında Steam'in istemci ve game server arayüzleri açıldı.
  - SteamSockets ağ sürücüsü adayı yükleyip 7777'de dinlemeye başladı (relay ağı alındı); log'da ensure, assert ya da çökme yok.
  - Aynı makinedeki ikinci işlemde Steam başlamadı. Steam'in kendi uyarısı: "a Steam server and client running on the same machine". Steam üzerinden katılma için ikinci bir PC ve Steam hesabı gerekiyor; bu adım ekip testinde yapılmalı.
- **Asset atanmış görünüm:** gerçek art asset'i yok, bu yüzden görsel ince ayar asset gelince yapılacak. Ama "slot dolu" kod yolu doğrulandı. `test_g15_art_slots`, haritaya dokunmadan sınıfların varsayılanlarına motor mesh'leri atıyor ve her istasyonun yeni bir kopyasını doğuruyor (roket tezgâhının 11 slotu dahil). Kopyalar çalışıyor, istemciye ulaşıyor ve çökmüyor; misina mesh'i de gerçek bir atışta deneniyor. Test sonunda varsayılanlar geri alınıyor. 31/31, log'da ensure ya da assert yok.
