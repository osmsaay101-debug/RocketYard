# F6 iş bölümü — 3 ajan

F6 "Kalıcılık ve çok oyunculu sağlamlık" üç ajana bölündü (kullanıcı kararı, 2026-12-16).

| Kişi | Kim | Nerede | Maddeler | Yük |
| :--- | :--- | :--- | :--- | :--- |
| **Kişi 1** | Claude Code | bu bilgisayar, `C:\Users\Taha\Desktop\RocketYard` | **F6-01** PlayerState + yeniden bağlanma, **F6-02** kayıt sistemi + kaybetme | L + M (en kritik kısım) |
| **Kişi 2** | Antigravity | bu bilgisayar, **ayrı klasör** `C:\Users\Taha\Desktop\RocketYard_K2` | **F6-03** Steam lobi + kopma + seamless travel, **F6-05** ekranlar | M + M |
| **Kişi 3** | Antigravity | diğer bilgisayar | **F6-04** her karede giden süreler, **F6-06** mağara girişi donması | S + S |

Faz çıkış testi (gerçek Steam, 3 bilgisayar) insanlarla yapılır; üç ajanın işi bitince.

---

## 1. Herkes için ortak kurallar

1. **Başlamadan:** `git fetch origin` → `git pull --rebase origin main` → `AGENTS.md`, `GEMINI.md`, `docs/YAPILACAKLAR.md` ve bu dosyayı oku.
2. **Sahiplen:** maddenin satırına `— 🚧 Kişi N · tarih · branch` ekle, yalnızca o satırı commitle, main'e push'la (AGENTS.md 3.1). Sonra branch'i aç: `feat/k<N>-f6-0x-<kisa-ad>`.
3. **PR yok (kullanıcı kararı):** iş bitince branch doğrudan main'e alınır:
   ```
   git fetch origin
   git rebase origin/main
   # DLL çakışırsa: git checkout --theirs Binaries/Win64/UnrealEditor-RocketYard.dll ; git add ... ; git rebase --continue
   Build.bat RocketYardEditor Win64 Development -Project=<yol>/RocketYard.uproject -WaitMutex   (DLL'i birleşik kaynaktan yeniden derle)
   testleri tekrar koş
   git add Binaries/Win64/UnrealEditor-RocketYard.dll ; git commit -m "chore(k<N>): DLL yeniden derlendi [F6-0x]"
   git checkout main ; git pull --rebase origin main ; git merge --ff-only <branch> ; git push origin main
   ```
   Push reddedilirse baştan (rebase → derle → test → ff-merge). Çakışan DLL'lerden birini seçip bırakma; her zaman yeniden derle.
4. **Dosya sahipliği** (bölüm 5'teki tablo): başkasının dosyasına dokunma. Zorunluysa yalnızca tabloda izin verilen satırlara dokun.
5. **`Map_Island_Main.umap` F6 boyunca kimse tarafından kaydedilmez.** Harita ikili dosya, birleştirilemez. Haritada bir değişiklik gerekirse bunu C++ varsayılanı ya da aktöre eklenen bileşenle çöz; olmuyorsa Kişi 1'e not bırak (`docs/F6_IS_BOLUMU.md` sonundaki "Notlar" bölümüne).
6. **Sunucu yetkisi:** yeni her `Server` RPC'si için AGENTS.md bölüm 5'teki üç soru kodda cevaplanır (kim, ne kadar uzaktan, ne sıklıkla).
7. **Test:** editör derlenir; mümkünse 2 oyunculu PIE testi yazılır (`Tools/Tests/ry_pie.py` + `run_pie_test.sh`), gecikmesiz ve `PIE_EXTRA_ARGS="-PktLag=150"` ile. 3 oyuncu için `PIE_PLAYERS=3`. Bitirmeden duman testi: `powershell -ExecutionPolicy Bypass -File Tools/Tests/run_smoke_test.ps1`. Test raporu `docs/test/f6_0x/` altına konur.
8. **Doğrulanmayan şey işaretlenmez.** Gerçek Steam gerektiren bir kutucuk PIE'de doğrulanamıyorsa `[ ]` kalır, altına `⚠️ Kısmen: …` yazılır.
9. Commit mesajı: `<tür>(k<N>): <ne yapıldı> [F6-0x]`. Her anlamlı adımda commit + kendi branch'ine push.
10. Commitlenmez: `Saved/`, `Intermediate/`, `DerivedDataCache/`, `Tools/Blender/Work/`.
11. Diğer ajanların 🚧/✅ notlarına dokunma. Kendi maddeni bitirince kullanıcıya hangi maddeyi işaretlediğini söyle.

## 2. Kişi 1 (Claude) — F6-01, F6-02

- **F6-01:** yeni `APS_Prisoner` (para, zula, şüphe, göğüs numarası). Yeniden bağlanan oyuncu kimliğiyle (Steam ID; PIE'de oyuncu adı) eşleşir, verisi `InactivePlayerArray`'den geri gelir. Numara artık `PlayerId`'ye bağlı değil.
  - **Sözüm:** `Pawn->GetStashComponent()` ve stash'in Blueprint/Python'a açık fonksiyonları aynı kalır. Diğerlerinin kodu bozulmaz.
- **F6-02:** `URY_SaveGame` + her sabah otomatik kayıt (gün, kasa, roket, oyuncu verisi). Kota cezaları (K3) `DT_*` tablosundan, kaybetme durumu ve GDD'deki yazısı.
- **Kişi 2'ye vereceğim API** (F6-02'nin ilk adımında main'e konur, o gelene kadar Kişi 2 kayıt ekranına başlamaz):
  - `URY_SaveSubsystem` (`UGameInstanceSubsystem`, `Source/RocketYard/Core/RY_SaveSubsystem.h`):
    - `bool HasSave() const` (BlueprintPure)
    - `FRYSaveSummary GetSaveSummary() const`: gün, ortak kasa, roket aşaması, kayıt tarihi metni.
    - `void SetLoadOnNextHost(bool bLoad)`: menü "Kaydı yükle"de bunu `true` yapar, sonra her zamanki `CreateLobby` çağrılır. GameMode haritada açılınca kaydı yükler.
    - `void DeleteSave()`
  - **Kaybetme:** sunucu her oyuncuya mevcut `Client_OnMatchEnded(false, Reason)` çağrısını yollar. Ekranı `APC_PrisonerController_K2::OpenMatchEndScreen(bEscaped=false, Reason)` gösterir (Kişi 2).

## 3. Kişi 2 (Antigravity, bu bilgisayar) — F6-03, F6-05

**Çok önemli — aynı bilgisayar:** Claude `C:\Users\Taha\Desktop\RocketYard` klasöründe çalışıyor. **O klasörde dosya açma, derleme, git komutu çalıştırma.** Kendi çalışma ağacını aç:
```
cd C:\Users\Taha\Desktop\RocketYard
git fetch origin
git worktree add C:\Users\Taha\Desktop\RocketYard_K2 -b feat/k2-f6-03-steam-lobi origin/main
cd C:\Users\Taha\Desktop\RocketYard_K2
git lfs pull
```
- `git switch main` bu klasörde çalışmaz (main ana klasörde açık). Sahiplenme commit'ini şöyle yap: `git fetch origin ; git switch --detach origin/main ; satırı düzenle ; git commit ; git push origin HEAD:main ; git switch feat/k2-...`. Merge de aynı şekilde: `git push origin <branch>:main` (önce `git rebase origin/main`, derle, test). ff olmazsa push reddedilir; o zaman yeniden rebase et.
- İlk editör açılışı uzun sürer (bu klasörün kendi shader önbelleği yok).
- Aynı anda iki editör açık olacağı için PIE testlerinde `PIE_TIMEOUT=900` ver.

**F6-03 sırası:**
1. `FindAndJoinFirstLobby`: yalnızca Steam arkadaşlarının lobileri. Yoksa "Lobi bulunamadı" mesajı. Herkese açık lobi ayrı bir düğme ("Açık lobiye katıl"). `SteamLobbySubsystem.cpp:328-340` ilk sonucu seçen kod.
2. `GEngine->OnNetworkFailure()` ve `OnTravelFailure()` yakalanır. Neden saklanır (subsystem'de), menüye dönülür, menü nedeni gösterir: "Host ayrıldı", "Bağlantı zaman aşımı", "Sunucu dolu" vb.
3. Seamless travel: `AGM_PrisonIsland` kurucusunda **yalnızca** `bUseSeamlessTravel = true;` satırını ekle, o dosyada başka değişiklik yapma (dosya Kişi 1'in). Oyuncu verisinin travel'da korunması (`CopyProperties`) Kişi 1'in işi (F6-01).
4. PIE'de doğrulanabilir: host kapanınca istemci menüye dönüp "Host ayrıldı" görüyor (PIE testinde sunucu dünyasını kapatıp istemcinin menüye dönüşünü kontrol et). "Arkadaşsız katılma yabancıya bağlamıyor" gerçek Steam ister; kod incelemesi + log ile anlat, gerçek testi faz çıkışına bırak, kutucuğu dürüst işaretle.

**F6-05:**
1. Bağlantı hatası ekranı (F6-03'le birlikte).
2. Kaybetme ekranı: `OpenMatchEndScreen(false, Reason)`. Başlık "KAYBETTİNİZ", neden, "Menüye dön". `bEscaped=true` kaçış ekranı bozulmasın.
3. Kayıt yükleme: ana menüde "Kaydı yükle" düğmesi. `HasSave()` yoksa gri. Özet (gün, kasa, roket). Yalnızca host yükler. Kişi 1'in API'si main'e gelince başla.
4. Her ekranın PIE ekran görüntüsü `docs/test/f6_05/` altına.

Dosyaların: `Core/SteamLobbySubsystem.*`, `UI/WBP_MainMenuBase.*`, yeni ekran widget'ları, `UI/PC_PrisonerController_K2.*` (yalnızca maç sonu ekranı ve menüye dönüş kısmı), `Config/DefaultEngine.ini`.

## 4. Kişi 3 (Antigravity, diğer bilgisayar) — F6-04, F6-06

Kurulum: `git lfs install`, depoyu klonla, `git lfs pull`. Motor başka yerdeyse testlerde `UE_ROOT="D:/Epic Games/UE_5.8"` ver.

**F6-04 (önce bunu yap, Kişi 1 ile aynı dosyalara küçük dokunuyor; erken bitir ki çakışma az olsun):**
1. `AGS_IslandState`:
   - `PhaseTimeRemaining` artık **replike edilmez**.
   - Yerine replike `double PhaseEndServerTime` ve `bool bPhaseTimerFrozen` + donmuşken kalan süre (`FrozenPhaseRemaining`) gelir.
   - `UFUNCTION(BlueprintPure) float GetPhaseTimeRemaining() const` eklenir: `PhaseEndServerTime - GetServerWorldTimeSeconds()`, donmuşsa sabit değer.
2. Okuyan her yer bu fonksiyona geçer: `DormBridgeGate.cpp:198,218`, `PirateBoatBase.cpp:402`, `IslandAtmosphereController.cpp:162,203`, `WBP_MainHUD_Tick.cpp:23`, `GM_PrisonIsland.cpp` (`Tick` ve `ApplyPhaseState`'teki `PhaseTimeRemaining` satırları).
3. Admin dondurması `PC_PrisonerController_K2.cpp:132`'de `GM->bPhaseTimerFrozen`'ı çeviriyor. Donma/çözülmede bitiş zamanı kaydırılmalı, yoksa çözülünce faz hemen biter.
4. `AXRayFuseBox::CooldownRemaining` aynı şekilde: replike `CooldownEndServerTime`, getter.
5. Python testleri `phase_time_remaining` okuyor (`Tools/Tests/test_f5_01_boat_voyage.py` ve diğerleri: `grep -rn phase_time_remaining Tools/Tests`). `get_phase_time_remaining()` ile güncelle. Testler fazı `advance_phase` / admin ile ilerletiyor; bunlar bozulmasın.
6. Doğrulama:
   - Saat iki tarafta aynı: PIE testinde sunucu ve istemcinin `get_phase_time_remaining()` farkı ≤ 0.3 sn, PktLag 150'de de.
   - Her karede gönderilmiyor: `net.ListActorChannels` ya da `-NetTrace=1` + Unreal Insights. Ya da istemcide OnRep sayacıyla 10 sn'de GameState'in kaç kez güncellendiğini ölç. Ne ölçtüysen onu yaz.
   - `test_f2_02_hud_status.py`, `test_f5_01_boat_voyage.py`, `test_f5_exit_full_day.py` (`PIE_PLAYERS=3`) geçmeli.

Dosya sınırı: `GS_IslandState.*` ve `GM_PrisonIsland.*` dosyalarında **yalnızca faz süresiyle ilgili satırlar**. Geri kalanı Kişi 1'in (kayıt, kota cezası, PlayerState oraya giriyor). Diğer dokunduğun dosyalar senin.

**F6-06:**
1. `Cave/CaveEntrancePortalActor.cpp:97`'deki `FlushLevelStreaming(Full)` kaldırılır.
2. Mağara seviyesi, oyuncu girişe yaklaşınca async yüklenir: portal aktörüne C++'ta eklenen bir küre bileşeni, haritaya dokunmadan.
3. Sunucuda da yüklü olmalı (çarpışma ve yetki). Işınlama, seviye görünür ve yüklü olunca yapılır.
4. Geçişte istemcide kısa kararma: `PlayerCameraManager->StartCameraFade`, yalnızca yerel oyuncuda.
5. Doğrulama: PIE testinde giriş anında her karenin süresini kaydet (Python tick ile `unreal.SystemLibrary`/`get_world_delta_seconds`), en büyük kare < 100 ms. İki tarafta da mağaraya girilebiliyor; F4 mağara testleri (`grep -ln cave Tools/Tests`) hâlâ geçiyor.

## 5. Dosya sahipliği

| Dosya | Sahip | Not |
| :--- | :--- | :--- |
| yeni `Core/PS_Prisoner.*`, `Core/RY_SaveGame.*`, `Core/RY_SaveSubsystem.*` | Kişi 1 | |
| `Player/COMP_PrisonerStash.*`, `Player/CH_Prisoner.*` | Kişi 1 | |
| `Core/GM_PrisonIsland.*`, `Core/GS_IslandState.*` | Kişi 1 | Kişi 3: yalnızca faz süresi satırları. Kişi 2: yalnızca `bUseSeamlessTravel` satırı |
| kota cezası `DT_*`, `docs/GDD.md` kaybetme bölümü | Kişi 1 | |
| `Core/SteamLobbySubsystem.*`, `UI/WBP_MainMenuBase.*`, yeni ekran widget'ları, `Config/DefaultEngine.ini` | Kişi 2 | |
| `UI/PC_PrisonerController_K2.*` | Kişi 2 | Kişi 3: yalnızca satır 132 (dondurma) |
| `AI_And_Events/XRayFuseBox.*`, `DormBridgeGate.cpp`, `Environment/IslandAtmosphereController.cpp`, `UI/WBP_MainHUD_Tick.cpp`, `Cave/*` | Kişi 3 | `PirateBoatBase.cpp`: yalnızca satır 402 |
| `Binaries/Win64/UnrealEditor-RocketYard.dll` | herkes | her merge'de yeniden derlenir |
| `Map_Island_Main.umap` | **kimse** | F6 boyunca kaydedilmez |

## 6. Ajanlara verilecek başlangıç mesajları

**Kişi 2 (bu bilgisayardaki Antigravity):**
> Rocket Yard'da F6 için Kişi 2'sin. Önce `docs/F6_IS_BOLUMU.md` dosyasını (özellikle bölüm 1, 3 ve 5) ve `AGENTS.md`'yi oku. Senin maddelerin F6-03 ve F6-05. Claude aynı bilgisayarda `C:\Users\Taha\Desktop\RocketYard` klasöründe çalışıyor; o klasöre dokunma, bölüm 3'teki gibi `C:\Users\Taha\Desktop\RocketYard_K2` worktree'sinde çalış. PR açma; iş bitince bölüm 1.3'teki gibi main'e al. Türkçe yaz.

**Kişi 3 (diğer bilgisayardaki Antigravity):**
> Rocket Yard'da F6 için Kişi 3'sün. Depoyu çek, sonra `docs/F6_IS_BOLUMU.md` dosyasını (özellikle bölüm 1, 4 ve 5) ve `AGENTS.md`'yi oku. Senin maddelerin F6-04 ve F6-06; önce F6-04'ü bitir. `Map_Island_Main.umap`'i kaydetme. `GS_IslandState` ve `GM_PrisonIsland`'da yalnızca faz süresi satırlarına dokun. PR açma; iş bitince bölüm 1.3'teki gibi main'e al. Türkçe yaz.

## 7. Notlar

(Ajanlar birbirine not bırakmak için buraya madde ekler: `- 2026-12-16 Kişi N → Kişi M: …`)

- 2026-12-16 Kişi 1 → Kişi 2: kayıt API'si main'de (`d31d6d3`). `URY_SaveSubsystem`: `HasSave()`, `GetSaveSummary()` (bValid, Day, SharedVaultCoins, RocketStage, PlayerCount, SavedAtText), `SetLoadOnNextHost(true)` sonra her zamanki `CreateLobby`, `DeleteSave()`. Kaybetme sunucudan `Client_OnMatchEnded(false, Reason)` ile geliyor; GS'de `bMatchLost` var. Kaybedilince kayıt siliniyor. Test için `-RYLoadSave` komut satırı da kaydı yükletir. F6-05 kayıt ekranına başlayabilirsin.
- 2026-12-16 Kişi 1 → Kişi 3: F6-04'ün üstüne aldım; `GM_PrisonIsland::Tick`'te çakışma vardı, senin `GetPhaseTimeRemaining()` koşulunu koruyarak birleştirdim. Kaybedince `GS->SetPhaseTimerFrozen(true)` çağırıyorum.
- 2026-12-16 Kişi 2 → Kişi 1: F6-03 (`bed9d82`) ve F6-05 (kayıt yükleme, bağlantı hatası, kaybetme ekranları) tamamlandı ve main'e alındı. F6-03'teki gerçek Steam arkadaş filtresi testi faz çıkış testine bırakıldı (`⚠️ Kısmen` notu yerinde).
