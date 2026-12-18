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
| **Roket montajı** | Çubukta zamanlama | Konsolun yanında bir tezgâh: civatalar, kaynak dikişi, yakıt deposu ve göstergesi | Civata: parlayan civataya bak, her tur için Sol Tık. Çok hızlı çevirirsen diş sıyrılır ve civatalar fırlar. Kaynak: Sol Tık basılı, dikiş boyunca soldan sağa götür; durursan dikiş ısınır, dikişten çıkarsan ark kesilir. Yakıt: dolum ağzına bak ve Sol Tık basılı tut; taşarsa yakıt sıfırlanır; aralıkta bırakırsan adım biter |
| **Mağara: zayıf nokta** | Ekranda 3 çatlak | Kayanın üstünde parlayan 3 çatlak çubuğu; kazmayla vurulur | Çatlağa bak, Sol Tık ile sallan. Sunucu kayadaki vuruş noktasını ölçer |
| **Mağara: elmas** | Ekranda kilit taşları | Elmasın etrafında 4 kilit taşı; sıradaki camgöbeği parlar | Sıradaki taşa vur. Yanlış taş ya da elmas çatlar; 3 hata elması kırar |
| **Tarla** | Çapalama, ekim, sulama | Kaldırıldı (parseller artık sahne). Yalnız mısır ve ot toplama kaldı | Bkz. bölüm 4 |
| **Köstebek** | Aniden çıkıp yok olur | Kovalamaca: iz bırakır, mısırı yarar, kaçar, durup bakar, deliğine dalar | Kazma ya da balta ile vur |
| **Kilit (hücre)** | Ekranda pim çubuğu | Elde kilit, maymuncuk ve gerdirme anahtarı | Sağ Tık basılı tutarak gerdir, bakışınla maymuncuğu çevir; titreyince Sol Tık ile pimi oturt. Yanlış açıda zorlamak maymuncuğu eğer, 3. seferde kırar ve pimler düşer. [E] ile bırak |
| **Mangal** | Çubukta iğne | Izgarada balık eti: çiğ pembe, altın sarısı, kömür. Duman ve cızırtı pişmeye göre artar | [E] eti koyar. Altın sarısı olunca Sol Tık ile çevir (et zıplar ve döner), tekrar Sol Tık ile al. Fazla kalırsa kömür olur ve kendiliğinden iner |
| **Bilek güreşi** | Ekranda basma | Masada iki önkol ve kenetli yumruk; dengeyle eğilir, masa sallanır | Sol Tık ile düzenli bas. Sağ Tık basılı: diren (itmezsin, tutuş harcarsın, sana gelen itiş ×0,55). Kemal yüklenirken direnip hemen ardından basmak karşı hamle (+3 basış). [E] kalk (bahis gider) |
| **Zar** | Ekranda sonuç | Dört 3D zar masaya yuvarlanır ve sunucunun attığı yüzlerle durur; tık, gümleme ve sallama sesi | Bahis ekranı aynı ($25 / $50 / $100) |
| **İş istasyonları** | Çubukta zamanlama | *İş istasyonları alt ajanı bitince doldurulacak* (bkz. bölüm 5) | |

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

*İş istasyonları alt ajanı tamamlanınca bu bölüm doldurulacak.*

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
- **Bilerek bırakılan:** mangalın pişme saati ve bölgesi istemciye gidiyor; etin rengi sürekli değişebilsin diye. Hile yapılmış bir istemci tam kıvamı hesaplayabilir. Bunun etkisi küçük (+45 can).

---

## 7. Commit listesi (`main..feat/tactile-minigames`)

COMMIT_LIST

---

## 8. Derleme ve test sonuçları

Derleme: `Build.bat RocketYardEditor Win64 Development`. Sonuç **Succeeded**, 0 hata. Her birleştirmeden sonra DLL birleşik kaynaktan yeniden derlendi.

Bütün testler 2 oyunculu PIE ile koştu (listen server + 1 istemci), sonuçlar bu daldan:

| Test | Sonuç |
| :--- | :--- |
| test_g15_tactile_base | 27/27 |
| test_g15_cave_tactile (yeni) | 15/15 |
| test_f5_07_cave_weak_spot (dokunsal yola çevrildi) | 22/22 |
| test_g15_mole_chase (yeni) | 32/32 |
| test_g06_farm (tarla testi, güncellendi) | 18/18 |
| test_f5_06_work_jobs | 20/20 |
| test_g15_rocket_tactile (yeni) | 37/37 |
| test_f5_08_rocket_assembly | 17/17 |
| test_f5_04_rocket_parts / test_f5_05_rocket_seat | 17/17 · 24/24 (roket alt ajanının dalında) |
| test_g14_rocket_cabin | 76/76 |
| test_g15_prison_tactile (yeni: mangal, zar, bilek güreşi) | 40/40 |
| test_g04_cell_lock (dokunsal kilide çevrildi) | 26/26 |
| test_g07_sounds (kilit adımları dokunsal) | 53/53 |
| test_f5_09_arm_wrestle | 6/6 |
| test_f2_04_windows | 89/89 |
| İş istasyonu testleri | *alt ajan bitince* |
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

Ekran görüntüleri: `Saved/PieTests/<tarih>_<test>/`.

---

## 9. Editörde atanacak asset listesi

Bütün slotlar `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly)`. Boş bırakılabilirler; o durumda kodla üretilen şekil, efekt ve ses kullanılır.

| Sınıf | Mesh (1 birim = 1 cm, pivot merkezde) | Niagara | Ses |
| :--- | :--- | :--- | :--- |
| `ACaveWorkNode` | CrackMarkMesh, LockStoneMesh | StrikeNiagara, DiamondCrackNiagara | StrikeSound (varsayılan SC_Mine_PickHit) |
| `AFarmMole` | MoleBodyMesh, MoleHeadMesh, MoleNoseMesh, DirtMoundMesh, LootBeaconMesh | DustNiagara, DigFountainNiagara, WhackNiagara | SqueakSound, RustleSound, DigSound (PopSound ve WhackSound aynı) |
| `ARocketSiteBase` (tezgâh) | RigFrameMesh, BoltPanelMesh, BoltHeadMesh, WeldPlateMesh, WeldBeadMesh, FuelTankMesh, GaugeDialMesh, GaugeNeedleMesh; elde: WrenchPropMesh, TorchPropMesh, HosePropMesh | BoltStripFX, WeldSparksFX, WeldSmokeFX, FuelSteamFX | RatchetSound, BoltStripSound, MissClankSound, WeldArcSound, WeldOverheatSound, FuelPumpSound, FuelOverflowSound, StepDoneSound |
| `ACookingSpot` | MeatMesh | SmokeNiagara | SizzleSound |
| `ASolitaryCell` | LockBodyMesh, PickMesh | — | (kırılma ve tık sesi prosedürel) |
| `ADiceDealer` | DieMesh | — | DiceClackSound, DiceShakeSound |
| `AArmWrestleTable` | ForearmMesh | — | StrainSound, SlamSound |
| İş istasyonları | *alt ajan bitince* | | |

**Yerleşim ve ayar (EditAnywhere):**
- Roket: `RigOffset` (20, -175, 0) ve `RigYaw` 25.
- Mangal: `GrillOffset` (0, 0, 126) ve `GrillRimHeight` 98.
- Bilek güreşi: `BraceFactor`, `CounterWindowSeconds`, `CounterPresses`.
- Kilit: `PinToleranceDeg` 7, `PinYawRange` 40, `StrikesToBreakPick` 3.

---

## 10. Kalanlar ve notlar

- Tüm görseller asset atanana kadar motor şekilleri ve kod efektleriyle çalışıyor.
- `Map_Island_Main` haritasına dokunulmadı.
- Roket tezgâhı kodda konsolun yanına yerleşiyor. İstenirse harita sahibi `RigOffset` ile kaydırabilir.
- Mangalın ızgarası varilin üstünde iki ayakla duruyor. Varilin alevi harita asset'i; ızgara alevin üstüne kaldırıldı.
