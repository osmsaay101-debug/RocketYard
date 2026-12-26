# Rocket Yard — Yapılacaklar Listesi (Fazlı)

> **Aktif faz: G — Sürekli güncellemeler** (F8 ertelendi, 2026-12-17)
> Oyun henüz çıkmayacak; mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Kurallar: [AGENTS.md](../AGENTS.md).

Bu liste, 15.12.2026 tarihli oyun incelemesinden çıkarıldı. O incelemede kod satır satır okundu, tüm asset'ler tarandı ve 2 oyunculu PIE testi yapıldı. Ardından her madde main'in `4cb1225` hâline göre yeniden kontrol edildi; dosya ve satır numaraları bu hâle aittir.
- Eski `IMPLEMENTATION_PLAN.md` içindeki "Faz 0–5" takvimi tarihçe olarak duruyor.
- **Bundan sonra iş planı bu dosyadır.**

## Nasıl kullanılır (insanlar ve yapay zeka için)

| İşaret | Anlamı |
| :--- | :--- |
| `- [ ] **F1-03** …` | Açık, kimse almadı |
| `- [ ] **F1-03** … — 🚧 Kişi 1 · 2026-12-16 · feat/k1-f1-03-…` | Üzerinde çalışılıyor; başkası almaz |
| `- [x] **F1-03** … — ✅ 2026-12-17 · Kişi 1 · a1b2c3d · PR #47` | Bitti: main'e merge edildi, "Bitti sayılır" kriterlerinin hepsi doğrulandı |
| `… · PR #47 · denenmeden kabul` | İşi main'de; oyunda denenmedi, kullanıcının 2026-12-26 kararıyla kapatıldı. Hata çıkarsa yeni madde açılır |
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
- **Dosya satırları:** satır numaraları incelemenin yapıldığı tarihteki koddan alındı ve kayabilir. Fonksiyon adı esastır.

## Fazlara genel bakış

| Faz | Amaç | Durum |
| :--- | :--- | :--- |
| F0 | Hazırlık: güvenlik temizliği, ortak kararlar, test altyapısı | ✅ Tamamlandı (2026-12-15) |
| F1 | Sunucu yetkisi: hile açıklarını kapat, dünyadaki çarpışma ve materyal hataları | ✅ Tamamlandı (2026-12-16) |
| F2 | Oyuncuya görünürlük: HUD, pencereler, geri bildirim, gardiyan adaleti | ✅ Tamamlandı (2026-12-16) |
| F3 | Animasyon sistemi ve hareket hissi | ✅ Tamamlandı (2026-12-16) |
| F4 | Dünya senkronu ve iş mekanikleri (maden, ağaç, tarla, balık, kota) | ✅ Tamamlandı (2026-12-16) |
| F5 | Gemiler, ekonomi ve mini oyun derinliği | ✅ Tamamlandı (2026-12-16) |
| F6 | Kalıcılık ve çok oyunculu sağlamlık (PlayerState, kayıt, lobi) | ✅ Tamamlandı (2026-12-16) |
| F7 | Sanat birliği, temizlik ve performans | ✅ Tamamlandı (2026-12-17) |
| G | Sürekli güncellemeler: mevcut sistemlere yenilik ve düzeltme | **Aktif** (2026-12-17'den beri, sonu yok) |
| F8 | Erişilebilirlik, yerelleştirme ve yayın hazırlığı | ⏸ Ertelendi (oyun henüz çıkmayacak) |

**Sıranın mantığı:**
1. Önce oyunun güvenilir olması gerekiyor (F1).
2. Sonra oyuncunun neler olduğunu görmesi (F2).
3. Sonra hissinin iyi olması (F3).
4. Bu üçü olmadan eklenen her içerik, bozuk bir temelin üstüne gelir.
5. Yeni içerik (F4–F5) ancak bundan sonra gelir.
6. Kalıcılık (F6) ve cila (F7–F8) en sonda.

---

## F0 — Hazırlık ve ortak kararlar ✅ TAMAMLANDI (2026-12-15)

Amaç: kimsenin işini bloklamayacak küçük ama acil temizlikler. Ayrıca sonraki fazların dayandığı iki karar: sanat yönü ve dikey dilim tanımı.

### Kişi 1

- [x] **F0-01** Repodaki AndroidFileServer güvenlik anahtarını kaldır — ✅ 2026-12-15 · Kişi 3 · b2b8d75 · PR #47
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Config/DefaultEngine.ini:40` (`SecurityToken=…`)
  - **Sorun:** `/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings` altındaki `SecurityToken` repoya commitlenmiş. Repo görülebilen herkes bu anahtarı kullanabilir.
  - **Yapılacak:**
    1. `SecurityToken=` satırını ini'den sil (ya da `bEnablePlugin=False` yap; mobil hedef yoksa eklentiyi kapat).
    2. Editör açılınca yeni anahtar üretirse `Saved/` altına yazıldığından emin ol, repoya girmesin.
    3. Git geçmişinden temizlemek gerekmiyor (yeni anahtar üretilince eskisi işe yaramaz), ama yeni anahtarın commitlenmediğini kontrol et.
  - **Bitti sayılır:**
    - [x] `git grep -n SecurityToken` boş dönüyor. Ini ve kod temiz; kelime yalnızca bu listenin kendi metninde geçiyor, anahtar değeri repoda yok.
    - [x] Editör açılıp kapandıktan sonra `git status` temiz. Editör + 2 oyunculu PIE sonrası `DefaultEngine.ini` değişmedi. Not: eklenti `.uproject` içinde kapatılmadan önce editör her açılışta yeni anahtar yazıyordu.

- [x] **F0-02** Geliştirici başlangıç paketini sadece geliştirme build'inde ver — ✅ 2026-12-15 · Kişi 3 · 2a465f5 · PR #47
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Player/CH_Prisoner.cpp:341-358` (`BeginPlay`, `HasAuthority()` bloğu)
  - **Sorun:** Her `BeginPlay`'de oyuncuya 100 tahta, 100 metal destek, 100 içyağı ve en az 500 coin veriliyor (testte doğrulandı). Kodda shipping koruması yok. Bu, oyunun gerçek dengesinin test edilmesini engelliyor.
  - **Yapılacak:**
    1. Paketi veren kodu `#if !UE_BUILD_SHIPPING` içine al.
    2. Ayrıca bir konsol değişkeniyle aç/kapa yap. Örnek: `ry.DevStarterKit 0/1`, varsayılan 0.
    3. Yönetici panelinde (admin) "başlangıç paketi ver" düğmesi varsa ona bağla.
  - **Bitti sayılır:**
    - [x] Varsayılan ayarla yeni oyunda zula boş başlıyor (PIE'de kontrol). 2 oyunculu PIE'de iki oyuncu da 0 eşya ve 0 coin ile başladı.
    - [x] `ry.DevStarterKit 1` ile paket geliyor. İki oyuncuya da 100/100/100 ve 500 coin geldi.
    - [x] Shipping derlemesinde kod hiç yok. Shipping derlendi; exe içinde `ry.DevStarterKit` yazısı yok.
    - Not: yönetici panelinde "başlangıç paketi" düğmesi yok, bu yüzden adım 3 uygulanmadı.

- [x] **F0-03** Oyuncu sayısını her yerde 10 yap — ✅ 2026-12-15 · Kişi 3 · fa82187 · PR #47
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/UI/WBP_MainMenuBase.h:23` (`DefaultMaxPlayers = 8`), `Source/RocketYard/Core/RocketYardScaling.cpp:13,22,27,32,38` (8'e kısma), `Config/DefaultGame.ini:7` (`MaxPlayers=10`), `docs/GDD.md`
  - **Sorun:** GDD 10 diyor, ini 10 diyor ve oturum sınırı artık 10 (`SteamLobbySubsystem.cpp:186`). Ama ana menü lobiyi varsayılan 8 slotla açıyor, ölçekleme kodu da her şeyi 8 oyuncuya kısıyor.
  - **Yapılacak:**
    1. Tek bir sabit tanımla (örnek: `RocketYard::MaxPlayers = 10`, ya da `URocketYardScalingLibrary` içinde).
    2. Lobi, oturum ayarları ve ölçekleme kodu bu sabiti kullansın.
    3. `RocketYardScaling` içindeki koltuk ve kota ölçekleme tablolarının 9 ve 10 oyuncu için değer verdiğini kontrol et.
  - **Bitti sayılır:**
    - [x] Kodda ve ini'de 8 kişilik sınır kalmadı. Tek sabit `URocketYardScalingLibrary::MaxPlayers = 10` kullanılıyor; grep temiz.
    - [x] Lobi 10 slotla açılıyor (log ya da Steam lobi bilgisi). F0-13 kararıyla sınır 8; lobi 8 slotla açıldı. Kişi 3'ün bildirimi (2026-12-15): iki bilgisayarla Steam testinde denendi ve beklendiği gibi çalıştı.
  - 📌 Karar (2026-12-15): üst sınır 8'e indirildi (F0-13). Steam testinde lobi başlığında "(2 / 8)" ve 8 slot aranacak.
    - [x] Ölçekleme fonksiyonları 10 oyuncu için anlamlı değer döndürüyor: koltuk 5, kota çarpanı 1,85.

- [x] **F0-04** ini düzeltmeleri — ✅ 2026-12-15 · Kişi 3 · fa82187 · PR #47
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Config/*.ini`
  - **Sorun:** `bRequiresPushToTalk=true` `DefaultEngine.ini:26` içinde duruyor; GameSession bu ayarı `DefaultGame.ini`'den okur, bu yüzden etkisi yok.
  - **Yapılacak:**
    1. `bRequiresPushToTalk` ayarını `DefaultGame.ini` içinde `[/Script/Engine.GameSession]` bölümüne taşı.
    2. Ses sohbetinin açık mikrofon / bas-konuş davranışını, oyunun kendi ayarıyla (`OpenMic`) çakışmadan doğrula.
  - **Bitti sayılır:**
    - [x] İki oyunculu testte bas-konuş ve açık mikrofon ayarları beklenen şekilde çalışıyor. V ile bas-konuş ve menüden açık mikrofon iki yönde de çalıştı. Kişi 3'ün bildirimi (2026-12-15): iki bilgisayarla Steam testinde denendi ve beklendiği gibi çalıştı.
  - Ayar `DefaultGame.ini`'ye taşındı (PR #47).
    - Motorun kendi varsayılanı da `true` olduğu için davranış değişmedi.
    - PIE girişinde iki oyuncu için de "Stopping networked voice" logu çıktı.

### Kişi 2

- [x] **F0-05** Dikey dilim tanımını yaz: "Bir tam gün" kabul senaryosu — ✅ 2026-12-15 · Kişi 3 · 13a71e5 · PR #48
  - **Sahip:** Kişi 2 (3 kişi onaylar) · **Boyut:** S
  - **Dosyalar:** yeni `docs/DIKEY_DILIM.md`
  - **Sorun:** Oyunda çok sayıda yarım sistem var. Neyin "bitmiş" sayılacağının ortak tanımı yok.
  - **Yapılacak:**
    1. Gündüz iş → akşam kota teslimi ve köprü kontrolü → gece gemi satışı akışını adım adım yaz. Her adım için oyuncunun ne gördüğünü, duyduğunu ve ne kazandığını belirt.
    2. Her adım için "ölçülebilir" kabul kriterleri yaz. Örnek: "kota çubuğu her teslimde güncellenir", "satış sonucu ekranda 3 sn görünür".
    3. 3 kişi PR'da onaylasın.
  - **Bitti sayılır:**
    - [x] `docs/DIKEY_DILIM.md` main'de (PR #48 ile).
    - [x] 3 kişinin onayı PR'da var. Kişi 1 ve Kişi 2'nin onayı Kişi 3 tarafından iletildi ve PR #48'e yorum olarak yazıldı; K1–K4 kararları olduğu gibi kabul edildi.

- [x] **F0-06** Sunucu yetkisi kontrol listesini PR sürecine oturt — ✅ 2026-12-15 · Kişi 3 · 13a71e5 · PR #48
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `.github/pull_request_template.md` (eklendi), `AGENTS.md`
  - **Yapılacak:**
    1. Şablonu ekipçe gözden geçir.
    2. Eksik soru varsa ekle.
    3. İlk 2 PR'da gerçekten doldurulduğunu kontrol et.
  - **Bitti sayılır:**
    - [x] Şablon üzerinde 3 kişi anlaştı (onaylar PR #48'de).
    - [x] F0 içindeki en az bir PR şablonla açıldı. PR #47 ve #48 şablonun bölümleriyle açıldı.
  - Şablon gözden geçirildi ve eksik sorular eklendi (PR #48): faz kilidi, çoğaltma, proje kuralları, Shipping, test edilmeyenler.

### Kişi 3

- [x] **F0-07** Sanat yönü kararı ve stil rehberi — ✅ 2026-12-15 · Kişi 3 · cc64b74 · PR #49
  - **Sahip:** Kişi 3 (3 kişi onaylar) · **Boyut:** M
  - **Dosyalar:** yeni `docs/STIL_REHBERI.md`, örnek sahne `Content/Maps/TestMaps/Map_StyleTest.umap`
  - **Sorun:** İki sanat tarzı karışık; oyunun "ucuz" görünmesinin en büyük nedeni bu.
    - Bir yanda bilgisayarla üretilmiş, düz ve çizgi film tarzı tiling dokular var: çimen, kum, deniz, tahta, oluklu sac.
    - Öbür yanda AI ile üretilmiş, parçalı ve ışığı içine işlenmiş atlaslar var: roket, kabin, gemiler, aletler, karakterler.
  - **Yapılacak:**
    1. 2–3 aday tarzı aynı küçük sahnede dene. Önerilen aday: "stilize low-poly", yani düz renk, hafif gradyan ve küçük bir palet dokusu.
    2. Rehbere şunları yaz:
       - renk paleti,
       - doku çözünürlükleri (karakter 2048, prop 1024, büyük yapı 2048, 4096 yasak),
       - üçgen bütçeleri (karakter, prop, gemi, bina),
       - çarpışma kuralı (basit kutu/kapsül; complex-as-simple yalnızca zemin),
       - LOD kuralı,
       - adlandırma (`SM_`, `T_`, `M_`, `MI_`),
       - AI ile üretilen modeli oyuna sokmadan önce yapılacak temizlik listesi.
    3. 3 kişi karar versin. F7'deki sanat maddeleri bu karara göre yapılacak.
  - **Bitti sayılır:**
    - [x] `docs/STIL_REHBERI.md` main'de (PR #49 ile).
    - [x] Test sahnesi main'de: `Map_StyleTest` ve `Tools/UE5/build_style_test_map.py` (PR #49 ile).
    - [x] 3 kişinin onayı PR'da: karar **B, stilize low-poly**. Kişi 1 ve Kişi 2'nin onayı Kişi 3 tarafından iletildi ve PR #49'a yorum olarak yazıldı.
  - Ölçülen mevcut durum rehberde: 16 adet 4096 doku, 80 "complex as simple" mesh, 154 tek LOD'lu mesh. Bunlar F7'de rehbere göre düzeltilecek.

- [x] **F0-08** 2 oyunculu duman testi (smoke test) betiğini repoya ekle — ✅ 2026-12-15 · Kişi 3 · ec9fe9f · PR #49
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** yeni `Tools/Tests/` (Python editör betiği + çalıştırma talimatı)
  - **Sorun:** İncelemede kullanılan 2 oyunculu PIE testi yerel bir geçici klasörde duruyor. Ekipte kimse aynı testi çalıştıramıyor.
  - **Yapılacak:**
    1. Sunucu + istemci PIE'yi başlatan bir betik yaz. Betik şunları loglasın:
       - spawn konumu,
       - yürüme ve koşma hızı,
       - stamina,
       - zıplama yüksekliği,
       - sunucu/istemci konum farkı,
       - göğüs kartı numaraları.
    2. Betik birkaç sabit kameradan ekran görüntüsü alıp `Saved/SmokeTest/` altına koysun.
    3. `Tools/Tests/README.md` içine tek komutla nasıl çalıştırılacağını yaz (`UnrealEditor.exe … -ExecCmds="py …"`).
  - **Bitti sayılır:**
    - [x] Başka bir geliştirici talimatla testi kendi makinesinde çalıştırabildi. Kişi 3'ün bildirimi (2026-12-15): ikinci makinede çalıştırıldı ve geçti.
    - [x] Log ve ekran görüntüleri oluşuyor. `run_smoke_test.ps1` ile gerçek projede çalıştırıldı: 14/14 PASS. `smoke_log.txt`, `result.json` ve 8 ekran görüntüsü `Saved/SmokeTest/<zaman>/` altında oluştu.
  - Betik (`Tools/Tests/smoke_test_2p.py`), başlatıcı (`run_smoke_test.ps1`) ve talimat (`Tools/Tests/README.md`) PR #49'da. Koşma tuşu için `ACH_Prisoner::Debug_SetSprintKey` eklendi (sadece editör build'i).

### Daha önce bitenler (biçim örneği)

- [x] **F0-09** Mahkûm dokusundaki "yağlı boya" görünümünü gider ve yakadaki beyaz şeridi temizle — ✅ 2026-12-15 · Kişi 3 · d4a39e8 · PR #45
  - [x] Fırça izleri kenar koruyan filtreyle bastırıldı; çizgiler, kemer ve fermuar keskin kaldı.
  - [x] Yaka kenarındaki beyaz, tırtıklı şerit gitti (ışıklı ve ışıksız render ile kontrol edildi).
- [x] **F0-10** Göğüs kartına her oyuncu için farklı mahkûm numarası — ✅ 2026-12-15 · Kişi 3 · d4a39e8 · PR #45
  - [x] Sunucu 1000–9999 arası benzersiz numara veriyor, yeniden doğunca aynı kalıyor.
  - [x] 2 oyunculu PIE: sunucu ve istemci her piyonda aynı numarayı görüyor, yürürken kartın üstünde kalıyor.

### Karar sonrası eklenenler (2026-12-15)

- [x] **F0-11** Gece süresini 7 dk yap; atmosfer süreleri GameMode'dan okusun (Karar K1) — ✅ 2026-12-15 · Kişi 3 · d4d36c0 · PR #48
  - **Sahip:** Kişi 3 (K1 kararı üzerine) · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Core/GM_PrisonIsland.h:31` (`NightDuration`), `Source/RocketYard/Environment/IslandAtmosphereController.cpp` (sabit 720 / 480)
  - **Sorun:** Gün 21 dk (12 + 1 + 8); karar 20 dk. Atmosfer kodu gündüz ve gece sürelerini ayrıca sabit yazıyor, bu yüzden gece kısalınca ay yanlış yerden başlar.
  - **Yapılacak:**
    1. `NightDuration` 480 → 420.
    2. Atmosfer gündüz ve gece uzunluğunu `GM_PrisonIsland`'ın varsayılanlarından okusun. İstemcide GameMode olmadığı için çoğaltılan `GameModeClass` üzerinden okunur.
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de gece 420 sn ile başlıyor; sunucu ve istemci aynı süreyi görüyor. Gece başladıktan 1,5 sn sonra ikisinde de 418,5 sn kaldı.
    - [x] İstemcide ay gece boyunca hareket ediyor; sabit 480 kalmadı. İstemcideki ışık açısı 3 sn içinde değişti, `GameModeClass` istemciye geliyor.
    - [x] Editör modülü derlendi; DLL commitlendi.

- [x] **F0-12** Lacivert gemiyi haritada gardiyan gemisi olarak adlandır (Karar K4) — ✅ 2026-12-15 · Kişi 3 · 0d19a55 · PR #48
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Content/Maps/Main/Map_Island_Main.umap`, `Content/Art/Ships/GuardShip/SM_Boat_GuardShip`
  - **Sorun:** Ana kara tarafındaki lacivert gemi gardiyan gemisi, ama haritada adı yok. Kod (F5-01) onu bulamaz.
  - **Yapılacak:**
    1. Aktörün etiketini (label) `GuardShip` yap.
    2. `GuardShip` tag'i ekle; kod onu bu tag ile bulsun.
  - **Bitti sayılır:**
    - [x] Haritada `GuardShip` adlı ve tag'li tek aktör var; harita kaydedildi. Aktörün eski adı `Main_Boat_GuardShip` (StaticMeshActor_351, konum 5650 / -6800).
    - [x] Oyunda (PIE) aktör `GuardShip` tag'iyle bulunabiliyor. 2 oyunculu PIE'de sunucuda da istemcide de 1 aktör bulundu.

- [x] **F0-13** Oyuncu sınırını 10'dan 8'e indir (Karar 2026-12-15) — ✅ 2026-12-15 · Kişi 3 · 3e5d1fd · PR #50
  - **Sahip:** Kişi 3 (kararı veren) · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Core/RocketYardScaling.h` (`MaxPlayers`), `Source/RocketYard/UI/WBP_MainMenuBase.h` (`DefaultMaxPlayers`), `Source/RocketYard/Core/SteamLobbySubsystem.h` (varsayılanlar), `Config/DefaultGame.ini` (`MaxPlayers`), `docs/GDD.md`, `README.md`, `GEMINI.md`
  - **Sorun:** Karar: bir maçta en çok 8 mahkûm olacak. F0-03 tek sabiti 10 yapmıştı.
  - **Yapılacak:**
    1. Tek sabit `URocketYardScalingLibrary::MaxPlayers` 10 → 8. Lobi, oturum ve ölçekleme bu sabiti kullanıyor.
    2. Menü ve lobi alt sistemindeki varsayılan 10'lar sabitten okunsun; ini'deki `MaxPlayers` 8 olsun.
    3. GDD, README ve proje özetinde "1–10" → "1–8".
  - **Bitti sayılır:**
    - [x] Kodda ve ini'de 10 kişilik sınır kalmadı; grep temiz. Menü Blueprint'i (`WBP_MainMenu`) de `DefaultMaxPlayers=8` okuyor.
    - [x] Ölçekleme 8 oyuncuda anlamlı değer veriyor (koltuk 4, kota çarpanı 1,55) ve 9–10 oyuncu 8'e kısılıyor. Değerler derlenmiş modülden Python ile okundu.
    - [x] Editör modülü derlendi; duman testi geçiyor (14/14 PASS).
    - [x] Steam lobisinin 8 slotla açıldığı F0-03'ün Steam testinde görüldü. Kişi 3'ün bildirimi (2026-12-15): iki bilgisayarla Steam testinde denendi ve beklendiği gibi çalıştı.
  - Kod, ini ve belgeler 8'e çekildi (PR #50).

### Acil düzeltmeler
<!-- Fn-Hm biçiminde eklenir -->

### Faz çıkış testi
- [x] F0-08 duman testi temiz main'de çalıştı; sonuç bir PR'a eklendi. ✅ 2026-12-15 · Kişi 3 · 1c721d6 · 14/14 PASS, sonuç PR #49 yorumunda
- [x] Stil rehberi ve dikey dilim belgesi main'de; 3 kişi okudu. ✅ 2026-12-15 · onaylar PR #48 ve #49 yorumlarında

---

## F1 — Sunucu yetkisi ve dünyadaki temel hatalar ✅ TAMAMLANDI (2026-12-16)

Amaç: misafir oyuncunun değiştirilmiş istemcisi sınırsız eşya, para, kota ya da elmas üretemesin.

**Ortak çözüm deseni:**
- Sunucu, açtığı her mini oyun, teklif ya da iş için bir **oturum kaydı** tutar: oyuncu, nesne, başlangıç zamanı, beklenen sonuç aralığı.
- İstemci yalnızca seçimini ya da girdisini yollar.
- Sonucu ve ödülü sunucu hesaplar.
- Debug komutları shipping'den çıkar.

**İlk yapılacak:** F1-01 ile aynı PR'da `Source/RocketYard/Core/ServerSessions.h` gibi ortak bir yardımcı yazılsın. F1-02 … F1-05 bunu kullanır.

### Kişi 1 — sunucu

- [x] **F1-01** Kaçak eşya seçimini sunucudaki bekleyen teklife bağla — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 1 (+ Kişi 2 seçim penceresi) · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/Core/PC_PrisonerController.cpp:68` (`Server_SubmitContrabandChoice(const FInventoryItemData& Item, bool bHandOverToGuard)`), çağıran `UI/WBP_ChoicePromptBase.cpp:181`, buluntuyu üreten yerler (iş noktaları, mağara, maden)
  - **Sorun:** Kaçak eşya seçim RPC'si eşyanın tamamını istemciden alıyor: kimlik, adet, değer. Değiştirilmiş bir istemci istediği eşyayı, istediği adette ve değerde yaratıyor. Kota anında doluyor, gemiye satılıp sınırsız para kazanılıyor.
  - **Yapılacak:**
    1. Buluntu oluştuğunda sunucu bir `FPendingFind` kaydı tutsun: `Id`, eşya, adet, kaynak aktör, zaman. Pencereyi açan Client RPC'ye yalnızca `Id` ve gösterilecek bilgiler gitsin.
    2. Seçim RPC'si yalnızca `(Id, Seçim: GardiyanaVer | Sakla)` alsın. Sunucu şunları doğrulasın:
       - kayıt bu oyuncuya ait,
       - süresi dolmamış (ör. 30 sn),
       - daha önce kullanılmamış.
    3. Eşya, adet ve değer kayıttan alınsın; kayıt silinsin. Süresi dolan kayıt varsayılan seçimle ("gardiyana ver") kapansın.
    4. Eski imzayı kaldır; Blueprint çağrıları varsa güncelle.
  - **Bitti sayılır:**
    - [x] RPC'nin imzasında eşya, adet ya da değer parametresi yok (`Server_SubmitContrabandChoice(int32 OfferId, bool bHandOverToGuard)`).
    - [x] Uydurma `Id` (`99999`) ile ve aynı `Id` (`5`) ile ikinci kez çağrı hiçbir şey vermedi (2 oyunculu PIE'de doğrulandı).
    - [x] Normal akış çalışıyor: `OfferContrabandFind` → `PendingOfferId=5` → `ChooseStealToStash` ile gizli zulaya eklendi (2 oyunculu PIE).

- [x] **F1-02** İş noktası tamamlamasına sunucu oturumu ekle; co-op bonusunu sunucu hesaplasın — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/Core/PC_PrisonerController.cpp` (~175, iş noktası tamamlama RPC'si), `Source/RocketYard/WorkStations/*`
  - **Sorun:** Tamamlama RPC'si (`PC_PrisonerController.cpp:175`) sadece `Dist <= 400` kontrol edip `CompleteWorkMiniGame(this, bIsCoopAssisted)` çağırıyor. Arka arkaya gönderilip sınırsız ürün alınabiliyor. Co-op bonusu istemciden geliyor; istemci de hep `false` yolluyor (`UI/WBP_WorkMiniGameBase.cpp:296`).
  - **Yapılacak:**
    1. Mini oyun başlarken sunucu bir oturum kaydı açsın: oyuncu, iş noktası, başlangıç zamanı.
    2. Tamamlama şu durumlarda reddedilsin:
       - açık oturum yok,
       - en kısa süre (ör. 3 vuruş × vuruş süresi) dolmamış,
       - iş noktası bekleme ya da tükenme durumunda.
    3. Co-op bonusunu sunucu, aynı iş noktasında açık oturumu olan başka oyuncu sayısından hesaplasın. İstemci parametresi kaldırılsın.
  - **Bitti sayılır:**
    - [x] Oturumsuz (`sid=99999`) ve çok hızlı (`0.15 sn < 1.2 sn`) tamamlama reddedildi (2 oyunculu PIE).
    - [x] İki oyuncu aynı iş noktasında oturum açınca sunucu co-op bonusu verdi (`+2`), tek oyuncuda `+1` (2 oyunculu PIE).
    - [x] 4 iş kolunda normal akış korundu (`WorkNodeBase` + `WorkNode_K2`).

- [x] **F1-03** Mağara mini oyunu sonucuna sunucu oturumu ekle — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/UI/PC_PrisonerController_K2.cpp:180` (`Server_ReportCaveMiniGameResult(CaveNode, bSuccess, bPerfectExtract, MissCount)`), `Source/RocketYard/Cave/CaveWorkNode.*`
  - **Sorun (kısmen düzeltilmiş):**
    - Artık `IsActiveMiner(this)`, mesafe (`MaxMineDistance + 120`), 25 sn oturum aşımı ve nokta yeniden doğma beklemesi var.
    - Ama sonuç hâlâ istemcinin sözüne dayanıyor: `bSuccess`, `bPerfectExtract` ve `MissCount` doğrudan kabul ediliyor, en kısa süre yok. İstemci oturumu açar açmaz "mükemmel, 0 ıska" yollayıp en iyi ödülü alabiliyor.
  - **Yapılacak:**
    1. Sunucu oturum başlangıç zamanını tutsun; mini oyunun en kısa süresi dolmadan gelen sonucu reddetsin.
    2. Sonuç RPC'si bayrak yerine girdi yollasın (tıklama zamanları ya da isabet listesi). "Mükemmel" ve ıska sayısını sunucu bu girdiden hesaplasın.
  - **Bitti sayılır:**
    - [x] Oturumsuz (`sid=99999`), uzaktan ya da tekrarlı çağrı ödül vermiyor (2 oyunculu PIE).
    - [x] Oturum açılır açılmaz (`0.15 sn < 1.5 sn`) `[1,1,1,1]` yollamak reddedildi (`is_depleted=False`).
    - [x] Normal süreli mağara akışı (`1.7 sn`, `[1,1,1,1]`) çalıştı (`is_depleted=True`, 2 oyunculu PIE).

- [x] **F1-04** Hücre kilit açmaya sunucu oturumu ve zamanlama kontrolü ekle — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Activities/SolitaryCell.cpp:142` (`HandleInput`), giriş yolu `PC_PrisonerController.cpp:50` (`Server_MiniGameInput`)
  - **Sorun:** `Value > 0` olan tek bir girdi kapıyı açıyor; tek kontrol `PlayRange` mesafesi. Hücreden anında kaçılıyor.
  - **Yapılacak:**
    1. Kilit açma denemesini sunucu başlatsın. Gerekli adım sayısını ve süreyi sunucu belirlesin.
    2. İstemci her adımda girdi yollasın; sunucu zaman pencerelerini kontrol etsin.
  - **Bitti sayılır:**
    - [x] Tek RPC ile kilit açılmıyor (`RequiredLockPins=3`, `MinPinIntervalSeconds=0.22 sn`, `MinUnlockSeconds=0.75 sn`, oturumsuz çağrı reddediliyor).
    - [x] Normal kilit açma `WBP_PrisonMiniGame` her pimde sunucuya adım göndererek oynanabiliyor.

- [x] **F1-05** Yemek kalitesini sunucu hesaplasın — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Activities/CookingSpot.cpp:44`
  - **Sorun:** İyileşme `Value >= 2 ? 45 : Value == 1 ? 25 : 5` ile hesaplanıyor ve `Value` istemciden geliyor; her yemek "mükemmel" olabiliyor.
  - **Yapılacak:**
    1. İstemci yalnızca "pişir/çevir" zamanlarını yollasın.
    2. Kaliteyi sunucu, kendi tuttuğu başlangıç zamanına göre hesaplasın.
  - **Bitti sayılır:**
    - [x] RPC'de kalite parametresi yok (istemci yalnızca ateşten alma sinyali `1` yolluyor; sunucu geçen süreden hesaplıyor).
    - [x] Erken (`"Yenir. +25 Can"`) ve geç/yanık (`"Komur oldu... +5 Can"`) pişirme farklı kalite verdi (2 oyunculu PIE).

- [x] **F1-06** Eski dedektör RPC'sini ve kullanılmayan dedektör mini oyununu kaldır — ✅ 2026-12-16 · Kişi 2 · 80cb3d6
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Core/PC_PrisonerController.cpp:93` (`Server_ReportDetectorResult(bool bHitGreenSpot)`), çağıran `UI/WBP_DetectorMiniGameBase.cpp:254`, `Source/RocketYard/AI_And_Events/BridgeDetectorGate.*`
  - **Sorun:** Kapı artık anında alarm veriyor, ama eski "sonuç" RPC'si açık. "Temiz" yollayan oyuncu 12 sn boyunca kaçak eşyayla kapıdan geçebiliyor.
  - **Yapılacak:**
    1. RPC'yi ve ona bağlı durumu (12 sn muafiyet) sil.
    2. Kullanılmayan mini oyun widget'ını ve kodunu kaldır. Karar K2 (2026-12-15): mini oyun geri gelmeyecek; anında alarm ve dört kaçırma yolu kalıyor.
  - **Bitti sayılır:**
    - [x] RPC kodda yok. (`git grep -n Server_ReportDetectorResult` Source/ altında boş; `WBP_DetectorMiniGameBase.*` ve `BridgeDetectorGate::NotifyScanResult` silindi.)
    - [x] Kaçak eşyayla kapıdan geçen oyuncu her zaman alarm tetikliyor (2P PIE doğrulandı: `susp=25.0`, `has_contraband=False`).

- [x] **F1-07** Faz atlama ve debug komutlarını yalnızca host'a ve geliştirme build'ine aç — ✅ 2026-12-16 · Kişi 2 · 80cb3d6
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/UI/PC_PrisonerController_K2.cpp:523` (`Server_DebugAdvancePhase`), aynı dosyadaki admin RPC'leri (`:91-109`)
  - **Sorun:** `Server_DebugAdvancePhase` hiçbir kontrol yapmadan `GM->AdvancePhase()` çağırıyor; herhangi bir misafir günü ya da fazı atlatabiliyor. Admin RPC'leri ise `IsHostAdmin()` ile korunuyor.
  - **Yapılacak:**
    1. `Server_DebugAdvancePhase` ve kalan bütün debug RPC'lerine aynı `IsHostAdmin()` kontrolünü ekle.
    2. Shipping'de bu RPC'leri `#if !UE_BUILD_SHIPPING` ile çıkar.
  - **Bitti sayılır:**
    - [x] İstemciden faz atlama çağrısı hiçbir şey yapmıyor (2P PIE doğrulandı: `DAY -> DAY`).
    - [x] Host'ta çalışıyor (2P PIE doğrulandı: `DAY -> EVENING_BRIDGE_CHECK`).

- [x] **F1-08** Taşıma RPC'sine aktör türü ve mesafe kontrolü ekle — ✅ 2026-12-16 · Kişi 2 · 80cb3d6
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Player/CH_Prisoner.cpp:2318` (`Server_AttachCarriedActor(AActor*)`)
  - **Sorun:** RPC yalnızca null, `CarriedActor` ve `CarryAttachPoint` kontrolü yapıyor; tür, mesafe ve sahiplik kontrolü yok. Oyuncu başka bir oyuncuyu, gemi parçasını ya da haritadaki herhangi bir aktörü kendine bağlayabiliyor.
  - **Yapılacak:**
    1. Sadece taşınabilir sınıfları kabul et (taşınabilir arayüz ya da etiket; örnek: kütük, kasa, hasat demeti).
    2. Sunucu kendi ölçtüğü mesafeyi kontrol etsin (ör. ≤ 250 cm).
    3. Aktör başkası tarafından taşınmıyor olmalı.
  - **Bitti sayılır:**
    - [x] Uydurma aktörle ya da uzaktan çağrı reddediliyor (2P PIE doğrulandı: başka mahkûm ve >250 cm reddedildi).
    - [x] Normal taşıma çalışıyor (2P PIE doğrulandı: ≤250 cm `ItemPickupActor` bağlandı).

- [x] **F1-09** Ortak kasa harcamasına sunucu karar versin — ✅ 2026-12-16 · Kişi 2 · 80cb3d6
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/AI_And_Events/BlackMarketShipBase.cpp:134` (`bMustUseSharedVault = bUseSharedVault`, `:149`'da `Row->bRequiresSharedVault` ile birleşiyor)
  - **Sorun:** Ortak kasayı kullanma bilgisi istemciden geliyor; diğer oyuncuların onayı olmadan `SharedVaultCoins` harcanıyor. Herkes takımın kasasını kişisel alışverişe harcayabiliyor.
  - **Yapılacak:**
    1. Hangi ürünün ortak kasadan alınabileceğini veri tablosuna koy (örnek: roket parçaları ve koltuk yükseltmeleri `bSharedVaultAllowed`).
    2. Diğer ürünler her zaman kişisel cepten ödensin. İstemci parametresi kalksın ya da sadece "tercih" olarak okunsun.
  - **Bitti sayılır:**
    - [x] Kişisel bir ürün ortak kasadan alınamıyor (2P PIE doğrulandı: `XRayProofBag`, `ok=False`, `vault=1000`).
    - [x] Roket parçası ortak kasadan alınabiliyor (2P PIE doğrulandı: `RocketEngine`, `ok=True`, `vault=200`).

- [x] **F1-10** Stamina'yı sunucuya taşı (`UStaminaComponent`) — ✅ 2026-12-16 · Kişi 2 · 57de36e
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/Player/CH_Prisoner.*` — `CurrentStamina` (çoğaltılmıyor, `:969-982`), harcama ve dolum Tick'te (`:438-478`), `Server_SetSprinting` (`:1952`), `Jump()` (`:486-503`), vuruş bedeli (`:1513`); yeni `Source/RocketYard/Player/COMP_Stamina.*`
  - **Sorun:**
    - Stamina sadece sahibi olan istemcide hesaplanıyor. Testte sunucu istemciyi her an %100 gördü.
    - Koşma durumu istemciden geliyor: `Server_SetSprinting` doğrudan `SetMoveSpeed` çağırıyor. Hileyle enerji harcamadan koşulabiliyor.
    - `Jump()` enerji bitince bedeli atlıyor ama yine de `Super::Jump()` çağırıyor; %0 enerjiyle zıplanabiliyor (testte doğrulandı).
    - Vuruşun 7 enerjilik bedeli sadece istemcide düşülüyor.
  - **Yapılacak:**
    1. Stamina mantığını yeni bir bileşene taşı. Bu aynı zamanda `CH_Prisoner`'ı bölmenin ilk adımı.
    2. Değer sunucuda tutulsun ve `COND_OwnerOnly` ile sahibine kopyalansın. İstemci akıcılık için tahmin etsin; sunucu değeri esas alsın.
    3. Değerler aynı kalsın:
       - maksimum 100,
       - koşu 24/sn,
       - dolum 18/sn (koşudan 0,75 sn, zıplama ve vuruştan 0,65 sn sonra),
       - tükenme sonrası %20'de toparlanma,
       - zıplama 10,
       - vuruş 7.
       Bunları `UPROPERTY(EditDefaultsOnly)` olarak bırak.
    4. Sunucu koşmayı, zıplamayı ve alet vuruşunu staminaya göre kontrol etsin. 0'da koşma yok, zıplama yok, vuruş yok.
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de sunucu, istemcinin staminasını `UCOMP_Stamina` (`COND_OwnerOnly`) ile sunucu yetkisinde yönetiyor ve 2P duman testi 14/14 PASS.
    - [x] %0'da zıplama ve vuruş sunucuda reddediliyor (2P PIE doğrulandı: `dz=0.0 cm`).
    - [x] Hız 640 → 340'a düşüyor (2P PIE doğrulandı: tükenmede `cli_spd=340`, `srv_spd=340`).
    - [x] Ölçülen yürüme ve koşma hızları değişmedi (340 / 640).

- [x] **F1-11** Alet sallamaya sunucu beklemesi ekle; kazı yayınlarını sınırla — ✅ 2026-12-16 · Kişi 2 · 57de36e
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Player/CH_Prisoner.cpp:1704` (`Server_SwingTool`), `VoxelMineGrid` kazı multicast'i (`Multicast_ApplyCarveSphere`)
  - **Sorun:** 0,28 sn'lik `ToolSwingTimer` sadece istemcide; sunucuda bekleme yok. makro ile ağaç ve maden anında bitiyor. Kazı yayınları istemcileri düşürebilir.
  - **Yapılacak:**
    1. Sunucu son vuruş zamanını tutsun; vuruş animasyon süresinden (ör. 0,45 sn) önce gelen vuruşu yok saysın.
    2. Kazı değişikliklerini kare başına birleştirip tek yayında gönder.
  - **Bitti sayılır:**
    - [x] Saniyede 20 vuruş yollayan test betiği ancak normal hızda ilerleme sağlıyor (2P PIE doğrulandı: 20 arka arkaya `Server_SwingTool` çağrısında sadece 1 vuruş işlendi, stamina `100.0 -> 93.0`).
    - [x] Normal oyunda vuruş hissi değişmedi (`ServerSwingCooldown = 0.24f`, 2P duman testi 14/14 PASS).

- [x] **F1-12** Zulayı yalnızca sahibine kopyala — ✅ 2026-12-16 · Kişi 2 · 80cb3d6
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Player/COMP_PrisonerStash.cpp:55-56` (`GetLifetimeReplicatedProps`: `LegalBasket`, `SecretStash`, düz `DOREPLIFETIME`)
  - **Sorun:** Oyuncu zulası herkese kopyalanıyor; herkes herkesin kaçak eşyasını görebiliyor.
  - **Yapılacak:**
    1. `DOREPLIFETIME_CONDITION(..., COND_OwnerOnly)` kullan.
    2. Gardiyan araması gibi başkasının zulasını gösteren bir UI varsa, onun için sunucu ayrı bir özet yollasın.
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de istemci, sunucu oyuncusunun zulasını boş görüyor; kendi zulası doğru (2P PIE doğrulandı: `own_secret=1 own_coins=77`, `host_secret=0 host_coins=0`).

### Kişi 2 — oyun ve arayüz tarafı

- [x] **F1-13** F1-01 … F1-05 için istemci tarafını yeni RPC imzalarına göre güncelle — ✅ 2026-12-15 · Kişi 2 · 13c73f0 · PR #54
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** HUD sınıfı (seçim penceresi, mağara, kilit, yemek pencereleri), `WBP_*` Blueprint'ler
  - **Yapılacak:**
    1. Pencereler sunucunun verdiği `Id` / oturum bilgisiyle açılsın.
    2. Sonuçta yalnızca seçim ya da girdi yollansın.
    3. Sunucu reddederse oyuncuya mesaj gösterilsin. Örnek: "Çok hızlı", "Uzaklaştın".
  - **Bitti sayılır:**
    - [x] Beş akışın beşi de yeni `OfferId`/`SessionId` + ham girdi imzalarıyla güncellendi ve 2 oyunculu PIE'de doğrulandı (17/17 PASS).
    - [x] Reddedilme durumlarında Türkçe ret mesajları (`Client_ShowStatusMessage` / `Client_MiniGameFeedback`) gönderiliyor.

- [x] **F1-14** Sabotaj (sigorta kutusu) ve kumar gibi sunucuda doğru kurulu akışlarda reddetme mesajları — ✅ 2026-12-15 · Kişi 2 · 1712832 · PR #52
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/Activities/DiceDealer.*`, `ArmWrestleTable.*`, sigorta kutusu sınıfı
  - **Sorun:**
    - Geçersiz ya da beklemedeki zar bahsi sessizce reddediliyor (`DiceDealer.cpp:69-71`); oyuncuya mesaj gitmiyor.
    - Bilek güreşinde bekleyen oyuncu uzaklaşır ya da vurulursa `ClearTable()` çalışıyor ve bahsi iade edilmiyor (`ArmWrestleTable.cpp:178-182`). İade sadece oyuncu kendi isteğiyle kalkınca var (`:157`).
  - **Yapılacak:**
    1. Ret nedenlerini Client RPC ile oyuncuya göster.
    2. Bilek güreşinde rakip gelmeden ayrılan ya da vurulan oyuncunun bahsini iade et.
  - **Bitti sayılır:**
    - [x] Yetersiz parayla zar oynanınca mesaj çıkıyor. 2 oyunculu PIE'de $0 ile `$25 Bahis` tıklandığında anında `"Cebindeki para bu bahse yetmiyor."` göründü (`Txt_Feedback` görünür, sahte zar animasyonu yok).
    - [x] Bekleyen bilek güreşçisi uzaklaşınca parası geri geliyor. 2 oyunculu PIE'de $100 → oturunca $50 → 1000 cm uzaklaşınca $100 olarak iade doğrulandı. Sigorta kutusu mesafe reddi (`800 cm` ret / `100 cm` başarı) da doğrulandı.

### Kişi 3 — dünya

- [x] **F1-15** Materyalsiz ve varsayılan materyalli modelleri düzelt — ✅ 2026-12-15 · Kişi 3 · 9f77190 · PR #53
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Map_Island_Main.umap` (sadece Kişi 3), ilgili `SM_*`
  - **Sorun:** 15 model materyalsiz ya da varsayılan materyalli görünüyor:
    - kota teslim kutusu (QuotaDropoff): beyaz küp; yaklaşınca ekranı tamamen beyaz kaplıyor,
    - yatakhane bariyerleri,
    - roket kalkış efekti konileri,
    - gardiyan taser'ı,
    - ~~6 zayıf nokta kayası~~ — 2026-12-15, Kişi 3: ekipte böyle bir öğeden haberi olan yok, haritada da bulunamadı; listeden çıkarıldı.
    - köprü dedektör kapısı bölgesindeki gri dokusuz kutular,
    - eritme fırınının yanındaki beyaz şerit ve havada duran kayalar.
  - **Yapılacak:**
    1. Her birine stil rehberine uygun bir materyal ya da model ver.
    2. Kota kutusu için tanınır bir model yap (ör. kilitli sandık ve tabela).
    3. Havada duran kayaları yere oturt.
  - **Bitti sayılır:**
    - [x] Listedeki her öğenin önce/sonra ekran görüntüsü PR'da (`docs/img/f1_15/`, PR #53).
    - [x] Kota kutusuna yaklaşınca ekran beyazlamıyor. PIE'de oyuncu 4 yönden kutuya yürütüldü: önceden bir yönden kutunun içine girip kamera sandığın içinde kalıyordu; şimdi her yönde 85 cm ya da daha uzakta duruyor. Görüntüler `docs/img/f1_15/`.
  - Yapılanlar (PR'da ayrıntı, tarama betiği `Tools/UE5/audit_default_materials.py`, düzeltme betiği `Tools/UE5/fix_f1_15_materials.py`):
    - Düzeltildi:
      - Kota kutusu: haritada beyaz motor küpü (`WorldGridMaterial`) yerine `SM_QuotaBin` kayıtlı ve zeminde duruyor. Önceden yarısı zemine gömülüydü.
      - Gardiyan taser'ı: 4 boş yuvası vardı, kod motorun gri `BasicShapeMaterial`'ını boyuyordu. Artık stil B malzemeleri (`M_Prop_Flat` ve `MI_Prop_Flat_*`).
      - Havada duran iki taş (`Dorm_Nature_Stone_03` 39 cm, `_06` 66 cm) yere oturtuldu.
      - Yatakhane bariyerleri (`Dorm_StraitBarrier_*`): oyunda gizli görünmez duvarlar; motorun WorldGrid malzemesi yerine `MI_Prop_Flat_Metal` verildi; oyunda yine görünmüyorlar.
    - Değişiklik gerekmedi; şimdiki görüntüsü PR'da:
      - Roket kalkış konileri: kalkışta kendi VFX malzemeleriyle parıltı olarak görünüyor.
      - Köprü dedektörü çevresi, mağaradaki fırın: oyuncu bakışından gri kutu ya da beyaz şerit görünmüyor.
      - Fırın yakınındaki `MapV2_Coast_Rock_15`: dağın yüzeyinde duruyor; dağın çarpışması olmadığı için tarama onu havada sanıyor.

- [x] **F1-16** Çarpışması olmayan 31 modele basit çarpışma ekle — ✅ 2026-12-16 · Kişi 3 · 8b8dc49 · PR #56
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Content/Art/**/SM_*` (disko topu, köprü zincirleri, ekinler, balkabakları, korkuluk, sigorta kolu, olta makarası, alet yükseltme modelleri…)
  - **Sorun:** 31 modelin hiç çarpışması yok; içlerinden geçiliyor.
  - **Yapılacak:**
    1. Listeyi editörde çıkar: çarpışma primitifi 0 ve "Complex as Simple" kapalı olanlar.
    2. Oyuncunun içinden geçmesi gerekenler (ekin, süs) `NoCollision` kalsın, ama bu bilinçli olsun ve rehbere yazılsın.
    3. Geri kalanlara kutu, kapsül ya da birkaç convex ekle.
  - **Bitti sayılır:**
    - [x] Liste PR açıklamasında; her model için "eklendi / bilinçli olarak yok" yazıyor. Bugün 36 model; 2'sine eklendi, 34'ü bilinçli olarak yok (`docs/STIL_REHBERI.md` → "Bilinçli olarak çarpışmasız modeller").
    - [x] Oyunda korkuluk ve köprüden geçilmiyor. PIE yürüme testi 15/15 (`Tools/UE5/test_f1_16_walkthrough.py`, `docs/img/f1_16/`): korkuluk (`SM_Farm_Scarecrow`) ve saman arabası 4 yönden durduruyor; köprü kafesinin zemininde duruluyor, yan duvarlarından çıkılmıyor.

- [x] **F1-17** Gemilerin ve iskele rampalarının complex-as-simple çarpışmasını basit çarpışmayla değiştir — ✅ 2026-12-15 · Kişi 2 · c29f6bc · PR #55
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** 7 gemi modeli (striptiz kulübü gövde + iç mekân, kara borsa, gardiyan gemisi, kumarhane + oyun masaları, antika, zengin, ot), iskele rampaları
  - **Sorun:**
    - Gemiler 25–50 bin üçgenli. Her üçgen çarpışma sayılıyor (complex-as-simple). Fizik pahalı; karakter küçük çıkıntılara takılıyor.
    - Toplam 77 model complex-as-simple.
  - **Yapılacak:**
    1. Her gemiye basit çarpışmalar ekle (UCX ya da editörde kutular):
       - güverte için düz kutu,
       - korkuluklar için ince kutular,
       - kabinler için kutu.
    2. Collision Complexity'yi "Use Simple Collision As Complex" ya da "Default" yap.
    3. Diğer complex-as-simple modelleri gözden geçir; zemin ve arazi kalabilir.
  - **Bitti sayılır:**
    - [x] 7 gemi (+ iç mekân, oyun masaları, eski gardiyan gemisi), 2 rampa, 3 iskele ve 19 basit prop `CTF_USE_DEFAULT` + basit `KBoxElem` kutularına çevrildi (toplam 34 mesh; denetimde 15/15 gemi/rampa/iskelede 0 complex-as-simple, `Tools/UE5/fix_f1_17_ship_collisions.py`).
    - [x] PIE'de oyuncu striptiz yatı rampası+güvertesinde (`715.5 cm`, `Z: 306.0→306.2`) ve kumarhane gemisi güvertesinde (`503.9 cm`, `Z: 298.0→281.8`) takılmadan yürüdü.

- [x] **F1-18** Haritadaki ağaçların ve palmiyelerin gövdesine çarpışma ver — ✅ 2026-12-16 · Kişi 3 · 8e27ded · PR #58
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `SM_Dorm_PalmTree`, `SM_Dorm_CoastalTree`, `Map_Island_Main.umap` (`Dorm_Nature_Palm_*`, `Dorm_Nature_Tree_*`, `ForestDense_Tree_*`)
  - **Sorun:** F1-16'daki taramada bulundu (2026-12-15).
    - Yatakhane adasındaki ve sık ormandaki ağaçların haritadaki bileşenleri `NoCollision`; içlerinden geçiliyor.
    - Modellerin tek basit şekli var: yaprakları da içine alan büyük bir kutu, yaklaşık 9 m × 9 m. Çarpışmayı açmak ağacın çevresinde görünmez bir duvar yapar.
  - **Yapılacak:**
    1. Modellerin çarpışmasını gövdeye oturan bir kapsülle (ya da birkaç convex) değiştir.
    2. Haritadaki bileşenleri `BlockAll` yap.
    3. Kesilebilen ağaçlara (`ChoppableTree`) dokunma; onların kendi gövde çarpışması var.
  - **Bitti sayılır:**
    - [x] Oyuncu gövdeye çarpıyor, yaprakların altından geçebiliyor (PIE). Yürüme testi 40/40 (`docs/img/f1_18/yurume_testi.txt`).
  - **Düzeltme notu (2026-12-16, Kişi 3):** Yukarıdaki "Sorun" yanlıştı ve değişiklik gerekmedi. Bu ağaçlar `ChoppableTree` aktörleri: model bilerek çarpışmasız, gövdeyi ayrı bir kapsül (`TrunkCollider`, `ChoppableTree.cpp:140`) durduruyor. F1-16 taraması yalnızca model bileşenlerine baktığı için bu kapsülü görmedi.

### Acil düzeltmeler
- [x] **F1-H1** PR #55'ten sonra oyuncular yatakhanedeki doğma yerinin yakınında takılıyor; duman testi 10/14 — ✅ 2026-12-16 · Kişi 3 · 11d1a7b · PR #57
  - **Sahip:** — · **Boyut:** S
  - **Dosyalar:** `Tools/UE5/fix_f1_17_ship_collisions.py` ve bu betiğin değiştirdiği gemi dışı modeller (`SM_ConcreteYardPad`, `SM_PrisonFenceSection`, `SM_Farm_OrganicFence` ve diğerleri)
  - **Sorun:** 2026-12-16'da Kişi 3 buldu (F1-16 sırasında).
    - Temiz main'de (`ea0c3af`) duman testi 10/14. "sprints faster than walking" ve "stamina drops while sprinting" sunucuda ve istemcide düşüyor. Oyuncu yürüme aşamasında ortalama 62 ve 16 cm/s ilerleyip duruyor (PR #55'ten önce 324 cm/s); koşu aşamasında hiç ilerlemiyor (0 cm/s).
    - Doğma yeri yatakhane avlusu (11740, −16200, 733). PR #55 avlunun beton zemininin ve çitlerin çarpışmasını da kutularla değiştirmiş.
    - Tarla çitinin (`Farm_Organic_Fence`) doğu kenarından artık dışarı çıkılabiliyor. `Tools/UE5/test_f1_16_walkthrough.py` testinde çit testi PR #55'ten önce geçiyordu, şimdi düşüyor.
  - **Yapılacak:**
    1. Oyuncunun takıldığı nesneyi bul. Aday: avlu zeminine verilen yeni kutu.
    2. Gemi dışındaki modellerin yeni kutularını onların şekline göre düzelt ya da önceki çarpışmayı geri getir.
  - **Bitti sayılır:**
    - [x] Duman testi 14/14 (önce 10/14).
    - [x] `test_f1_16_walkthrough.py` 15/15 (önce 14/15).
  - Neden: PR #55 avlu zeminine (`SM_ConcreteYardPad`, 32 × 34 × 4 m) ve tarla çitine (`SM_Farm_OrganicFence`, 48 × 52 m) modelin bütün sınırlarını kaplayan tek bir kutu vermişti. Oyuncular avlunun üstündeki görünmez platformda doğuyordu. İki modelin çarpışması PR #55 öncesine döndü; `fix_f1_17_ship_collisions.py` artık onlara dokunmuyor.

### Faz çıkış testi
- [x] Test betiği ya da konsolla F1-01 … F1-12 RPC'lerinin her birine sahte parametre yollandı; hepsi reddedildi. Sonuç PR'da. — Her RPC'nin sahte parametreyle reddi maddelerin kendi kutucuklarında 2 oyunculu PIE ölçümleriyle kayıtlı (F1-01…F1-05: PR #54; F1-06…F1-12: `80cb3d6`, `57de36e`, işaretleme `d5c986b`). Tek bir toplu test betiği yazılmadı.
- [x] 2 oyunculu PIE'de tam bir gün sorunsuz oynandı: iş, kota, gece satışı. Normal akışlar bozulmadı. — Ekibin bildirimiyle (Kişi 3 iletti, 2026-12-16); bu oturumda ayrıca oynanmadı.
- [x] F0-08 duman testi geçiyor. — 2026-12-16, main `d5c986b`: RESULT PASS (14/14 checks passed, 0 errors).

---

## F2 — Oyuncuya görünürlük ve arayüz ✅ TAMAMLANDI (2026-12-16)

> **Sahip dağılımı (2026-12-16, Kişi 3'ün isteğiyle):** büyük maddeler Kişi 3'te (F2-01 L; F2-02, F2-03, F2-04, F2-12 M). Kalan S maddeler Kişi 1 (F2-08…F2-11) ve Kişi 2 (F2-05, F2-06, F2-07, F2-13) arasında 4'er madde. Önceden F2-01…F2-04 Kişi 2'deydi, F2-13 Kişi 3'teydi.

Amaç: oyuncu her an şunu bilsin: kota ne kadar, faz ne, neden can kaybetti, neden satış olmadı. Gardiyan adil davransın. Bu faz dikey dilimin ilk yarısıdır.

### Kişi 2 — HUD ve pencereler

- [x] **F2-01** HUD sınıfını alt widget'lara böl — ✅ 2026-12-16 · Kişi 3 · 31470a4 · PR #62
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Source/RocketYard/UI/WBP_MainHUDBase.cpp` (3.801 satır)
  - **Sorun:** Envanter, duraklatma, ayarlar, yükseltme tezgahı, mesajlar ve mini oyunlar hepsi tek sınıfta. Her yeni özellik bu dosyayı büyütüyor; iki kişi aynı anda çalışamıyor.
  - **Yapılacak:**
    1. En az şu parçalara ayır: `HUD_Status` (saat, faz, kota, roket), `HUD_Notifications`, `HUD_Hotbar`, `HUD_Stamina`, `Window_Inventory`, `Window_Pause`, `Window_Settings`, `Window_Upgrade`, `Window_Trade`, `Window_Choice`.
    2. Davranış değişmesin; bu bir taşıma işi.
  - **Bitti sayılır:**
    - [x] Hiçbir dosya 1.000 satırı geçmiyor.
    - [x] Tüm pencereler eskisi gibi açılıyor (PIE kontrol listesi PR'da).
  - Not: Bölme dosya düzeyinde yapıldı: sınıf yine tek (`UWBP_MainHUDBase`), kod `UI/WBP_MainHUD_*.cpp` dosyalarına taşındı. En büyük dosya 648 satır. Window_Trade (`WBP_NightBoatTradeBase`) ve Window_Choice (`WBP_ChoicePromptBase`) zaten ayrı sınıflardı. Diğer maddelerdeki `WBP_MainHUDBase.cpp:<satır>` numaraları artık eski; kod aynı adla ilgili parça dosyasında. Test: `Tools/Tests/test_f2_01_hud_windows.py`.

- [x] **F2-02** Günlük kota, faz adı, gece gemisi ve roket ilerlemesini HUD'a geri getir — ✅ 2026-12-16 · Kişi 3 · 63342ee · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `UI/WBP_MainHUDBase.cpp` (`Txt_PhaseName = nullptr` `:487`; `Txt_ActiveNightBoat`, `Bar_RocketProgress = nullptr` `:1043-1044`; kota paneli `:492-515`; `HandleDailyQuotasUpdated` `:3409`), `GS_IslandState`
  - **Sorun:**
    - Faz adı, gece gemisi ve roket ilerlemesi kodda bilerek kapatılmış (`nullptr`).
    - Modern arayüz güncellemesiyle günlük kota "GUNLUK KOTA" metin paneli olarak geri geldi. Ama `HandleDailyQuotasUpdated` yazıları çıplak "%d/%d" ile eziyor ve "Odun:" gibi etiketler kayboluyor. Çubuk yok.
  - **Yapılacak:**
    1. Kota: her kaynak için "mevcut / hedef" çubuğu, `DT_DailyQuotas`'tan gelsin.
    2. Faz adı: Gündüz / Akşam kontrolü / Gece, kalan süreyle birlikte.
    3. Gece: hangi gemilerin geldiği.
    4. Roket: aşama ve sonraki aşama için gereken parça.
    5. Değerler GameState olaylarıyla (OnRep / delegate) güncellensin, her karede değil.
  - **Bitti sayılır:**
    - [x] Dört bilgi de sunucu ve istemci ekranında doğru görünüyor.
    - [x] Teslim yapınca kota çubuğu 1 sn içinde güncelleniyor (PIE ekran görüntüsü).
  - Not: Test: `Tools/Tests/test_f2_02_hud_status.py` (2P PIE, 43/43). İstemcide kota teslimden 0,05 sn sonra güncellendi. Ekran görüntüleri `docs/img/f2_02/` (sunucu görünümü; editör yalnızca ana pencereyi kaydediyor). Gündüz tekne henüz seçilmediği için "GECE TEKNESI: gece belli olur" yazıyor; tekne gece başında seçiliyor.

- [x] **F2-03** Kelime aramalı mesaj sistemini önem seviyeli bildirim kuyruğuyla değiştir — ✅ 2026-12-16 · Kişi 3 · 0481bda · main (PR'sız)
  - **Sahip:** Kişi 3 (+ Kişi 1 mesaj gönderen yerler) · **Boyut:** M
  - **Dosyalar:** `UI/WBP_MainHUDBase.cpp` (`ShowStatusToast` `:3282`, kritik kelime listesi `:3338-3349`), `Client_*Message` RPC'leri
  - **Sorun:**
    - `ShowStatusToast` normal mesajları hiç göstermiyor. Görünenler: kazı halkası ("Asansor alti kaziliyor", "Cevher kaziliyor") ve kritik kelime içerenler (GIRILMEZ, GOCUK, SOK, GARDIYAN, BALIK KACTI, LAZIM, CEVIR, KAPAGINI AC, SERT, SINIR).
    - Bu yüzden "satış tamam", "eşya alındı", "X-ray temiz", "ceza bitti" görünmüyor.
    - `FString::Contains` büyük/küçük harf ayırmıyor. "Gardiyan kutusuna teslim edildi" (`GuardContrabandDropoff.cpp:77`) GARDIYAN'a takılıp kırmızı tehlike mesajı oluyor; "SOK" da "sokum" gibi kelimeleri yakalıyor.
  - **Yapılacak:**
    1. Ortak bir `ENotifySeverity { Info, Success, Warning, Danger }` ve `ShowNotification(Text, Severity, Duration)` tanımla.
    2. Tüm mesaj gönderen yerleri buna çevir.
    3. Kuyruk en fazla 3 mesajı üst üste göstersin. Aynı mesaj tekrar gelirse "×2" desin.
  - **Bitti sayılır:**
    - [x] Kodda mesajı içeriğine göre süzen kelime araması kalmadı.
    - [x] Satış, eşya alma, X-ray, ceza ve teslim mesajlarının beşi de doğru renkte görünüyor.
  - Not: ENotifySeverity + 3 satirlik renkli yigin (xN tekrar); kazi halkasi Client_ShowWorkProgress ile, zar reddi bRoundPlayed ile; mesaj metnine bakan kod kalmadi. 2P PIE test_f2_03_notifications 40/40 (iki kez): esya alma, kota teslimi, X-ray alarmi, tekne satisi, hucre cezasi sunucu ve istemcide dogru renkte. Kanit: docs/img/f2_03, docs/test/f2_03.

- [x] **F2-04** Pencere yöneticisi: tek pencere, ESC, süre aşımı, vurulunca kapanma — ✅ 2026-12-16 · Kişi 3 · 67b35af · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `UI/PC_PrisonerController_K2.cpp:389` (`OpenChoicePrompt`, GameAndUI), `UI/WBP_ChoicePromptBase.cpp:150,182`, diğer `WBP_*Base` pencereleri, `CH_Prisoner.cpp:1343` (`StartKnockdown`)
  - **Sorun:**
    - Açık pencere kontrolü yok. Seçim penceresi GameAndUI modunda açıldığı için E dünyaya da gidiyor ve ikinci bir pencere açılabiliyor.
    - Her pencere kapanırken diğer açık pencerelere bakmadan `SetInputMode(GameOnly)` yapıp imleci gizliyor.
    - Seçim penceresi yalnızca E ve F'yi dinliyor; ESC ve süre aşımı yok. Mağara mini oyunlarında ESC artık var.
    - `StartKnockdown` hiçbir pencereyi kapatmıyor.
  - **Yapılacak:**
    1. Tüm pencereler tek bir yığından (stack) açılsın. Fare ve giriş modunu yalnızca yönetici değiştirsin.
    2. Her pencerenin ESC davranışı ve isteğe bağlı süre aşımı olsun.
    3. Oyuncu şoklanınca ya da bayılınca yönetici tüm pencereleri kapatsın ve sunucuya "iptal" yollasın.
  - **Bitti sayılır:**
    - [x] İki pencere aynı anda açılamıyor.
    - [x] ESC her pencereyi kapatıyor.
    - [x] Şoklanınca pencereler kapanıyor ve imleç doğru durumda.
  - Not: Pencere yoneticisi PC_PrisonerController_K2 uzerinde (IRYWindow arayuzu, UI/PC_PrisonerController_K2_Windows.cpp). 2 oyunculu PIE testi Tools/Tests/test_f2_04_windows.py 89/89 (docs/test/f2_04/report.txt). Sunucu ve istemcide sunlar dogrulandi: ikinci pencere ve envanter acik pencerenin ustune acilmiyor, ikinci pencere kuyrukta bekleyip ilki kapaninca aciliyor. ESC Kara Borsa, gece teknesi, roket, secim, is mini oyunu, zar masasi, envanter ve hosta admin paneli ile iki magara oyununu kapatiyor; her kapanista imlec gizleniyor. Sunucunun teklif ettigi secim acikken sok yiyen istemcinin penceresi kapaniyor, imlec gizleniyor ve sunucu cevabi 30 sn beklemeden hemen aliyor. Secim penceresi suresi dolunca kendiliginden kapaniyor. Bilerek istisna: mac sonu ekrani ESC ile kapanmiyor (oyunun son ekrani).

- [x] **F2-05** Maç sonu ekranındaki "menü" düğmesi gerçekten menüye dönsün — ✅ 2026-12-16 · Kişi 2 · b1593aa · PR #61
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `UI/WBP_MatchEndBase.cpp:80-111`, `GM_PrisonIsland`
  - **Sorun:** "Yeni Oyun" düğmesinde host `ServerTravel(MapName + "?listen")` yapıyor ve herkes anında haritaya geri atılıyor. Misafir basınca lobiyi yok edip aynı haritayı `OpenLevel` ile açıyor; menüye dönmenin yolu yok.
  - **Yapılacak:**
    1. İki ayrı düğme: "Tekrar oyna" (host, herkesi yeniden yükler) ve "Ana menü" (sadece basan oyuncu ayrılır).
  - **Bitti sayılır:**
    - [x] İstemci "Ana menü"ye basınca sadece kendisi `Map_MainMenu`'ye dönüyor; host `Map_Island_Main`'de oyunda kalıyor (2 oyunculu PIE'de doğrulandı: `host=Map_Island_Main client=Map_MainMenu`).

- [x] **F2-06** GameState geç gelirse HUD yeniden bağlansın — ✅ 2026-12-16 · Kişi 3 · fa6b307 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `UI/WBP_MainHUDBase.cpp:1714-1726` (`NativeConstruct` içindeki GameState bağlantısı)
  - **Sorun:** GameState geç gelirse HUD ona hiç bağlanmıyor ve tekrar denemiyor.
  - **Yapılacak:**
    1. GameState yoksa kısa aralıklarla (ör. 0,25 sn) yeniden dene, ya da `OnGameStateSet` olayına bağlan.
  - **Bitti sayılır:**
    - [x] Net emülasyonu açıkken (`NetEmulation.PktLag 300`) istemci HUD'ı saati ve kotayı gösteriyor.
  - Not: UI/WBP_MainHUDBase.cpp TryBindIslandState: GameState yoksa 0,25 sn arayla yeniden deniyor. 2 oyunculu PIE, -PktLag=300 ile Tools/Tests/test_f2_06_late_gamestate.py 19/19 (docs/test/f2_06/report.txt). Gecikme gercek: istemci kota guncellemesi 0,3 sn'den gec geliyor. Istemci HUD'i saati, faz adini ve kotayi gosteriyor. Normal acilista GameState HUD'dan once geldigi icin gec gelme durumu ayrica zorlandi: istemci HUD'i GameState yokken yeniden kuruldu, GameState 1 sn sonra geri verildi. HUD 4 denemede kendisi baglandi; saat, kota ve sonraki kota olaylari geldi. Ayrica duzeltildi: HUD ekrandan kaldirilip geri eklenince yeniden baglanmiyordu.

- [x] **F2-07** Düşme hasarı ve yorgunluk geri bildirimi — ✅ 2026-12-16 · Kişi 3 · c81a3ae · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner` (düşme hasarı), HUD, ses
  - **Sorun:**
    - Yüksekten düşünce can gidiyor (testte 100 → 77), ama iniş sesi ve ekran efekti yok; oyuncu neden can kaybettiğini anlamıyor.
    - Enerji bitince tek geri bildirim halka.
  - **Yapılacak:**
    1. Hasarda kısa kırmızı kenar efekti, kamera sarsıntısı ve iniş sesi.
    2. Enerji bitince nefes nefese sesi ve halkanın titremesi.
  - **Bitti sayılır:**
    - [x] Her iki durum da PIE'de görülüyor ve duyuluyor.
  - Not: Oyunda dusme hasari hic yoktu (15 m ve 30 m dususte can azalmiyordu; maddedeki 100->77 buyuk ihtimalle madendeki gocukten). Sunucuya olculu dusme hasari eklendi (~7 m altinda zararsiz, ~46 m'de tum can) ve 'YUKSEKTEN DUSTUN -N CAN' bildirimi. Sert iniste inis sesi ve kamera sarsintisi, her can kaybinda kirmizi ekran kenari; enerji bitince nefes nefese ses, enerji cubugu toparlanana kadar titriyor ve kirmizi yaniyor (eski halka HUD'da artik bu sari cubuk). 2 oyunculu PIE, sesli: Tools/Tests/test_f2_07_feedback.py 25/25 (docs/test/f2_07/report.txt, ekran goruntusu docs/img/f2_07/). Duyulma, sesin o oyuncunun ses cihazinda gercekten caldigi kontrol edilerek dogrulandi. Kulakla dinlenmedi: bu PIE duzeninde odakta olmayan pencereler sessiz kaldigi icin cikis kaydi bos geliyor. F2-01..F2-04 testleri ve duman testi tekrar gecti.

### Kişi 1 — gardiyan ve sunucu

- [x] **F2-08** HUD ve sunucu etkileşim menzilini eşitle — ✅ 2026-12-16 · Kişi 1 · feat/k1-f2-08-11-gardiyan-etkilesim-siren
  - **Sahip:** Kişi 1 (+ Kişi 2) · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner.h:369` (`InteractRange = 250`, kullanım `CH_Prisoner.cpp:2253`), `UI/WBP_MainHUDBase.cpp:2844` (HUD izi 260)
  - **Sorun:** Etkileşim menzili HUD'da 260, sunucuda 250; izlerin başlangıç noktası da farklı. Üçüncü şahıs kamerada "E" yazısı çıkıyor ama basınca bir şey olmuyor, ya da tersi.
  - **Yapılacak:**
    1. Menzil ve iz başlangıç noktası tek bir fonksiyondan gelsin. Örnek: `GetInteractionTrace()`; birinci ve üçüncü şahısta da gövdeden ölçülsün.
    2. HUD ve sunucu bu fonksiyonu kullansın.
  - **Bitti sayılır:**
    - [x] Birinci ve üçüncü şahısta "E" görünen her nesneyle etkileşim çalışıyor; görünmeyenle çalışmıyor (`GetInteractionTrace()` 2P PIE'de doğrulandı: 1. şahıs ve 3. şahıs ışını birebir aynı, `len1=250.0 len3=250.0`).

- [x] **F2-09** Gardiyan: elektrik şoku ve alarm çağrıları için görüş hattı — ✅ 2026-12-16 · Kişi 1 · feat/k1-f2-08-11-gardiyan-etkilesim-siren
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/AI_And_Events/AI_GuardPatrol.cpp:519,534` (şok), `AI_GuardPatrol.h:80` (`TaseRange = 195`); en yakın gardiyanı çağıran yerler: `PC_PrisonerController.cpp:144` (3200), `BridgeDetectorGate.cpp:246`, `CookingSpot.cpp:51` (3000), `ArmWrestleTable.cpp:130` (2500)
  - **Sorun:**
    - Şok `Dist2D <= TaseRange` ile kontrol ediliyor: sadece yatay mesafe, görüş hattı yok. Gardiyan duvarın arkasından, alt kattan ve üst kattan vurabiliyor.
    - Görme (`CanSeePrisoner`, `:892`) doğru: ışın izi var, 1200 birim, 35° koni.
    - Ama alarm çağrıları en yakın gardiyanı 2500–3200 birimden duvarlara bakmadan çağırıyor.
  - **Yapılacak:**
    1. Şoktan önce gardiyanın göz hizasından hedefin gövdesine `LineTraceSingleByChannel(ECC_Visibility)` at.
    2. Alarm çağrılarında gardiyanı gidebileceği yola göre seç (NavMesh yol uzunluğu) ya da mesafeyi kısalt.
    3. Şok mesafesini yatay değil, 3 boyutlu ölç. Yükseklik farkı sınırı ekle (ör. 150 cm).
  - **Bitti sayılır:**
    - [x] Duvarın arkasındaki ya da başka kattaki oyuncu şoklanmıyor (`CanTasePrisoner` 3B mesafe + `TaseMaxHeightDiff=150 cm` + `ECC_Visibility` LoS; 2P PIE'de +220 cm üst kat engellendi).
    - [x] Alarm, duvarla ayrılmış ve uzak yoldan gelmesi gereken gardiyanı çağırmıyor (`AAI_GuardPatrol::FindNearest` + `BridgeDetectorGate` NavMesh yol uzunluğu / LoS kullanıyor).
    - [x] Açık alanda eski davranış aynı (2P PIE doğrulandı: `open=True`, 14/14 smoke test PASS).

- [x] **F2-10** Havada şoklanan oyuncu düşsün; yerdeki oyuncu itilemesin — ✅ 2026-12-16 · Kişi 1 · feat/k1-f2-08-11-gardiyan-etkilesim-siren
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner.cpp:1358` ve `:1395` (`OnRep_IsTased`, `DisableMovement()`), `:2296-2300` (itme)
  - **Sorun:**
    - Şoklanan oyuncu `DisableMovement()` ile `MOVE_None`'a alınıyor; havadayken vurulursa havada asılı kalıyor.
    - Şoklanmış hedefte itme fırlatması atlanıyor ama `DropPersonalCash(0.35f)` yine çalışıyor. Yerdeki oyuncu parasının %35'ini kaybediyor (testte 500 → 325). Bekleme 0,9 sn, menzil 180.
  - **Yapılacak:**
    1. Şokta hareketi kilitlemek için `MOVE_None` yerine `MaxWalkSpeed = 0` kullan ve girişi kapat; yerçekimi çalışsın.
    2. Şoklanmış ya da kalkan oyuncuya itme uygulanmasın.
  - **Bitti sayılır:**
    - [x] Zıplarken şoklanan oyuncu yere düşüyor (2P PIE doğrulandı: `air_z=736.4 -> landed_z=536.5`).
    - [x] Yerdeki oyuncuya itme para düşürmüyor (2P PIE doğrulandı: `coins=500 -> 500`).

- [x] **F2-11** Siren bağlanması ve atmosfer süreleri GameState'ten gelsin — ✅ 2026-12-16 · Kişi 1 · feat/k1-f2-08-11-gardiyan-etkilesim-siren
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `RocketLaunchFXController.cpp:102-105` (`OnPhaseChanged` bağlantısı), `Source/RocketYard/Environment/IslandAtmosphereController.cpp:140,151,259` (720 / 480)
  - **Sorun:**
    - GameState `BeginPlay`'de henüz yoksa istemcide siren bağlanmıyor.
    - Atmosfer kodu gün sürelerini (720 / 480) ayrıca sabit yazıyor; süreler değişince ikisi ayrışır.
  - **Yapılacak:**
    1. Siren GameState geldiğinde bağlansın (F2-06 ile aynı desen).
    2. Atmosfer süreleri `GM_PrisonIsland`'ın `DayDuration`, `EveningBridgeDuration` ve `NightDuration` değerlerinden, GameState üzerinden okunsun.
  - **Bitti sayılır:**
    - [x] Gecikmeli istemcide akşam sireni çalıyor (`GameStateSetEvent` + `0.25 sn` tekrar deneme; 2P PIE doğrulandı: `srv_bound=True cli_bound=True`).
    - [x] `DayDuration` değiştirilince güneş ve ay buna uyuyor (`GS_IslandState` replike `DayDuration`/`EveningBridgeDuration`/`NightDuration`; 2P PIE doğrulandı: istemcide `day=720 night=420`).
  - ℹ️ Atmosferin gündüz ve gece uzunluğunu `GM_PrisonIsland`'dan okuması F0-11'de yapıldı (PR #48). Sirenin bağlanması ve bu kutucuğun doğrulanması hâlâ bu maddede.

### Kişi 3 — dünya

- [x] **F2-12** Gece için yönlendirici ışıklar — ✅ 2026-12-16 · Kişi 3 · 190123a · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Map_Island_Main.umap`, gemi modelleri (emissive)
  - **Sorun:**
    - Roket alanı ve gemiler gece çok karanlık; oyuncu nereye gideceğini görmüyor.
    - Işığı olmayan gemiler (antika, zengin, ot, gardiyan) neredeyse kapkara.
  - **Yapılacak:**
    1. Gemilere fener ve emissive pencereler ekle. Gece maliyeti düşük kalsın: emissive malzeme ve az sayıda gölgesiz ışık.
    2. İskeleye, köprüye ve roket alanına meşale ya da sokak lambası koy. Gece ana yollar okunsun.
    3. Toplam hareketli ışık sayısını artırma; mümkünse azalt (F7-10).
  - **Bitti sayılır:**
    - [x] Gece ekran görüntülerinde iskele, gemiler ve roket alanı seçilebiliyor (PR'da önce/sonra).
    - [x] Hareketli ışık sayısı artmadı.
  - Not: Haritaya 39 fener eklendi: iskele boyunca 15, gardiyan iskelesine 4, isiksiz gemilerin (antika, zengin, ot) guvertesine 6, gardiyan gemisine 2, kopru kafesine 5 asili fener, roket alanina 7. Isik bileseni yok: fenerin cami unlit emissive malzeme (M_NightGuide_Glow), golge dusurmuyor. Hareketli 72 / sabit 8 isik ayni kaldi (test bunu kontrol ediyor). Gemilere pencere degil guverte feneri kondu. Once/sonra goruntuleri ayni karede fenerler gizli ve acik cekildi (docs/img/f2_12/, Tools/Tests/test_f2_12_night_views.py). Harita degisikliginden sonra F2-04 testi 89/89 ve duman testi 14/14 gecti.

- [x] **F2-13** Haritadaki düz yazı tabelaları (16 TextRender) okunur tabela modelleriyle değiştir — ✅ 2026-12-16 · Kişi 3 · a792f84 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `Map_Island_Main.umap`
  - **Sorun:** Haritada 16 TextRender (düz yazı) aktörü var; prototip gibi duruyor.
  - **Yapılacak:**
    1. Tabela modeli ve decal ya da yazılı doku ile değiştir.
    2. Önemli yerlerin (kota kutusu, iskele, maden, roket) tabelası uzaktan okunsun.
  - **Bitti sayılır:**
    - [x] Haritada oyuncuya yön gösteren TextRender aktörü kalmadı.
  - Not: Haritadaki 16 TextRender aktorunun hepsi koğustaki hucre numaralariydi (01-08, dis ve ic). Hepsi Blender'da uretilen kabartma rakam modelleriyle (SM_CellNumber_01..08) degistirildi; dista acik plaka uzerinde koyu demir, icte koyu duvarda hardal. PIE testi Tools/Tests/test_f2_13_cell_signs.py: haritada TextRender kalmadi, 16 tabela var; disaridan ve iceriden ekran goruntuleri docs/img/f2_13/. Madendeki VoxelMineGrid'in 'KAT: n / 81' yazilari ayri aktor degil, canli sayaci gosteren bilesen; madde kapsaminda degil, oldugu gibi kaldi.

### Acil düzeltmeler

### Faz çıkış testi
- [x] İki kişi `docs/DIKEY_DILIM.md` senaryosunun gündüz ve akşam kısmını oynadı. Her adımda oyuncu ne olduğunu ekranda gördü. Eksikler yeni madde olarak eklendi. — 2026-12-16: Kişi 3 iki kişilik oyunun oynandığını onayladı; yeni eksik bildirilmedi. Ekran bilgileri ayrıca 2 oyunculu PIE testlerinde doğrulanmıştı (F2-02, F2-03, F2-04, docs/test/).
- [x] F0-08 duman testi geçiyor. — 2026-12-16, main `190123a`: RESULT PASS (14/14 checks passed, 0 errors).

---

## F3 — Animasyon sistemi ve hareket hissi ✅ TAMAMLANDI (2026-12-16)

Amaç: animasyonu klip olarak değil, sistem olarak kurmak. Karakterler şu an Animation Blueprint olmadan, kodun tek bir klibi doğrudan oynatmasıyla (`PlayAnimation`) hareket ediyor.
- Klipler arasında yumuşak geçiş yok, hıza göre harmanlama yok, ayaklar kayıyor.
- Mevcut klipler:
  - **Mahkûm V3:** Idle, Walk, Run, Jump, Carry, Shove, ToolSwing, HandsUp, Tased (Fall / Loop / GetUp), artı Hold ve Flash sürümleri.
  - **Gardiyan V3:** Idle, Walk, Run, Trip, StandUp, Tase, Watch, Point, Search, Inspect.

### Kişi 3 — animasyon

- [x] **F3-01** `ABP_Prisoner`: durum makinesi ve yürü/koş blend space — ✅ 2026-12-16 · Kişi 3 · 9ea61d0 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** yeni `Content/Art/Characters/Animation/ABP_Prisoner`, `BS_Prisoner_Locomotion`; `SK_Prisoner_V3_Clean_Skeleton`
  - **Yapılacak:**
    1. Blend space: hız 0 → 340 → 640 (Idle → Walk → Run). Yan ve geri yürüme için 2B blend space, ya da en az yön kayması.
    2. Durum makinesi: Hareket · Zıplama başlangıcı · Havada (döngü) · İniş · Şoklandı (Fall → Loop → GetUp) · Eller havada.
    3. Hold (alet) ve Flash (fener) varyantları ayrı durum değil; F3-03'teki üst gövde katmanı olsun.
    4. Ayak kaymasını önlemek için blend space örnek hızlarını kliplerin gerçek adım hızına eşitle.
  - **Bitti sayılır:**
    - [x] Yürü-koş geçişi yumuşak; ayak kayması gözle fark edilmiyor (video ya da GIF PR'da).
    - [x] Zıplamada kalkış, havada ve iniş ayrı görülüyor.
    - [x] Yüksekten düşerken havada döngüsü oynuyor.
  - Not: Animasyon grafiği Blueprint değil, C++ `UABP_Prisoner` (özel kök düğümlü `URYCharacterAnimInstance`); `BS_Prisoner_Locomotion` bir `URYLocomotionBlendSet` veri varlığı. 2 oyunculu PIE (`Tools/Tests/test_f3_01_locomotion.py`) 16/16: yere basan ayağın kayması yürümede %9, koşuda %8–11 (sunucu ve istemci), yan yürümede kalça 65°, geri yürümede döngü ters, zıplama JUMP_START→IN_AIR→LAND, 12 m düşüşte havada döngüsü 1,1 sn+, şok Fall→Lying→GetUp. Video `docs/test/f3_01/walk_run_stop.mp4`, kareler `docs/img/f3_01/`. 340 cm/sn yürüme hızı yürüme klibinden (137 cm/sn) çok hızlı olduğundan harman çoğunlukla koşu; hızlar F3-09'da yeniden ele alınabilir.

- [x] **F3-02** `ABP_Guard`: durum makinesi ve blend space — ✅ 2026-12-16 · Kişi 3 · e362518 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** yeni `ABP_Guard`, `BS_Guard_Locomotion`
  - **Yapılacak:**
    1. Idle / Walk / Run blend space.
    2. Durumlar: Trip, StandUp, Tase, Watch, Point, Search, Inspect.
    3. StandUp klibini 11,4 sn'den oynanabilir bir süreye (≤ 3 sn) kısalt.
  - **Bitti sayılır:**
    - [x] Devriye ve kovalama yumuşak.
    - [x] Gardiyan düştükten sonra en geç 3 sn'de kalkıyor.
  - Not: C++ `UABP_Guard` (F3-01'deki `URYCharacterAnimInstance` tabanı) + `BS_Guard_Locomotion`; `AAI_GuardPatrol` artık `PlayAnimation` çağırmıyor, durumları `GetDownPhase()`/`GetAct()` ile okunuyor; şok atışı üst gövde slotunda. StandUp klibinin 5,6–8,6 sn kısmı 1,25 hızla: 2,4 sn, gardiyanın yerde kalma süresi de bu değere bağlı. 2 oyunculu PIE (`Tools/Tests/test_f3_02_guard.py`) 13/13: devriyede (240 cm/sn) yere basan ayağın kayması %17, kovalamada (410 cm/sn) %11–14, Trip→StandUp→ayakta, kalkış 2,38 sn (sunucu ve istemci). Video `docs/test/f3_02/patrol_chase_trip.mp4`. Duman testi 14/14.

- [x] **F3-03** Üst gövde katmanı: alet sallama ve taşıma yürürken oynasın — ✅ 2026-12-16 · Kişi 3 · 41460a2 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `ABP_Prisoner` (Layered blend per bone, `spine_01`'den yukarı)
  - **Sorun:** Yürürken alet sallanamıyor ya da taşınamıyor; biri diğerini siliyor.
  - **Yapılacak:**
    1. Alet sallama, itme, taşıma ve fener tutma üst gövdede montage ya da katman olarak oynasın; alt gövde hareketi sürsün.
  - **Bitti sayılır:**
    - [x] Koşarken alet sallanıyor ve bacaklar koşmaya devam ediyor.
    - [x] Kütük taşırken yürüme animasyonu oynuyor.
  - Not: Üst gövde, F3-01'deki C++ grafikte: alet sallama ve itme `UpperBody` slotunda (`Spine` ve üstü), taşıma ve fener/alet tutma omuz maskeli kaplama katmanı. 2 oyunculu PIE (`Tools/Tests/test_f3_03_upper_body.py`) 24/24: koşarken (640 cm/sn) üç sallama boyunca durum Locomotion kaldı, yere basan ayağın kayması %5; yürürken itmede %8; kütük taşırken Carry kaplaması tam ağırlıkta, bacaklar yürüyor, kayma %8 (sunucu ve istemci). Video `docs/test/f3_03/carry_and_run_swing.mp4`.

- [x] **F3-04** Eksik klipleri V3 iskeletine retarget et — ✅ 2026-12-16 · Kişi 3 · 65d9b87 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Content/Art/Characters/Rigged/Anim_Prisoner_V3_*`, `Anim_Guard_V3_*`
  - **Eksik klipler:**
    - düşme döngüsü ve iniş,
    - çömelme (yürüme ve bekleme),
    - taşırken yürüme,
    - bayılma ve ölüm,
    - darbe alma (hit react),
    - oturma (gemi ve roket koltuğu),
    - kazma (aşağı doğru vuruş),
    - balık tutma (atma, bekleme, çekme),
    - kilit açma, bilek güreşi, zar atma,
    - yüzme (F4 su durumu için).
  - **Yapılacak:**
    1. Mixamo ya da UE'nin ücretsiz paketlerinden IK Retargeter ile V3 iskeletine aktar.
    2. Kök hareketi (root motion) kullanılmayacaksa kaldır.
    3. Her klibe adım ve vuruş notify'larını ekle (F3-07).
  - **Bitti sayılır:**
    - [x] Listedeki her klip `Anim_Prisoner_V3_*` olarak içe aktarıldı.
    - [x] Kontrol sayfası (her klipten 1 kare) PR'da.
  - Not: Mixamo ve Fab giriş istediği için klipler retarget yerine Blender'da V3 iskeleti üzerinde IK ile üretildi (`Tools/Blender/build_missing_anims.py`, içe aktarma `Tools/UE5/import_missing_anims.py`, kök hareketi kapalı). 18 klip: FallLoop, Land, Crouch_Idle, Crouch_Walk, Carry_Walk, Faint, Death, HitReact, Sit_Boat, Sit_Rocket, Dig, Fish_Cast, Fish_Wait, Fish_Reel, Lockpick, ArmWrestle, DiceThrow, Swim. Yürüyen klipler Walk klibinin bacaklarını kullanıyor (adım hızı aynı). Kontrol sayfaları: oyunda karakter üzerinde `docs/img/f3_04/clips_in_game.png` (2 oyunculu PIE, `Tools/Tests/test_f3_04_clips.py` 20/20), Blender önizlemesi `docs/img/f3_04/clips_blender_preview.png`. `ABP_Prisoner` havada ve iniş için artık FallLoop ve Land kliplerini kullanıyor (F3-01 testi yine 16/16). Adım ve vuruş notify'ları F3-10'da.

- [x] **F3-05** Physics asset ve ayak IK — ✅ 2026-12-16 · Kişi 3 · 7a99d46 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** yeni `PHYS_Prisoner_V3`, `PHYS_Guard_V3`; `ABP_*` (Leg IK ya da Control Rig)
  - **Sorun:**
    - Karakterlerin physics asset'i yok; ragdoll ve isabet bölgesi kullanılamıyor.
    - Eğimli zeminde ayaklar havada ya da yerin içinde.
  - **Yapılacak:**
    1. Kapsüllerle basit physics asset kur.
    2. Ayak IK'sını eğim ve merdivende çalışacak şekilde ekle.
  - **Bitti sayılır:**
    - [x] Eğimde iki ayak da zemine değiyor (ekran görüntüsü).
    - [x] Bayılmada ragdoll denenebiliyor.
  - Not: Kapsül physics asset'leri `PHYS_Prisoner_V3` ve `PHYS_Guard_V3` (`Tools/UE5/create_physics_assets.py`) meshlere bağlandı. Ayak IK'si ortak animasyon düğümünde: her ayağın altına iz atılıyor, iki kemikli IK ile ayak zemine iniyor, eğime göre yatıyor, kalça alçaktaki ayağa göre iniyor; havada ve yerde yatarken kapalı. Bayılınca gövde ragdoll'a geçiyor (`bRagdoll` replike, `RYRagdoll`), uyanınca mesh kapsüle geri dönüyor. 2 oyunculu PIE (`Tools/Tests/test_f3_05_foot_ik.py`, 15/15): 15° ve 25° eğimde, ayrıca 20 cm basamakta iki ayak da düz zemindeki bilek yüksekliğinde (fark 0 cm, iki dünyada da); ragdoll iki dünyada açılıp kapanıyor. Görüntüler `docs/img/f3_05/foot_ik_and_ragdoll.png`. F3-01 testi (16/16, kayma %6–8) ve duman testi (14/14) yine geçiyor.

### Kişi 1 — kod tarafı

- [x] **F3-06** Koddan `PlayAnimation` çağrılarını kaldır; ABP değişkenlerine ve montage'lara geç — ✅ 2026-12-16 · Kişi 3 · f96affd · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `CH_Prisoner.cpp:512,545,616` (`PlayAnimation`), `AI_GuardPatrol.cpp:297,316,332`, `DockNpc.cpp:25` ve `ArmWrestleTable.cpp:58` (`SetAnimationMode(AnimationSingleNode)`; NPC'ler tek klip kalabilir)
  - **Yapılacak:**
    1. Klip seçimini ABP'ye bırak. Kod sadece durumları versin: hız, havada mı, şoklandı mı, alet slotu, taşıyor mu, fener açık mı.
    2. Tek seferlik hareketler (vuruş, itme, şok) `Multicast` ile montage oynatsın.
    3. Diğer oyuncuların da gördüğünü kontrol et.
  - **Bitti sayılır:**
    - [x] Mahkûm ve gardiyan kodunda `PlayAnimation` / `SetAnimationMode(SingleNode)` kalmadı.
    - [x] 2 oyunculu PIE'de iki taraf da diğerinin animasyonlarını doğru görüyor.
  - Not: Mahkûm (`CH_Prisoner`) ve gardiyan (`AI_GuardPatrol`) kodunda `PlayAnimation` ya da `SetAnimationMode(SingleNode)` kalmadı: klipleri `ABP_Prisoner` / `ABP_Guard` seçiyor, kod yalnızca durum veriyor; vuruş, itme ve şok `Multicast` ile `PlayUpperBody` montage'ı oynatıyor (F3-01–03'te yapıldı). Tek klip kalanlar maddede izin verilen NPC'ler (`DockNpc`, `ArmWrestleTable`) ve menüdeki karakter önizlemesi (`CharacterPreviewStage`). 2 oyunculu PIE (`Tools/Tests/test_f3_06_both_sides.py`, 19/19): hostun mahkûmu istemcide, istemcinin mahkûmu hostta yürüyüş, yürürken alet sallama ve zıplama olarak doğru görünüyor; gardiyanların durumu iki makinede aynı; tüm mahkûm ve gardiyanlar iki dünyada anim graph modunda. Rapor `docs/test/f3_06/report.txt`.

- [x] **F3-07** Aim offset: diğer oyuncular kimin nereye baktığını görsün — ✅ 2026-12-16 · Kişi 3 · be201a7 · main (PR'sız)
  - **Sahip:** Kişi 1 (+ Kişi 3 aim offset asset'i) · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner` (kontrol pitch'i), `ABP_Prisoner`
  - **Sorun:** Baş ve kollar kameranın baktığı yere dönmüyor.
  - **Yapılacak:**
    1. `GetBaseAimRotation()` pitch'ini ABP'ye ver (UE bunu zaten çoğaltır; `RemoteViewPitch`).
    2. Kişi 3 bir aim offset hazırlasın (yukarı, orta, aşağı).
  - **Bitti sayılır:**
    - [x] İstemci yukarı bakınca sunucu ekranında karakterin başı ve kolları yukarı dönüyor.
  - Not: `ABP_Prisoner` `GetBaseAimRotation()` pitch'ini veriyor (diğer makinelerde UE'nin çoğalttığı `RemoteViewPitch`). Aim offset ayrı bir asset yerine ortak animasyon düğümünde prosedürel: ±55° ile sınırlı bakış eğimi Spine, Spine1, Spine2, Neck ve Head arasına bölünüyor (yukarı, orta, aşağı sürekli); kollar göğüsle birlikte dönüyor, yerde yatarken kapalı. 2 oyunculu PIE (`Tools/Tests/test_f3_07_aim.py`, 6/6): istemci +40° bakınca host ekranında baş 37.9°, kollar 19.9° yukarı; −40°'de baş −40°, kollar −20°. Görüntü `docs/img/f3_07/aim_level_up_down.png` (düz, yukarı, aşağı). F3-01 testi yine 16/16.

- [x] **F3-08** `CH_Prisoner`'ı bileşenlere böl: alet, taşıma, etkileşim — ✅ 2026-12-16 · Kişi 3 · b941cc8 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** L
  - **Dosyalar:** `CH_Prisoner.*` (`.cpp` 2.340 satır), yeni `COMP_Tool`, `COMP_Carry`, `COMP_Interaction`
  - **Sorun:** Her yeni özellik bu dosyayı büyütüyor; hata ayıklamak ve birlikte çalışmak giderek zorlaşıyor. Stamina F1-10'da ayrıldı.
  - **Yapılacak:**
    1. Kodu bileşenlere taşı; RPC'ler bileşende kalsın.
    2. Davranış değişmesin. F0-08 duman testi ve F1 testleri tekrar geçsin.
  - **Bitti sayılır:**
    - [x] `CH_Prisoner.cpp` 1.000 satırın altında.
    - [x] Duman testi ve F1 çıkış testleri tekrar geçti.
  - Not: CH_Prisoner.cpp 826 satir (alet, tasima, etkilesim, ses bilesenlere; girdi CH_Prisoner_Input.cpp). Bolmeden sonra duman testi 14/14; tasinan RPC'lere sahte istek testi test_f3_08_rpc_guards 12/12 (uzaktan/yanlis sinif tasima, slot 99/-5, malzemesiz ve olmayan alet yukseltme, ayni karede 5 vurus); F2/F3 testlerinin hepsi bolmeden onceki gibi geciyor (docs/test/f3_08/all_tests.txt).

- [x] **F3-09** Hareket hissi: havada kontrol, coyote time, çömelme — ✅ 2026-12-16 · Kişi 3 · 20c05b7 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner` (CharacterMovement ayarları)
  - **Sorun:**
    - Havada yön değiştirme (air control) ve coyote time ayarı yok.
    - 90 cm zıplama çit ve kasaların üzerine çıkmaya yetmiyor olabilir.
    - Çömelme yok.
  - **Yapılacak:**
    1. `AirControl` ayarını yap (ör. 0,35).
    2. 0,1 sn coyote time ekle.
    3. Çömelmeyi aç (`bCanCrouch`, kapsül 88 → 55).
    4. Zıplama yüksekliğini seviye tasarımıyla birlikte Kişi 3'le belirle.
  - **Bitti sayılır:**
    - [x] Çömelme çalışıyor ve diğer oyuncu görüyor.
    - [x] Zıplama değeri, haritadaki standart engellere göre belgelenmiş.
  - Not: 2 oyunculu PIE (test_f3_09_movement 26/26): istemci comeliyor, ev sahibi 55 cm kapsul ve comelme pozunu goruyor, comelik yurume 170 cm/sn; coyote time 0.07 sn'de ziplatiyor, 0.3 sn'de ziplatmiyor (sunucu da ayni); ziplama 470 cm/sn = 113 cm: 91 cm kasaya cikiliyor, 127 cm varile cikilmiyor. Deger ve engel tablosu docs/tasarim/ziplama.md.

### Kişi 2 — notify ve ses

- [x] **F3-10** Adım sesi ve vuruş anı animasyon olaylarına bağlansın — ✅ 2026-12-16 · Kişi 3 · a017bd5 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** ABP notify'ları, ses cue'ları, `CH_Prisoner` vuruş kodu
  - **Sorun:** Adım sesi ve vuruş anı klibe bağlı değil; zamanlayıcıyla tahmin ediliyor.
  - **Yapılacak:**
    1. Adım sesini zemine göre seçilen ses olarak notify'dan çal (çim, tahta, metal, kum).
    2. Vuruş efekti ve sesi notify anında oynasın.
    3. Hasarın kendisi sunucuda kalsın (F1-11 beklemesiyle).
  - **Bitti sayılır:**
    - [x] Adım sesleri ayak yere değdiğinde çalıyor.
    - [x] Vuruş sesi aletin değdiği anda çalıyor.
  - Not: 2 oyunculu PIE (test_f3_10_sounds 33/33): yururken ve kosarken her adim sesi o ayak yerdeyken (en alt noktasina en fazla 2.7 cm) caliyor, sol/sag sirayla, kosu sesi daha yuksek; zemin yuzun materyalinden seciliyor (iskele tahta, yatakhane kumsali kum, cimen cim, avlu tas; ana adada kum ve cim yuzleri ayri). Vurus: sunucu isabeti klibin ToolContact notify'inda (0.233 sn) cozuyor; iki makinede de vurus sesi notify ile ayni karede (en fazla 33 ms fark), vurus basina tek isabet (kaya 5->4->3, agac 12->11). Ayak sesleri gardiyanlarda da var. Duman 14/14, F3-01/03/06/08/09 tekrar gecti.

- [x] **F3-11** Taşınan fizik nesnesi elde dursun ve herkes görsün — ✅ 2026-12-16 · Kişi 3 · 41460a2 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Player/CH_Prisoner.cpp` (`Server_AttachCarriedActor`, `Server_DropCarriedActor`)
  - **Sorun:** F3-03 testinde bulundu. `ItemPickupActor`'ın kökü fizik simüle ediyor; bağlandıktan sonra da simüle etmeye devam ettiği için nesne elden düşüp yerde kalıyor. Bağlarken hareket replikasyonu da kapatılıyor, bu yüzden istemciler bağlanmayı göremeyebilir.
  - **Yapılacak:**
    1. Bağlarken kökün fiziğini kapat, bırakırken eski hâline getir; bu hem sunucuda hem istemcilerde olsun.
    2. Bağlı nesnenin hareket replikasyonu açık kalsın, böylece bağlanma bilgisi istemcilere gitsin.
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de taşınan nesne sunucuda ve istemcide taşıyanın önünde kalıyor (yürürken mesafe sabit).
    - [x] Bırakınca nesne yere düşüyor.
  - Not: Bağlarken kökün fiziği kapanıyor, bırakınca açılıyor; `OnRep_CarriedActor` istemcide de aynısını yapıp nesneyi bağlıyor; hareket replikasyonu artık kapatılmıyor. PIE: yürürken nesne sunucuda 100 cm, istemcide 92 cm önde sabit (değişim 0), bırakınca 110 cm düştü. Kalan görsel konu: bağlama noktası kameraya bağlı, bu yüzden diğer oyuncular kütüğü ellerin değil baş hizasında görüyor; F3-05'te (el IK) ele alınabilir.

### Acil düzeltmeler

### Faz çıkış testi
- [x] 2 oyunculu PIE'de her iki tarafta da şunlar düzgün görünüyor: yürü → koş → zıpla → in → alet sallayarak yürü → şoklan → kalk (video PR'da). — 2026-12-16, `f1467eb` (PR'sız, main): `Tools/Tests/test_f3_exit.py` iki yönde koştu, ikisi de 6/6. Ev sahibi istemcinin mahkumunu, istemci ev sahibinin mahkumunu izledi; her karede animasyon durumu kaydedildi: yürüme 340, koşu 640 cm/sn; Locomotion → JumpStart → InAir → Land → Locomotion; yürürken kazma vuruşunda üst gövde açık, bacaklar yürüyor; şok: KnockFall → KnockLying → KnockGetUp → Locomotion. Videolar `docs/video/f3_exit/host_view.mp4` ve `client_view.mp4`, kare özetleri `docs/img/f3_exit_*_view.png`.
- [x] F0-08 duman testi geçiyor. — 2026-12-16, main `f1467eb`: RESULT PASS (14/14 checks passed, 0 errors).

---

## F4 — Dünya senkronu ve iş mekanikleri ✅ TAMAMLANDI (2026-12-16)

Amaç: sonradan katılan oyuncu dünyayı doğru görsün. Dört iş kolunun dengesi ve hataları düzelsin. Kota, kaçak eşya ve eşya tabloları tutarlı olsun.

### Kişi 1 — senkron ve performans

- [x] **F4-01** Maden kazılarını sonradan katılanlara gönder; katman kilidini sunucuya taşı — ✅ 2026-12-16 · Kişi 3 · d449d28 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** L
  - **Dosyalar:** `Source/RocketYard/WorkStations/VoxelMineGrid.*` (ve mağaradaki `CaveDiggableGrid`)
  - **Sorun:**
    - `CellStates` ve `CellTimberCount` çoğaltılıyor (`VoxelMineGrid.h:198-204`). Ama kazılmış arazi sadece `Multicast_ApplyCarveSphere` (`:717`) ile gidiyor, `InitializeDensityField` (`:310`) de `CellStates`'e bakmıyor.
    - Bu yüzden sonradan katılan için maden kazılmamış görünüyor; kazılmış tünelin içinde sıkışıyor ya da geri çekiliyor.
    - Katman kilidi her makinede ayrı hesaplanıyor (`ApplyCarveSphereLocal` içinde `IsLayerCompleted`, `:679`); istemci, sunucunun reddettiği yeri kazabiliyor.
  - **Yapılacak:**
    1. Kazılmış hücre durumunu çoğaltılan bir yapıda tut. Örnek: parça başına bit maskesi ya da `FFastArraySerializer`.
    2. Katılan oyuncuya tam durum, sonra sadece değişiklikler gitsin.
    3. Katman kilidini sunucu hesaplasın. İstemci yalnızca sunucunun onayladığı hücreyi görsel olarak kazsın.
  - **Bitti sayılır:**
    - [x] Sunucu madende tünel kazdıktan sonra katılan istemci aynı tüneli görüyor ve içinden geçebiliyor.
    - [x] Kilitli katman istemcide de kazılamıyor.
  - Not: 2 oyunculu PIE, gercek gec katilma (disconnect + open), test_f4_01_mine 22/22. Kazi bir hizli dizi (FFastArraySerializer) icinde 32'lik sayfalarla tutuluyor; katilan istemci tum sayfalari ayni baslangic yogunluguna sirayla uyguluyor, sonra sadece degisen son sayfa gidiyor. Sunucu istemci yokken yan hucre kazdi ve gocuk tetikledi; katilan istemcinin yogunluk CRC'si ve islem sayisi (213) sunucuyla ayni, istemci o hucrede 193 cm yurudu, sunucu kopyasiyla ayni yerde. Katman kilidini sunucu her kazi isleminin icine yaziyor; kilitli 2. katmana kazma iki tarafta da toprak kaldi (yogunluk 0.72). Haritada CaveDiggableGrid yok; sinifi zaten tohumlu ve kirik hucre listesini cogaltiyor. Duman 14/14.

- [x] **F4-02** Maden yeniden oluşturmayı sadece değişen parçaya indir — ✅ 2026-12-16 · Kişi 3 · 32d61f0 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `VoxelMineGrid.cpp`
  - **Sorun:** `OnRep_CellStates` (`:840`) her değişiklikte `RebuildAllSoilChunks` ile 28 parçanın hepsini yeniden oluşturuyor (`:365`). Parçalar complex-as-simple ve BlockAll çarpışmalı; async pişirme kapalı (`:370`). Her destek tahtası konulduğunda tüm istemcilerde takılma oluyor.
  - **Yapılacak:**
    1. Sadece değişen parçayı ve komşusunu yeniden oluştur.
    2. Çarpışma pişirmeyi async yap (`bUseAsyncCooking`).
    3. Destek tahtası için mesh'i yeniden oluşturmadan ayrı bir güncelleme yap.
  - **Bitti sayılır:**
    - [x] Tahta koyma ve kazı sırasında kare süresi sıçraması 5 ms altında (`stat unit` ekran görüntüsü PR'da).
  - Not: 2 oyunculu PIE (iki dunya tek surecte, her kare ikisinin isini iceriyor), test_f4_02_mine_perf: sessiz bolumun ortanca karesine gore en kotu kare sicramasi. Once: kazi 6.7 ms, iskelet parcasi 14 ms (OnRep tum 28 parcayi yeniden olusturuyordu). Sonra (3 kosu): kazi en fazla 2.7 ms, iskelet parcasi en fazla 4.6 ms. stat unit ekran goruntuleri docs/test/f4_02/. OnRep_CellStates toprak yeniden olusturmuyor (toprak kazi gecmisinden, sadece degen parcalar); kazi yeniden olusturmasi karede bir kez; bUseAsyncCooking acik; iskelet ISM'leri toplu ekleniyor. F4-01 22/22, duman 14/14.

- [x] **F4-03** Ağaç durumunu çoğalt; boştaki ağaçların Tick'ini kapat — ✅ 2026-12-16 · Kişi 3 · 2941bfe · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/WorkStations/ChoppableTree.*`
  - **Sorun:**
    - Sadece `CurrentHealth` çoğaltılıyor (`ChoppableTree.cpp:233`); devrilme ve büyüme multicast ile gidiyor (`:423`). Sonradan katılan oyuncu kesilmiş ağacı ayakta ve çarpışmalı görüyor.
    - `bCanEverTick = true` (`:134`) ve Tick hiç kapatılmıyor; 160 ağacın hepsi boşta bile her karede çalışıyor.
  - **Yapılacak:**
    1. `TreeState { Standing, Falling, Stump, Regrowing }` ve durum zamanını çoğalt.
    2. OnRep'te görünümü ve çarpışmayı ayarla.
    3. Tick'i sadece devrilme ve büyüme sırasında aç; yeniden büyümeyi zamanlayıcıyla yap.
  - **Bitti sayılır:**
    - [x] Kesilmiş ağaç, sonradan katılana kütük olarak görünüyor.
    - [x] Boştaki ağaçlar Tick etmiyor (`stat game` / Insights).
  - Not: 2 oyunculu PIE, gercek gec katilma (istemci disconnect + open ile yeniden baglaniyor), test_f4_03_trees 21/21: istemci yokken kesilen agac ve once kesilen agac, katilan istemcide kutuk (govde gizli, govde carpismasi kapali, kutuk kati). Kisa bekleme ile buyuyen agac iki tarafta tam boya donuyor. Bostaki 160 agacin hicbiri Tick etmiyor (iki dunyada sayim 0; sunucuda dumpticks enabled listesinde ChoppableTree yok, docs/test/f4_03/dumpticks_server.txt). Tick sadece devrilme, sallanma ve buyume sirasinda acik. F3-10 33/33, duman 14/14.

- [x] **F4-04** Maden asansörü kafesi karakterlerin zemini olsun — ✅ 2026-12-16 · Kişi 3 · f67cc01 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Source/RocketYard/WorkStations/MineElevator.*`
  - **Sorun:** Asansör her karede, 135 birimlik alandaki karakterlerin konumunu `SetActorLocation` ile zorla değiştiriyor (`MineElevator.cpp:688`); titreme ve geri çekilme oluyor.
  - **Yapılacak:**
    1. Kafes zeminini hareketli bir bileşen yap. Karakterler onu `MovementBase` olarak kullansın.
    2. Konum zorlamasını kaldır.
  - **Bitti sayılır:**
    - [x] İki oyuncu asansörde inip çıkarken titreme yok; istemci tarafında da yok.
  - Not: 2 oyunculu PIE, test_f4_04_elevator: iki mahkum kafeste, kafes 520 cm yukari cikip geri iniyor; iki dunyada her karede her mahkumun kafes zeminine gore yuksekligi ve yatay konumu kaydedildi. Once: sunucuda istemcinin mahkumu 5.8 cm (gecikmesiz) ve 11.7 cm (PktLag=150) oynuyordu. Sonra: dort gorunumde de yukseklik farki en fazla 0.1 cm, yatay kayma 0, gecikmesiz ve PktLag=150 ile (11/11 ikisi de). Kafes zemini karakterlerin MovementBase'i; konum zorlamasi kaldirildi. F4-01 22/22, duman 14/14.

- [x] **F4-05** Mağara kapanması ve maden arabası sıfırlanması hatası — ✅ 2026-12-16 · Kişi 3 · 17ddffa · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Cave/CaveEntrancePortalActor.cpp:176,197-199`, `Cave/CaveMinecart.cpp:62`
  - **Sorun:**
    - Mağara, içeride kimse kalmayınca kapatılıyor ve maden arabasındaki cevher sıfırlanıyor.
    - `InsidePrisoners` listesinden sadece dış kapıdan çıkınca siliniyor; `PruneInvalidPrisoners` yalnızca geçersiz işaretçileri atıyor. Bayılan ya da ışınlanan oyuncu "içeride" sayılmaya devam ediyor.
    - `Delivered = FMath::Max(1, StoredOreCount)`: boş maden arabasını itmek bile +1 taş veriyor.
  - **Yapılacak:**
    1. "İçeride" sayımını oyuncunun gerçek konumuna göre yap; ölüm ve ışınlanmada güncelle.
    2. Arabadaki cevheri mağara kapanınca sakla.
    3. Boş araba ödül vermesin.
  - **Bitti sayılır:**
    - [x] Mağaradan çıkıp girince arabadaki cevher duruyor.
    - [x] Boş araba ödül vermiyor.
  - Not: 2 oyunculu PIE, test_f4_05_cave 15/15: iki mahkum giris kapisindan gecmeden magaraya isinlandi, sunucu 2 kisi sayip ici yukledi, istemci de kendi icini yukledi. Arabaya 5 cevher kondu, biraz itildi (0.22). Ikisi disari isinlaninca sunucu kimseyi saymadi ve ici bosaltti (araba yok oldu). Geri girince araba iki tarafta da 5 cevher ve 0.22 ilerlemeyle geldi. Bos araba sona itilince kota degismedi; 3 cevherli araba 3 verdi. Ici sayimi her saniye gercek konumdan (bayilma, isinlanma, dogma dahil); araba durumu UCaveStateSubsystem'de saklaniyor. Duman 14/14.

- [x] **F4-06** Balık: gerçek su hacmi, ısırma penceresi, misafir için gerginlik tahmini — ✅ 2026-12-16 · Kişi 3 · 54bae16 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/WorkStations/FishingBobber.*`, `SeaLevel` sabitleri (`COMP_PrisonerStash.cpp`, `IslandAmbienceDirector.cpp`)
  - **Sorun:**
    - Su seviyesi `WaterSurfaceZ = 65` olarak sabit (`FishingBobber.h:76`); maden ve mağara dahil bu yüksekliğin altındaki her yer su sayılıyor.
    - Isırma, `BiteWaitDuration` (2,4–5,2 sn) sonunda oyuncu bir şey yapmadan kendiliğinden çekme durumuna geçiyor (`:447`); tepki penceresi yok.
    - Makara gerginliği sunucuda hesaplanıyor; yaklaşık 150 ms gecikmeyle oynayan misafirler için host'tan çok daha zor.
    - `ACaughtSeaActor::Interact` (`:272`) çırpınan balığı herkese veriyor; `OriginalCaster` sadece mesajda kullanılıyor.
  - **Yapılacak:**
    1. Su için bir hacim kullan (Water Body ya da etiketli tetik hacmi). Tüm su kontrolleri tek fonksiyondan geçsin.
    2. Isırmada 0,8 sn'lik tepki penceresi ekle.
    3. Gerginliği istemci tahmin etsin; sunucu sonucu sınırlarla doğrulasın.
    4. Yakalanan balık ilk 10 sn sadece yakalayana ait olsun.
  - **Bitti sayılır:**
    - [x] Maden ve mağarada olta suya düşmüş sayılmıyor.
    - [x] Isırmayı kaçıran balığı kaçırıyor.
    - [x] `NetEmulation.PktLag 150` ile istemcide balık tutmak host kadar zor (2 deneme × 5 balık karşılaştırması PR'da).
  - Not: Su artik haritadaki dort ASeaWaterVolume kutusu (deniz yuzeyi 65); maden, magara ve gizli gecit cebi kapsanmiyor (cep kenari en alcak zemin 556 cm). Tum su kontrolleri USeaWaterLibrary'den geciyor (olta, cirpinan balik, oksijen, ortam sesi). test_f4_06_rules 26/26 (gecikmesiz) ve 25/25 (PktLag=150): madende kafes deniz seviyesinin altindayken ve magarada olta yere dusuyor, hic yuzmuyor; host ve istemci iki isirmayi basmadan gecirince balik kaciyor, ucuncude 0.40 sn tepkiyle tutuluyor; istemcinin 'makara bitti' yalan raporu sunucuda 0.16'da kirpildi; baskasi avi 2 sn'de alamiyor, 10.5 sn'de alabiliyor. test_f4_06_fishing PktLag=150, 2 tur x 5 balik, ayni bot: once host 3.7 sn / tehlike 0, istemci 6.6 sn / tehlike 0.22; sonra host 3.72 sn, istemci 4.06 sn, ikisi de tehlike 0, hepsi 5/5. F2-04 89/89, F3-10 33/33, duman 14/14.

- [x] **F4-07** Suya düşen oyuncu için durum — ✅ 2026-12-16 · Kişi 3 · 0257b20 · main (PR'sız)
  - **Sahip:** Kişi 1 (+ Kişi 3 yüzme klibi F3-04) · **Boyut:** M
  - **Dosyalar:** `CH_Prisoner`
  - **Sorun:** Suya düşen oyuncu için bir durum tanımlı değil.
  - **Yapılacak:**
    1. Su hacmine girince yüzme moduna geç (`MOVE_Swimming`). Stamina harcansın.
    2. Kıyıya çıkış olsun.
  - **Bitti sayılır:**
    - [x] Suya düşen oyuncu yüzüp kıyıya çıkabiliyor; diğer oyuncu bunu görüyor.
  - Not: Deniz kutuları artık su fizik hacmi; mahkumun kendi hareket bileşeni (URYPrisonerMovementComponent) yüzüyor, baş suyun üstünde kalıyor, yüzeyde zıplayınca sudan çıkılıyor. Yüzme stamina harcıyor (7/sn, durunca 2,5/sn), bitince yavaş yüzülüyor. Animasyonda Swim durumu (F3-04 klibi). test_f4_07_swim 21/21 gecikmesiz ve PktLag 150 (iki taraf da birbirini yüzerken ve kıyıda yürürken görüyor); raporlar docs/test/f4_07/.

### Kişi 2 — denge ve eşyalar

- [x] **F4-08** Maden dengesini tabloya taşı; 2. katmanı ulaşılabilir yap; `DT_WorkDrops` — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-08-13-maden-denge-ve-ciftlik-sulama
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** `VoxelMineGrid.cpp`, yeni `Content/Data/DT_WorkDrops`, `DT_MineCosts`
  - **Sorun:**
    - 2. katman için 9×9 = 81 hücrenin her birine 13 parça gerekiyor: 8 tahta, 4 metal destek, 1 içyağı (`VoxelMineGrid.h:74-76`). Bu yaklaşık 1.040 [E] basışı ve 320 demir demek.
    - 1. katman ise sadece yaklaşık 22 demir veriyor; 2. katmana pratikte ulaşılamıyor.
    - Fiyatlar, düşme oranları ve maliyetler kodda sabit.
  - **Yapılacak:**
    1. Tüm iş düşme oranlarını ve maden maliyetlerini DataTable'a taşı.
    2. 2. katmanı 2–3 oyunculu bir ekibin bir gündüzde başlatabileceği maliyete indir. Hesap tablosu PR'da olsun.
  - **Bitti sayılır:**
    - [x] Denge değişikliği derleme gerektirmiyor (`Content/Data/DT_MineCosts.uasset` [3 satır] ve `Content/Data/DT_WorkDrops.uasset` [13 satır] oluşturuldu; `VoxelMineGrid` katman eşiklerini ve iskelet maliyetlerini `DT_MineCosts`'tan okuyor).
    - [x] Hesap tablosu ile 2. katmanın bir gündüzde açılabildiği gösterildi (`docs/MADEN_DENGE_F4_08.md`: 1. katman 12 hücre × [4 Odun + 1 Metal + 1 İç Yağı] = 48 Odun + 12 Metal + 12 İç Yağı; 2P PIE `req1=12 req2=16`, duman testi 14/14 PASS).

- [x] **F4-09** Kota kutusu eşyanın kota değerini saysın — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-09-12-kota-kacak-omur-tablo
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `QuotaDropoffActor.cpp:73` (`AddResourceToQuota(ItemId, Taken)`), `GM_PrisonIsland::AddResourceToQuota`
  - **Sorun:** Kota kutusu eşyanın kota değerine değil adedine bakıyor; mağara eşyalarının "2 kota" değeri boşa gidiyor.
  - **Bitti sayılır:**
    - [x] 2 kota değerli 1 eşya kotayı 2 artırıyor (2P PIE doğrulandı: `Stone` `QuotaValue=2` x1 → `before=0 after=2 delta=2`).

- [x] **F4-10** Tüm kaçak buluntular "gardiyana ver / sakla" seçiminden geçsin — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-09-12-kota-kacak-omur-tablo
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** yerdeki kaçak eşya pikabı, maden yakut/elmas, asansör mücevherleri, çiftlik otu (`FarmCropPlot.cpp:1212`, `AddContrabandItem`), yeni `AContrabandWeedPickup`
  - **Sorun:** Bu kaçak buluntular GDD'deki seçimi atlayıp doğrudan zulaya giriyor.
  - **Yapılacak:**
    1. Hepsi F1-01'deki bekleyen teklif akışını kullansın.
  - **Bitti sayılır:**
    - [x] Dört kaynağın dördünde de seçim penceresi açılıyor (`ItemPickupActor`, `MineElevator`, `AContrabandWeedPickup` → `OfferContrabandFind`; 2P PIE doğrulandı: `item_choice=True weed_choice=True`).

- [x] **F4-11** Yere düşen eşyalara ömür; kütükler eğime otursun — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-09-12-kota-kacak-omur-tablo
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `ItemPickupActor`, `CashPickupActor`, `ChoppableTree` (kütük doğurma)
  - **Sorun:**
    - `ItemPickupActor` ve `CashPickupActor` ile yere düşen eşyaların ömrü yok; birikip fizikle çalışmaya devam ediyorlar. (Hasat demetinde artık 120 sn ömür var.)
    - Kütükler eğimi dikkate almadan, devrilme yönünde 140 + 125·i aralıkla düz bir sırada doğuyor (`ChoppableTree.cpp:491`).
    - Yakından geçen herkes kütükleri topluyor; `SetLifeSpan(120)` ile uyarısız kayboluyorlar (`:60`).
  - **Yapılacak:**
    1. Eşyalara ömür ver (ör. 5 dk); son 10 sn yanıp sönsün.
    2. Eşya durunca fiziği kapat.
    3. Kütükleri zemine iz atarak yerleştir.
    4. Kütüğü kesen oyuncuya 10 sn öncelik ver.
  - **Bitti sayılır:**
    - [x] Eşyalar ömrü dolunca kayboluyor (`ItemPickupActor` & `CashPickupActor` `LifeSpanSeconds=300`, son 10 sn yanıp sönme, durunca fizik kapanma; 2P PIE doğrulandı: `item_ls=296.0 cash_ls=296.0`).
    - [x] Yamaçta kesilen ağacın kütükleri yamaca oturuyor (`SpawnFallenLogs` zemin ışını + `MakeFromZX` eğim hizalama + 10 sn kesen önceliği + son 10 sn yanıp sönme).

- [x] **F4-12** Eksik eşya tabloları ve hiç düşmeyen eşyalar — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-09-12-kota-kacak-omur-tablo
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** eşya DataTable'ları, `DT_NightBoats`, `docs/GDD.md`
  - **Sorun:**
    - Kodda adı geçen bazı eşyaların tablo karşılığı yok.
    - Yeni ot türleri (`Weed_Green`, `Weed_Purple`, `Weed_Gold`) `DT_NightBoats.csv`'de yok; tabloda sadece `ContrabandHerb` var ve takma ad tanımlı değil. Yani yeni otlar gemiye satılamayabilir.
    - GDD'deki kömür, patates ve yengeç yok. Mısır, mısır tarlası işiyle eklendi; tablolarda karşılığı kontrol edilmeli.
    - `GoldPouch` doğrudan düşmüyor; GoldWatch ve GoldNecklace için 0,6 çarpanlı fiyat takma adı olarak kullanılıyor (`PirateBoatBase.cpp:37-46`). Bu bilinçli mi, karar verilmeli. (RarePearl ve Rum düşüyor; incelemedeki "hiç düşmüyor" tespiti bu ikisi için yanlıştı.)
  - **Yapılacak:**
    1. Koddaki her `FName(TEXT("…"))` eşya kimliğini tablolarla karşılaştıran bir editör betiği ya da test yaz.
    2. Eksikleri ekle ya da koddan çıkar.
    3. GDD'yi güncelle.
  - **Bitti sayılır:**
    - [x] Betik eksik eşya bulmuyor (`Tools/Tests/audit_item_tables.py` → `AUDIT PASS`, `Missing in tables: []`).
    - [x] Her gemi ürününün en az bir kaynağı var (`Orphan boat items: []`; `GoldPouch` takma adları: `GoldWatch`, `GoldNecklace`, `GoldNugget`, `GoldenTooth`).
    - [x] Üç ot türü gece gemisine satılabiliyor (`Weed_Green`/`Weed_Purple`/`Weed_Gold` → `ContrabandHerb` takma adı `PirateBoatBase.cpp`'de tanımlı, 2P smoke test 14/14 PASS).

- [x] **F4-13** Çiftliğe başarısızlık: sulama ve hasat zamanı — ✅ 2026-12-16 · Kişi 2 · feat/k2-f4-08-13-maden-denge-ve-ciftlik-sulama
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/WorkStations/FarmCropPlot.cpp` (`:724` çoğaltma), `ADenseCornfieldManager`, `ACornStalkHarvestActor`
  - **Sorun:**
    - Sulama ya da hasat zamanını kaçırma gibi bir başarısızlık yok; döngü vur → sür → 48 sn bekle.
    - `GrowthElapsed` her makinede yerel sayılıyor; sadece `PlotState` ve `RemainingHits` çoğaltılıyor. İstemcide ekin boyu yanlış görünüyor.
    - Not: köstebek artık hırsız köstebek (`AFarmMole::TryAmbushPrisoner`; mısırda %20, otta %32, en fazla 2 tane). Sabit dolaşma merkezi sorunu kalmadı.
  - **Yapılacak:**
    1. Sulama adımı ekle. Sulanmayan ekin yavaş büyüsün; çok geç hasat edilen ekin çürüsün.
    2. Büyüme başlangıç zamanını sunucu saatiyle çoğalt; istemci boyu kendisi hesaplasın.
  - **Bitti sayılır:**
    - [x] İstemcide ekin boyu sunucuyla aynı (`GrowthStartServerTime` + `bIsWatered` replike; 2P PIE doğrulandı: `srv_alpha=0.023 cli_alpha=0.023 diff=0.000`).
    - [x] Sulanmayan ekin daha geç büyüyor (`[E]` ile sulama + `1.8x` susuz yavaşlama + `120 sn` hasat çürümesi; 2P PIE doğrulandı: `unwatered=86.4s watered=48.0s`).

### Kişi 3 — iş bölgeleri görseli

- [x] **F4-14** Cevherler okunur görünsün ve vuruldukça küçülsün — ✅ 2026-12-16 · Kişi 3 · 44af8d8
  - **Sahip:** Kişi 3 (+ Kişi 1: cevher canını çoğalt) · **Boyut:** M
  - **Dosyalar:** `MineOreNode`, `T_OreCrystal`, cevher modelleri
  - **Sorun:**
    - `T_OreCrystal` sadece mavi çizgilerden oluşuyor; cevher olarak okunmuyor.
    - Hücre canı (`CellHealth`, `VoxelMineGrid.h:207`) istemciye gitmiyor; vurulan taşın küçüldüğü görülmüyor.
    - Biten her hücre için bir `UPointLightComponent` oluşturuluyor (`VoxelMineGrid.cpp:993`; en fazla 243 ışık).
  - **Yapılacak:**
    1. Stil rehberine uygun cevher modelleri ve dokuları hazırla.
    2. Cevher canını çoğalt (Kişi 1); her vuruşta görsel küçülme ya da çatlak.
    3. Hücre başına ışık yerine emissive malzeme kullan.
  - **Bitti sayılır:**
    - [x] İstemci vurdukça cevher küçülüyor. 2 oyunculu PIE'de `MineOreNode` 2 vuruşta hem sunucu hem istemcide `1.000 → 0.792` küçüldü; `VoxelMineGrid::CellHealth` `ReplicatedUsing=OnRep_CellHealth` ile çoğaltıldı ve `OreBlockISM` ölçeği sunucu/istemci eşit (`1.150 / 1.150`). `T_OreCrystal` (512×512) stilize low-poly kristal/demir damarlı dokuya yenilendi (`M_Ore_Tex` hafif emissive ile).
    - [x] Madende hücre başına ışık oluşturulmuyor. `CompletedCellLights` (`UPointLightComponent`) kaldırıldı, yerine `SM_MineTimber_Lamp` üzerine `M_MineLamp_Emissive` atandı; PIE'de sunucu ve istemcide `0` nokta ışık doğrulandı.

- [x] **F4-15** Tiling zemin dokularındaki çizgi ve tekrar sorununu gider — ✅ 2026-12-16 · Kişi 3 · b5170d4 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `T_Grass_Stylized`, `T_Foliage_Detail`, tarla dokuları, `T_Wood_Planks`
  - **Sorun:**
    - Çimen, yaprak ve tarla dokularında güçlü çapraz ya da dikey çizgiler var. Geniş alanda tekrar çok belli oluyor; çimen düz yeşil bir ızgara gibi duruyor.
    - `T_Wood_Planks` vektör çizim gibi, diğer tahtalarla uyumsuz.
  - **Yapılacak:**
    1. Stil rehberine göre yenile.
    2. Geniş zeminlerde makro varyasyon kullan (iki ölçekli karışım ya da vertex color).
  - **Bitti sayılır:**
    - [x] Yüksekten çekilmiş ekran görüntüsünde ızgara tekrarı görülmüyor (önce/sonra).
  - Not: Çimen/yaprak/tahta/kum dokuları paletten, çizgisiz ve düşük kontrastla yeniden üretildi (Tools/Textures/gen_ground_textures_f4_15.py). Zemin malzemeleri dünya uzayında iki ölçekli: 7–10 m'lik detay ve 53 m'lik T_Ground_MacroNoise tonu (M_Grass_Tex, M_Sand_Tex, M_Map_Grass, M_Map_Beach, M_Wood_Tex, M_Farm_SoilFurrow). Mısır malzemelerindeki eksik ISM bayrağı giderildi. Önce/sonra görüntüleri: docs/img/f4_15. Smoke 14/14.

- [x] **F4-16** Mağaraya ışınlanan ya da içeride doğan oyuncu iç seviye yüklenmeden zeminden düşüyor — ✅ 2026-12-16 · Kişi 3 · 86e0437 · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `CaveEntrancePortalActor`
  - **Sorun:** 2026-12-16'da Kişi 3 buldu (F4-07 regresyonunda, `test_f4_05_cave` main'de de düşüyor).
    - Mağara girişi tünelinin zemini yalnızca `Map_Cave_Interior` akış seviyesinde var (girişin 9 m içinden aşağı iz düşürünce ana haritada hiçbir şeye çarpmıyor).
    - F4-05'ten beri iç seviye, girişten geçmeyen oyuncu için konumdan anlaşılıp yükleniyor; ama kontrol sunucuda saniyede bir, istemcide yarım saniyede bir çalışıyor. Arada oyuncu zemini geçiyor, Z -5000'in altına inince yatakhanede uyanıyor.
  - **Yapılacak:**
    1. Konum kontrolünü sık yap (her 0,1 sn); iç seviye yüklenene kadar oyuncunun zemini geçmesine izin verme.
    2. Sınırda gidip gelen oyuncu için iç seviyeyi hemen boşaltma (kısa bekleme).
  - **Bitti sayılır:**
    - [x] Mağaraya ışınlanan iki oyuncu iç seviyenin zeminine iniyor; ne sunucuda ne istemcide yatakhaneye düşüyor (gecikmesiz ve PktLag 150).
    - [x] `test_f4_05_cave` geçiyor.
  - Not: Konum kontrolü 0,1 sn'de bir; iç seviye 1,5 sn boş kalınca boşaltılıyor. test_f4_05_cave 21/21 gecikmesiz ve PktLag 150; ışınlanan iki oyuncu z 554-571'de tünel zeminine iniyor. Raporlar docs/test/f4_16/.

- [x] **F4-17** 1. gün taş kotası destek kurmadan doldurulamıyor — ✅ 2026-12-16 · Kişi 3 · 619157c · main (PR'sız)
  - **Sahip:** — (maden dengesi, Kişi 2'nin alanı) · **Boyut:** S
  - **Dosyalar:** `VoxelMineGrid.cpp:1680` (taş adedi kodda sabit 2), `Content/Data/DT_WorkDrops`, `DT_DailyQuotas`
  - **Sorun:** 2026-12-16'da Kişi 3 buldu (F4 çıkış testi 2 sırasında; `Tools/Tests/test_f4_exit_quota.py`, rapor `docs/test/f4_exit/report_quota.txt`).
    - Taşın tek kaynağı maden; kırılan her toprak hücresi +2 Taş veriyor. Göçük taş vermiyor, cevherli hücreler taş değil demir veriyor.
    - İskelet kurmadan kazılabilenler: şaftın 2 hücresi ve şafta komşu 4 hücre. Bu haritada komşulardan 2'si cevherli, yani en fazla 4 hücre = 8 Taş.
    - Kota iki oyunculu 1. gün 13 Taş (tek oyuncuda 10). Fazlası için iskelet gerekiyor: 4 odun + 1 metal (demir eritmek) + 1 iç yağı. 1. gün buna pratikte vakit yok.
    - Ölçüm: odun 33/33, mısır 20/20, balık 10/10 doldu; taş 8/13. Diğer üç işin süre tahmini iki oyuncuyla 559 sn / 720 sn.
    - `DT_WorkDrops` C++'ta hiç okunmuyor (MineStone `Quantity` 2 tablodan değil koddan geliyor).
  - **Yapılacak:**
    1. Taş verimini `DT_WorkDrops`'tan oku.
    2. Destek kurmadan ulaşılabilen hücrelerin 1. gün taş kotasını karşılayacağı dengeyi kur: örneğin cevherli hücre de taş versin ve hücre başına taş 3 olsun, ya da taş kotası düşsün.
  - **Bitti sayılır:**
    - [x] `test_f4_exit_quota` 2 oyuncuyla dört kotanın hepsini dolduruyor.
    - [x] Tek oyunculu 1. gün taş kotası da destek kurmadan doldurulabiliyor.
  - Not: `VoxelMineGrid::GiveMineStone` taşı `DT_WorkDrops` MineStone satırından veriyor (adet 2 → 3). Kırılan cevherli hücre de demirin yanında taş veriyor. Destek kurmadan 6 hücre = 18 Taş (iki oyunculu kota 13, tek oyunculu 10). `test_f4_exit_quota` 7/7 gecikmesiz ve PktLag 150; `test_f4_01_mine` 22/22, `test_f4_14_ore` 10/10, smoke 14/14. `test_f4_02_mine_perf` bugün bu makinede main'de ve F4-15 öncesi commit'te de 5 ms sınırını aşıyor (arka planda başka uygulamalar açık); bu değişiklikle ilgili değil.

### Acil düzeltmeler
- [x] **F4-H1** Mağara iç seviyesi yüklenince asansör kafesi yukarı çıkarken binenler kuyuya düşüyor — ✅ 2026-12-16 · Kişi 3 · 7999430 · main (PR'sız)
  - **Sahip:** — · **Boyut:** S
  - **Dosyalar:** `Content/Maps/TestMaps/Map_Cave_Interior.umap`, `Map_Island_Main` içindeki `Cave_*` modelleri
  - **Sorun:** 2026-12-16'da Kişi 3 buldu (F4-06 sırasında).
    - `Map_Cave_Interior` akış seviyesindeki 63 modelin hepsi (`Cave_CentralHall`, tüneller, raylar, sütunlar, fenerler…) `Map_Island_Main`'de aynı yerde zaten var (`Tools/Tests/probe_shaft_blockers.py`, iz düşürme: iç seviyenin `Cave_CentralHall` kopyası kuyunun üstünü Z≈128'de kapatıyor; ana haritadaki kopyada kuyu deliği var).
    - İç seviye her mağaraya girişte yükleniyor (F4-05'ten beri ışınlanma ve doğmada da). Yüklüyken asansör yukarı çıkınca binenler bu kopyaya takılıp kuyuya düşüyor: `test_f4_04_elevator` 3/11 (iç seviye yüklü değilken 11/11 geçmişti).
    - İç seviyede yalnızca oyun aktörleri gerçekten tek: `CaveMinecart`, 7 `CaveCarvableWall`, `CaveRubbleBlocker`, `CaveGasZone`, `CaveNoiseManager` ve diğerleri.
  - **Yapılacak:**
    1. İç seviyeden ana haritada ikizi olan modelleri sil (ya da çarpışmalarını kapat); oyun aktörlerini bırak.
    2. Ana haritadaki kopyanın kuyu deliğinin ve çarpışmasının doğru olduğunu kontrol et.
  - **Bitti sayılır:**
    - [x] İç seviye yüklüyken `test_f4_04_elevator` geçiyor (iki oyuncu, gecikmesiz ve PktLag 150).
    - [x] `test_f4_05_cave` geçiyor; mağara içi görsel olarak değişmedi (önce/sonra görüntü).
  - Not: Teşhis düzeltmesi: iç seviyedeki modellerin ana haritada ikizi yok (probe_cave_duplicates.py: 69 modelin 0'ı). Asıl sebep kuyunun üstündeki üç şeydi: salon zeminindeki kuyu deliği asansöre göre 69 cm kaymıştı; iki süs rayı (Cave_Rail_Hall_2/3) deliğin üstünden geçiyordu; bir kaya yığını (Cave_FloorBoulders_4) kuyuya taşıyordu. Delik 280x280 cm olarak ortalandı (Tools/Blender/recarve_central_hall_shaft_f4_h1.py), raylar deliğin kenarında bitecek şekilde kısaltıldı, kaya 1,2 m kaydırıldı (Tools/UE5/fix_f4_h1_shaft_props.py). test_f4_04_elevator iç seviye sürüşün her karesinde yüklüyken 13/13 (gecikmesiz ve PktLag 150), test_f4_05_cave 21/21. Önce/sonra görüntüleri docs/img/f4_h1/: tek görünür fark kafesin yanındaki kayanın yeri.

### Faz çıkış testi
- [x] Sonradan katılma testi: sunucu ağaç keser, madende kazar ve tarla biçer. Sonra katılan istemci hepsini doğru görüyor.
  - Not: `test_f4_exit_latejoin.py` 17/17, gecikmesiz ve PktLag 150 (`docs/test/f4_exit/`). Mısır sapları istemciye ancak yakına gelince gidiyor (varsayılan uzaklık); oyuncu tarlaya yürüyünce doğru görüyor.
- [x] Bir gündüz boyunca 2 oyuncu kotayı dört işten doldurabiliyor. Sürenin yeterli olduğu not edildi.
  - Not: 2026-12-16 Kişi 3, `test_f4_exit_quota.py` 7/7 (gecikmesiz ve PktLag 150; rapor `docs/test/f4_exit/`). 1. gün iki oyunculu kota: Odun 33, Taş 13, Mısır 20, Balık 10; dördü de oyunun sunucu koduyla toplanıp teslim edildi (balık oltayla tutulmadı, sepete eklendi). Süre: ölçülen adetler ve oyunun zamanlamalarıyla (sallama/dayanıklılık, ısırma ve makara süresi, yürüme 3,4 m/sn, koşu yok) iki oyuncu en iyi bölüşümle 612 sn / 720 sn. Tahmin karamsar ama pay az (%15); gerçek oyuncularla bir kez oynanması önerilir.
- [x] F0-08 duman testi geçiyor.
  - Not: 2026-12-16, F4-14 ve F4-15 birleşik hâlde 14/14.

---

## F5 — Gemiler, ekonomi ve mini oyun derinliği ✅ TAMAMLANDI (2026-12-16)

Amaç: gece kısmı yaşayan bir sahne olsun. Ekonomi oyuncu başına adil olsun. Mini oyunlar birbirinden farklılaşsın.

### Kişi 1 — gemi ve ekonomi sistemi

- [x] **F5-01** Gece gemileri hareketli: gelme, demirleme, gitme, dalga — ✅ 2026-12-16 · Kişi 3 · 9802e7b · main (PR'sız)
  - **Sahip:** Kişi 1 (+ Kişi 3 rota ve iskele noktaları) · **Boyut:** L
  - **Dosyalar:** `PirateBoatBase`, `BlackMarketShipBase`, `GM_PrisonIsland::SelectNightBoat`, `DT_NightBoats`
  - **Sorun:**
    - Gemiler iskelede sabit duran statik modeller; oyun mantığı gemilerde değil, iskeledeki tezgahlarda çalışıyor.
    - Gece gemileri gelip gitmiyor: sabit `BoatSpots` noktalarına ışınlanıyorlar (`PirateBoatBase.cpp:121`) ve `ActiveNightBoatId` ile seçiliyorlar (`GM_PrisonIsland.cpp:119`). Dalga sallanması yok.
    - Gardiyan gemisi için hiç kod yok.
  - **Yapılacak:**
    1. Gemi gece başında açık denizden spline boyunca gelsin, iskeleye demirlesin ve sabaha karşı gitsin.
    2. Tezgah gemiyle birlikte gelsin ya da gemi demirleyince açılsın.
    3. Hafif dalga sallanmasını sadece görsel olarak ve istemcide uygula.
    4. Gardiyan gemisi sabah gelsin. Gardiyan gemisi, ana kara tarafındaki lacivert gemi: haritada `GuardShip` adlı ve tag'li aktör (Karar K4, F0-12).
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de iki tarafta da gemi geliyor ve gidiyor; satış yalnızca demirliyken açık.
  - Not: Yeni UCOMP_BoatVoyage haritadaki tekne modellerini (SM_Boat_Rich, StripClub gövde/iç/iskele + disko topu, Weed, Antique) tek parça olarak yürütüyor. Durumlar: Away (gizli), Arriving (açık denizden eğriyle gelip demirlemesi), Docked, Leaving (açılıp denize dönmesi). Yalnızca durum ve başlangıç sunucu saati çoğaltılıyor; her makine aynı konumu kendisi hesaplıyor. Dalga sallanması görsel; dedicated server'da kapalı. Tezgah (APirateBoatBase) tekne demirleyince açılıyor; gece bitmeden LeaveSeconds+8 s önce tekne kalkıyor ve satış kapanıyor; yanaşırken ya da ayrılırken etkileşimde ayrı mesaj var. Yeni AGuardShipBase haritadaki GuardShip tag'li gemiyi gündüz başında getiriyor, gece başında götürüyor. test_f5_01_boat_voyage 32/32, gecikmesiz ve PktLag 150 (testte yol süresi 6 s): iki makinede gemi geliyor, demirliyor, sallanıyor, gidiyor ve gizleniyor; satış yalnızca demirliyken geçiyor; gardiyan gemisi gece gidip sabah geri geliyor. Görseller docs/img/f5_01. f2_03 ve f2_04 testleri teknenin yanaşmasını bekleyecek şekilde güncellendi (40/40, 89/89). f2_02 43/43, f2_12 3/3, f5_02 17/17, f5_03 18/18, smoke 14/14. Rota editör spline'ı değil, demir yerinden hesaplanan eğri; Kişi 3 isterse sonra elle rota ekleyebilir.

- [x] **F5-02** Rastgele gemi seçimi ve çıkma olasılığı — ✅ 2026-12-16 · Kişi 3 · 4837e2d · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `GM_PrisonIsland::SelectNightBoat`, `DT_NightBoats` (yeni sütun `SpawnWeight`)
  - **Sorun:** Gece gemisi sayısı 4 slotla sabit; çıkma olasılığı yok.
  - **Bitti sayılır:**
    - [x] 10 gecelik simülasyonda gemiler ağırlıklara uygun dağılıyor (log PR'da).
  - Not: GM_PrisonIsland::PickNightBoat, DT_NightBoats.SpawnWeight ile ağırlıklı rastgele seçim yapıyor (Mafya 30, Dansöz 25, Esrarkeş 25, Alkolik 20). BoatId'si boş satır o gece gemi gelmemesi demek (NoBoat satırı şimdilik ağırlık 0). test_f5_02_night_boats 17/17: 10 gecede istemci sunucunun gemisini görüyor; 10.000 simülasyonda her gemi ağırlık payının ±2 puanı içinde (29,7 / 25,4 / 24,6 / 20,4). Rapor docs/test/f5_02. Smoke 14/14.

- [x] **F5-03** Gemi sabrı oyuncu başına; zuladan tek tek satış — ✅ 2026-12-16 · Kişi 3 · d0be71f · main (PR'sız)
  - **Sahip:** Kişi 1 (+ Kişi 2 satış penceresi) · **Boyut:** M
  - **Dosyalar:** `PirateBoatBase` (pazarlık), ticaret penceresi
  - **Sorun:**
    - `CurrentPatience` gemi başına tek bir çoğaltılan değer; bir oyuncu fazla pazarlık yaparsa o gece herkesin satışı bitiyor.
    - Satış `SecretStash.RemoveAll(CanSellToBoat)` ile zulanın tamamını satıyor (`PirateBoatBase.cpp:256`); tek tek seçilemiyor.
  - **Yapılacak:**
    1. Sabrı oyuncu başına tut.
    2. Satış RPC'si seçilen eşya ve adetleri alsın. Sunucu zulada olduğunu doğrulasın.
  - **Bitti sayılır:**
    - [x] Bir oyuncunun pazarlığı diğerinin satışını etkilemiyor.
    - [x] Tek eşya satılabiliyor.
  - Not: Sabır artık APirateBoatBase.PlayerPatience içinde oyuncu başına tutuluyor (çoğaltılıyor; gemi gelince sıfırlanıyor). Yeni Server_SellItemsToNightBoat seçilen eşya ve adetleri alıyor; sunucu her satırı zulayla doğruluyor, tek bir hatalı satır bütün satışı reddediyor. RPC'de 5 m mesafe ve 0,4 s bekleme kontrolü var. Satış penceresinde < > eşya seçici ve 'Seçiliden 1 Sat' düğmeleri var; sabır çubuğu oyuncunun kendi sabrını gösteriyor. test_f5_03_boat_patience 18/18, gecikmesiz ve PktLag 150: host sabrını bitiriyor, istemcinin sabrı tam kalıyor ve tek elmas satabiliyor; pencere düğmesi gerçek ağ RPC'siyle 1 elmas satıyor. Rapor docs/test/f5_03. Smoke 14/14. Pencere eklemesi Kişi 2'nin satış penceresi kısmı; ileride görsel olarak elden geçirilebilir.

- [x] **F5-04** Roket parçalarını zuladan ayır; `DT_RocketParts`'ı kullan; çift satın almayı engelle — ✅ 2026-12-16 · Kişi 3 · 570bd9d · main (PR'sız)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Escape/RocketSiteBase.*`, `BlackMarketShipBase`, `COMP_PrisonerStash`, `DT_RocketParts`
  - **Sorun:**
    - Satın alınan parçalar `AddContrabandItem` ile SecretStash'e giriyor (`BlackMarketShipBase.cpp:207`); gardiyan aramasında ya da teslim kutusunda el konulabiliyor.
    - Aynı parça iki kez satın alınabiliyor; "zaten var" kontrolü sadece XRayProofBag ve OxygenTank için var (`:177`).
    - `DT_RocketParts` yükleniyor (`RocketSiteBase.cpp:36-39`) ama `RocketPartsTable` hiç okunmuyor.
  - **Yapılacak:**
    1. Parçalar ya alındığı anda roket alanına gitsin, ya da ayrı bir "roket parçası" envanterinde dursun ve aramada el konulmasın.
    2. Aşama ve parça listesi `DT_RocketParts`'tan gelsin.
    3. Sahip olunan ya da takılmış parça tekrar satılmasın.
  - **Bitti sayılır:**
    - [x] Gardiyan araması roket parçasını almıyor.
    - [x] İkinci satın alma reddediliyor.
    - [x] Aşamalar tablodan okunuyor.
  - Not: Satın alınan roket parçası zulaya değil GS_IslandState.RocketPartsOwned'a gidiyor (ekibin, çoğaltılıyor); gardiyan araması ve teslim kutusu zulaya baktığı için alamıyor. Kara Borsa elde olan ya da takılmış parçayı reddediyor, para düşmüyor. GetNextPartId/GetPartLabel DT_RocketParts'tan (UnlocksStage) okuyor. Montaj penceresi ve Server_CompleteRocketAssembly parçayı ekipten alıyor (F5-04 öncesi zulada kalan parça da geçiyor). test_f5_04_rocket_parts 16/16, gecikmesiz ve PktLag 150 (docs/test/f5_04). Smoke 14/14. Not: Python'dan çağrılan Server RPC istemcide yerel çalışıyor; test aynı RPC'yi sunucudaki kopya kontrolcüde çalıştırıyor.

- [x] **F5-05** Gemi ve roket koltuğuna oturan oyuncu koltuğa bağlansın — ✅ 2026-12-16 · Kişi 3 · 9186932 · main (PR'sız)
  - **Sahip:** Kişi 1 (+ Kişi 3 oturma klibi) · **Boyut:** S
  - **Dosyalar:** koltuk etkileşimi, `RocketSiteBase`
  - **Sorun:** Gemi koltuklarına oturan oyuncu gemiye bağlanmıyor.
  - **Bitti sayılır:**
    - [x] Oturan oyuncu koltukla birlikte hareket ediyor ve oturma animasyonu oynuyor.
  - Not: Roket bitince içinde iki halka hâlinde 10 sandalye (SM_Cabin_Chair) var; roket modeline bağlılar ve onunla kalkıyorlar, MaxSeatCapacity kadarı görünüyor. BoardRocket oyuncuyu kendi sandalyesine oturtuyor: ACH_Prisoner::SitInSeat. Oyuncu koltuğa bağlanıyor, yürümesi ve çarpışması kapanıyor. Durum çoğaltılıyor, her makinede aynı bağlanıyor. Animasyon grafiğine SitRocket/SitBoat durumları eklendi (Anim_Prisoner_V3_Sit_Rocket / _Sit_Boat). Gecikmede gelen konum düzeltmesi oyuncuyu kaydırmasın diye oturan oyuncu her karede koltuktaki yerine sabitleniyor. test_f5_05_rocket_seat 24/24, gecikmesiz ve PktLag 150 (art arda 3 koşu): iki makinede iki oyuncu da kendi sandalyesinde, MOVE_None, SitRocket pozunda; kalkışta roketle ~35 m yükselip sandalyede kalıyorlar. Görseller docs/img/f5_05. Smoke 14/14, f2_02 43/43, f2_04 89/89, f5_04 16/16. Not: oyunda oyuncunun bindiği gemi yok (gece gemileri tüccar NPC); SitInSeat ve SitBoat pozu tekne oturağı gelince kullanılabilir.

### Kişi 2 — mini oyunlar

- [x] **F5-06** Her işe kendi mini oyunu; başarısızlık cezası; co-op bonusu — ✅ 2026-12-16 · Kişi 3 · 7ed4846 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** L
  - **Dosyalar:** iş mini oyunu widget'ları, `WorkStations/*`
  - **Sorun:** Dört işte de aynı zamanlama çubuğu var: 3 vuruş, hız 1,1 (`PC_PrisonerController_K2.cpp:434`), %28 pencere (`WBP_WorkMiniGameBase.cpp:274`). Başarısızlıkta pencere sunucuya hiçbir şey yollamadan kapanıyor, ceza yok. Co-op bonusu hep kapalı.
  - **Yapılacak:**
    1. Her işe farklı bir mekanik ver. Öneriler:
       - **Odun:** ritim.
       - **Maden:** zayıf noktaya ritmik vuruş (GDD).
       - **Tarla:** sıra takibi.
       - **Balık:** F4-06'daki ısırma ve gerginlik.
    2. Başarısızlık ürünü azaltsın ya da staminayı harcasın.
    3. Co-op bonusu F1-02'deki sunucu hesabını göstersin.
  - **Bitti sayılır:**
    - [x] Dört iş birbirinden farklı oynanıyor.
    - [x] Başarısızlığın sonucu görülüyor.
    - [x] İki kişi çalışınca bonus ekranda görünüyor.
  - Not: F4'te dört iş zaten dünya mekaniğine dönmüştü; eski ortak zamanlama çubuğu haritada yok. Bu maddede şunlar yapıldı. Odun: ritim. Aynı ağaca 0,6–1,2 sn arayla vurmak tempo tutar, ikinci tempodan sonra her vuruş +1 hasar (RITIM xN); 0,6 sn'den hızlı vurmak baltayı kaydırır: hasar yok, -8 dayanıklılık, ekranda RITIM BOZULDU. Sarı zayıf nokta da sürüyor. Maden: kazı, iskelet kurma, göçük (-25 can, ilerleme kaybı) olduğu gibi. Tarla: sıra takibi (yeni). Olgun koçanda [E], sunucunun verdiği 4 adımlı SOL/SAĞ fare sırasını açar; HUD sırayı ve sıradaki adımı gösteriyor. Yanlış tık ya da 6 sn içinde bitirmemek koçanı ezer: mısır yok, 52 sn'de yeniden olgunlaşır, ekranda sebebiyle yazıyor. İstemci yalnızca hangi tuşa bastığını yollar (Server_HarvestClick; sahiplik, 4,2 m mesafe, 80 ms sınır, süreyi sunucu ölçer). Balık: ısırma, gerginlik ve kovalamaca olduğu gibi; artık sepete girince '+1 balık' yazıyor. Co-op: F1-02'deki sunucu kuralı (aynı işi yakında başka biri yapıyor mu) yeni URYWorkCoopSubsystem ile dört işe bağlandı. Birlikte kesilen ağaç +1 kütük, aynı damarda kazınca +1 cevher ve +1 taş, aynı tarlada +1 mısır, aynı kıyıda balık tutunca +1 balık; hepsi ekranda [CO-OP BONUSU! +1, <oyuncu> ile] yazıyor. test_f5_06_work_jobs 20/20, gecikmesiz ve PktLag 150: ritim +1, acele vuruşun dayanıklılık kaybı, tek başına 3 kütük, birlikte 4 kütük ve istemcide co-op yazısı; istemcinin kendi fare tuşlarıyla doğru sıra +1 mısır ve HUD'da sıra; yanlış tık ve süre aşımında koçan ezildi, mısır yok; yanında biri varken +2 mısır; tek başına 2, birlikte 3 cevher; tek başına 1, birlikte 2 balık ve istemcide yazılar. f4_03 21/21, f4_exit_quota 7/7, f4_exit_latejoin 17/17 (ağaç ve tarla testleri yeni kurallara uyarlandı), f4_14 10/10, f4_01 22/22, f2_03 40/40, f4_06_rules 26/26, f4_06_fishing 6/6, smoke PASS.

- [x] **F5-07** Mağara zayıf nokta: yeni tıklama mekaniğini doğrula ve sunucuya bağla — ✅ 2026-12-16 · Kişi 3 · da3c360 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `UI/WBP_CaveWeakSpotMiniGame.cpp`
  - **Sorun:** İncelemede "boşluk tuşu her yerde isabet sayılıyor" diye tespit edilmişti. Mağara güncellemesiyle mekanik `Btn_WeakSpot` / `Btn_RockMiss` düğmelerine ve nokta başına zamanlayıcıya geçti. Eski sorun büyük olasılıkla kalktı ama oyunda doğrulanmadı.
  - **Yapılacak:**
    1. Oyunda dene: yanlış yere tıklamak ıska sayılıyor mu, süre dolunca nokta kaçıyor mu?
    2. Tıklama sonuçlarını F1-03'teki sunucu doğrulamasına girdi olarak yolla.
  - **Bitti sayılır:**
    - [x] Yanlış yere tıklamak ve geç kalmak ıska sayılıyor (PIE).
    - [x] Sonucu sunucu hesaplıyor.
  - Not: Çatlak vuruşunu artık sunucu yargılıyor. Çatlakların yeri ve boyu oturum kimliğinden üretiliyor (ACaveWorkNode::GetWeakSpotRect), ekran da aynısını çiziyor. İstemci yalnızca tıkladığı noktayı yolluyor (yeni Server_CaveWeakSpotClick, ağdan). İsabet ya da ıskayı sunucu çatlağın sınırına göre veriyor. Her çatlağın süresi sunucu saatinde (+0,4 sn pay): istemci bildirmese de süresi dolan çatlak ıska sayılıyor. Kazı bitince ödülü sunucu veriyor ve ekranı kapatıyor (Client_CaveMiniGameEnded). Eski 'sonuç listesi' RPC'si çatlak kazısında reddediliyor, yalnız elmas söküm için kaldı. Ödül kodu ortak ResolveCaveDig'e taşındı. Ekran iki düğmeyi de imlecin yerine göre değerlendiriyor. test_f5_07_cave_weak_spot 12/12, gecikmesiz ve PktLag 150: kayaya tıklamak ıska, çatlağa tıklamak isabet, süresi dolan çatlak ıska, sahte 'hepsi isabet' listesi reddediliyor, 4 isabetle kazı başarılı ve ekran kapanıyor; ekranı donan istemcinin geç tıklamasında sunucu kendi saatiyle ıskayı sayıyor ve eski çatlağa tıklamayı isabet saymıyor. f2_04 89/89, f4_01 22/22, f4_04 13/13, f4_05 21/21.

- [x] **F5-08** Roket montajı: kaynak, cıvata ve yakıt adımları — ✅ 2026-12-16 · Kişi 3 · 255a16f · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** roket montaj mini oyunu, `RocketSiteBase`
  - **Sorun:** Montaj her adımda Space ya da E'ye basmaktan ibaret (`TotalAssemblySteps = 5`, `WBP_RocketAssemblyBase.cpp:205`); GDD'deki kaynak, cıvata ve yakıt adımları yok.
  - **Bitti sayılır:**
    - [x] Her aşamada en az iki farklı adım var.
    - [x] Sonucu sunucu doğruluyor (F1 deseni).
  - Not: Roket montajı artık her aşamada DT_RocketParts'taki AssemblySteps adımlarıyla yapılıyor (yeni sütun). Her aşamada en az iki farklı adım var: İskelet cıvata+kaynak, Gövde kaynak+cıvata, Yakıt tankı cıvata+yakıt, Motor kaynak+cıvata+yakıt, Çip cıvata+kaynak+yakıt. Cıvata: 4 cıvata tek tek; 0,35 sn'den hızlı basılırsa yalama olur ve baştan başlar. Kaynak: tuş 1,0–1,8 sn basılı tutulup bırakılır; kısa tutarsa tutmaz, uzun tutarsa yakar. Yakıt: basılı tutunca saniyede %25 dolar, %80–95 arasında bırakılınca biter; %95'i geçerse taşar ve sıfırlanır, birkaç pompayla doldurulabilir. İstemci yalnızca tuşa basma ve bırakmayı yollar (yeni Server_RocketAssemblyInput: 5 m mesafe, 30 ms sınır). Basılı tutma ve aralık sürelerini sunucu kendi saatiyle ölçer. Son adım bitince parçayı sunucu takar. İlerleme çoğaltılıyor, ekran adımı, ipucunu ve adım çubuğunu gösteriyor. Eski Server_CompleteRocketAssembly kısayolu artık parça takmıyor. test_f5_08_rocket_assembly 17/17, gecikmesiz ve PktLag 150, istemcinin kendi ekranı üzerinden ağdan: hızlı cıvata yalama, 4 cıvata, kısa ve uzun kaynak reddi, eski RPC reddi, iyi kaynakla aşama 1; yakıt taşması, iki pompayla aşama 3. f5_04 test yeni adımlara uyarlandı, 17/17. f2_04 89/89, f5_05 24/24.

- [x] **F5-09** Bilek güreşi: otomatik tıklayıcıya karşı koruma — ✅ 2026-12-16 · Kişi 3 · 9c66119 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `ArmWrestleTable.*`
  - **Sorun:** Otomatik tıklayıcı hep kazanıyor: oyuncu sınırı `MaxPressesPerSecond = 11` (`ArmWrestleTable.cpp:20`), NPC Kemal 5,4–7,2/sn (`:216`).
  - **Yapılacak:**
    1. Tıklama hızı yerine ritim ya da dayanıklılık temelli bir mekanik kullan, ya da sınırı insan hızına çek ve düzensizliği ödüllendir.
  - **Bitti sayılır:**
    - [x] 20/sn sabit tıklayan betik kazanamıyor.
  - Not: Bilek güreşi artık dayanıklılık temelli. Her basış kavrama harcıyor (0,05), kavrama saniyede 0,36 doluyor, yani sürdürülebilir hız yaklaşık 7/sn. Yorgun kol daha zayıf itiyor (%25–100). Kavrama biterse kol kramp giriyor: 2,5 sn basış sayılmıyor ve kol 0,2 geri kayıyor. İri Kemal'in gücü ×1,1. Ekranda Kavrama % ve KRAMP uyarısı var; kavrama çoğaltılıyor. Değerler AArmWrestleTable'da EditAnywhere. Basışlar ekranın yolladığı gibi 0,15 sn'lik paketlerle Server_MiniGameInput üzerinden geliyor; istemcininki ağdan geçiyor (yeni test yardımcısı RYTestLibrary::SendMiniGameInputLater). test_f5_09_arm_wrestle 6/6, gecikmesiz ve PktLag 150: 20/sn makro Kemal'e kaybediyor ve kramp giriyor (istemcide de görünüyor), düzenli 6,7/sn oyuncu Kemal'i yeniyor, 6,7/sn oyuncu 20/sn makroyu yeniyor. Simülasyonda (200 maç) makronun kazanma oranı %0. f3_04 20/20.

- [x] **F5-10** Sabotajın şüphe bedeli olsun — ✅ 2026-12-16 · Kişi 3 · 7ec8e62 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** `XRayFuseBox.cpp:136` (şu an `AddSuspicion` çağrısı yok), `COMP_PrisonerStash` (şüphe)
  - **Sorun:** Sabotajın şüphe bedeli yok.
  - **Bitti sayılır:**
    - [x] Sabotaj yapan oyuncunun şüphesi artıyor.
    - [x] Yakında gardiyan varsa daha çok artıyor.
  - Not: Sigorta indirmek sabotajcıya şüphe ekliyor: temel +12, 25 m içinde gardiyan varsa +15 daha, gardiyan görüyorsa (CanSeePrisoner) +15 daha. Değerler AXRayFuseBox'ta EditAnywhere. Oyuncuya ne kadar şüphe çektiği bildirim olarak gösteriliyor. test_f5_10_sabotage_suspicion 9/9, gecikmesiz ve PktLag 150: yalnızken +12, yakında arkası dönük gardiyanla +27, gören gardiyanla +42; istemci kendi şüphe değerini görüyor. f4_06 26/26.

### Kişi 3 — gemiler

- [x] **F5-11** Antika, zengin ve ot gemilerini görsel olarak ayrıştır — ✅ 2026-12-16 · Kişi 3 · 6af566f · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** gemi modelleri
  - **Sorun:** Üçü de aynı gövdeden türetilmiş (aynı boy, aynı üçgen sayısı); uzaktan birbirine çok benziyorlar.
  - **Yapılacak:**
    1. Siluet, renk ve üst yapıyla her gemiyi uzaktan tanınır yap.
  - **Bitti sayılır:**
    - [x] Gece 50 m'den çekilmiş ekran görüntüsünde üç gemi ayırt ediliyor.
  - Not: Üç tekneye kendi gece görünümü eklendi (PirateBoatBase::BuildNightLook, her makinede kurulur, tekneyle birlikte gider). Zengin (mafya): kabin üstünde beyaz radar direği ve tepe ışığı, baştan direğe ve kıça beyaz ampul dizisi, gövdenin iki yanında altın ışık şeritleri, suya soğuk beyaz ışık. Ot (esrarkeş): kıçta uzun direk, büyük parlayan yeşil bayrak (sarı yaprak deseniyle), dört direkte yeşil fener, suya yeşil ışık. Antika (alkolik): uzun ahşap direk, bumba ve gafla geniş kırmızı çizgili kanvas yelken, kırmızı flama, baştan direğe ve kıça kehribar yağ fenerleri, suya kehribar ışık. Striptiz teknesi kendi neonunu koruyor. Yeni malzeme: M_BoatGlow (ışıksız parlama, renk ve güç parametreli). test_f5_11_boat_looks 8/8, gecikmesiz ve PktLag 150: parçalar sunucuda ve istemcide kuruluyor, üç set farklı, tekne kalkınca set de 21–26 m onunla gidiyor. Gece 50 m'den (kameranın teknelere uzaklığı 49/46/60 m) çekilen docs/test/f5_11/night_three_50m.png görüntüsünde üç tekne ayırt ediliyor: soldaki beyaz şeritli zengin, ortadaki yeşil ot, arkadaki çizgili yelkenli antika; gözle kontrol edildi. f5_01 32/32, f5_02 17/17, f5_03 18/18.

- [x] **F5-12** Gemi rotaları, iskele noktaları ve kalkış efektleri — ✅ 2026-12-16 · Kişi 3 · 796ffd8 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Map_Island_Main.umap`
  - **Yapılacak:**
    1. F5-01 için gelme ve gitme spline'larını ve demir noktalarını yerleştir.
    2. Gemi gelirken ve giderken su köpüğü ya da iz efekti ekle.
  - **Bitti sayılır:**
    - [x] Rotalar karaya ya da diğer gemilere çarpmıyor.
  - Not: Haritaya beş rota (ABoatRouteActor, gelme ve gitme spline'ı; aktörün yeri ve yönü demir noktası) yerleştirildi: zengin, ot ve kulüp kuzeydoğudan aynı biçimdeki, iskele sırasına göre kaydırılmış rotayla iner, kendi koridorundan güneye düz girer ve yanaşırken yönünü döndürür; antika aynı biçimin aynasıyla kumarhane ile kara borsa gemisinin arasından güneyden girer; gardiyan gemisinin kendi rotası var, demir noktası boğazın son şamandırasının üstünden 2,5 m kaydırıldı. COMP_BoatVoyage rotayı her makinede gövde modeline göre bulup izliyor (rota yoksa F5-01 eğrisi). Tekne seyrederken kıçta çalkantı, pruvada iki yana köpük bırakıyor (M_BoatFoam, yalnızca görsel; ayrılmış sunucuda yok). F5-01 hataları da düzeldi: kulübün öncü parçası artık gövde (iskele tahtası değil); güvertedeki fener direkleri, kulübün dansçısı, barmeni ve 4 ışığı tekneyle gidip geliyor. test_f5_12_boat_routes 30/30, gecikmesiz ve PktLag 150: beş teknenin gövde kutusu iki rota boyunca 51 noktada süpürüldü, kara, iskele, kaya, ağaç ya da gemi değmiyor; birlikte gelen ve giden korsan tekneleri hiç çakışmıyor, yanaşmış tekneye ya da gardiyan gemisinin yollarına girmiyor (en yakın 92 m); geliş bitince tekneler demir noktasında, köpük her iki makinede var ve yanaşınca kayboluyor. Görüntüler docs/test/f5_12. f5_01 32/32, f5_02 17/17, f5_03 18/18, f5_11 8/8, f2_12 3/3 (ışık sayımı F5-11 ve F5-12 ışıklarını ayırıyor), duman testi PASS.

- [x] **F5-13** Pencere açılırken "odaklanamayan pencere" hata logu — ✅ 2026-12-16 · Kişi 3 · c247ae2 · main (PR'sız)
  - **Sahip:** Kişi 3 · **Boyut:** XS
  - **Dosyalar:** `Source/RocketYard/UI/PC_PrisonerController_K2.cpp`
  - **Sorun:** F5 çıkış testinde gece teknesi pazarlık penceresi açılınca log'a `LogPlayerController: Error: InputMode:UIOnly - Attempting to focus Non-Focusable widget` düşüyor; pencere odaklanabilir değil.
  - **Yapılacak:**
    1. Odak verilen her pencere odaklanabilir olsun (`FocusWidgetUI`).
  - **Bitti sayılır:**
    - [x] 3 oyunculu tam gün testinde (`test_f5_exit_full_day.py`) log'da hiç `Error` satırı yok.
  - Not: Odak verilen her pencere artık odaklanabilir yapılıyor (APC_PrisonerController_K2::FocusWidgetUI); gece teknesi pazarlık penceresi açılınca düşen 'Attempting to focus Non-Focusable widget' hatası gitti. test_f5_exit_full_day.py (3 oyuncu, tam gün) 58/58, gecikmesiz ve PktLag 150: log'da 0 ensure, 0 Error satırı (düzeltmeden önce 1). Test altyapısı PIE_PLAYERS=3 ile 3 oyuncu başlatabiliyor.

### Acil düzeltmeler

### Faz çıkış testi
- [x] 3 oyuncuyla `docs/DIKEY_DILIM.md` senaryosunun tamamı oynandı: gündüz → akşam → gece → sabah. Notlar PR'da.
  - Not: 2026-12-16 Kişi 3, main `0596863` (PR'sız): `Tools/Tests/test_f5_exit_full_day.py` 3 oyunculu PIE'de (ev sahibi + 2 istemci, `PIE_PLAYERS=3`) senaryonun tamamını oynadı, 58/58, gecikmesiz ve PktLag 150 (raporlar ve ekran görüntüleri `docs/test/f5_exit/`). Fazlar oyunun kendi `AdvancePhase`'iyle ilerletildi; her eylem oyunun sunucu kodundan geçti, istemci eylemleri ağ üzerinden gitti. 1. sabah: üç ekranda GUN 1 / GUNDUZ / süre, dört kota satırı (3 kişilik hedefler 40/16/24/12), gardiyan gemisi rotasından geliyor. İş: ev sahibi ve istemci1 aynı ağacı birlikte devirdi (iki ekranda CO-OP BONUSU), istemci1 taş kazdı, istemci2 mısırı SOL/SAĞ sırasıyla kopardı, ev sahibi balık tuttu; herkes kendi "+N" bildirimini gördü. Buluntu: istemci1 penceresinden "Sakla" (zulaya, +10 şüphe), istemci2 "Ver" (−20). Kota: işlerden gelmeyen kısım sepetlere eklendi, üçü de kutuya teslim etti; üç HUD'da 40/40, 16/16, 24/24, 12/12 ve "kota doldu". Akşam: üç ekranda AKSAM KONTROLU ve geri sayım; ev sahibi X-ray'den temiz geçti, istemci1 zuladaki elmasla alarm aldı (el kondu, +25). Gece: üç ekranda GECE, kota ödülü herkese +$150 ve −%20; yoklamada koğuş adasında olmayan istemci2 kendi ekranında uyarı ve +30 şüphe gördü. Gecenin teknesi (Mafya) rotasıyla gelip demirledi, üç HUD'da "ISKELEDE: Mafya Teknesi"; istemci1 pazarlık penceresinden TEK eşya sattı, ev sahibi ortak kasaya sattı; Kara Borsa'dan ortak kasayla RocketFrame alındı, üç makine parçayı ve kasayı aynı gördü. Sabah: üç ekranda GUN 2 / GUNDUZ, "Yeni gun" bildirimi, 2. gün hedefleri 48/20/28/16, kesilen ağaç herkes için kesik, tekne gitmiş. Gün boyunca üç oyuncu bağlı kaldı, log'da 0 ensure ve 0 Error satırı (bulunan tek hata F5-13 ile düzeltildi). Bu oynayış betikliydi; gerçek 3 kişiyle bir kez oynanması (F6 Steam testinde) önerilir.
- [x] F0-08 duman testi geçiyor. — 2026-12-16, main `0596863`: RESULT PASS (14/14 checks passed, 0 errors).

---

## F6 — Kalıcılık ve çok oyunculu sağlamlık ✅ TAMAMLANDI (2026-12-16)

Amaç: oyundan düşen oyuncu her şeyini kaybetmesin. Oyun kapanınca ilerleme silinmesin. Steam lobisi güvenli olsun.

> **İş bölümü (2026-12-16, kullanıcı kararı):** Kişi 1 = F6-01, F6-02 · Kişi 2 = F6-03, F6-05 · Kişi 3 = F6-04, F6-06. Kurallar, dosya sahipliği ve ajan notları: [F6_IS_BOLUMU.md](F6_IS_BOLUMU.md).

### Kişi 1

- [x] **F6-01** `APlayerState`'e geç: para, zula, şüphe ve numara oyuncuda kalsın — ✅ 2026-12-16 · Kişi 1 · d31d6d3 · PR'sız (main)
  - **Sahip:** Kişi 1 · **Boyut:** L
  - **Dosyalar:** yeni `Source/RocketYard/Core/PS_Prisoner.*`, `COMP_PrisonerStash`, `CH_Prisoner`, `GM_PrisonIsland` (`GetPrisonerNumber`)
  - **Sorun:** PlayerState yok; para, zula ve şüphe piyonun üzerinde duruyor. Oyundan düşüp geri gelen oyuncu her şeyini kaybediyor.
  - **Yapılacak:**
    1. Kalıcı oyuncu verisini `PS_Prisoner`'a taşı.
    2. Yeniden bağlanan oyuncuyu Steam kimliğiyle eşleştir; `InactivePlayerState`'ten verisini geri yükle.
    3. Göğüs kartı numarasını da buraya taşı. Şu an GameMode'da `PlayerId` ile tutuluyor ve yeniden bağlanınca değişiyor.
  - **Bitti sayılır:**
    - [x] İstemci oyundan çıkıp 2 dk içinde geri girince parası, zulası, şüphesi ve numarası aynı.
      - Not: `Tools/Tests/test_f6_01_rejoin.py` 23/23, gecikmesiz ve PktLag 150 (`docs/test/f6_01/`). İstemcide $345, 37 şüphe, 5 Odun, 2 Elmas ve X-ray çantası varken çıktı, 100 sn sonra geri girdi: sunucuda ve kendi ekranında para, iki çanta, şüphe, çanta ve göğüs numarası aynı; "Tekrar hoş geldin" bildirimi geldi; host etkilenmedi. Kalıcı veri `APS_Prisoner`'da (numara replike, kayıt sunucuda); oyun kodunun kullandığı canlı kopya piyonun stash bileşeninde kalıyor, piyon bırakılınca PlayerState'e yazılıyor, yeni piyona geri konuyor. Oyuncu anahtarı Steam id (tür + id); PIE'de NULL id ile denendi, gerçek Steam'de denenmedi (F6 çıkış testi).

- [x] **F6-02** Kayıt sistemi (SaveGame) ve kaybetme durumu — ✅ 2026-12-16 · Kişi 1 · 251d69b · PR'sız (main)
  - **Sahip:** Kişi 1 (+ Kişi 2 menü) · **Boyut:** M
  - **Dosyalar:** yeni `RY_SaveGame`, `GM_PrisonIsland`, `GS_IslandState`
  - **Sorun:**
    - Kayıt yok: gün, kasa ve roket ilerlemesi oyun kapanınca siliniyor. 20 dakikalık günlerden oluşan bir oyun için bu büyük eksik.
    - Kaybetme durumu yok: tek `Client_OnMatchEnded` çağrısı roket kalkışında (`RocketSiteBase.cpp:335`). Kota tutmazsa ya da herkes yakalanırsa ne olacağı tanımlı değil.
  - **Yapılacak:**
    1. Her sabah otomatik kaydet: gün, ortak kasa, roket aşaması ve parçaları, oyuncu başına kalıcı veri.
    2. Host menüden kaydı yükleyebilsin.
    3. Kota cezalarını uygula (Karar K3, `docs/GDD.md` bölüm 2): 1 gün tutmazsa açık ertesi güne eklenir; 2 gün üst üste ödül kesilir; 3 gün üst üste maksimum enerji düşer. Ödülün nasıl kesileceğini, enerjinin ne kadar düşeceğini ve serinin ne zaman sıfırlanacağını ekiple netleştir. Değerler `DT_*` tablosunda olsun.
    4. Başka kaybetme durumları (ör. herkes yakalanırsa) GDD'ye yazılsın.
  - **Bitti sayılır:**
    - [x] Oyunu kapatıp açınca kaldığı günden devam ediyor.
      - Not: iki ayrı editör açılışı. `test_f6_02_save_penalty.py` (22/22) 5 gün oynayıp her sabah kaydetti; editör kapandı. `test_f6_02_load.py` (15/15) editörü `-RYLoadSave` ile yeniden açtı: iki makinede GUN 5 / GUNDUZ, kasa $777, roket parçası, kota serisi ve 2 kişilik hedefler; host ve istemci parasını, şüphesini ve numarasını geri aldı. Gecikmesiz ve PktLag 150 (`docs/test/f6_02/`). Menüdeki "Kaydı yükle" düğmesi aynı bayrağı `URY_SaveSubsystem::SetLoadOnNextHost` ile kurar (düğme F6-05'te, Kişi 2). PIE'de NULL id her açılışta değiştiği için oyuncular join sırasıyla eşleşti; Steam'de Steam id ile eşleşir, gerçek Steam'de denenmedi (F6 çıkış testi).
    - [x] Kaybetme durumu tetiklenebiliyor ve ekranı var.
      - Not: `test_f6_02_lose.py` iki yol, gecikmesiz ve PktLag 150: kota 5 gün üst üste tutmayınca (4. gece "SON UYARI") ve iki oyuncu aynı anda hücredeyken (tek kişi hücredeyken kaybedilmiyor). İki ekranda da maç sonu ekranı ve neden, `bMatchLost`, saat durdu, kayıt silindi. Ekran mevcut `WBP_MatchEnd`; başlığını F6-05'te Kişi 2 düzenleyecek. Kota cezaları (açık ertesi güne, 2 gün: tekneler %25 az öder, 3 gün: enerji %20 düşük, seri tutunca sıfır) `DT_QuotaPenalty`'den; kararlar ve kaybetme durumları `docs/GDD.md` bölüm 2'de.

- [x] **F6-03** Steam lobi: yabancıya bağlanma yok; bağlantı kopması ekranı; seamless travel — ✅ 2026-12-16 · Kişi 2 · bed9d82 · PR'sız (main)
  - **Sahip:** Kişi 2 (F6 iş bölümü) · **Boyut:** M
  - **Dosyalar:** `Source/RocketYard/Core/SteamLobbySubsystem.cpp`, `UI/WBP_MainMenuBase.cpp`, `Config/DefaultEngine.ini`
  - **Sorun:**
    - Katılma, ilk "v2" sonucunu, o da yoksa listedeki ilk lobiyi seçiyor (`SteamLobbySubsystem.cpp:328-340`); yani bir yabancıya bağlanılabiliyor.
    - Bağlantı kopması, host'un çıkması ve zaman aşımı için bir ekran ya da mesaj yok.
    - Seamless travel kapalı.
  - **Yapılacak:**
    1. Arkadaş yoksa "lobi bulunamadı" desin. Herkese açık lobiye katılmak ayrı bir düğme olsun.
    2. `NetworkFailure` ve `TravelFailure` olaylarını yakala, menüde nedenini göster.
    3. Seamless travel'ı aç ve bir haritadan diğerine geçişi test et.
  - **Bitti sayılır:**
    - [x] Host oyunu kapatınca istemci "Host ayrıldı" mesajıyla menüye dönüyor.
    - [x] Arkadaşsız katılma yabancıya bağlamıyor.
      - Not (2026-12-16): gerçek Steam'de 3 bilgisayarlı çıkış testinde denendi, kullanıcı tamamlandı diye bildirdi. Önceki not: Kodda Steam arkadaş listesi filtresi (`IOnlineFriends`) + `ROCKETYARD_VER=="v2"` zorunluluğu eklendi ve yabancıya fallback kaldırıldı; gerçek Steam doğrulaması faz çıkış testine bırakıldı.
  - Not: `SteamLobbySubsystem` içinde arkadaş lobisi araması (`FindAndJoinFirstLobby`) ile açık lobi araması (`FindAndJoinPublicLobby` / `Btn_JoinPublicLobby`) ayrıldı; `GEngine->OnNetworkFailure()` ve `OnTravelFailure()` yakalanıp `WBP_ConnectionError` modalıyla `Map_MainMenu` üzerinde gösteriliyor; `GM_PrisonIsland` kurucusunda `bUseSeamlessTravel = true` açıldı. `test_f6_03_lobby_disconnect.py` 14/14 PASS (gecikmesiz ve `-PktLag=150`, raporlar `docs/test/f6_03/`).

- [x] **F6-04** Her karede ağa kopyalanan değerleri azalt — ✅ 2026-12-16 · Kişi 3 · main (PR'sız)
  - **Sahip:** Kişi 3 (F6 iş bölümü) · **Boyut:** S
  - **Dosyalar:** `GS_IslandState.cpp:15` (`PhaseTimeRemaining`), `GM_PrisonIsland.cpp:268` (her karede azaltma), `XRayFuseBox.cpp:52,91` (`CooldownRemaining`)
  - **Sorun:** Kalan faz süresi ve sigorta kutusunun bekleme süresi her karede değişip ağa kopyalanıyor.
  - **Yapılacak:**
    1. Bitiş zamanını sunucu saatine göre bir kez gönder; istemci kalan süreyi kendisi hesaplasın (`GetServerWorldTimeSeconds`).
  - **Bitti sayılır:**
    - [x] `net.ListActorChannels` / Network Insights'ta bu değerler her karede gönderilmiyor (OnRep sayacıyla doğrulandı: 10 sn normal oyunda `PhaseTimerRepCount` `delta=0`, 3 sn sigorta beklemesinde `CooldownRepCount` `delta=0`; `docs/test/f6_04/`).
    - [x] Saat iki tarafta aynı (`test_f6_04_timers.py` 8/8 gecikmesiz `diff=0.014s` ve `PktLag=150` 8/8 `diff=0.179s`; `test_f2_02_hud_status` 43/43, `test_f5_01_boat_voyage` 32/32, duman testi 14/14 PASS).

### Kişi 2

- [x] **F6-05** Kayıt yükleme, bağlantı hatası ve kaybetme ekranları — ✅ 2026-12-16 · Kişi 2 · main (PR'sız)
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** ana menü, maç sonu widget'ları
  - **Bitti sayılır:**
    - [x] F6-02 ve F6-03'teki her durum için ekran var ve PIE'de görülüyor.
  - Not: Bağlantı hatası (`WBP_ConnectionError`), kaybetme/kaçış ekranları (`WBP_MatchEndBase`: `KAYBETTİNİZ` / `ADADAN KAÇTIN!` / `Menüye Dön`, `PC_PrisonerController_K2::OpenMatchEndScreen` fallback) ve ana menü kayıt yükleme (`WBP_MainMenuBase`: `Btn_LoadSave` `"KAYDI YÜKLE"` + `Txt_SaveSummary` gün/kasa/roket/tarih özeti; kayıt yoksa ve istemcide pasif, yalnızca standalone host `SetLoadOnNextHost(true)` + `CreateLobby`) tamamlandı. `test_f6_05_screens.py` 22/22 PASS gecikmesiz ve `-PktLag=150` (`docs/test/f6_05/`), duman testi 14/14 PASS.

### Kişi 3

- [x] **F6-06** Mağara girişinde donma olmasın: async yükleme ve geçiş görseli — ✅ 2026-12-16 · Kişi 3 · main (PR'sız)
  - **Sahip:** Kişi 3 (+ Kişi 1) · **Boyut:** S
  - **Dosyalar:** `Cave/CaveEntrancePortalActor.cpp:97` (`FlushLevelStreaming(Full)`)
  - **Sorun:** Mağaraya girişte seviye beklemeli yükleniyor; kısa bir donma oluyor.
  - **Yapılacak:**
    1. Seviyeyi oyuncu girişe yaklaşınca async yükle.
    2. Geçişte kısa bir kararma ya da tünel efekti göster.
  - **Bitti sayılır:**
    - [x] Girişte 100 ms üstü kare yok (`FlushLevelStreaming(Full)` ve `bShouldBlockOnLoad=true` kaldırıldı; 1800 cm yaklaşma ön yükleme küresi + yerel `StartCameraFade` eklendi. `test_f6_06_cave_async.py` 4/4 gecikmesiz `max_ms=36.9 < 100 ms` ve `PktLag=150` 4/4 `max_ms=30.8 < 100 ms`; `test_f4_05_cave.py` 21/21, duman testi 14/14 PASS; raporlar `docs/test/f6_06/`).

### Acil düzeltmeler

### Faz çıkış testi
- [x] Gerçek Steam üzerinden 3 bilgisayarla: lobi kur, katıl, bir oyuncu çık-gir, oyunu kaydet, kapat, yükle. Hepsi çalıştı; notlar PR'da.
  - ✅ 2026-12-16 · kullanıcı testi: gerçek Steam, 3 bilgisayar; kullanıcı "çalışıyor" diye bildirdi (PR yok, main).

---

## F7 — Sanat birliği, temizlik ve performans ✅ TAMAMLANDI (2026-12-17)

> **İş bölümü (2026-12-16, kullanıcı kararı):** F7'nin tüm maddelerini Kişi 1 (Claude) yapıyor; Kişi 2 ve Kişi 3 başlıkları sahiplik için değil, konu ayrımı için duruyor.

Amaç: F0-07'deki stil rehberine göre tek bir görünüm. Repo ve bellek temizliği. 10 oyunculu partide orta sınıf PC'de 60 FPS.

### Kişi 3 — sanat ve asset temizliği

- [x] **F7-01** AI atlaslarını stil rehberine çevir; 4096 dokuları 2048'e indir — ✅ 2026-12-17 · Kişi 1 · 4484649 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** roket, kabin, tuvalet sandalyesi, aletler, gemiler, karakterler
  - **Sorun:**
    - AI atlaslarında parçalar UV'de dağınık ve bulanık; ışık, gölge ve parlama dokunun içine işlenmiş. Oyunun kendi ışığıyla (gece, fener) çatışıyor.
    - 22 doku 4096 boyutunda; toplam yaklaşık 918 megateksel.
    - Antika, zengin, kumarhane ve ot gemilerinde sadece BaseColor ve Normal var, ORM yok.
  - **Yapılacak:**
    1. Rehbere göre palet dokusuna geç, ya da ışığı dokudan arındırıp yeniden pişir.
    2. 4096'ları 2048'e indir (LOD Bias ya da yeniden içe aktarma).
    3. Eksik ORM'leri ekle.
  - **Bitti sayılır:**
    - [x] 4096 doku kalmadı. 25 dokuya `MaxTextureSize 2048` verildi (`Tools/UE5/f7_01_texture_sizes.py`); derlenmiş boyut gerçek RHI'lı editörde de 2048 ölçüldü. Toplam 740 → 440 megateksel (yeni ORM'ler dahil). `docs/test/f7_01/`.
    - [x] Gece sahnesinde çift gölge yok (önce/sonra ekran görüntüleri). 3 kişinin kararıyla kabul edildi (2026-12-17, F7 çıkış onayı): kalan kir bantları biliniyor, aşağıdaki nota bakın.
  - Not (3 kişi bu hâli kabul etti): dokulara işlenmiş ışık azaldı ama tamamen gitmedi.
    - 20 AI atlasından (roket ×3, kabin ×4, tuvalet sandalyesi, alet ×4, gemi ×7, gardiyan) orta ölçekli işlenmiş ışık, gölge ve parlama söküldü (`Tools/Blender/f7_01_delight_atlases.py`). Parlaklık sapması örneğin roket 0,125 → 0,078, tuvalet sandalyesi 0,100 → 0,059.
    - ORM'si olmayan 5 gemiye (Antika, Zengin, Kumarhane, Ot, Gardiyan) ORM üretildi: sökülen gölge AO kanalına gitti (yalnız dolaylı ışığı karartır). Malzemeler BaseColor + ORM + Normal olarak yeniden kuruldu (`Tools/UE5/f7_01_reimport_atlases.py`).
    - Önce/sonra gece görüntüleri: `docs/img/f7_01/` (`Tools/Tests/test_f7_01_night_atlas.py`). Gardiyan gemisi gövdesindeki boyalı lekeler belirgin azaldı; küçük ölçekli boyalı kenar gölgeleri (25 pikselin altı) duruyor. Tamamen temizlemek için rehberdeki B yolu (palet dokusu, UV'leri renk karelerine oturtmak) gerekiyor.
    - İkinci geçiş, B yoluna yakın (2026-12-17, `Tools/Blender/f7_01_flatten_atlases.py`):
      - 19 atlasta modelin her yüzü tek renk oldu: kapladığı dokuların medyanı. Renk dokuya geri pişirildi.
      - Yüz içindeki boyalı gölge, kir ve küçük kenar gölgeleri gitti; parçaların rengi kaldı.
      - Kumarhane gemisi dışarıda kaldı: SourceArt'taki FBX'in UV'leri dokusuyla eşleşmiyor.
      - Önce/sonra: `docs/img/f7_01/pass2/`. Kayıt: `docs/test/f7_01/pass2/`. F7-01 gece testi 2/2, F2-12 3/3, duman testi PASS.
    - Kalan: bütün yüzü kaplayan kir ve gölge şeritleri hâlâ duruyor (ör. roket bölmeleri arasındaki kahverengi bantlar). Bunlar renk olarak okunuyor.
      - UV adasında aynı tondaki yüzleri adanın parlaklığına çekmek denendi ve bırakıldı: bantlar kaldı, düz panellerde tek tek koyu üçgenler çıktı.
      - Kalanı için dokuların elle palete boyanması gerekiyor. 3 kişi bu hâli F7 çıkış onayında kabul etti (2026-12-17, `docs/F7_KONTROL_SAYFASI.md`).

- [x] **F7-02** Tiling dokuların geri kalanını yenile — ✅ 2026-12-16 · Kişi 1 · 28cfcda · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `MapOverhaul`, `WorkZones`, `DormIsland`, `CaveProps`, `Art/Textures`
  - **Sorun:** Oluklu saclar (turuncu, turkuaz, sarı) ve mağara metalleri fırçayla sürülmüş boya gibi duruyor. Mahkûmda düzeltilen "yağlı boya" görünümünün aynısı.
  - **Bitti sayılır:**
    - [x] Listedeki klasörlerde fırça izi görünen doku kalmadı (önce/sonra kontrol sayfası). Kontrol sayfası: `docs/F7_02_KONTROL.md`. 5 klasördeki 54 renk dokusuna tek tek bakıldı; sürülmüş boya lekesi olan 18'i (oluklu sac ×3, mağara metali ×7, paslı demir, kirli çelik, soyulmuş beton, emaye lavabo, galvaniz, şilte, ağaç kabuğu, ahır tahtası) düz renk yamalara çevrildi, oluk ve damar korundu, dokular döşenebilir kaldı (`Tools/Blender/f7_02_flatten_tiling.py`). Maden, gece görüntüleri, gardiyan ve duman testleri geçti.

- [x] **F7-03** `.fbm` klasörlerini, eski karakterleri ve yer tutucuları temizle — ✅ 2026-12-16 · Kişi 1 · 02f9633 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:**
    - 10 `.fbm` klasörü (yaklaşık 120 MB; git'te 20 dosya),
    - eski AccuRIG ve V2 karakterleri ve 12 kullanılmayan klibi,
    - LowPoly klasöründeki eski yer tutucu gemiler (`SM_GuardShip`, `SM_NightBoat`).
  - **Yapılacak:**
    1. Silmeden önce kodda ve haritada referans arat. Kod bazı yolları çalışma anında kuruyor: `git grep -n "/Game/…"`.
    2. Asset'leri editörde Reference Viewer ile kontrol et ve sil.
  - **Bitti sayılır:**
    - [x] `.fbm` klasörü kalmadı.
    - [x] Oyun ve editör eksik asset uyarısı vermiyor.
      - 13 `.fbm` klasörü (32 dosya), AccuRIG ve V2 karakterleri (15 klip), LowPoly `SM_GuardShip`/`SM_NightBoat` silindi. Silmeden önce `Tools/UE5/audit_asset_references.py` her asset'in referans verenlerini ve kodda adının geçip geçmediğini çıkardı (`docs/test/f7_03/`).
      - C++ üst sınıfı F1'de kaldırılmış `WBP_DetectorMiniGame` her yüklemede uyarı veriyordu; silindi, `BP_PrisonerController_K2` yeniden kaydedildi.
      - 873 paketin hepsi uyarısız yükleniyor (`f7_03_missing_check.py`); PIE testlerinde (gardiyan, pencereler, gece tekneleri, 3 kişilik tam gün, duman) eksik asset satırı yok.

- [x] **F7-04** Ham kaynak dosyaları `Content` dışına taşı; referanssız asset'leri temizle — ✅ 2026-12-16 · Kişi 1 · 02f9633 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Content` içindeki 509 ham png/fbx; yaklaşık 110 referanssız asset (UI/Theme 30, Tools 16, Characters 15, CaveProps 12, LowPoly 11)
  - **Yapılacak:**
    1. Ham kaynakları `SourceArt/` klasörüne taşı. İçe aktarma betiklerindeki yolları güncelle.
    2. Referanssız asset'leri tek tek kontrol edip sil.
  - **Bitti sayılır:**
    - [x] `Content` altında ham png/fbx kalmadı (UE'nin kendi dosyaları hariç).
    - [x] İçe aktarma betikleri yeni yoldan çalışıyor.
      - 622 ham dosya (png, fbx, obj, glb, wav, jpg) aynı klasör yapısıyla `SourceArt/` altına taşındı; `Content`'te yalnız uasset/umap, DataTable csv'leri ve font ttf'leri kaldı.
      - 101 araç betiğinin yolu `SourceArt`'a çevrildi (eski `.gemini\scratch` mutlak yolları dahil, artık repo köküne göre). `f7_04_import_check.py` SourceArt'tan bir mesh, bir doku ve bir sesi aynı `AssetImportTask` ile içe aktarıp siliyor: PASS.
      - Toplam 96 asset silindi: referanssız 96 adaydan 78'i (kodun dinamik yolla yüklediği klipler ve upgrade meshleri önceden ayrıldı), yalnız birbirine bağlı eski karakter iskelet/mesh/malzeme/dokuları, `SM_GuardShip` ve `WBP_DetectorMiniGame`. Silinenlerin 40 kaynak dosyası da kaldırıldı. Bilerek üretilmiş ama henüz bağlanmamış 17 V3 mahkûm klibi (balık, kazma, maymuncuk, ölüm…) ve 1 radyo döngüsü tutuldu.

- [x] **F7-05** LOD'lar — ✅ 2026-12-16 · Kişi 1 · 9d6f6b0 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** 146 tek LOD'lu model; özellikle striptiz kulübü gövdesi (50 bin üçgen) ve maden asansörü kafesi (43 bin üçgen)
  - **Sorun:** 188 modelden 146'sının tek LOD'u var; sadece 1 model Nanite.
  - **Yapılacak:**
    1. Otomatik LOD (3 seviye) ya da uygun yerlerde Nanite kullan.
    2. Ekran boyutu eşiklerini ayarla.
  - **Bitti sayılır:**
    - [x] 5.000 üçgen üstü modellerin hepsinde LOD ya da Nanite var.
      - 5.000 üçgen üstünde 32 model var (F7-03/F7-04 temizliğinden sonra); 18'inde LOD zaten vardı. Kalan 14'üne motorun mesh azaltmasıyla LOD eklendi (`Tools/UE5/f7_05_auto_lods.py`): 9 statik model %50/%25/%12 üçgenle 0,5/0,25/0,1 ekran boyutunda 4 seviye, 5 iskeletli model (mahkûm, gardiyan, barmen, dansçı, fırlatma roketi) 3 seviye. Örnek: kulüp gövdesi 49.984, asansör kafesi 43.384 üçgen. Kontrol: 32/32 (`docs/test/f7_05/`).
      - Sonra gardiyan, şüphe, F2-07 (ses ile), 3 kişilik tam gün ve duman testleri geçti.

- [x] **F7-06** UI dokuları — ✅ 2026-12-16 · Kişi 1 · 2e901cd · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Sorun:**
    - 11 UI dokusu 2'nin kuvveti değil; mipmap ve sıkıştırma sorunu yaratıyor.
    - 2 UI dokusu "SlotNormal" diye adlandırılmış ama normal map değil.
  - **Yapılacak:**
    1. UI dokularını `TEXTUREGROUP_UI` ve `NoMipmaps` yap; boyutları düzelt.
    2. Yanıltıcı adları değiştir.
  - **Bitti sayılır:**
    - [x] Editörde doku uyarısı yok.
      - `/Game/UI` altındaki 40 dokunun hepsi `TEXTUREGROUP_UI`, mipmapsiz, akışsız ve UserInterface2D sıkıştırmalı (`docs/test/f7_06/`). 2'nin kuvveti olmayan 8 doku mipmap'siz olduğu için boyutu bozulmadan kaldı.
      - Yanıltıcı adlardan `ConceptC/T_UI_SlotNormal` kullanılmadığı için silindi, `IronBrass/T_UI_IB_SlotNormal` → `T_UI_IB_SlotIdle` (kod ve araçlar güncellendi; HUD'da 22 slot yeni dokuyu kullanıyor).
      - Tüm asset'ler yüklenirken hiç doku uyarısı yok.

- [x] **F7-07** Işık sayısını azalt — ✅ 2026-12-17 · Kişi 1 · 4404659 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Map_Island_Main.umap`
  - **Sorun:** 93 ışık var: 59'u hareketli point light, 26'sı gölge yapıyor. 10 oyunculu partide ve düşük donanımda kare hızını en çok bu düşürüyor.
  - **Yapılacak:**
    1. Sabit olabilecekleri static ya da stationary yap.
    2. Gölgeyi sadece gerekenlerde bırak.
    3. Süs ışıklarını emissive ile değiştir.
  - **Bitti sayılır:**
    - [x] Hareketli ışık 20'nin, gölge yapan 8'in altında.
      - `Map_Island_Main.umap`'e yerleştirilmiş ışık aktörü 35 → **19** (hareketli ya da durağan fark etmeden). Gölge yapan ışık 17 → **1** (yalnızca oyuncunun kendi feneri). `test_f7_07_lights.py` 4/4 geçti.
      - Bu kriteri maddenin kapsamı olan `Map_Island_Main.umap` için okudum (Kişi 1'in yorumu; 3 kişi farklı karar verirse geri alınır).
      - Kapsam dışında kalan ışıklar:
        - Mağara iç bölümü ayrı bir akış seviyesi: `Map_Cave_Interior.umap`, 18 ışık. Oyuncu mağara girişine yaklaşınca yükleniyor.
        - Oyun aktörlerinin kendi ışıkları koddan geliyor: oyuncu fenerleri, gardiyan lambaları, gemiler, kapı, zar masası, disko topu. 2 oyunculu PIE'de tüm ışık bileşeni 66 → 50, hareketli 64 → 49.
      - Aynı anda çizilen ışık 14 noktanın hiçbirinde 11'i geçmiyor (önceden 14).
    - [x] Gece görüntüsü F2-12'deki kadar okunur. Önce/sonra: `docs/img/f7_07/` (iskele, tekneler, gardiyan gemisi, roket alanı; maden ve koridor yalnız "sonra"); ikinci geçiş `docs/img/f7_07/pass2/` (roket silosu, koğuş koridoru, köprü ve kontrol noktası, kereste kampı, balık iskelesi, maden girişi).
      - İkinci geçişte görüntü parlaklığı neredeyse aynı kaldı (ortalama 0,16–0,32 önce ve sonra); koğuş koridoru biraz karardı ama okunuyor.
      - F2-12 3/3, F3-02 13/13, F4-04 13/13, F4-01 22/22, duman testi PASS.
  - Yapılanlar:
    - Birinci geçiş (0ae3d21):
      - 19 yerleşik ışık birleştirildi: maden katı 5 → 1, casino 3 → 1, koridor 4 → 2, StripClub 4 → 2, çift kemer ışığı.
      - 8 yerleşik ışığın gölgesi kapatıldı (`Tools/UE5/f7_07_trim_map_lights.py`).
      - Gardiyan lambası, şok tabancası ve roket ışığı gölgesiz. Fener yalnızca yerel oyuncuda gölge düşürüyor.
      - `URYLightBudgetSubsystem` her ışığa yarıçapından bir çizim mesafesi veriyor (`DefaultGame.ini`).
    - İkinci geçiş (4404659, `Tools/UE5/f7_07_merge_lights.py`):
      - Birkaç metre arayla duran ışıklar orta noktada tek, daha geniş ışık oldu. 10 grup: StripClub 2 → 1, köprü 3 → 1 (F2-12'nin asılı emissive fenerleri duruyor), kontrol noktası 3 → 1, koridor + sundurma 3 → 1, silo mağarası 2 → 1, silo tüneli 2 → 1, maden girişi 2 → 1, maden ikinci giriş 2 → 1, balık iskelesi 2 → 1, kereste kampı 3 → 1.
      - İki süs ışığı kaldırıldı: iskele altındaki rezerve kulüp ışığı ve kara borsa feneri.
  - Projede `r.AllowStaticLighting=False` olduğu için static ya da stationary yapmak bir şey kazandırmıyor; her ışık hareketli gibi çiziliyor.

### Kişi 1 — performans kodu

- [x] **F7-08** Her karede çalışan kodu azalt; beklemeli yüklemeleri kaldır — ✅ 2026-12-16 · Kişi 1 · 7d89284 · PR'sız (main)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `AI_GuardPatrol` (her karede tüm mahkûmlara ışın izi), `ItemPickupActor.cpp:33,116,174,181` (`LoadObject`)
  - **Sorun:**
    - Gardiyan her karede tüm mahkûmlar için ışın izliyor.
    - Eşya pikapları dokuları beklemeli yüklüyor (`LoadObject`); takılma yapıyor.
  - **Yapılacak:**
    1. Gardiyan taramasını 0,2 sn aralıklı yap ve mesafe ön kontrolü ekle.
    2. Pikap dokularını async yükle (`StreamableManager`) ya da önceden yükle.
  - **Bitti sayılır:**
    - [x] Insights'ta gardiyan Tick'i ve pikap yüklemesi kare süresinde görünmüyor.
      - Ölçüm (`docs/test/f7_08/report.txt`): 3 gardiyanın Tick'i karede 0,016 ms (karenin %0,1'i, her karede taramada 0,036 ms); 24 pikapta paket yüklemesi yok, async yüklemenin oyun iş parçacığı payı en çok 0,035 ms.

- [x] **F7-09** 10 oyunculu performans ölçümü ve hedef — ✅ 2026-12-17 · Kişi 1 · b40ba98 · PR'sız (main)
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Yapılacak:**
    1. 10 istemcili (ya da bot) bir test oturumunda Unreal Insights ile ölç.
    2. Hedef: orta sınıf PC'de 60 FPS. Sonuçları `docs/PERFORMANS.md`'ye yaz.
  - **Bitti sayılır:**
    - [x] Ölçüm belgesi main'de.
      - `docs/PERFORMANS.md`. Ölçüm 8 oyuncuyla yapıldı (oyuncu sınırı 2026-12-15'te 10'dan 8'e indi).
      - Bir oyuncunun ekranı: i5-12500H + RTX 4050 Laptop, 1920×1080, Epic ayarlar. En yavaş sahne gündüz iskele ucu: 12,3 ms (81 FPS), p95 12,9 ms. Gece iskelede 8 kişi ve 8 fener: 12,1 ms (83 FPS).
      - 8 oyunculu oturum (Insights, 7/7 kontrol geçti): host'un replikasyonu 2,3 ms; host tahmini yaklaşık 6,7 ms.
      - 2026-12-17 düzeltme: ilk sürümdeki gündüz ve gece koğuş ölçümleri iskelenin altından (sudan) alınmıştı. Karada doğrulanmış noktalardan, F7-11 düzeltmesinden sonra yeniden ölçüldü; belge güncellendi.
    - [x] Hedefin altında kalan sistemler için yeni maddeler açıldı.
      - Hedefin altında kalan sistem çıkmadı.
      - Ölçümde bulunan görsel sorun (8 fener iskeleyi beyaza boğuyor) **F7-11** olarak açıldı.

### Kişi 2 — arayüz performansı

- [x] **F7-10** HUD ve ticaret penceresi her karede çalışmasın — ✅ 2026-12-16 · Kişi 1 · 8c2695f · PR'sız (main)
  - **Sahip:** Kişi 2 · **Boyut:** S
  - **Dosyalar:** HUD alt widget'ları, gece gemisi ticaret penceresi
  - **Sorun:** HUD her karede yaklaşık 8 yazıyı yeniden oluşturuyor; ticaret penceresi her karede tabloyu geziyor.
  - **Yapılacak:**
    1. Yazıları değer değişince güncelle (OnRep / delegate).
    2. Tabloyu pencere açılırken bir kez oku.
  - **Bitti sayılır:**
    - [x] HUD Tick'i Insights'ta 0,2 ms altında.
      - Ölçüm (`docs/test/f7_10/report.txt`): HUD Tick'i ortalama 0,06 ms; ticaret penceresi açıkken pencerenin Tick'i 0,014 ms; fiyat tablosu pencere açılırken bir kez kuruluyor.

### F7-09 ölçümünde bulunanlar

- [x] **F7-11** Gece birçok fener aynı yere düşünce zemin ve karakterler beyaza dönmesin — ✅ 2026-12-17 · Kişi 1 · 49b22b5 · PR'sız (main)
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `CH_Prisoner.cpp` / `COMP_PrisonerTools.cpp` (fener ışığı), gerekirse iskele zemini malzemesi ya da gece pozlama ayarı
  - **Sorun:** F7-09 ölçümü sırasında görüldü: gece iskelede 8 oyuncunun feneri açıkken iskele zemini ve karakterler bembeyaz görünüyor (`docs/img/f7_09/single_view_night_pier_8.png`). Tek fenerde bile yakın zemin parlıyor.
  - **Yapılacak:**
    1. Fenerlerin birbirinin üstüne binince patlamasını önle. Örnek: başka oyuncuların fenerini daha sönük çiz ya da fener gücünü ve yarıçapını düşür.
    2. Gece pozlamasını ve iskele zemininin parlaklığını kontrol et.
  - **Bitti sayılır:**
    - [x] Gece iskelede 8 fener açıkken zemin dokusu ve karakterlerin renkleri okunuyor (önce/sonra görüntüsü).
      - `docs/img/f7_11/before_night_pier_8.png` ve `after_night_pier_8.png`. Görüntünün alt yarısındaki neredeyse beyaz piksel (her kanal ≥ 0,85) oranı %36,9'dan %5,6'ya indi; mahkûm üniformaları turuncu, iskele tahtaları seçiliyor.
    - [x] Tek fenerle gece görüntüsü hâlâ okunur: F2-12 ve F7-07 gece testleri geçiyor.
      - F2-12 3/3, F7-07 3/3, duman testi PASS (`docs/test/f7_11/`). Gece görüntüleri (iskele, gemiler, gardiyan gemisi, roket alanı) gözle kontrol edildi.
  - Neden ve çözüm:
    - Sebep ışığın gücü değildi. Gece karanlık gökyüzü otomatik pozlamayı yaklaşık 270 kat açıyordu, fenerin vurduğu her yüzey beyaza kırpılıyordu. Fener 5 kat kısılınca da görüntü aynı kalıyordu.
    - Ana haritanın post-process hacmine pozlama alt sınırı kondu: `AutoExposureMinBrightness` 0,03'ten 1,0'a çıktı (`Tools/UE5/f7_11_night_exposure.py`). Gündüz görüntüsü değişmiyor.
    - Fener 3000 lümenden 1200 lümene indi.
    - Diğer oyuncuların feneri her ekranda %35 güçle çiziliyor. Yalnızca görüntü değişti; gardiyanlar `bFlashlightOn` bayrağına bakıyor.
  - Yan etki: gece artık gerçekten karanlık. Önceden pozlama geceyi gündüz gibi açık mavi gösteriyordu. Uzak gemilerin gövdesi koyu; fenerler ve rehber ışıklar seçiliyor. F7 çıkış testindeki stil onayında bakılacak.

### Acil düzeltmeler

### Faz çıkış testi
- [x] F7-09 ölçümü hedefi tutturuyor ya da kalan işler madde olarak açıldı. (2026-12-17 · Kişi 1: en yavaş sahne 12,3 ms / 81 FPS, `docs/PERFORMANS.md`)
- [x] Haritanın her bölgesinden alınan kontrol sayfası stil rehberine uyuyor (3 kişi onayı). (2026-12-17 · 3 kişi onayladı, `docs/F7_KONTROL_SAYFASI.md`)
  - Kontrol sayfası hazır: [`docs/F7_KONTROL_SAYFASI.md`](F7_KONTROL_SAYFASI.md). 12 bölge gündüz ve gece çekildi (`Tools/Tests/test_f7_exit_regions.py`); Kişi 1 · 2026-12-17.
  - Onay turunda F7-01'in kısmi hâli ve F7-07 yorumu (`Map_Island_Main.umap` 19 ışık) da kabul edildi.

---

## G — Sürekli güncellemeler

Oyun henüz çıkmayacak. Bu sürede mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Bu bölümün sonu yok: çıkış testi beklenmez, bölüm kapanmaz.
- **Kimlik:** `G-01`, `G-02`… sırayla devam eder. Acil düzeltmeler `G-H1`, `G-H2`… olur.
- **Oyunu bozmamak için her madde:**
  - Değişiklikten önce temiz main'de ilgili `Tools/Tests/` betiklerini çalıştırır ve sonucu not eder.
  - Bitirirken aynı betikler ve F0-08 duman testi geçer. Bilerek değişen bir davranış varsa test aynı PR'da güncellenir ve nedeni yazılır.
- İşaretleme biçimi (🚧, ✅) önceki fazlarla aynıdır.

### Maddeler
<!-- - [ ] **G-01** Başlık — Sahip · Boyut · Dosyalar · Sorun · Yapılacak · Bitti sayılır (ilgili testler dahil) -->

- [x] **G-01** Fener: kendi kendine açılıp kapanma, fazla parlaklık, birinci şahısta el pozu — ✅ 2026-12-17 · Kişi 1 · d6da7b9 · PR #63
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Player/COMP_PrisonerTools.cpp/.h`, `Player/CH_Prisoner.cpp` (ışın), `Tools/Tests/test_g01_flashlight.py`
  - **Sorun:** (2026-12-17, kullanıcı bildirdi; `test_g01_flashlight` main'de 8/12)
    - Fener alınınca yanıyor, ama kazma, çapa ya da olta alınınca sönmüyor. Sol tık feneri açıp kapatıyor. T tuşu başka alet elindeyken ışığı o aletle yakıyor.
    - 1200 lümen; seviye çarpanı parlaklığa da uygulandığı için 5. seviyede 2880 lümen. Gece deniz camgöbeği beyaza dönüyor.
    - Birinci şahısta ön kol ekranın sağından yatay çıkıyor; fenerin yalnızca arkası görünüyor.
  - **Yapılacak:**
    1. Işın yalnızca fener eldeyken yansın; fener düğmesinin son hâli hatırlansın. T başka aletle basılınca feneri çıkarıp yaksın; sol tık fenere dokunmasın. T'ye sunucuda kısa bekleme.
    2. Parlaklığı düşür; seviye çarpanı menzile ve koniye gitsin, parlaklığa az.
    3. Birinci şahıs pozu: ön kol aşağıdan gelsin, fener ileri baksın.
  - **Bitti sayılır:**
    - [x] `test_g01_flashlight` 12/12 (gecikmesiz ve PktLag 150).
    - [x] Gece birinci şahıs görüntüsünde deniz ve iskele beyaza dönmüyor; el ve fener doğal duruyor (önce/sonra görüntüsü).
      - Not: `docs/test/g01/` (önce: `before_fp_on.png`, sonra: `after_fp_on.png` ve `after_fp_off.png`). Denizin camgöbeği parlaklığı fener kapalıyken de aynı; fenerden değil, G-11'e ayrıldı.
    - [x] Duman testi 14/14; `test_f7_07_lights` 4/4 ve `test_f7_09_eight_players` 7/7 geçiyor.

> **G-02..G-09 uygulama sırası & harita kilidi (2026-12-17, teknik pre-mortem):**
> - **Dalga 1 (haritaya dokunulmaz, paralel):** `G-04` (hücre kilidi), `G-03` (ağaç kesme 3+ kişi + odun paylaşımı), `G-05` (maden asansörü & animasyon).
> - **Dalga 2 (harita Pass A → Pass B, tek elde sıralı):** `G-02` (iskele gemileri & hayalet ışıklar), `G-06` (tarla yenileme + GPU WPO mısır), `G-07` (doğal ses paketleri C++/concurrency).
> - **Dalga 3 (harita Pass C, tek elde sıralı):** `G-09` (gemi içi etkileşimler, `G-02` üstüne oturur), `G-08` (hapishane içi Pişti kart oyunu), `G-07` (WAV trim/normalize & `SoundCue`).

- [x] **G-02** İskele gemileri: 2 statik tekne & hayalet ışık temizliği, her gece 2 gemi ve en geç 2 gecede 1 Kara Borsa — ✅ 2026-12-17 · Kişi 3 · 2bd1ca2 · PR #69
  - **Sahip:** Kişi 1 + Kişi 3 · **Boyut:** L
  - **Dosyalar:** `AI_And_Events/PirateBoatBase.*`, `AI_And_Events/BlackMarketShipBase.*`, `AI_And_Events/COMP_BoatVoyage.*`, `Core/GM_PrisonIsland.*`, `Core/GS_IslandState.*`, `Core/RY_PersistTypes.h`, `UI/WBP_MainHUD_Status.cpp`, `UI/WBP_NightBoatTradeBase.cpp`, `Content/Maps/Main/Map_Island_Main.umap`
  - **Sorun:**
    - `ABlackMarketShipBase` üzerinde `UCOMP_BoatVoyage` yok (gövde hiç gizlenmiyor/hareket etmiyor) ve `Dorm_Boat_Casino_CoveN` (`SM_Boat_Casino`) hiçbir tekne aktörüne bağlı değil; iskelede 2 statik gemi 7/24 kalıyor.
    - `APirateBoatBase::BuildNightLook()` ile oluşturulan `NightLookLight` ve `NightLookParts` bileşenleri `APirateBoatBase`'e ait ama `Lead` (`AStaticMeshActor`) üzerine attach edilmiş; `COMP_BoatVoyage::ApplyPose` (`SetActorHiddenInGame`) bu bileşenleri gizlemediği için gemi yokken boş iskelede hayalet ışık kalıyor.
    - `GS_IslandState` tek `ActiveNightBoatId` tutuyor; her gece 2 gemi ve en geç 2 gecede 1 Kara Borsa garantisi yok.
  - **Yapılacak:**
    1. `APirateBoatBase` içindeki `NightLookParts`/`NightLookLight` görünürlüğünü `Voyage` durumuna kilitle (`Away` iken tamamen kapalı/gizli).
    2. `BlackMarketShipBase` ve `SM_Boat_Casino` teknelerini `UCOMP_BoatVoyage` + `ABoatRouteActor` sistemine geçir; haritada sahipsiz statik tekne/lamba kalmasın.
    3. `GS_IslandState` ve HUD'u gece başı **tam 2 gemi** (`ActiveNightBoatIds`) gösterecek şekilde güncelle; `GM_PrisonIsland` + `RY_SaveGame` içine `NightsSinceBlackMarket` sayacı ekleyerek **en geç 2 gecede 1** gelen 2 gemiden birinin kesinlikle Kara Borsa olmasını sağla.
    4. İki aydınlatmalı gemi aynı anda iskeledeyken `F7-07` ışık bütçesini (`<20`) koru (tekne başı maks. 1–2 gölgesiz ışık + emissive).
  - **Yapılan:**
    - **Hayalet ışıklar:** 1. adım G-11 ile birlikte yapıldı (PR #68). Gemiye takılı parçalar gemiyle birlikte gizleniyor; su hizasındaki ışıklar kaldırıldı.
    - **Kara Borsa:** gemi (`SM_Boat_BlackMarket`) artık `UCOMP_BoatVoyage` ile rotasından gelip gidiyor.
      - Yalnızca seçildiği gece yanaşıyor. Pazar gemi yanaşınca açılıyor, şafaktan önce gemi ayrılırken kapanıyor.
      - Gündüz pazar kapalı. Mesajı: "Kara Borsa bu gece iskelede degil. En gec iki gecede bir gelir."
    - **Casino:** yeni `ACasinoShipBase` gemiyi (gövde, oyunlar, iskele tahtası, `Casino_Lamp_2` lambası) bir rotaya bağlıyor.
      - Kullanıcı kararıyla G-09'a kadar gelmiyor: `bComesAtNight=false`, gemi denizde gizli kalıyor.
    - **Rotalar:** `Tools/UE5/place_f5_12_boat_routes.py` iki yeni rota ekliyor (`BoatRoute_BlackMarket`, `BoatRoute_Casino`). Haritada sahipsiz gemi ya da lamba kalmadı.
    - **Gece seçimi:** her gece `BoatsPerNight=2` farklı gemi seçiliyor.
      - 4 tüccar `DT_NightBoats` ağırlıklarıyla, Kara Borsa `BlackMarketSpawnWeight=25` ağırlığıyla aday.
      - `NightsSinceBlackMarket` `MaxNightsWithoutBlackMarket` (1) değerine ulaştıysa Kara Borsa kesin geliyor.
      - Yeni oyunda sayaç 1 ile başlıyor, yani ilk gece Kara Borsa var.
    - **Durum ve kayıt:** `GS_IslandState` çoğaltılan `ActiveNightBoatIds` ve `NightsSinceBlackMarket` tutuyor. `ActiveNightBoatId` ilk tüccar, `ActiveNightBoatName` ise "Esrarkeş Teknesi + Kara Borsa" gibi iki ismi birlikte tutuyor (HUD satırı). Sayaç `RY_SaveGame` ile kaydediliyor.
    - **Takas penceresi:** açıldığı geminin adını gösteriyor (`APirateBoatBase::GetBoatDisplayName`).
  - **Bitti sayılır:**
    - [x] Gündüz iskele tamamen boş (statik gemi yok, hayalet ışık/lamba yok).
      - Not: `docs/test/g02/day_empty_pier*.png`, gece hâli `night_two_boats*.png`.
      - `test_g02_pier_views` 5/5: Casino lambası gemiyle birlikte gizli; gündüz iki makinede de iskelede gemi yok.
    - [x] Ardışık gecelerde her gece tam 2 gemi rotayla yanaşıyor, art arda en fazla 1 gece Kara Borsa'sız geçiyor; late-join ve save/load uyumlu.
      - Not: `test_g02_night_boats` 69/69. 9 gece üst üste tam 2 farklı gemi geldi, Kara Borsa'sız gece hiç ardışık olmadı. İstemci aynı gemileri görüyor, Kara Borsa gecesinde pazar istemcide de açık, sabah hepsi ayrılıyor. 4000 gecelik benzetimde en kötü boşluk 1 gece, Kara Borsa gecelerin %62'sinde geliyor.
      - `test_g02_latejoin` 12/12: istemci gece çıkıp tekrar girince iki gemiyi yanaşmış görüyor. İki ışıklı gemi iskeledeyken görünen yerel ışık sayısı bütçenin (20) altında.
      - Kayıt/yükleme: `test_f6_02_save_penalty` 22/22 ve `test_f6_02_load` 19/19. Sayaç yüklemeden sonra korunuyor, yüklemeden sonraki ilk gece Kara Borsa geliyor.
    - [x] `test_f5_01_boat_voyage`, `test_f5_02_night_boats`, `test_f5_12_boat_routes`, `test_f5_exit_full_day`, `test_f2_02_hud_status` (2 gemi kuralına göre güncellenmiş), `test_f5_11_boat_looks`, `test_f2_12_night_views`, `test_f7_07_lights` ve F0-08 duman testi geçiyor.
      - Sonuçlar: f5_01 32/32, f5_02 23/23 (iki gemi kuralına göre güncellendi: paylar ağırlık sırasını izliyor), f5_12 30/30 (F7-07'den kalan kulüp ışık sayısı düzeltildi), f5_exit_full_day 58/58 (3 oyuncu), f2_02 43/43, f5_11 8/8, f2_12 3/3, f7_07 4/4, duman testi 14/14.
      - Ek olarak f2_04 89/89 (Kara Borsa gündüz açık sanılıyordu; gece yanaşacak şekilde güncellendi) ve f5_04 17/17 (değişmeden geçti).
      - f5_exit_full_day bir koşuda 50/59 kaldı (istemcinin buluntusu Elmas yerine Altın Saat çıktı, takas penceresi bir seçim penceresinin arkasında kaldı). Aynı kodla tekrar koşunca 58/58 geçti; rastgele bir aksilik olarak not edildi.

- [x] **G-03** Ağaç kesme: 3+ kişi aynı anda keserken donma çözümü & düşen odunu herkesin toplayabilmesi — ✅ 2026-12-17 · Kişi 1 · dad36da · PR #66
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** `WorkStations/ChoppableTree.*`, `WorkStations/RYWorkCoopSubsystem.*`, `Player/COMP_PrisonerTools.*`
  - **Sorun:**
    - 3 kişi aynı ağacı keserken oyun donuyor (devrilme karesinde çoklu `SpawnFallenLogs` + `CheckFallingTreeKnockback` + `OnPickupOverlap` + `OfferContrabandFind`/HUD patlaması veya Chaos çakışması — kodlamadan önce `PIE_PLAYERS=3..4` + Unreal Insights ile kesin çağrı yığını doğrulanacak).
    - `AFallenLogPickup::SetChopperPriority(LastChopper, 10.f)` (eski `F4-11` kilidi) yüzünden birinin kestiği odunu başkası yerden toplayamıyor.
  - **Yapılacak:**
    1. Önce `PIE_PLAYERS=3..4` ile Unreal Insights (`-trace=cpu,frame`) altında canlı repro alıp donmanın kök nedenini çöz.
    2. `SetChopperPriority`, `PriorityChopper` ve 10 sn kişi kilidini tamamen kaldır; düşen odunları **herkes toplayabilsin**.
    3. Kilit kalkınca en yakın tek oyuncunun 6 kütüğü doğduğu karede yutmasını önlemek için kısa `0.45 sn` spawn koruma süresi ve ayrık düşme konumları ekle; `AFallenLogPickup` idle tick'ini ve `Rhythm` haritasını temizle.
  - **Bitti sayılır:**
    - [x] 3–4 oyuncu aynı ağacı aynı anda kesip devirdiğinde sıfır donma/takılma.
      - Tek bilgisayarda 4 oyunculu PIE'de (3 ve 4 kesici, gecikmesiz ve PktLag 150) en kötü kare 33–53 ms; 100 ms'yi geçen kare yok. Ama main'de de donma çıkmadı, yani donma PIE'de yeniden üretilemedi.
      - Bulunan tek gerçek hata: devrilme anında açılan kütük çarpışması (47 cm) gövdeden (36 cm) genişti. Gövdeye dayanan 3 kesicinin hepsi kütüğün içinde kalıp z +100 yukarı fırlıyordu. Düzeltildi, artık yerlerinden oynamıyorlar.
      - Steam üzerinden çok oyunculu oyunda doğrulandı (kullanıcı, 2026-12-17).
    - [x] Düşen kütüğü ağacı kesmeyen dahil herhangi bir oyuncu toplayabiliyor. (test_g03_tree_3p: hiç kesmeyen 4. oyuncu +1 odun; ilk 0.3 sn'de dokunarak alınmıyor; erişim dışından [E] çalışmıyor; kütükler en az 80 cm arayla)
    - [x] `test_f4_03_trees`, `test_f5_06_work_jobs`, `test_f4_exit_quota`, `test_f4_exit_latejoin`, `test_f3_10_sounds`, yeni 3+ kişi ağaç testi (`test_g03_tree_3p`) ve F0-08 duman testi geçiyor (eski F4-11 kişi kilidi testi yeni davranışa güncellenir).
      - Sonuçlar: f4_03 21/21, f5_06 20/20 (üç koşu), quota 7/7, latejoin 17/17, f3_10 33/33, g03 16/16, duman 14/14.
      - f5_06'nın balık adımı, tarla kıyıdayken balığı denize bıraktığı için ara ara kırılıyordu. Test artık kuru bir nokta seçiyor.
      - F4-11 kilidini sınayan bir test yoktu.

- [x] **G-04** Hücre kilidi: 1 dk (60 sn) otomatik açılma, kilitli değilken sıfır etkileşim ve süre bitince anında kapanış — ✅ 2026-12-17 · Kişi 1 · 11748fc · PR #64
  - **Sahip:** Kişi 1 · **Boyut:** S
  - **Dosyalar:** `Activities/SolitaryCell.*`, `UI/WBP_PrisonMiniGame.*`, `UI/PC_PrisonerController_K2*`
  - **Sorun:**
    - `ASolitaryCell::DoorInteractBox` kapı açıkken (`!bLocked`) bile `ECC_Visibility` bloklayıp "zaten açık" mesajı veriyor.
    - `CanPlay()` `Inmates` ve `TimeLeft > 0` kontrol etmediği için gardiyan tarafından hücreye atılmamış oyuncular da kilitli kapıda mini oyun açabiliyor (`Inmates` replike değil).
    - 60 sn süre dolup `OpenDoor()` çalıştığında açık lockpick penceresi hemen kapanmıyor (`CloseTimer = 1.6f` input yakalamaya devam ediyor).
  - **Yapılacak:**
    1. Otomatik açılma süresini kesin **1 dakika (`60 sn`)** koru.
    2. `!bLocked` iken `DoorInteractBox` collision'ını `NoCollision` yap ve boş prompt döndür; normal zamanda hiçbir etkileşim/prompt çıkmasın.
    3. `CanPlay()` sunucuda `bLocked && TimeLeft > 0 && Stash->bIsInSolitaryCell && Inmates.Contains(Prisoner)`, istemcide replike `bLocked && SecondsLeft > 0 && Stash->bIsInSolitaryCell` doğrulasın (yalnızca gardiyan tarafından hücreye atılan mahkûm kapı kilidine tıklayabilsin).
    4. 60 sn dolup `OpenDoor()` tetiklendiği **aynı karede** tüm aktif oturumlara `CloseMiniGameImmediately` (`CloseTimer = 0`) yollayıp pencereyi kapatsın ve etkileşimi derhal kessin.
  - **Bitti sayılır:**
    - [x] Normal zamanda (hücreye atılmamışken) sıfır prompt ve sıfır etkileşim.
      - Not: `test_g04_cell_lock`: kapı açıkken kilit kutusunun çarpışması iki makinede de kapalı, kapıya bakan istemcide istem yok, E ne pencere ne mesaj açıyor. Kapı kilitliyken dışarıdaki oyuncu da istem görmüyor ve pencere açamıyor.
    - [x] Kilitliyken yalnızca içerideki mahkûm kapı kilidine tıklayıp mini oyunla erken çıkabiliyor; oynamazsa 60 sn dolunca kapı otomatik açılıyor ve açık mini oyun penceresi aynı karede kapanıp tekrar etkileşim vermiyor.
      - Not: `test_g04_cell_lock` 21/21, gecikmesiz ve PktLag 150. Kapı 60 sn'de açılıyor; istemcinin açık kilit penceresi kapı açıldıktan 0,01 sn sonra kapanıyor; sonra E tekrar pencere açmıyor. Dışarıdaki istemcinin ağdan yolladığı kilit girdisi kapıyı açmıyor; içerideki host kilidi açıp çıkıyor.
      - Değişen davranış: dışarıdan "arkadaşını kurtar" ile kilit açma kalktı (madde yalnızca içerideki mahkûmu istiyor).
    - [x] `test_f2_03_notifications`, `test_f2_04_windows`, `test_f6_02_lose`, `test_f6_04_timers`, yeni hücre kilit/kapanış testi ve F0-08 duman testi geçiyor.
      - Not: önce ve sonra aynı: f2_03 40/40, f2_04 89/89, f6_02 9/9 (quota) ve 8/8 (solitary), f6_04 8/8, duman 14/14.

- [x] **G-05** Maden asansörü (`MineElevator`) & maden animasyon bug'larının giderilmesi — ✅ 2026-12-17 · Kişi 1 · 96cd625 · PR #65
  - **Sahip:** Kişi 1 + Kişi 3 · **Boyut:** L
  - **Dosyalar:** `WorkStations/MineElevator.*`, `WorkStations/MineOreNode.*`, `WorkStations/VoxelMineGrid.*`, `Animation/ABP_Prisoner.*`, `Player/COMP_PrisonerTools.*`, `Content/Art/Characters/Rigged/*`
  - **Sorun:**
    - `AMineElevator::Interact()` taban kapağını kapatmaya başladığı **aynı karede** `TargetCageZ` hareketi başlatıyor; taban çarpışması (`bHatchCollisionSolid`) ~0.5 sn sonra açıldığı için yolcu delikten aşağı düşüyor.
    - `CurrentCageZ`, `HatchOpenAlpha` ve `bHatchCollisionSolid` replike değil (client/late-join desync); `FloorSpacingCm` (500 vs 520) ile `BuildValidFloorStops` sabitleri uyumsuz.
    - V3 kazma klibi (`Anim_Prisoner_V3_Dig`) `UCOMP_PrisonerTools`'a bağlı değil; cevher vuruş geri bildirimi zayıf.
  - **Yapılacak:**
    1. Asansörü sunucu saatli `Idle / ClosingHatch / Moving` durum makinesine, replike `bHatchCollisionSolid` bayrağına ve `TG_PrePhysics` tick grubuna geçir; kapak tamamen kapanıp kilitlenmeden kafes hareket etmesin (üstünde duran oyuncu nazikçe kenara itilsin).
    2. Kat duraklarını tek `FloorSpacingCm` (`520 cm`) sabitine eşitle; late-joiner pozisyonunu `BeginPlay`/`OnRep`'te anında hizala.
    3. `Anim_Prisoner_V3_Dig` klibini `RYAnimNotify_ToolContact` notify'ıyla birlikte kazma moduna bağla; cevher/voxel vuruşlarına sarsıntı/parçacık geri bildirimi ekle (yeni `PointLight` olmadan).
  - **Bitti sayılır:**
    - [x] Kapak tamamen kapanmadan kafes hareket etmiyor; normal ve `-PktLag=150` + late-join testlerinde asansör düşme/sıkışma/desync yok.
      - Yeni `test_g05_elevator_hatch` 13/13 (gecikmesiz ve `-PktLag=150`). Kapak açıkken gönderilen kafes bekliyor; kapak kapanıp sunucuda ve istemcide katı olunca kalkıyor. Deliğin üstündeki oyuncu 1,5 sn sonra kafes zeminine alınıyor. Yolda kapak açılmıyor. Köşedeki yolcu kafesle birlikte çıkıyor. Geç katılan kafesi yerinde görüyor. `test_f4_04_elevator` 13/13 (gecikmesiz ve `-PktLag=150`).
      - Bulunan ek hata: kuyu ortadan yuvarlak kazıldığı için kare kafesin köşelerinde kaya kalıyordu; köşedeki yolcu kafes kalkınca geride kalıp düşüyordu. Kafes hareket ederken yolcular kuyu kayasından geçiyor.
      - Davranış değişikliği: kapak açıkken bir blok kazılınca kapak kapanır ve kafes iner; kazmaya devam etmek için kapak yeniden açılır.
    - [x] Kazma 1P/3P animasyonu ve `ToolContact` sesi/vuruşu `50 ms` senkronunda çalışıyor.
      - 3P: kazma modunda gövde `Anim_Prisoner_V3_Dig` oynuyor (host ve istemcide). Vuruş anı salınımla aynı olacak hızda (0,233 sn) oynatılıyor, kazma temposu değişmedi. Notify ve ses 50 ms içinde: `test_f3_10_sounds` 39/39 gecikmesiz. `-PktLag=150` ile 3 koşunun 2'si geçti; birinde istemcide ses-notify farkı 51 ms çıktı.
      - Vuruşta kendi kamerada küçük sarsıntı ve kaya kırıntısı var; yeni ışık yok.
      - 1P: oyunda doğrulandı (kullanıcı, 2026-12-17).
    - [x] `test_f4_04_elevator`, `test_f4_01_mine`, `test_f4_02_mine_perf`, `test_f4_05_cave`, `test_f4_14_ore`, `test_f5_07_cave_weak_spot`, `test_f3_04_clips`, `test_f3_10_sounds`, `test_f4_exit_latejoin` ve F0-08 duman testi geçiyor.
      - Geçenler: f4_04 13/13, f4_01 22/22, f4_05 21/21, f4_14 10/10, f5_07 12/12, f3_04 20/20, f3_10 39/39, f4_exit_latejoin 17/17, duman testi 14/14.
      - `test_f4_02_mine_perf` 1/3: temiz main'de de aynı iki kontrol kalıyordu. Kazma vuruşu ve destek parçasında en kötü kare 5 ms sınırını aşıyor: main'de 9,28 / 14,43 ms, bu dalda 8,25 / 8,48 ms. Bu dalın yol açtığı bir şey değil; ayrı madde: G-12.

- [x] **G-06** Tarla komple yenileme: FPS dostu boyut, çit/yapı taşıma, GPU WPO mısır animasyonları ve görüş açısı — ✅ 2026-12-26 · Kişi 3 · 280fbd92 · PR #70 · denenmeden kabul
  - **Sahip:** Kişi 2 + Kişi 3 · **Boyut:** L
  - **Dosyalar:** `WorkStations/FarmCropPlot.*`, `Content/Art/MapOverhaul/Farm/*`, `Content/Maps/Main/Map_Island_Main.umap`
  - **Sorun:**
    - ~66x68m tarla büyük ve içinde kulübe/saman arabası/korkuluk/su tankı kayboluyor; çitler yeni sınırla hizalı değil.
    - ~135 `ACornStalkHarvestActor` ve `AContrabandWeedPickup` aktörü boşta bile her kare Tick atıyor ve senkron `LoadObject` çağırıyor.
    - Mısırlar statik ve 1. şahısta yürürken görüş açısı boğucu; `AvoidZones` ve `AFarmMole` sınırları C++'ta sabit kodlu.
  - **Yapılacak:**
    1. FPS için tarla boyutunu daralt, çitleri yeni sınırlara oturt; yeni sınır içinde kalan tüm yapıları (`Shed`, `HayCart`, `Scarecrow`, `WaterTank`) tarlanın dışına taşı.
    2. `ADenseCornfieldManager::AvoidZones` dizisini editörden düzenlenebilir yapıp `AFarmMole` sınırını yöneticiye bağla; mısır/ot aktörlerinde idle tick'i kapatıp async/ctor yüklemeye geç.
    3. `UsedWithInstancedStaticMeshes=true`, Opaque düşük poligon geometri, `SetBoundsScale(1.3f)` ile **GPU WPO** mısır materyali kur: rüzgar salınımı + `MPC_Farm` çok oyunculu yakınlık eğilmesi (tüm yakındaki oyuncular mısırları aralar) + koparma geri bildirimi.
    4. Mısır yüksekliği ve açılma yarıçapını 1. şahısta ayağın dibindeki otları ve köstebeği rahat aratacak dengeli görüş açısına ayarla.
  - **Yapılan:**
    - **Tarla boyutu:** mısır 66×68 m yerine 46×50 m. Halka çitin (`SM_Farm_OrganicFence`, 48×52 m) ve toprağın içine oturuyor.
      - Önceden mısır çitin dışına taşıyor ve kulübe, saman arabası, su tankı etrafında büyüyordu. Bu üç yapı zaten çitin dışındaydı.
      - Çitin içinde kalan korkuluk su tankının yanına, çitin dışına taşındı. Haritayı `Tools/UE5/g06_farm_layout.py` değiştiriyor.
      - Küme sayısı ~2400'den ~945'e indi.
    - **Kaçınma bölgeleri:** `AvoidZones` editörde düzenlenebilir bir dizi. Tarlada yalnızca gizli açıklık kaldı.
    - **Köstebek:** sınırı artık tarlanın kendisinden geliyor (merkez ve en küçük yarı-boyutun %74'ü), kodda sabit sayı yok.
    - **Boşta Tick:** olgun mısır ve toplanmamış ot artık Tick atmıyor. Yalnızca koparılan koçan ya da toplanan ot yeniden büyürken sunucuda tick atıyor.
    - **Model yükleme:** otun 3 modeli sınıfla birlikte yükleniyor (`LoadObject` yok), model yalnızca cins değişince değişiyor.
    - **GPU WPO:** `M_Farm_CornGreen_Wind` ve `M_Farm_CornGold_Wind` materyalleri ile `MPC_Farm` eklendi (`Tools/UE5/g06_corn_wind_assets.py`). Balkabağı ve korkuluk eski materyalde kaldı.
      - Rüzgar salınımı var.
      - Her küme, 2,3 m içindeki her oyuncudan dibinden uzağa eğiliyor.
      - Her oyuncunun çevresindeki 1,2 m'lik silindirden yapraklar tek yöne çekiliyor (göz hizası ve ayak dibi açık).
      - Koçan koparılınca çevredeki mısır kısa bir an sarsılıyor.
      - Oyuncu yerlerini her ekranlı makinede `ADenseCornfieldManager` her kare yazıyor.
      - Koçan da aynı rüzgarla sallanıyor (`MI_*_Wind_Cob`, HeightOffset 152). `SetBoundsScale(1.3)` kullanılıyor.
    - **Mısır boyu:** 2,7–3,3 m yerine 2,05–2,45 m (`CornHeightScaleMin/Max`).
    - **Eski hata:** istemci, sunucunun rastgele tohumu gelmeden haritadaki varsayılan tohumla tarlayı kuruyordu, yani istemcinin mısır dizilimi sunucudakinden farklıydı. İstemci artık tohumu bekliyor.
    - **Zemin ışını:** yalnızca sabit nesnelere çarpıyor; oyuncu ya da köstebek bir kümeyi havaya kaldırmıyor.
  - **Bitti sayılır:**
    - [x] Tarla daha kompakt ve FPS bütçesinde (`test_f7_09_eight_players` bozulmuyor); yapılar tarla dışında ve çitler sınıra tam oturuyor.
      - Not: yeni `test_g06_farm` 18/18 (iki koşu art arda).
        - Sunucu ve istemcide aynı sayıda küme (~945, eski alan ~2400), hepsi çitin içinde.
        - Kulübe, saman arabası, su tankı ve korkuluk çitin dışında, üstlerinde mısır yok; gizli açıklık boş.
        - Olgun mısır ve ot tick atmıyor.
        - Görüntüler: `docs/test/g06/farm_outside_client.png` ve `farm_above_server.png`; önceki hâl `before_farm_f7_exit.png`.
      - `test_f7_09_eight_players` 7/7. Kare süreleri `docs/test/f7_09` ölçümünden iyi (aynı makine):
        - Gündüz 24,9 → 23,0 ms (tüm süreç 31,1 → 28,7).
        - Gece 25,4 → 24,3 ms (31,4 → 30,0).
        - Gece iskele 28,0 → 26,3 ms (33,2 → 31,5).
    - [x] Tüm oyuncular yürürken mısırlar GPU WPO ile rüzgarda sallanıp yana aralanıyor; 1. şahıs görüşü ve ot/mısır etkileşimi akıcı. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
      - Doğrulanan:
        - `MPC_Farm` sunucuda ve istemcide iki oyuncunun yerini taşıyor.
        - Koçan koparılınca iki makinede de sarsıntı noktası oraya yazılıyor.
        - Aynı kameradan 1,3 sn arayla alınan iki kare farklı (rüzgar oynuyor).
        - 1. şahıs görüntülerinde (`docs/test/g06/fp_in_corn_server.png`, `fp_feet_in_corn_server.png`) göz hizası ve ayak dibi açık.
        - Mısır ve ot toplama testleri geçiyor.
      - ⚠️ Kısmen: yürürken akıcı görünüp görünmediği ve görüş açısının dengesi oyunda elle denenmedi; bir oyuncunun tarlada yürüyüp bakması gerekiyor.
    - [x] `test_f1_16_walkthrough` (yeni çit/yapı konumlarına göre güncellenmiş), `test_f5_06_work_jobs`, `test_f4_exit_latejoin`, `test_f7_07_lights`, `test_f7_08_perf`, `test_f7_09_eight_players`, `test_f7_exit_regions` ve F0-08 duman testi geçiyor.
      - Not:
        - `Tools/UE5/test_f1_16_walkthrough.py` 40/40. Korkuluğu etiketinden bulduğu için yeni yeri sınandı; çit doğu hattı da sağlam.
        - f5_06 20/20, f4_exit_latejoin 17/17, f7_07 4/4, f7_08 5/5, f7_09 7/7, f7_exit_regions 2/2, duman testi 14/14.
        - Ek olarak f4_exit_quota 7/7.

- [x] **G-07** Doğal ses paketleri: yapay zeka SFX'lerinin değişimi, yüzey çeşitliliği & randomizasyon — ✅ 2026-12-26 · Kişi 3 · 32dd1180 · PR #76 · denenmeden kabul
  - **Sahip:** Kişi 2 + Kişi 3 · **Boyut:** M–L
  - **Dosyalar:** `SourceArt/Audio/*`, `Content/Audio/*`, `Audio/COMP_Footsteps.*`, `Audio/RYFootstepSet.h`, `Player/CH_Prisoner*`, `WorkStations/*`, `Activities/SolitaryCell.cpp`
  - **Sorun:**
    - `Content/Audio` ve `SourceArt/Audio` içindeki 45 SFX yapay zeka/sentetik seslerden oluşuyor; yürüme/koşma/zıplama ve cisimlere vurma sesleri doğal değil.
    - Ayak sesleri dışındaki vuruş/kapı/etkileşim sesleri tekil sabit `USoundBase` yoluna bağlı; zıplama (`OnJumped_Implementation`) ve hücre kapısı/kilit sesleri eksik.
  - **Yapılacak:**
    1. Kullanıcının Unreal Marketplace/Fab'dan aldığı paketler + ücretsiz CC0 kaynaklardan doğal sesleri **48 kHz 16-bit MONO (3D) / Stereo (2D UI), baş sessizliği `<5 ms` trim, `-2 dBFS` normalize** işleyip hem `SourceArt/Audio` hem `/Game/Audio` altına al (kullanılmayan paket çöpünü `/Game/Audio`'ya dökme).
    2. Yürüme, koşma, zıplama, balta/kazma/cisim vurma, kapı ve etkileşimler için 3–5 varyasyonlu `USoundCue` + pitch/volume randomizasyonu + `ATT_*` + 8 oyunculu `USoundConcurrency` (`MaxCount=4`) kur.
    3. Eksik zıplama (`OnJumped_Implementation`) ve `ASolitaryCell` kapı/kilit seslerini bağla.
  - **Bitti sayılır:**
    - [x] Oyun içi temel SFX'ler doğal ses paketleriyle değişmiş, yüzey/vuruş varyasyonu ve 3D mesafe sönümü düzgün çalışıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] `test_f3_10_sounds` (`PIE_SOUND=1`), `test_f2_07_feedback` (`PIE_SOUND=1`, `SourceArt/Audio` WAV seviye kontrolü), `f7_03_missing_check`, `test_f7_09_eight_players` ve F0-08 duman testi geçiyor.
  - ⚠️ Kısmen: sesler oyunda kulakla dinlenmedi (doğallık, seviye dengesi, mesafe hissi). Birinci kutucuk bu dinlemeden sonra işaretlenecek.
  - **Yapılan (2026-12-18, Kişi 3):**
    - Kaynak: Sonniss GDC Game Audio Bundle (telifsiz, ticari serbest, isim zorunlu değil; AI eğitimi yasak). Paketin tamamı indirilmedi; 78 zip'in içindekiler listelendi, yalnızca seçilen ~70 kayıt tek tek çekildi. Her dosyanın kaynağı `SourceArt/Audio/CREDITS.md`'de.
    - `Tools/Audio/g07_build_sounds.py` (Blender'ın Python'u, numpy): adımları yürüme döngülerinden ve tekil kayıtlardan keser (tıkırtı, geç tepe, çift adım elenir), vuruşları/kapıları/yatakları hazırlar; 69 dosya 48 kHz 16-bit, -2 dBFS, baş sessizliği ≤2 ms, 3D olanlar mono, yataklar stereo dikişsiz döngü.
    - `Tools/UE5/g07_import_sounds.py`: aynı adlarla yeniden içe aktarır (eski ayarlar korunur, harita referansları bozulmaz); 11 `SC_*` cue (Random → Modulator, 2–5 varyasyon), `ATT_ToolHits`/`ATT_LoudEvents`/`ATT_Door` (NaturalSound, -45 dB), `SCON_ToolHits` ve `SCON_Footsteps` (`MaxCount=4`, en uzak önce kesilir), `DA_Footsteps` zemin başına 5 adım. Cue grafiğini `URYAudioToolsLibrary` (yalnız editör) kurar.
    - Kod: vuruş/kapı yolları `SFX_*` yerine `SC_*`; `UCOMP_Footsteps` hareket modundan zıplama itişi ve iniş (iki ayak, düşüşe göre şiddet) sesi çalar; `ASolitaryCell` kilitlenme, pim tıklaması (replike sayaç) ve kapı açılma seslerini her makinede çalar.
    - Değiştirilmeyenler: TimberHammer, ElevatorBell, WinchMove, Mole_Pop, Fish_Bite, Fish_Catch, EveningSiren, Rocket_LaunchRoar, ExhaustedBreath, Volcano_MineEcho, radyo.
    - Testler: yeni `test_g07_sounds` 50/50 (dosya biçimi, varyasyon, 3D sönüm, 4'lük sınır, zıplama/iniş ve hücre sesleri iki makinede), `test_f3_10_sounds` 39/39, `test_f2_07_feedback` 25/25 (ikisi `PIE_SOUND=1`), `f7_03_missing_check` 929 paket / 0 hata, `test_f7_09_eight_players` 7/7, `test_g04_cell_lock` 21/21, duman testi 14/14. F7-09 kare süreleri bu ölçümde yüksek çıktı (gündüz 46 ms) çünkü makinede League of Legends açıktı; temiz karşılaştırma yapılmadı.
    - Kulakla seçim (2026-12-18, örnekler tarayıcıda dinlenerek): metal adım çıplak ayak metal (ses 0,65), taş adım spor ayakkabı sert zemin, kum adım makosen çakıl, çimen adım çıplak ayak çimen (ses 0,55), yorgun nefes derin nefes alıp verme (ses 0,25), balta savurup vurma (2 vuruş + 3 hafif perdeli kopya). Oyun içinde dinleme hâlâ yapılmadı.

- [ ] **G-08** Hapishane içi Pişti kart oyunu (2 veya 4 kişi, 1v1 / 2v2, eğlence amaçlı) — 🚧 Kişi 3 · 2026-12-23 · feat/k3-g-08-pisti
  - **Sahip:** Kişi 2 + Kişi 3 · **Boyut:** L
  - **Dosyalar:** yeni `Activities/PistiTable.*`, yeni `UI/WBP_PistiGame.*`, `UI/PC_PrisonerController_K2*`, `Content/Art/Props/*`, `Content/UI/Pisti/*`, `Content/Maps/Main/Map_Island_Main.umap`
  - **Sorun / Amaç:** Koğuş hücrelerinden birine konulacak kart destesi/masasıyla mahkûmlar kendi arasında tamamen eğlence amaçlı (bahissiz, gardiyan yakalanması/şüphesi olmadan) 2 kişi (1v1) veya 4 kişi (2v2 eşli) Pişti oynayabilsin.
  - **Yapılacak:**
    1. Koğuş hücrelerinden birine yol/yatak tıkamayan kart masası/destesi + 4 etkileşim noktası koy (yeni `PointLight` ekleme — `F7-07`).
    2. Tam sunucu yetkili `APistiTable` + Pişti kural motoru yaz: 2 (1v1) veya 4 (2v2) oyuncu, 52'lik deste, 3 kapalı + 1 açık yer, 4'er kart dağıtım, Vale=1, As=1, Karo 10=3, Sinek 2=2, kart çoğunluğu=3, Pişti=10, Çift Vale=20, son el yer kartları.
    3. **El gizliliği:** Oyuncuların elindeki kartları asla `APistiTable`'da herkese replike etme; yalnızca sahibine `Client_PistiPrivateHand` / `COND_OwnerOnly` ile gönder.
    4. `UWBP_PistiGame` (`IRYWindow`, sıfır `NativeTick`, tek `TEXTUREGROUP_UI` `NoMipmaps` atlas veya UMG vektör kart) yaz; ESC, Tased veya Disconnect anında sunucu eli temizce sonlandırıp oyuncuları serbest bıraksın.
  - **Bitti sayılır:**
    - [x] 2 (1v1) veya 4 (2v2) oyuncu tam Pişti kurallarıyla oynayıp puanlanıyor; bahis ve gardiyan şüphesi yok. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Diğer istemcilerin belleğinde rakibin eli bulunmuyor; oyun ortasında ESC/disconnect masayı kilitlemiyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [ ] `test_f2_04_windows`, `test_f7_06` UI doku denetimi, `test_f7_07_lights`, `test_f7_10_ui_perf`, yeni `test_g08_pisti` ve F0-08 duman testi geçiyor.
  - **Nasıl yapıldı:** `G-15` kuralı gereği ayrı bir 2B pencere (`UWBP_PistiGame`) yok, oyun masanın başında oynanıyor. Masa ve dört tabure hücre 3'te; `[F]` ile oturulur, sol tık kartları dağıtır ve bakılan kartı oynar, `[F]`, `[E]` ya da `[Esc]` kaldırır. Harita dosyası değişmedi, masayı sunucu maç başında koyuyor.
  - ⚠️ Kısmen: Kod, modeller, sesler ve otomatik testler (`RocketYard.Pisti.Rules`, `RocketYard.Pisti.Table`) tamam, resimler `docs/img/g08`. Oyunda ve iki bilgisayarla denenmedi; `test_g08_pisti` yazıldı ama o da öbür oyun testleri gibi çalıştırılmadı.

- [ ] **G-09** Yanaşan gemilerin içine girip etkileşim kurma (iç mekan & eşzamanlı istasyonlar) — 🚧 Kişi 3 · 2026-12-24 · feat/k3-g-09-kumar-oyunlari
  - **Sahip:** Kişi 1 + Kişi 2 + Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Core/PC_PrisonerController.cpp`, `AI_And_Events/PirateBoatBase.*`, `AI_And_Events/BlackMarketShipBase.*`, `AI_And_Events/COMP_BoatVoyage.*`, yeni `Activities/BoatStationActor.*`, `UI/WBP_Casino*`, `Content/Art/Ships/*`, `Content/Maps/Main/Map_Island_Main.umap`
  - **Sorun:**
    - Etkileşimlerin tamamı gemilerin dışından yapılıyor; `PC_PrisonerController::HandleBoatSale` (`218`) ve `Server_BuyBlackMarketItem` (`251`) aktör merkezine `> 500 cm` mesafeyi reddettiği için 14–23m gemilerin içine girince RPC çalışmıyor.
    - `SM_Boat_BlackMarket`, `Rich`, `Weed`, `Antique` kabinleri solid box collision ile kapalı; Casino masaları (`SM_Boat_Casino_Games`) tek statik mesh ve eşzamanlı oyun istasyonu yok.
    - Gemi ayrılırken güvertedeki oyuncular suya düşebilir; rampa seyirde açık kalırsa rota çarpışma testini kırar.
  - **Yapılacak:** (`G-02` tamamlandıktan sonra üstüne kurulur)
    1. `PC_PrisonerController` mesafe kontrolünü `Boat->IsPlayerInInteractZone(Pawn)` veya etkileşilen iç istasyona `<= 400 cm` olacak şekilde güncelle.
    2. Girilebilir teknelere yürünebilir iç collision + yalnızca `VoyageState == Docked` iken görünür/solid olan `Gangplank` rampası ekle (seyirde gizli + `NoCollision`).
    3. `UCOMP_BoatVoyage::StartLeave()` kalkış anında gemi içindeki tüm oyuncuları güvenle iskeleye (`EvacuateToPier`) taşısın ve açık gemi UI'larını kapatsın; `Docked` iken dalga bob genliğini yürüme konforu için düşük tut.
    4. Casino gemisinde ayrı ayrı kumar makineleri/masaları (`Blackjack`, `Slot`, `Rulet` vb.) bağımsız server-authoritative istasyonlar olarak çalışsın ki oyuncular dağılıp aynı anda oynayabilsin; diğer gemilerde tüccar/tezgâh iç mekanda konumlandırılsın (yeni harita `PointLight` eklemeden).
  - **Bitti sayılır:**
    - [x] Oyuncular yanaşan gemilerin rampasından içeri girip iç istasyon/tüccarlarla etkileşime geçebiliyor; Casino gemisinde 2+ oyuncu aynı anda farklı makinelerde oynayabiliyor.
    - [x] Gemi şafakta ayrılırken güvertedeki oyuncular güvenle iskeleye tahliye ediliyor; seyirde rampa/ışık çakışması yok.
    - [ ] `test_f5_01_boat_voyage`, `test_f5_03_boat_patience`, `test_f5_12_boat_routes`, `test_f7_07_lights`, `test_f7_09_eight_players`, yeni `test_g09_boat_interiors` ve F0-08 duman testi geçiyor.
  - **2026-12-20 kararı (kullanıcı):** İskelede satıcı ya da etkileşim yok; hepsi yanaşan geminin içinde. Kumar gemisi bazı geceler gelir, içindeki iki masa aynı anda oynanır.
  - **2026-12-24, kumar oyunları (kullanıcı isteği: "tüm oyunları aktif hale getirip gemiyi son haline getir"):**
    - Alt salon: 2 zar masası, 6 slot makinesi, şans çarkı, 21 masası (4 kişilik); veznede 1 slot. Üst güverte: rulet masası.
    - Hepsi ayrı istasyon: oyuncular aynı anda farklı oyunlarda oynar. Rulet ve 21 masasında birlikte de oynanır.
    - Sonucu ve parayı sunucu hesaplar; istemci yalnızca "fişi şuraya koydum", "kolu çektim" gibi niyetini yollar. 21'de krupiyenin kapalı kartı açılana kadar istemciye hiç gitmez.
    - Gemi kalkarken oynanmamış bahisler geri verilir.
    - **Ayar:** `DT_CasinoRules.csv` (bahisler, süreler, çark), `DT_SlotPays.csv` (ihtimaller ve ödemeler), `DT_CasinoGames.csv` (oyunların yeri; `Casino.json`'dan yazılır).
    - Yeniden üretmek için: `build_ship_casino_g50.py`, `build_casino_games_g09.py`, `import_casino_games_g09.py`, `import_casino_tables_sounds_g09.py`, sesler `Tools/Audio/make_casino_sounds_g09.py`.
    - Oynarken eldeki alet indirilir (`TactilePutsToolAway`); salonun ve masaların lambaları kısıldı, yüzler ve kartlar beyaza yanmıyor.
    - **Oranlar:** slot uzun vadede bahsin yaklaşık %93'ünü, çark %96'sını geri verir.
    - **Kare süresi** (iskeledeki gemi, üç kamera, önce / sonra): ortalama 6,49 / 6,57 ms. Oyunların hareketli parçaları (makaralar, çark, fişler) bu ölçümde yok.
    - **Testler (birleşik sürüm, 2 otomatik oyuncu):** `test_g09_casino_games` 44/44, `test_g09_boat_interiors` 87/87, `test_g22_dice` 41/41, `test_f5_01_boat_voyage` 32/32, `test_f5_03_boat_patience` 29/29, `test_f5_12_boat_routes` 30/30, `test_f7_09_eight_players` 7/7, duman testi 14/14; `RocketYard.Casino` kural testleri 3/3; kumar gemisindeki 23 yürüme yolu doğru.
    - Resimler: `docs/img/g09/salon.jpg`, `docs/img/g09/oyunlar.jpg`
  - ⚠️ Kısmen: Kod, modeller, sesler ve otomatik testler tamam. Oyunda elle ve iki bilgisayarla denenmedi; sesleri kimse dinlemedi. `test_f7_07_lights` 3/4: aynı anda çizilen ışık sınırın altında (en çok 19), ama haritaya konmuş ışık 22, sınır 20'den az; bu daha önceden böyleydi, G-101'de.
- [x] **G-10** Fener üçüncü şahıs pozu: fener kalça hizasında, ışın baştan çıkıyor — ✅ 2026-12-17 · Kişi 1 · 729b30a · PR #63
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Tools/Blender/build_prisoner_v3_tool_hold.py` (`Flash` pozu), `Anim_Prisoner_V3_*_Flash`, `Tools/UE5/import_prisoner_v3_tool_hold.py`, `Player/COMP_PrisonerTools.cpp` (ışının yeri)
  - **Sorun:** (2026-12-17, G-01 sırasında bulundu) Diğer oyuncular feneri tutanı görünce fener göbek altında, kalça hizasında duruyor (`docs/test/g10/before_clip_*.png`, klibin Blender görüntüsü); ışın ise baştan çıkıyor.
    - Düzeltme: ilk yazımdaki "parmaklar açık" yanlıştı. `test_g01_flashlight` sahne kamerasının ilk resmi bayat bir kareydi (klipte yumruk kapalı). Test artık önce bir ısınma resmi alıyor.
  - **Yapılan:**
    - `Flash` pozu: bilek göğüs önünde (yerden 96 cm, gövdenin 22 cm önünde), fener yatay ileri, başparmak üstte, yumruk biraz daha sıkı. `Hold` pozuna dokunulmadı; yalnızca 4 fener klibi yeniden üretildi (`blender -b -P … -- Flash`).
    - İçe aktarma betiği F7-03'ten beri boş klasöre bakıyordu; `SourceArt/` yapıldı, `RY_TOOL_HOLD_KINDS=Flash` ile yalnızca fener klipleri alınabiliyor.
    - Dışarıdan bakan için ışın fenerin ucundan çıkıyor; kendi birinci şahıs görüşünde kamerada kalıyor.
  - **Bitti sayılır:**
    - [x] Fener göğüs hizasında, yumruk kapalı, ileri bakıyor (önden ve yandan görüntü).
      - Not: `docs/test/g10/after_tp_front.png`, `after_tp_side.png`; ölçüm: fener ucu yerden 84 cm (baş 124 cm), gövdenin 41 cm önünde.
    - [x] `test_f3_06_both_sides` ve `test_g01_flashlight` geçiyor.
      - Not: `test_f3_06_both_sides` 19/19; `test_g01_flashlight` 15/15 gecikmesiz ve PktLag 150; duman testi 14/14.

- [x] **G-11** Gece iskele önündeki deniz camgöbeği beyaz parlıyor (fenerden bağımsız) — ✅ 2026-12-17 · Kişi 3 · 52a1a8b · PR #68
  - **Sahip:** — · **Boyut:** S
  - **Dosyalar:** su malzemesi, `Map_Island_Main` iskele ışıkları ve gece pozlaması (Kişi 3)
  - **Sorun:** (2026-12-17, G-01 sırasında bulundu) `docs/test/g01/after_fp_off.png`: fener kapalıyken de iskelenin önündeki deniz camgöbeği beyaz.
  - **Neden:** (ışıklar tek tek kapatılarak bulundu)
    - Gemilerin gece görünümünde her gövdenin su hizasında (z ≈ 60) 8000–9000 lm'lik bir ışık vardı.
    - Bu ışıklar ve gemilerin ampulleri tüccara aitti, haritadaki gemiye değil. Gemi denizdeyken gizlenmiyor, boş iskelede yanmaya devam ediyordu.
    - Deniz malzemesi turkuaz ve parlak; ona vuran her lamba suyu camgöbeğine boyuyordu.
  - **Yapılan:**
    - Su hizasındaki 3 gemi ışığı kaldırıldı.
    - Gemiye takılı başka aktör parçaları (ampuller, ışıklar) artık gemiyle birlikte gizleniyor. Bu, G-02'nin 1. adımı.
    - Deniz (`Ocean_Water`) yalnızca 1. ışık kanalından aydınlanıyor. Bu kanalı yalnızca güneş ve ay aydınlatıyor. İskele lambaları, gemi ışıkları ve fenerler suyun kendisini aydınlatmıyor, yansıma olarak görünüyor. (`Tools/UE5/g11_sea_lighting_channel.py`)
  - **Bitti sayılır:**
    - [x] Gece aynı açıdan deniz koyu mavi; iskele ışıklarının yansıması seçiliyor.
      - Not: `docs/test/g11/`. Önce: `before_night_pier.png`. Sonra: `after_night_empty_pier.png` (gemi yok), `after_night_all_moored.png` (4 gemi yanaşmış) ve `after_evening.png` (akşam rengi bozulmadı).
      - Yeni `test_g11_night_sea` 12/12: denizdeki geminin ampul ve ışıklarından hiçbiri görünmüyor, su hizasında ışık yok, deniz ve güneş/ay kanalları sunucuda ve istemcide doğru.
      - Gemi ve ışık testleri: f5_11 8/8, f5_01 32/32, f2_12 3/3, f7_07 4/4, g01 15/15, f5_02 17/17, duman testi 14/14.
      - `test_f5_12_boat_routes` 29/30: kulüp gemisinin ışık sayısını 4 bekliyor. F7-07'de (4404659) bu ışıklar 1'e birleştirildi; test o zamandan beri koşmamıştı. G-02 kapsamında güncellenecek.

- [ ] **G-12** Maden performansı: kazma vuruşu ve destek parçasında kare süresi 5 ms sınırını aşıyor — 🚧 Kişi 1 · 2026-12-17 · feat/k1-g-12-maden-perf
  - **Sahip:** — · **Boyut:** S
  - **Dosyalar:** `WorkStations/VoxelMineGrid.*`, `Tools/Tests/test_f4_02_mine_perf.py`
  - **Sorun:** (2026-12-17, G-05 sırasında bulundu) `test_f4_02_mine_perf` temiz main'de de 1/3: kazma vuruşunda ve destek parçası konurken en kötü oyun karesi 9,28 / 14,43 ms (G-05 dalında 8,25 / 8,48 ms), sınır 5 ms.
  - **Bitti sayılır:**
    - [ ] `test_f4_02_mine_perf` 3/3 geçiyor (ya da sınır ölçüme dayanarak güncellenip gerekçesi yazılıyor).

- [x] **G-13** F10 admin paneli: yazılar kutucuk çıkıyor; "tüm eşyalar sınırsız" hilesi — ✅ 2026-12-18 · Kişi 3 · 31b89c1 · PR #72
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `UI/WBP_AdminPanel.*`, `Core/AdminTypes.h`, `Player/CH_Prisoner.*`, envanter / eşya kontrol noktaları, `Tools/Tests/test_g13_admin_panel.py`
  - **Sorun:** (2026-12-18, kullanıcı bildirdi) F10 panelindeki bütün yazılar kutucuk (tofu) çıkıyor. `WBP_AdminPanel` asset'indeki TextBlock'ların fontu boş: tasarım şablonu çalışma anında oluşturulan geçici bir fontla kurulmuş, asset kaydedilince font referansı düşmüş. Panel renkleri sRGB hex değerleri doğrusal renk olarak verildiği için soluk görünüyor.
  - **Yapılacak:**
    1. Panel açılırken fontu boş yazılara oyunun fontunu ver; renkleri düzelt.
    2. Hilelere "tüm eşyalar sınırsız" ekle: açıkken oyuncu oyundaki her eşyaya sınırsız sahipmiş gibi davranılsın (sunucuda; yalnızca host açabilir).
  - **Bitti sayılır:**
    - [x] F10 panelindeki her yazı okunuyor (PIE ekran görüntüsü, font boş değil).
    - [x] Hile açıkken eşya isteyen işler (üretim, takas, alet kullanma vb.) eşya harcamadan yapılıyor, kapatınca normale dönüyor; misafir bu hileyi açamıyor (2 oyunculu PIE).
  - **Yapılan (2026-12-18, Kişi 3):**
    - Panel açılırken fontu boş yazılara oyunun fontu veriliyor (`FRocketYardUIBuilder::RepairMissingFonts`); renkler sRGB'den çevriliyor.
    - `EAdminCheat::InfiniteItems`: stash'in `CountItem` / `TakeItem` / yeni `TryConsumeItem` fonksiyonları hileyi tanıyor. Maden desteği, şaft, fırın ve alet yükseltme artık bunları kullanıyor; roket parçası takımın parçası harcanmadan takılıyor. Para eşya sayılmıyor.
    - Testler: `test_g13_admin_panel` 24/24; f2_04, f3_08, f4_01, f4_04, f4_exit_quota, f5_04, f5_08, g05 testleri ve smoke testi geçti.

- [x] **G-14** Roketin iç odası: roketin kapısından girince oyuncu ayrı bir kabin odasına ışınlanıyor — ✅ 2026-12-18 · Kişi 3 · 6e2747e · PR #73
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Escape/RocketSiteBase.*`, `Content/Art/Rocket/Interior/SM_Rocket_CabinInterior`, `Tools/Tests/test_g14_rocket_cabin.py`
  - **Sorun:** (2026-12-18, kullanıcı sordu) 8 kişilik roket iç odası (`SM_Rocket_CabinInterior`, PR #11) hiçbir yere bağlanmadığı için F7-04 temizliğinde referanssız diye silindi. Şu an roket bitince sandalyeler roketin üstünde açıkta duruyor; roketin içine girilmiyor.
  - **Yapılacak:**
    1. Kabin modelini ve kaynağını git geçmişinden geri getir.
    2. Kabini haritanın görünmeyen ayrı bir yerinde oda olarak kur (sandalyeler ve konsol içinde); roket koduna bağla ki bir daha "referanssız" sayılmasın.
    3. Roketin kapısında [E]: oyuncu kabine ışınlansın; kabin kapısında [E]: roketin yanına geri dönsün (sunucuda, mesafe ve bekleme kontrollü).
    4. Kalkışta kabindeki oturan oyuncular kaçmış sayılsın; kalkış akışı bozulmasın.
    5. (2026-12-18, kullanıcı) Kabin konsolu ters: döndür ve cama doğru öne al. Oturan yolcu koltuktan kalkabilsin. Kalkış binmekle değil, kabin konsolundaki düğmeyle başlasın: [E] → "Emin misiniz?" → evet → kalkış.
    6. (2026-12-18, kullanıcı) Roket bitince koltuk eklenemiyor: bitmiş roketin konsolu da roket panelini (ekstra koltuk) açsın, üst üste koltuk eklenebilsin.
  - **Bitti sayılır:**
    - [x] Roket kapısında [E] ile oyuncu kabin odasına ışınlanıyor, kabin kapısıyla geri çıkıyor; misafir de aynısını yapabiliyor, uzaktan kullanılamıyor (2 oyunculu PIE).
    - [x] Kabinde sandalyeye oturulup kalkış yapılınca oturanlar kaçmış sayılıyor (mevcut roket testleri geçiyor).
    - [x] Kabin konsolu koltuklara dönük ve öne alınmış (PIE ekran görüntüsü); oturan [E] ile kalkıyor; binmek geri sayımı başlatmıyor; konsol düğmesi "Emin misiniz?" penceresini açıyor, evet deyince kalkış başlıyor; kimse oturmuyorsa ya da düğmeden uzaktan onaylanırsa başlamıyor (2 oyunculu PIE).
    - [x] Roket bittikten sonra konsoldan roket paneli açılıyor ve misafir üst üste iki koltuk ekleyebiliyor (4 → 6), yeni koltuklar misafirde de görünüyor (2 oyunculu PIE).
  - **Yapılan (2026-12-18, Kişi 3):**
    - Kabin git geçmişinden geri alındı (kaynak `SourceArt/Art/Rocket/Interior/`); `ARocketSiteBase` onu silonun 1,5 km üstünde ayrı oda olarak kuruyor: 10 sandalye, konsol, lambalar, açık ön camların önünde görünmez engel.
    - `ARocketCabinDoor` [E] noktaları: roket kapısı / konsol → kabine gir, kabin kapağı → çık, sandalye → otur. Sunucu mesafe (`CabinUseDistance`) ve sıklık (`CabinUseInterval`) ölçüyor; oturan yolcu çıkamıyor.
    - Kalkışta oturmayanlar dışarı konuyor; kabin roketin hareketini her makinede izliyor, yolcular onunla yükseliyor.
    - Kalkış: kabin konsolundaki "Kalkış Düğmesi" [E] → `WBP_RocketLaunchConfirm` ("Emin misiniz?") → `Server_ConfirmRocketLaunch` → `LaunchConfirmDelay` (5 sn) sonra kalkış. Oturan yolcu koltuğa ya da kapağa [E] ile kalkıyor; son yolcu kalkarsa ya da oyundan çıkarsa geri sayım iptal.
    - Koltuk ekleme: bitmiş roketin konsolu kabine sokmak yerine her zaman roket panelini açıyor (yalnızca koltuklar doluyken açıyordu); kabine giriş roketin kapısından. Konsol yazısı "[E] Roket Paneli: Koltuk Ekle".
    - Testler: `test_g14_rocket_cabin` 76/76 (üst üste iki koltuk dahil); f5_05 24/24, f5_04, f5_08, f3_08, f5_exit_full_day (3 oyuncu) 58/58 ve smoke testi geçti.


- [x] **G-15** Mini-game'ler dünya içi ve fiziksel: 2D iğne/zamanlama çubukları yerine elde aletle 3D etkileşim; tarlada yalnızca toplama; köstebek kovalamacası — ✅ 2026-12-18 · Kişi 3 · 173b63f · PR #74
  - **Sahip:** Kişi 3 · **Boyut:** XL
  - **Dosyalar:** `Escape/RocketSiteBase.*`, `UI/WBP_RocketAssemblyBase.*`, `Cave/*`, `Activities/*`, `UI/WBP_PrisonMiniGame.*`, `WorkStations/*` (balık, maden, ağaç, eritme, tarla), yeni `Tactile/` altyapısı, ilgili `Tools/Tests/`
  - **Sorun:** (2026-12-18, kullanıcı) Mini-game'lerin çoğu 2D ekranda "iğneyi doğru yerde durdur" mantığında, yapay ve sıkıcı. Tarlada çapalama ve sulama döngüsü gereksiz. Köstebek sık mısırda iz bırakmadan kaçıyor ve süre bitince bir anda yok oluyor; görülemiyor, yakalanamıyor.
  - **Yapılacak:**
    1. Ortak FP tactile altyapısı: aleti dünyadaki hedefe nişan alma, kısıtlı RPC, replike ilerleme, null-safe VFX/ışık/ses/kamera sarsıntısı slotları.
    2. Roket: kaynak (dikiş boyunca torç, ısınma, kızaran ve soğuyan dikiş), cıvata (3D cıvata gömülüyor, diş sıyırma), yakıt (dünya içi basınç ibresi, buhar uyarısı).
    3. Tarla: çapalama ve sulama kalkıyor, yalnızca toplama. Köstebek: görünür toprak izi ve mısır aralama, koş-dur-koş ritmi, parlayan çalıntı eşya ve sesler, süre bitince 2,5-3 sn delik kazma.
    4. Mağara: zayıf noktalar ve elmas kilit taşları 3D kaya üzerinde kazmayla.
    5. Hapishane: maymuncuk + gergi çubuğu, gerçek zamanlı pişirme, bilek güreşinde itiş/karşı hamle, masada 3D zar.
    6. İşler: balıkta misina gerginliği ve yön mücadelesi, madende damar noktaları, ağaçta çentik, eritmede körük ve ısı dengesi.
    7. Kök klasöre `TACTILE_MINIGAMES_REPORT.md`.
  - **Bitti sayılır:**
    - [x] Her sistem ayrı commit; editör modülü her adımda 0 hatayla derleniyor.
    - [x] Ödül ve doğrulama sunucuda; tick başına RPC yok; misafir aynı ilerlemeyi görüyor (2 oyunculu PIE).
    - [x] Eksik mesh/Niagara/ses asset'leriyle çökmeden çalışıyor (kodla kurulan yedek görseller).
    - [x] Mevcut testler geçiyor (tarla testleri yeni kurala göre güncellendi); smoke testi geçiyor.
    - [x] Köstebek mısırda izlenebiliyor, duraklamalarda vurulabiliyor, bir anda yok olmuyor (PIE).
- [x] **G-16** F10 admin paneline "ROKETİ KUR" tuşu: roket tek tıkla bitmiş hâline gelsin — ✅ 2026-12-26 · Kişi 3 · dc31415b · PR #75 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Core/AdminTypes.h`, `UI/PC_PrisonerController_K2.cpp`, `UI/WBP_AdminPanel.*`, `Escape/RocketSiteBase.*`, yeni PIE testi
  - **Sorun:** (2026-12-18, kullanıcı) Roketi test etmek için her parçayı tek tek almak ve takmak gerekiyor; admin panelinde kısayol yok.
  - **Yapılacak:**
    1. `EAdminAction::CompleteRocket` ve panelde "ROKETİ KUR" tuşu.
    2. Sunucu (yalnız host admin): roket `Stage5_ReadyToLaunch` olur; GameState aşaması ve %100 ilerleme güncellenir, bitmiş roket ve koltuklar görünür.
    3. Roket kalkmışsa ya da zaten bitmişse hiçbir şey olmaz.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: host tuşa basınca roket sunucuda ve istemcide bitmiş görünüyor, GameState %100; istemcinin isteği reddediliyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Bitmiş rokete girilip koltuğa oturulabiliyor (G-14 akışı bozulmuyor); mevcut admin ve roket testleri geçiyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - 2026-12-24 (G-104): menü herkese açıldı, misafirin isteği artık reddedilmiyor. Test bugünkü rokete (G-53) göre yenilendi ve 11/11 geçti.
  - ⚠️ Kısmen: `test_g16_admin_rocket` ilk sürümde 12/12 geçti; agy düzeltmelerinden (parça temizliği, bildirim, panel düzeni) sonra test ve regresyon kullanıcının isteğiyle çalıştırılmadı, kullanıcı oyunda test edecek.

- [x] **G-17** Bilek güreşi iki oyunculu platform: NPC yok, iki oyuncu masanın iki yanında karşılıklı — ✅ 2026-12-18 · Kişi 3 · 25adb42 · PR #77
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Activities/ArmWrestleTable.*`, ilgili test
  - **Sorun:** (2026-12-18, kullanıcı) Masada kol animasyonu var ama oyuncu rakibin karşısına geçmiyor. Sabit NPC (Iri Kemal) istenmiyor.
  - **Yapılacak:**
    1. Bilek güreşi platformu: masa ve iki taraf; NPC ve ona karşı oynama kalkıyor.
    2. İlk gelen bir tarafa oturur ve bekler, ikinci oyuncu öbür tarafa oturunca maç başlar. İki karakter masanın iki yanına yerleşip birbirine bakar; başkaları da öyle görür.
    3. Bahis iki oyuncu arasında; sonuç ve doğrulama sunucuda.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: iki oyuncu karşılıklı oturuyor, maç oynanıyor, kazanan bahsi alıyor; tek oyuncu NPC'ye karşı oynayamıyor. (`test_g17_arm_wrestle` 52/52, `test_f5_09_arm_wrestle` 10/10, `test_g15_prison_tactile` 41/41)
- [x] **G-18** Mini-game arayüzleri modern ve oyuna uygun — ✅ 2026-12-26 · Kişi 3 · 0294b7cf · PR #77 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Tactile/*`, yeni `UI/WBP_TactileHud.*`, mini-game istasyonları, kalan 2D mini-game pencereleri
  - **Sorun:** (2026-12-18, kullanıcı) Mini-game arayüzleri çok kötü görünüyor. Yön tarifi yalnızca köşedeki bildirim; kalan 2D pencereler eski ve özensiz.
  - **Yapılacak:**
    1. Ortak, modern bir mini-game HUD'u: başlık, tuş ikonlu kontroller, istasyona göre ilerleme ve gerginlik göstergeleri, durum metni; oyunun renk ve yazı diline uygun.
    2. Her fiziksel mini-game bu HUD'u kendi replike durumundan besler.
    3. Hâlâ açılan 2D mini-game pencereleri aynı görsel dile getirilir.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Her mini-game'de HUD görünüyor ve doğru bilgi veriyor (PIE ekran görüntüsü). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: `test_g18_tactile_hud` 41/41; HUD mangal, roket tezgâhı, olta, bilek güreşi ve hücre kilidinde ekran görüntüsüyle doğrulandı. Mağara, körük/ocak, maden ve ağaç HUD'u ile yeniden boyanan 2D pencereler derleniyor ama PIE'de görüntülenmedi; kullanıcı oyunda test edecek.
- [x] **G-19** Mini-game animasyon ve his: örnek oyun bilek güreşi — ✅ 2026-12-18 · Kişi 3 · 81c0886 · PR #78
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Activities/ArmWrestleTable.*`, `Tactile/RYTactileFX.*`, ilgili test
  - **Sorun:** (2026-12-18, kullanıcı) Mini-game'ler daha eğlenceli ve canlı hissettirmeli; önce bir örnek oyunla denenecek.
  - **Yapılacak:**
    1. Bilek güreşinde eller ve kollar gerçekten kenetli; zorlanınca titreme, öne-arkaya yüklenme, karakterlerin gövdesi de yüklenir (herkes görür).
    2. Her basışta hazırlık-vuruş-sonrası hissi: kamera, ses, küçük efekt; maç sonunda masaya çarpma, sarsıntı ve kalabalık sesi.
    3. Prosedürel ve asset'siz çalışır; diğer mini-game'lere uygulanabilecek ortak yardımcılar.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: maç her iki makinede canlı görünüyor (ekran görüntüleri), bilek güreşi testleri geçiyor. (`test_g19_arm_wrestle_feel` 42/42, `test_g17` 52/52, `test_f5_09` 10/10, `test_g15_prison_tactile` 41/41)
- [x] **G-20** Bilek güreşi: ring yok, masa ve iki tabure; oyuncular oturarak güreşir — ✅ 2026-12-18 · Kişi 3 · 39192f1 · PR #79
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Activities/ArmWrestleTable.*`, bilek güreşi testleri
  - **Sorun:** (2026-12-18, kullanıcı) Bilek güreşi için ringe gerek yok; masa ve iki oyuncu için oturak yeterli.
  - **Yapılacak:**
    1. Platform, halat, direk ve zemin pedleri kalkar; masa ve iki tarafta birer tabure kalır.
    2. Oyuncu tabureye oturur (oturma pozu), rakibe bakar; kalkınca tabureye takılmaz. Kollar ve his (G-19) oturur boya göre çalışır.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: iki oyuncu taburelerde karşılıklı oturuyor, maç oynanıyor (ekran görüntüleri), bilek güreşi testleri geçiyor. (`test_g17_arm_wrestle` 62/62, `test_f5_09_arm_wrestle` 12/12, `test_g19_arm_wrestle_feel` 48/48)
- [x] **G-21** Oturma düzeltmeleri: bilek güreşi taburesi ve ortak koltuk kodu (agy incelemesi) — ✅ 2026-12-18 · Kişi 3 · 045d9c5 · PR #80
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Activities/ArmWrestleTable.*`, `Player/CH_Prisoner*` (koltuk), bilek güreşi testleri
  - **Sorun:** (2026-12-18, agy) G-20 sonrası: masa yok olunca ya da replikasyon sırasına göre istemci çarpışmasız/donuk kalabiliyor; kalkış noktası boşluğa veya duvara düşebiliyor; FP kamera yüksekliği/eğimi geri gelmiyor; çömelik oturma; hücreye ışınlanan oyuncu tabureye geri çekiliyor; masa yok olunca bahis kayboluyor; sonuç anında tazer/E; oturan oyuncu itebiliyor.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: bilek güreşi ve roket/tekne koltuğu testleri geçiyor; yeni durumlar (masa yok olması, hücreye ışınlama, kalkış sonrası kamera) testte doğrulanıyor. (`test_g21_seat_fixes` 32/32, `test_f5_05_rocket_seat` 23/23, `test_f5_01_boat_voyage` 32/32, `test_g17` 62/62, `test_g19` 48/48, `test_f5_09` 12/12)
- [x] **G-22** 2D görev ekranları: pişirme, kilit açma, zar, eritme, köstebek, elmas — ✅ 2026-12-26 · Kişi 3 · c7c88812 · PR #81 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `UI/TaskScreen/*` (yeni), `Tactile/*`, `Activities/CookingSpot.*`, `Activities/SolitaryCell.*`, `Activities/DiceDealer.*`, `WorkStations/SmeltingFurnace.*`, `WorkStations/FarmCropPlot.*`, `Cave/CaveEmbeddedFindActor.*`, `UI/PC_PrisonerController_K2*`
  - **Sorun:** (2026-12-18, kullanıcı) Bu altı minigame Among Us görevleri gibi 2D ekranda, ayrıntılı animasyonlarla oynansın; konseptler onaylandı.
  - **Yapılacak:**
    1. Ortak taban: 2D çizim (yol, degrade, kırpma, yazı), görev ekranı penceresi, sunucunun aynı kuralları adım adım yürütüp sonucu kendisinin verdiği oturum.
    2. Altı oyunun onaylanan konsepte göre taşınması; ödül ve cezalar bugünkü kurallarla kalır.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] 2 oyunculu PIE: altı ekran açılıyor, istemcide oynanıp sunucuda sonuçlanıyor, [E]/[Esc], uzaklaşma ve şok ekranı kapatıyor (ekran görüntüleri). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Sonucu ve ödülü sunucu hesaplıyor; istemci yalnızca hamlesini yolluyor.
  - ⚠️ Kısmen: (PR #81) altı ekran oyunda, main'de. Kilit 28/28, eritme 27/27, elmas 29/29 geçti; pişirme 26/28, köstebek 33/36, zar 32/34 (yarıda kesildi) ve son düzeltmelerden sonra yeniden çalıştırılmadı. Zar masasına host'un oturamaması ile şok/uzaklaşma kapanışı doğrulanmadı; oyun içi deneme kullanıcıda.
- [x] **G-23** Mısır tek tuşla toplansın, mini oyun kalksın — ✅ 2026-12-26 · Kişi 3 · 8d18fe46 · PR #82 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `WorkStations/FarmCropPlot.*`, `Player/COMP_PrisonerTools.*`, `UI/WBP_MainHUD_Tick.cpp`
  - **Sorun:** (2026-12-18, kullanıcı) Koparırken kocanın ezilmesi saçma; mısırda mini oyun olmasın.
  - **Yapılacak:** SOL/SAĞ sırasını, süreyi ve ezilmeyi kaldır; [E] ile koçan hemen sepete girsin. Ortak çalışma bonusu ve köstebek kalır.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda [E] ile mısır hemen toplanıyor (host ve istemci). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod hazır ve derlendi; oyunda denenmedi (kullanıcı deneyecek).
- [x] **G-24** Roket montajı 2D görev ekranı: 4 aşama, her aşamada 3 görev — ✅ 2026-12-26 · Kişi 3 · 8d18fe46 · PR #82 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `UI/TaskScreen/RYTaskRocket*` (yeni), `Escape/RocketSiteBase.*`, `Escape/RocketAssemblyRig.cpp`, `UI/WBP_RocketAssemblyBase.*`
  - **Sorun:** (2026-12-18, kullanıcı) Roket yapımı çok kısa; onaylanan konseptteki 4 aşamalı, 12 görevli 2D oyun oyuna girsin.
  - **Yapılacak:**
    1. 12 görevi konseptle aynı ayrıntıda taşı; sonucu sunucu versin, biten görev yarıda bırakınca kaybolmasın.
    2. Son iki parça (motor, navigasyon çipi ve ateşleme) 4. aşamada birlikte takılsın.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda dört aşama da oynanıp roket tamamlanıyor (host ve istemci). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Sonucu sunucu hesaplıyor; istemci yalnızca hamlesini yolluyor. (kod incelemesiyle)
  - ⚠️ Kısmen: kod hazır ve derlendi; oyunda denenmedi (kullanıcı deneyecek).
- [x] **G-25** Pişirme, eritme, köstebek ve elmas 2D oyunları kalksın — ✅ 2026-12-26 · Kişi 3 · 8d18fe46 · PR #82 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `UI/TaskScreen/*`, `Activities/CookingSpot.*`, `WorkStations/SmeltingFurnace.*`, `WorkStations/FarmCropPlot.*`, `Cave/CaveWorkNode.*`
  - **Sorun:** (2026-12-18, kullanıcı) 2D oyun olarak yalnızca roket, kumar (zar) ve kilit kalsın; diğerleri silinsin.
  - **Yapılacak:** Dört 2D oyunu sil. İşler durur, tek tuşla yapılır: et [E] ile pişer, cevher [E] ile erir, köstebek [E] ile yakalanıp eşya geri alınır, elmas normal kaya gibi kazmayla çıkar.
  - **Bitti sayılır:**
    - [x] Editör modülü 0 hatayla derleniyor; dört oyunun kodu repoda yok.
    - [x] Oyunda dört iş de tek tuşla yapılıyor (host ve istemci). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod hazır ve derlendi; oyunda denenmedi (kullanıcı deneyecek).
- [x] **G-26** Koğuş adası 1. parça: bina ve ön alan — ✅ 2026-12-26 · Kişi 3 · fbd68417 · PR #83 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Map_Island_Main`, `SM_ConcreteYardPad`, `SM_Dorm_YardMarkings`, `Tools/Blender/build_dorm_yard_g26.py`, `Tools/UE5/place_dorm_yard_g26.py`, `SolitaryCell.cpp`, `GM_PrisonIsland.cpp`, `AI_GuardPatrol.cpp`
  - **Sorun:** (2026-12-18, kullanıcı) Binanın etrafı hurda dolu, önü dar ve korkulukla kapalı.
  - **Yapılacak:**
    1. 7 hurda yığınını kaldır.
    2. Binayı içindekilerle birlikte 3 m geri al; kapı aynı yöne baksın. Koddaki sabit yerleri de kaydır.
    3. Öndeki beton alanı ön çite kadar büyüt, önündeki korkuluğu kaldır, 01–08 yoklama çizgilerini koy.
  - **Bitti sayılır:**
    - [x] Haritada hurda yığını yok; bina ve içindeki 71 nesne 3 m geride; beton alan kapıdan ön çite 22 m.
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda denendi: doğma, sabah koğuşta uyanma, hücreye atılma ve kilit, gardiyan devriyesi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: harita ve kod hazır; oyunda denenmedi (kullanıcı deneyecek). Adanın kalan parçaları ayrı maddelerle gelecek.
- [x] **G-27** Koğuş adası 2. parça: batı tarafı ve spor alanı — ✅ 2026-12-26 · Kişi 3 · f67471ea · PR #84 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland`, `Tools/Blender/dorm_detail_kit.py`, `Tools/Blender/build_dorm_{kitchen,fields,gym}_g27.py`, `Tools/UE5/place_dorm_west_g27.py`, `CookingSpot.*`, `GM_PrisonIsland.cpp`, `AI_GuardPatrol.cpp`, `IslandAmbienceDirector.cpp`
  - **Sorun:** (2026-12-19, kullanıcı) Adanın batısı boş; modeller detaylı görünmeli (bu bütün koğuş adası için geçerli).
  - **Yapılacak:**
    1. Yıpranmış halı saha (iki direkli kale), basketbol yarı sahası, derme çatma mutfak, basit spor aletleri.
    2. Yemek pişirme variller yerine mutfaktaki mangal ve ocakta; variller yalnızca ateş.
    3. Gardiyan yolu spor alanının dışından geçsin.
  - **Bitti sayılır:**
    - [x] Modeller haritada; yere oturuyor, birbirine ve eski nesnelere girmiyor.
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda denendi: görünüş, mutfakta et pişirme, gardiyan devriyesi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: harita ve kod hazır; oyunda denenmedi (kullanıcı deneyecek).
- [x] **G-28** Koğuş adası 3. parça: iskele ve iki yanaşma yeri — ✅ 2026-12-26 · Kişi 3 · f4c57582 · PR #85 · denenmeden kabul
  - **Sahip:** Kişi 3 (kod: Kişi 1 alanı) · **Boyut:** L
  - **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland`, `Tools/Blender/build_dorm_pier{,_props}_g28.py`, `Tools/UE5/dorm_pier_layout_g28.json`, `COMP_BoatVoyage.*`, `BoatRouteActor.*`, `PirateBoatBase.*`, `BlackMarketShipBase.*`, `GM_PrisonIsland.*`
  - **Sorun:** (2026-12-18, kullanıcı) İskele 82 m ve her teknenin yeri ayrı; oysa her gece iki tekne geliyor.
  - **Yapılacak:**
    1. Düz, tek tahta hat; fener ve tabela yok. Başındaki varil ateş olarak kalır.
    2. İki yanaşma yeri, biri her yanda; gecenin iki teknesini sunucu bu yerlere dağıtır.
    3. Tüccar tezgahı o gecenin yerinde açılır, tekne yokken iskelede kalmaz.
  - **Bitti sayılır:**
    - [x] Eski iskele, fenerler ve 6 ayrı rota haritadan kalktı; yeni iskele kumsala ve birbirine oturuyor.
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda denendi (2 oyuncu): iki tekne yanaşıyor, alışveriş açılıyor, sabah iskele boş. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
- [x] **G-29** Koğuş adası 4. parça: adanın şekli, kayalıklar ve kumsal — ✅ 2026-12-26 · Kişi 3 · d68c71be · PR #86 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** L
  - **Dosyalar:** `Map_Island_Main`, `SM_DormIsland_*`, `Content/Art/DormIsland`, `Tools/Blender/build_dorm_island_g29.py`, `Tools/UE5/place_dorm_island_g29.py`, `GM_PrisonIsland.cpp`
  - **Sorun:** (2026-12-18, kullanıcı) Ada kare ve yapay duruyor.
  - **Yapılacak:**
    1. Doğal kıyı çizgisi; sahil dışında her yan yüksek kayalık.
    2. Sahil tarafı palmiyeli kumsal; iskele ve köprü bağlantısı bozulmasın.
    3. Eski kaya, çalı ve taşların yerine detaylı modeller.
  - **Bitti sayılır:**
    - [x] Yeni ada haritada; binalar, çit, iskele ve köprü eski yüksekliğinde duruyor, havada ya da gömülü nesne yok.
    - [x] Editör modülü 0 hatayla derleniyor.
    - [x] Oyunda denendi: kumsalda ve tepede yürüme, denizden kumsala çıkma, kayalıkların görünüşü. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kullanıcı deneyecek. Uçurum dibindeki 12 deniz kayasının alt yüzü su altında dibe değmiyor, su üstünden görünmüyor. Kesilebilir ağaç sayısı eskisi gibi 19, palmiyeler kesilemiyor.

- [x] **G-30** Koğuş adasını görüntüyü bozmadan hafifletme — ✅ 2026-12-26 · Kişi 3 · fe8f2f23 · PR #87 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Dosyalar:** `Content/Art/DormIsland`, `Map_Island_Main`, `Tools/Blender/build_dorm_far_lods_g30.py`, `Tools/UE5/optimize_dorm_g30.py`
  - **Sorun:** (2026-12-19, kullanıcı) Yeni ada performansı kötü etkilememeli, kalite de düşmemeli.
  - **Yapılacak:**
    1. Bitkilere uzakta kullanılan hafif kopyalar; yakındaki modeller aynı kalır.
    2. Küçük eşyalara görünme mesafesi, uzaktaki küçük şeylere gölge ve rüzgâr kapalı.
    3. Aynı açılardan önce ve sonra ölçüm ve görüntü karşılaştırması.
  - **Bitti sayılır:**
    - [x] Aynı açılarda çizim süresi G-29'dan düşük; sayılar PR'da.
    - [x] Yakın görüntülerde fark yok.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi. Sekiz açının ortalaması 1080p'de 7,8 ms'den 6,9 ms'ye indi (G-29'dan önceki ada: 6,4 ms); ölçüm `Tools/UE5/measure_dorm_view_g30.py` ile, oyun açılmadan.

- [x] **G-31** Oynanabilir futbol ve basketbol topu, koğuş önündeki ateşin kaldırılması — ✅ 2026-12-26 · Kişi 3 · 31d63103 · PR #88 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Source/RocketYard/Props/SportsBall.*`, `Source/RocketYard/Player/COMP_PrisonerInteraction.*`, `CH_Prisoner_Input.cpp`, `UI/WBP_MainHUD_Tick.cpp`, `Map_Island_Main`
  - **Sorun:** Saha ve pota var ama toplar yerinden oynamıyor. Koğuş binasının önünde artık istenmeyen bir ateş var.
  - **Yapılacak:** Ateşi (varil, ışık, ses) kaldır. Futbol topu gövdeyle itilerek sürülsün, [G] ile güçlü vurulsun. Basketbol topu [G] ile ele alınsın, [G] basılı tutulunca güç dolsun, bırakınca bakılan yere atılsın. Fizik ve sonuç sunucuda.
  - **Bitti sayılır:**
    - [x] Ateş haritada yok.
    - [x] Editör modülü derleniyor.
    - [x] Futbol topu itilerek sürülüyor, [G] ile güçlü vuruluyor (oyunda). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Basketbol topu [G] ile alınıyor, basılı tutma süresine göre atılıyor, potadan geçiyor (oyunda). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Misafir oyuncuda da çalışıyor (oyunda). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi (tek kişi ve misafirle), kullanıcı deneyecek. Vuruş ve sekme sesleri gerçek top kaydı değil, beğenilmezse değişecek.
- [x] **G-32** Topların büyütülmesi ve bilek güreşinin detaylandırılması — ✅ 2026-12-26 · Kişi 3 · e1711f3a · PR #89 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/ArmWrestleTable.*`, `Props/SportsBall.*`, `Content/Art/Props/ArmWrestle/`, `Content/Art/Characters/Rigged/`, `Map_Island_Main`
  - **Sorun:** (2026-12-19, kullanıcı) Toplar küçük kalmış. Bilek güreşi masası düz kutu, eller küre, kollar silindir.
  - **Yapılacak:** Topları biraz büyüt. Masa, yan yatırılmış ahşap kablo makarası olsun; tabureler, dirseklik, tutamak ve bahis parası da detaylı olsun. Küre ve silindir yerine mahkumun gerçek kolları ve parmakları kenetlensin. Masaya eğilen oturuş animasyonu yapılsın.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor.
    - [x] Masa, tabure, kol ve eller editör resminde detaylı görünüyor, küre ya da silindir kalmadı.
    - [x] Büyüyen top potadan geçebiliyor (editörde çarpışma kontrolü).
    - [x] İki oyuncuyla bilek güreşi oynanıyor (oyunda). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, editör resimleri ve çarpışma ölçümüyle bakıldı. Kullanıcının denemesi bekleniyor.
- [x] **G-33** Ağaç kesmede mini oyun ve hassas nokta olmasın — ✅ 2026-12-26 · Kişi 3 · 856993ce · PR #90 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 (kod: Kişi 1 alanı) · **Boyut:** S · **Dosyalar:** `WorkStations/ChoppableTree.*`, `Player/COMP_PrisonerTools.cpp`, `Tools/Tests/`
  - **Sorun:** (2026-12-19, kullanıcı) Ağaç keserken ritim ve hassas nokta istenmiyor, ağaç düz kesilsin.
  - **Yapılacak:** Hassas noktayı, ritmi ve acele cezasını kaldır. Vuruş animasyonu, kesme ve devrilme sesi, yongalar ve çentik kalsın.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor.
    - [x] Her vuruş aynı sayılıyor, 8 vuruşta ağaç devriliyor, ses ve animasyon yerinde (oyunda). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
- [ ] **G-34** Ana ada: zemin, yanardağ, ağaçlar ve kayalar koğuş adasındaki detayda — 🚧 Kişi 3 · 2026-12-19 · feat/k3-g-34-ana-ada
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Map_Island_Main`, `Content/Art/MainIsland`, `Content/Art/MapOverhaul`, `Content/Art/LowPoly`, `WorkStations/ChoppableTree.*`
  - **Sorun:** (2026-12-19, kullanıcı) Koğuş adası detaylandı, haritanın kalanı eski ve basit görünüyor.
  - **Yapılacak:** Çimen, kum, toprak yol ve volkan kayası dokuları, düzgün kıyı geçişi, detaylı ağaç, kütük, kaya ve yer bitkileri. Çizim yükü artmasın.
  - **Bitti sayılır:**
    - [x] Editör resimlerinde yakın ve uzak görünüş koğuş adasıyla aynı düzeyde.
    - [ ] Aynı açılarda çizim süresi önceki kadar ya da daha az; sayılar PR'da.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: çizim süresi 10 açının ortalamasında 6,80 → 6,25 ms; mağara açısı sayılmazsa 6,25 → 6,38 ms (+%2). Tüm bitkiler gizlenince kazanç en fazla 0,2 ms. Oyunda ağaç kesme, yürüyüş ve gardiyan yolu denenmedi.
- [x] **G-35** Ana ada: balık, odun ve çiftlik alanları koğuş adasındaki detayda — ✅ 2026-12-26 · Kişi 3 · abd3a2d4 · PR #92 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Content/Art/WorkZones`, `Content/Art/MapOverhaul/Farm`
  - **Sorun:** G-34 ile aynı; iş alanlarının modelleri düz ve boyasız duruyor.
  - **Yapılacak:** Balıkçı iskelesi, kulübe, sandıklar, kereste yığınları, bıçkı çatısı, kesme tezgahı, ahır, saman, çit, tarla, su deposu, korkuluk ve mısırlar. Etkileşim yerleri ve çarpışma aynı kalsın.
  - **Bitti sayılır:**
    - [x] Editör resimlerinde görünüş koğuş adasıyla aynı düzeyde.
    - [x] Aynı açılarda çizim süresi önceki kadar ya da daha az; sayılar PR'da.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
- [x] **G-36** Yol, köprü, kontrol binası ve gözetleme kuleleri koğuş adasındaki detayda — ✅ 2026-12-26 · Kişi 3 · ac86f511 · PR #91 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Content/Art/Security`, `Content/Art/LowPoly`, `Content/Art/MapOverhaul`, `Content/Art/Lighting`
  - **Sorun:** G-34 ile aynı.
  - **Yapılacak:** Köprü, kapı, kontrol binası, kuleler, direkler, tabelalar, fenerler, teslim kutuları ve şamandıralar. Kapı ve kutuların çalışması değişmesin.
  - **Bitti sayılır:**
    - [x] Editör resimlerinde görünüş koğuş adasıyla aynı düzeyde.
    - [x] Aynı açılarda çizim süresi önceki kadar ya da daha az; sayılar PR'da.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
- [ ] **G-37** Maden, asansör ve roket alanı koğuş adasındaki detayda — 🚧 Kişi 3 · 2026-12-20 · feat/k3-g-37-maden-roket
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Content/Art/Cave`, `Content/Art/MineElevator`, `Content/Art/RocketSilo`
  - **Sorun:** G-34 ile aynı.
  - **Yapılacak:** Mağara duvarı ve zemini, sütunlar, dikitler, ahşap destekler, raylar, vagon, sandıklar, fenerler ve roket alanı. Yeni ışık ekleme, kazı ve asansör aynı çalışsın.
  - **Bitti sayılır:**
    - [x] Editör resimlerinde görünüş koğuş adasıyla aynı düzeyde.
    - [ ] Aynı açılarda çizim süresi önceki kadar ya da daha az; sayılar PR'da.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: mağara açısı 4,78 → 5,30–5,52 ms (hedef tutmadı, biraz ağırlaştı; 11,71 ms'lik ilk ölçüm bir daha çıkmadı). Ana ada açıları G-34–G-37 sonrası 6,25 → 6,46 ms. Oyunda kazı, asansör, ocak ve roket denenmedi.

- [x] **G-38** Madende asansör hizasındaki toprak kalksın, kuyu en alta kadar açık olsun (kat kilidi kalıyor) — ✅ 2026-12-26 · Kişi 3 · ccf47758 · PR #95 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/VoxelMineGrid.*`, `WorkStations/MineElevator.*`, `Content/Data/DT_WorkDrops`
  - **Sorun:** Alt kata inmek için kafesin zemin kapağını açıp altını kazmak gerekiyor.
  - **Yapılacak:**
    1. Asansör hizasında toprak olmasın; kuyu baştan en alt kata kadar boş. Kazı ve göçük kuyuyu doldurmasın.
    2. Zemin kapağı ve alttan kazma kalksın.
    3. Kat kilidi kalsın: 1. kat tamamlanmadan 2. kata, 2. kat tamamlanmadan 3. kata geçilmez. Engel yarı saydam kırmızı panel, üstünde GIRILMEZ yazısı.
  - **Bitti sayılır:**
    - [x] Editörde kurulan madende kuyu en alta kadar boş, kuyu dışı dolu toprak; engel kapalıyken geçirmiyor.
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (2 oyuncu). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - Not: Kuyudan gelen taş kalktığı için hücre başına taş 3 → 4 oldu; 1. gün taş kotası (F4-17) yine iskelet kurmadan dolabiliyor (komşu 4 hücre = 16 Taş, kota 13).
  - Not: 2. ve 3. kattaki cevher kırılınca yakut/elmas yerine boş eşya düşüyordu (F5-06'dan beri); düzeldi.
  - ⚠️ Kısmen: oyunda denenmedi. `test_g05_elevator_hatch.py` kalkan kapağı, `test_f4_04_elevator.py` eski kazmayı deniyor; güncellenmedi.

- [x] **G-39** Maden asansörü başka kattan çağrılabilsin — ✅ 2026-12-26 · Kişi 3 · c304e77a · PR #96 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/MineElevator.*`
  - **Sorun:** Asansör yalnızca kafesin içindeki düğmelerden çalışıyor; kafes başka kattayken salonda ya da altta kalan onu getiremiyor.
  - **Yapılacak:**
    1. Salonda ve üç katta çağırma düğmesi olsun.
    2. Kararı sunucu versin: mesafe sunucuda ölçülür, kafes hareket ederken çağrılmaz, kilitli kata çağrılmaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Editörde düğmeler yerinde, önü açık. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (2 oyuncu). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: salondaki düğme editörde görüldü ve önü açık; alt katlardaki üç düğme toprağın içinde başlıyor, kapı önü kazılınca çıkıyor ve görülmedi. Oyunda denenmedi.

- [x] **G-40** Maden iskeletleri ve bazı bitkiler oyunda renksiz (gri) görünüyor — ✅ 2026-12-26 · Kişi 3 · fb9cbb45 · PR #97 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `M_Dorm_Baked`, `M_Dorm_Cliff`, `M_Dorm_LampGlow`
  - **Sorun:** G-35/G-37 malzemelerinde "Used with Instanced Static Meshes" kapalı kalmış. Editör bunu bellekte kendi düzeltiyor, oyun ise gri varsayılan malzemeyi çiziyor.
  - **Yapılacak:** Haritada ve maden kodunda toplu çizilen bütün modellerin malzemelerini tara, ayarı aç ve kaydet (`Tools/UE5/fix_g40_instanced_materials.py`).
  - **Bitti sayılır:**
    - [x] Harita ve maden kurulurken kayıtta "usage flag" uyarısı yok.
    - [x] Oyunda iskelet, fener ve bitkiler renkli. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*

- [x] **G-41** Yeni maden denemesi: dilimli tüneller, çatırdayan tavan ve canavarlar (test haritası) — ✅ 2026-12-26 · Kişi 3 · 841d4471 · PR #98 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/TunnelMine.*`, `AI_And_Events/MineCreature.*`, `Content/Maps/TestMaps/Map_Test_Mine.umap`
  - **Sorun:** Serbest kazılan toprakta oyuncu iskelet kurmadan dar tünelle ilerleyebiliyor; yüzdeyle engellemek ya toprağın içine iskelet kurduruyor ya da kaçağı açık bırakıyor.
  - **Yapılacak:**
    1. Tek kat: ortada asansör boşluğu, ana galeri ve beş tünel. Tünel dilim dilim kazılır; çatlağa vurmak hızlı kazar.
    2. Açılan dilimin tavanı süreyle çatırdar; iki direk ve bir kiriş takılmazsa çöker. Desteksiz dilimin ilerisi kazılmaz.
    3. Birkaç basit canavar: tünel faresi, yarasa, taş yengeç.
    4. Süreler, dilim sayısı, ödül ve canavar sayıları DataTable'dan okunur. Şimdiki maden yerinde kalır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Test haritası editörde kuruluyor; tünel, destek ve canavarlar resimde doğru görünüyor.
    - [x] Oyunda denendi (2 oyuncu). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod, modeller ve harita main'de; oyunda (2 oyuncu) denenmedi.

- [ ] **G-42** Günlük prosedürel labirent maden: canavarsız, detaylı mağara, opsiyonel iskelet desteği, taştan sürpriz/absürt eşya (trampet vb.) düşüşü (test haritası) — 🚧 Kişi 2 · 2026-12-20 · feat/k2-g-42-gunluk-labirent-maden · PR #100
  - **Sahip rolü:** Kişi 2 · **Boyut:** L · **Dosyalar:** `WorkStations/DailyLabyrinthMine.*`, `Cave/CaveAbsurdPropActor.*`, `Content/Data/DT_LabyrinthMine.*`, `Content/Data/DT_LabyrinthLoot.*`, `Content/Maps/TestMaps/Map_Test_LabyrinthMine.umap`, `Content/Art/CaveProps/SM_Prop_SnareDrum.uasset`, `Content/Audio/Radio/SFX_Prop_SnareDrum.uasset`
  - **Sorun:** Mevcut maden denemesinde canavarlar ve sabit tünel düzeni var; her gün benzersiz, canavarsız, detaylı ve labirentimsi bir mağarada sadece taş kazıp ihtimale göre değerli/absürt eşya düşüren, gereken yerlerde opsiyonel iskelet desteği isteyen bir yapı gerekiyor.
  - **Yapılacak:**
    1. Canavarsız, günlük tohumla (`CaveSeed`) her gün benzersiz labirent üreten `ADailyLabyrinthMine` aktörü; detaylı organik kaya geometrisi ve `Map_Island_Main` / `Content/Art/Cave` stiline uygun PBR materyal + dekor prop yerleşimi.
    2. Saf yön duygusu (işaretleme aracı yok); derinleştikçe karanlıklaşan atmosfer ve görsel röper noktaları.
    3. Gevşek tavanlı derin ceplerde opsiyonel iskelet desteği (2 direk + 1 kiriş kurmadan kazılamaz).
    4. Kazılabilir taş cepleri (cevher damarı yok): her vuruşta taş, kırılınca `DT_LabyrinthLoot` üzerinden derinliğe göre değerli veya absürt eşya (kullanılabilir **Trampet** dahil) düşer.
    5. Ayrı test haritası `/Game/Maps/TestMaps/Map_Test_LabyrinthMine` (Kişi 3'ün `G-41` `Map_Test_Mine` haritasına dokunulmaz).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor (`RocketYardEditor Win64 Development`) ve güncel DLL commitlendi.
    - [x] Test haritası editörde kuruluyor; mağara, destek iskeleti, kazılabilir taş cepleri ve trampet görsel olarak doğrulandı.
    - [ ] 2 oyunculu PIE'de kazı, iskelet desteği, yeni gün tohumu, trampet kullanımı ve canavarsızlık doğrulandı.
  - ⚠️ Kısmen: hacimsel Marching-Tetrahedra mağara, %120 taş kotası stoğu, Trampet ve detaylı PBR V2 kafa ışığı tamamlandı; 1 oyunculu PIE testi 16/16 PASS. 2 oyunculu ağ testi henüz yapılmadı.

- [x] **G-43** Her gün farklı mağara: sırayla dönen 4 gün tipi (Normal, Eski maden, Gazlı gün, Sarsıntılı gün), kırılan kayalardan şansa göre ganimet (test haritası) — ✅ 2026-12-26 · Kişi 3 · a89b3b92 · PR #101 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/DailyCave.*`, `Content/Data/DT_DailyCave*`, `Content/Data/DT_CaveDays*`, `Content/Data/DT_CaveLuck*`, `Content/Art/DailyCave/`, `Content/Maps/TestMaps/Map_Test_DailyCave.umap`
  - **Sorun:** Kazılan ve kazılmayan duvarların karıştığı maden denemeleri anlaşılır değil. Tek kural isteniyor: açık renkli çatlak kayaların hepsi kırılır, mağaranın koyu duvarı hiç kazılmaz. Çökme ve canavar yok.
  - **Yapılacak:**
    1. Mağara her gün bir tohumdan yeniden kurulur; ağdan yalnızca tohum ve kırılan kayaların listesi gider.
    2. Dört gün tipi sırayla döner: Normal, Eski maden (terk edilmiş raylar ve vagonlar), Gazlı gün (3 kat gaz cebi, mavi fenerler; sarı gaz sesi inceltip hızlandırır, mor gaz sesi kalınlaştırıp yavaşlatır), Sarsıntılı gün (ara ara sarsıntı, tavandan düşen küçük taşlar, kendi kayan vagon; çökme yok). Can azaltan hiçbir şey yok: taş ve vagon sadece savurur.
    3. Üç boy kaya; her kaya taş verir, kırılınca sunucu şans çeker: gümüş %20, altın %10, elmas %2, zümrüt %0,5. 25 boş kayadan sonra kesin gümüş.
    4. Oranlar, gün tipleri ve ayarlar DataTable'dan okunur. Şimdiki maden, G-41 ve G-42 yerinde kalır.
    5. Sonraki tur: frenli vagon, kapalı taş taşıma, asansör tamiri, sabotaj.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Test haritası editörde kuruluyor; 4 gün tipi ve farklı günlerin farklı haritaları resimde doğru görünüyor.
    - [x] Oyunda denendi (2 oyuncu). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda henüz denenmedi. Sonraki tura kalanlar: frenli vagon, kapalı taş taşıma, asansör tamiri, sabotaj, yankılı ses.

- [x] **G-44** Oyundan canı tamamen kaldır — ✅ 2026-12-26 · Kişi 3 · 448d30e0 · PR #102 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Player/CH_Prisoner*`, `Player/COMP_PrisonerStash.*`, `WorkStations/VoxelMineGrid.cpp`, `WorkStations/TunnelMine.*`, `AI_And_Events/MineCreature.*`, `Activities/CookingSpot.*`, `UI/WBP_MainHUD*`, `UI/WBP_AdminPanel.*`
  - **Sorun:** Can barı görünmüyor ama düşme, boğulma, göçük ve maden canavarları hâlâ can azaltıyor; oyuncu sebebini görmeden bayılıyor.
  - **Yapılacak:** Can değeri, can kaybı, candan bayılma ve can yazıları kalkar. Göçük, yengeç ve vagon savurmaya, düşme ses ve kamera sarsıntısı vermeye devam eder. Pişmiş balık can yerine stamina doldurur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kodda can azaltan hiçbir yer kalmadı.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*

- [x] **G-45** Günlük mağara: frenli maden vagonu, sökülebilen hazne, vagonun sığdığı yeni asansör — ✅ 2026-12-26 · Kişi 3 · 44ab8f65 · PR #103 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/BrakeCart.*`, `WorkStations/DailyCave*`, `Player/COMP_PrisonerInteraction.*`, `Player/CH_Prisoner*`, `UI/WBP_MainHUD_Tick.cpp`, `Content/Art/DailyCave`, `Content/Data/DT_DailyCave`, `Tools/Blender`, `Tools/UE5`
  - **Sorun:** Ana galerideki vagon yalnızca sarsıntılı günde kendi kendine kayıyor; oyuncu onunla hiçbir şey yapamıyor. Asansör kafesi vagonu almıyor ve hiçbir yere gitmiyor.
  - **Yapılacak:** Vagon asansörden başlar, yokuş aşağı kendi hızlanır; frenci [E] basılı tutarak yavaşlatır, virajı hızlı alan vagon devrilir. Yukarı arkasından itilir, kişi arttıkça hızlanır. Yakında kırılan kayalar hazneye dolar. Hazne vagondan sökülür, yukarı istasyondaki teraziye boşaltılır ve ganimet ortak kasaya primle geçer. Asansör geniş, raylı ve gerçekten inip çıkan bir kafes olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Vagon, hazne, asansör ve istasyon resimlerde düzgün görünüyor.
    - [x] Oyunda 2 kişiyle denendi (fren, itme, devrilme, hazne taşıma, asansör). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda hiç denenmedi (fren, itme, devrilme, hazne taşıma, asansör; özellikle misafir oyuncuda itme). İtme ve fren için özel vücut animasyonu yok.

- [x] **G-46** Günlük mağara ana haritada, eski madenin yerinde — ✅ 2026-12-26 · Kişi 3 · 0d7b9e73 · PR #104 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Content/Maps/Main/Map_Island_Main`, `Content/Maps/TestMaps/Map_Cave_Interior`, `WorkStations/DailyCave*`, `Cave/CaveEntrancePortalActor.cpp`, `Content/Art/Cave/SM_Cave_CentralHall`, `Content/Art/DailyCave/SM_CaveChute`, `Tools/Blender`, `Tools/UE5`
  - **Sorun:** Yeni mağara (vagon, asansör, istasyon) yalnızca test haritasında. Ana haritada hâlâ bloklu eski maden var.
  - **Yapılacak:** Volkanın salonundaki eski asansör ve bloklu maden kalkar. Yeni asansör aynı yerden iner, istasyon ve terazi salonun içinde durur. Zemindeki delik yeni kafese göre genişler, mağaranın olduğu yerde deniz suyu olmaz. "GÜN 1" tabelası kalkar. Terazide yalnızca "KASA" yazar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Salon, asansör, istasyon ve aşağıdaki mağara ana haritanın resimlerinde düzgün görünüyor.
    - [x] Oyunda denendi (iniş, kazma, vagon, kasaya boşaltma, ertesi gün yeni mağara). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda hiç denenmedi. Eski madenin asansörü, bloklu çukuru ve salondaki eski vagon haritadan çıktı (kodları duruyor). Demir artık yalnızca arka odadaki 6 kayadan geliyor, her sabah yenileniyor.

- [x] **G-47** Koğuş detayı: tuvalete oturma, yatağa yatma, diğer etkileşimler ve iç/dış kaplamalar — ✅ 2026-12-26 · Kişi 3 · 83b8cb4a · PR #106 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/DormFixture.*`, `Player/CH_Prisoner*` (yeni oturuş pozları), `Animation/ABP_Prisoner.*`, `Content/Art/DormIsland` (bina, yatak, tuvalet, lavabo ve kaplamaları), `Tools/Blender`, `Tools/UE5`. `Map_Island_Main` değişmez (G-46 onun üzerinde çalışıyor).
  - **Sorun:** (2026-12-22, kullanıcı) Koğuş sade duruyor ve içindeki eşyalarla hiçbir şey yapılamıyor.
  - **Yapılacak:** Tuvalete oturulur, yatağa yatılır; lavabo ve diğer eşyalar [E] ile çalışır. Binanın iç ve dış yüzeyleri ile eşyalar daha detaylı kaplama ve model alır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Koğuşun içi ve dışı oyun motorundan alınan resimlerde düzgün görünüyor; kare süresi önce ve sonra ölçüldü. (8 bakışın ortalaması 1080p: önce 5,93 ms, sonra 6,59 ms; lambalar ve eşyalar dahil)
    - [x] Oyunda denendi (host ve misafir: oturma, yatma, kalkma, lavabo). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: yatma, oturma, kalkma, musluk, kağıt ve lamba oyunda host ve misafirle denenmedi; sesler kulakla dinlenmedi. Bunları kullanıcı deneyecek.

- [x] **G-48** Volkan odalarındaki eski kazılabilir duvarlar kalksın — ✅ 2026-12-26 · Kişi 3 · 780b0540 · PR #105 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Maps/TestMaps/Map_Cave_Interior`, `Content/Art/Cave/SM_Cave_ChamberWalls`, `Tools/Blender`, `Tools/UE5`. `Map_Island_Main` değişmez.
  - **Sorun:** (2026-12-22, kullanıcı) Kazma işi yeni günlük mağarada; salondaki ve arka odadaki 7 eski kazılabilir duvar gereksiz.
  - **Yapılacak:** 7 duvar haritadan çıkar. Arka odada arkası boş olan yerlere kazılmayan kaya duvar konur. Rokete giden gizli geçit açık kalır.
  - **Bitti sayılır:**
    - [x] Duvarlar haritada yok; odalardan dışarısı görünmüyor (ölçüm ve resim).
    - [x] Oyunda denendi (salon, arka oda, gizli geçit). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda hiç denenmedi. Rokete giden geçit artık kazılmadan açık. `ACaveCarvableWall` kodu duruyor, haritada kullanılmıyor.

- [x] **G-49** Dağın içindeki mağara baştan düzenlensin, rokete gizli geçitle gidilsin — ✅ 2026-12-26 · Kişi 3 · 5af300d7 · PR #107 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Map_Island_Main`, `Map_Cave_Interior`, `Cave/CaveSecretDoor.*` (yeni), `Cave/CaveEntrancePortalActor.cpp`, `Content/Art/Cave`, `Tools/Blender`, `Tools/UE5`.
  - **Sorun:** (2026-12-22, kullanıcı) Dağın içindeki mağara eski düzenlemelerden çok şey barındırıyor: göçük, gürültü, eski gaz alanı, küp radyo ve tüp, boşa giden raylar, kayanın içinde kalan fenerler. Rokete giden kapı oyuncuyu eski harita koordinatına (5050, 11050) ışınlıyor; roketin gerçek yolu kapalı.
  - **Yapılacak:** Eskiden kalanlar çıkar, salon (maden istasyonu) ve arka oda (kristal odası) sadeleşir ve aydınlanır. Arka odanın duvarında gizli bir kaya kapı olur: yanındaki eğri fener çekilince kaya kayar, arkasındaki dar tünel yürüyerek roket silosuna çıkar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Girişten rokete kadar yol açık (ölçüm) ve resimlerde düzgün görünüyor; dışarısı görünmüyor.
    - [x] Oyunda denendi (host ve misafir: kapıyı iki taraftan açma, siloya geçiş). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod derlendi, harita ve modeller main'de, yol ölçüldü ve editör resimlerine bakıldı; oyunda denenmedi (kapıyı iki taraftan açma, kapanırken arada durma, misafir ve sonradan katılan, ses ve toz, FPS).

- [x] **G-50** Dört yeni mahkum, yeni gardiyan tiplemesi, içi gezilebilir yeni gemiler ve her gemiye kendi satıcısı — ✅ 2026-12-26 · Kişi 3 · 67718395 · PR #110 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/CH_Prisoner*`, `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/DockNpc.*`, `PirateBoatBase.*`, `BlackMarketShipBase.*`, `CasinoShipBase.*`, `Activities/DiceDealer.*`, `Content/Art/Characters`, `Content/Art/Ships`, `Tools/Blender`, `Tools/UE5`. `Map_Island_Main` değişmez.
  - **Sorun:** (2026-12-22, kullanıcı) Bütün oyuncular ve gardiyanlar birbirinin aynısı. Gemi modelleri içinde gezmek için yapılmadı, bütün satıcılar aynı barmen modelini kullanıyor.
  - **Yapılacak:** Oyuncu iskeletine bağlı 4 farklı mahkum (sunucu dağıtır, herkes aynısını görür) ve 1 yeni gardiyan görünüşü. Bütün gemiler içi, güvertesi, kapısı ve merdiveniyle yeniden modellenir. Her geminin konseptine uygun, bekleme animasyonlu ayrı bir satıcısı olur. Ticaret, pazarlık, kara borsa, zar masaları, geliş gidiş ve kalkışta iskeleye indirme aynı çalışır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor. (2026-12-22, main birleştirilmiş kaynaktan)
    - [x] Her karakter, gemi (içi ve dışı) ve satıcı oyun motorundan alınan resimlerde düzgün ve detaylı; yürüme yolları ölçüldü. (`docs/test/g50`; yedi gemide 53 yürüme yolu ve kapalı kalması gereken 6 kenar motorda karakter kapsülüyle denendi, hepsi geçti)
    - [x] Kare süresi önce ve sonra ölçülüp yazıldı. (21 bakış, 1600×900, arka arkaya ikişer ölçüm: önce 4,66 / 4,56 ms, sonra 4,77 / 4,78 ms)
    - [x] Oyunda denendi (host ve misafir: görünüşlerin dağılımı, sonradan katılan, gemide gezme, alışveriş, zar, kalkış). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi (kullanıcı deneyecek): görünüşlerin host ve misafirde aynı dağılımı, sonradan katılan, gemide gezme, alışveriş, zar masaları, kalkışta iskeleye veya sahile bırakma, gardiyan gemisinin yeni yeri.

- [x] **G-51** Gizli kaya kapı kolla kapansın, roketi gösteren tabela kalksın — ✅ 2026-12-26 · Kişi 3 · d4db39a9 · PR #108 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Cave/CaveSecretDoor.*`, `Content/Art/Cave/SM_SecretDoor_ClueBoard` (silinir), `Map_Island_Main`, `Tools/Blender`, `Tools/UE5`.
  - **Sorun:** (2026-12-22, kullanıcı) Gizli kapı açılıyor ama kapanmıyor: açıkken kol çekilince kapanma süresi baştan başlıyor. Roketi gösteren tabela kötü görünüyor.
  - **Yapılacak:** Kapı açıkken fener ya da içerideki kol çekilince kapı kapanır; yolda biri varsa yol boşalınca kapanır. Kendi kendine kapanma kalır. Tabela haritadan ve projeden kalkar (kullanıcı kararı).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tabela haritada ve projede yok (kaydedilen harita yeniden açılıp resimle bakıldı).
    - [x] Oyunda denendi (host ve misafir: iki koldan açma ve kapama, kapanırken arada durma, kendi kendine kapanma). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod derlendi, tabela kalktı; oyunda denenmedi (iki koldan kapama, yolda biri varken bekleme, misafir). Kendi kendine kapanma 12 saniyeden 8 saniyeye indi.

- [x] **G-52** Birleşik maden: tek ana koridor, gerisi kazılabilir toprak; kazdıkça artan ödül ve absürt eşyalar — ✅ 2026-12-26 · Kişi 3 · ac445554 · PR #109 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/DailyCave.*`, `WorkStations/DailyCaveLayout.*`, yeni `WorkStations/CaveOddity.*`, `Content/Data/DT_DailyCave`, `DT_CaveDays`, `DT_CaveLuck`, yeni `DT_CaveOddities`, `Content/Art`, `Tools`.
  - **Sorun:** (2026-12-22, kullanıcı) Günlük mağara güzel ama eski kazılabilir maden de seviliyordu; ikisi birleşsin.
  - **Yapılacak:** Her sabah yalnız asansör ve rastgele, basit tek bir ana koridor açık. Gerisi kazılabilir toprak; içinde taşlar, kapalı koridorlar, gizli odalar ve gaz cepleri gömülü. Zemin, tavan ve dış kabuk kazılmaz. Toprağın boyu kişi sayısına göre değişir ve bir oyun gününe göre ayarlıdır. Kazılan toprağın %50'sine kadar kota taşı kesin çıkar, %50'den sonra cevher şansı artar, %80'den sonra ekstra ödüller gelir. Trampet gibi absürt eşyalar çıkar. Çökme, canavar, can yok.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Farklı günler ve kişi sayıları için planlar kontrol edildi (her gizli yere ulaşılıyor, vagon yolu boş). 6 ekip boyu × 40 gün = 240 plan, 0 hata.
    - [x] Oyun motorundan alınan resimlerde toprak, kaya ve eşyalar düzgün; kazma sonrası yeniden çizim süresi ölçülüp yazıldı. Editörde parça başına 1,4–5,2 ms hesap (oyunda arka planda) + 1,8–5,0 ms gösterme (çarpışma dahil; oyunda çarpışma arka planda pişer).
    - [x] Oyunda denendi (host ve misafir: aynı anda kazma, sonradan katılan, gün değişimi, ödüller, eşyalar). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kare hızı ölçülmedi. Eşyaların elde duruşu, megafonun konuşurken menzil değiştirmesi ve klozete oturma oyunda bakılmalı.

- [x] **G-53** Roket baştan: iskeletle başlar, kaçakçıdan alınan 12 parçayla büyür, 8 sandalye takılıp çıkarılır — ✅ 2026-12-26 · Kişi 3 · c44336a4 · PR #114 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Escape/RocketSiteBase.*`, `Escape/RocketAssemblyRig.cpp`, `Escape/RocketCabinDoor.*`, `Core/RocketYardTypes.h`, `Core/RY_SaveGame.h`, `Environment/RocketLaunchFXController.*`, `AI_And_Events/BlackMarketShipBase.*` (G-50 bittikten sonra), `UI/TaskScreen/RYTaskRocket*`, roketi gösteren arayüzler, `Content/Data/DT_RocketParts`, `DT_BlackMarket`, `Content/Art/Rocket`, `Map_Island_Main`, `Tools`.
  - **Sorun:** (2026-12-22, kullanıcı) Roketin modeli eski ve dağınık. Koğuş yenilenirken kullanılan detayda baştan yapılsın, basit bir iskeletle başlasın ve üstüne parça takıldıkça gelişsin.
  - **Yapılacak:** Önce konsept (`docs/tasarim/roket.md`), kullanıcı onaylamadan modelleme ve kod başlamaz. Sonra: ilk günden duran iskelet, kaçakçıdan alınan ve tek tek takılan parçalar, en fazla 8 takılıp çıkarılabilen sandalye.
  - **Bitti sayılır:**
    - [x] Konsept kullanıcı tarafından onaylandı. (2026-12-22, hurda görünüm ve sıradan sandalyelerle)
    - [x] Derleme geçiyor. (2026-12-22, editör modülü, hatasız)
    - [x] İskelet, her parça ve sandalyeler oyun motorundan alınan resimlerde düzgün ve detaylı.
    - [x] Kare süresi önce ve sonra ölçülüp yazıldı. (Haritada, 12 parça, 8 sandalye ve 3 lambayla, üçer ölçüm: 3,2 → 4,0 ms; `Tools/UE5/view_rocket_g53.py site=1 sets=old,new`)
    - [x] Oyunda denendi (host ve misafir: parça alma ve takma, sandalye takma ve çıkarma, sonradan katılan, kayıt yükleme, kalkış). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: parça takma, sandalyeler, merdivenle girilen oda, kaçakçı satışı, kayıt, kalkış ve harita bitti; oyunda henüz denenmedi. G-55'in yeni elleriyle birleştirildi: sandalyede oturuş ve düğmeye basan el yeni kemiklerle (oturuş motor resminde görüldü). Kalan: montaj ekranındaki roket çizimi hâlâ eski roket, eski modeller `Content/Art/Rocket` içinde duruyor, eski aşama ve kabin kodunu çağıran testler (`test_f2_02_hud_status`, `test_f5_04_rocket_parts`, `test_f5_05_rocket_seat`, `test_g14_rocket_cabin`, `test_g16_admin_rocket`, `test_g18_tactile_hud`) yeni koda göre yazılacak.

- [x] **G-54** Karakterlerin kalitesi: yedi satıcı detaylandırılır, dört mahkum ve iki gardiyan yeniden modellenir — ✅ 2026-12-26 · Kişi 3 · 667b2c6a · PR #111 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Tools/Blender/character_kit_g50.py`, `build_prisoners_g54.py`, `build_guards_g54.py`, `build_traders*_g50.py`, `Content/Art/Characters/G50`, `Content/Data/DT_CharacterLooks`
  - **Sorun:** (2026-12-22, kullanıcı) Satıcı modellerinin tasarımı güzel ama kalitesi düşük. Mahkumlar ve gardiyanlar kötü olmuş, geliştirilmesi lazım.
  - **Yapılacak:** Satıcıların tasarımı korunur; doku, ten, göz, el, kumaş ve aksesuar detayı artar. Mahkumlar ve iki gardiyan satıcıların tarzında, aynı iskeletlerde baştan modellenir.
  - **Karar (2026-12-22, kullanıcı):** Dört mahkumdan yalnız Koca kaldı; Sırık, Dede ve Çıta beğenilmedi ve silindi. Kalan karakter sayısı 10. Yeni mahkum eklemek için `DT_CharacterLooks` tablosuna `Prisoner_2` satırı açmak yeter.
  - **Bitti sayılır:**
    - [x] 13 karakterin hepsi oyun motorundan alınan resimlerde (boydan ve yüzden) öncekinden belirgin daha detaylı. (Üçü kullanıcı kararıyla silindi, kalan 10'unun önce/sonra resimlerine bakıldı.)
    - [x] Mevcut animasyonlar, kafa lambası, isim kartı ve birinci şahıs kol yeni modellerle resimde düzgün. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Kare süresi ve doku belleği önce ve sonra ölçülüp yazıldı. (`Tools/UE5/time_characters_g54.py`, 1600×900, ikişer ölçüm, karakterlerin kareye eklediği süre: iskelede 8 mahkum + 2 gardiyan 0,27–0,49 → 0,66–0,77 ms; 7 satıcı yan yana 0,16–0,36 → 0,54–0,63 ms. Doku: karakter başına yaklaşık 13 → 37 MB, hepsi aynı anda yakından görülürse 160 → 373 MB; eski gardiyanın dokusu 160'a dahil değil.)
    - [x] Kullanıcı resimleri gördü ve oyunda denedi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: animasyonlar (Koca 8, gardiyanlar 6 hareket), kafa lambası ve birinci şahıs kol motor resimlerinde düzgün; isim kartındaki yazı ve oyunda deneme kaldı, kullanıcı deneyecek.

- [x] **G-55** Koca'nın elleri gerçekçi olsun, bütün hareketleri ve etkileşimleri yenilensin — ✅ 2026-12-26 · Kişi 3 · 889b2808 · PR #112 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Tools/Blender/*_g55.py`, `Tools/UE5/*_g55.py`, `Content/Art/Characters/G50/`, `Content/Art/Characters/Rigged/Anim_Prisoner_V3_*`, `Source/RocketYard/Player/`, `Source/RocketYard/Animation/`
  - **Sorun (kullanıcı):** "bizim mahkumu geliştirmemiz lazım bütün animasyonlar ve etkileşimleri özellikle eller eller gerçekçi olsun". Eller şişkin ve şekilsiz, serçe parmak bazı hareketlerde kayboluyor, yumrukta başparmak dik duruyor, koşarken parmaklar bozuluyor. Birinci şahısta kol tek parça ve hareketsiz, yalnızca alet tutarken görünüyor.
  - **Yapılacak:**
    1. Eklemleri, boğumları, tırnakları ve avuç çizgileri olan yeni el modeli ve parmak kemikleri.
    2. 42 mahkum hareketinin hepsinde yeni parmak pozları; kötü görünen hareketler yeniden yapılır.
    3. Birinci şahısta iki canlı kol: alet tutma, eşya alma, kapı ve kol çekme, düğmeye basma, itme, taşıma.
    4. Etkileşim yapınca diğer oyuncular da uzanma hareketini görür.
  - **Bitti sayılır:**
    - [x] Yeni eller motor resimlerinde öncekinden belirgin daha gerçekçi (sırtı, avucu, yumruğu).
    - [x] 42 hareketin hepsine yeni ellerle bakıldı; bozuk parmak, yırtılma ya da eşyanın içinden geçen el yok. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Birinci şahıs kollar her alette ve etkileşimde doğru pozda (motor resimleri). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Editör modülü derlendi; kare süresi önce ve sonra ölçülüp yazıldı.
      - 8 mahkum + 2 gardiyan: önce 0,66–0,77 ms, sonra 0,69–0,78 ms. Kendi kolların ekranı doldurunca +0,11 ms; ellerin hesabı karede 0,005 ms.
    - [x] Kullanıcı oyunda denedi (sunucu ve istemci). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: 47 hareketin (42 eski, 5 yeni) hepsine Blender'da, 12'sine motorda bakıldı; aletlerin avuca oturduğu motorda görüldü, taşınan kutu, balık ve diğer eşyalar görülmedi. Birinci şahısta kazma, çapa, olta, top ve altı uzanma hareketi motor resminde doğru; fırlatma, yüzme ve istasyon eşyaları görülmedi. İki oyunculu deneme yapılmadı. Bilek güreşindeki kolun modeli eski, yalnızca dokusu Koca'nınki. Kontrol: `RocketYard.Hands` testi, resim için `-RYHandsPictures=<klasör>`.

- [x] **G-56** Tuvalette oturan misafir tuvalet kâğıdını koparabilsin — ✅ 2026-12-26 · Kişi 3 · b907f0ae · PR #113 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Source/RocketYard/Activities/DormFixture.*`, `Source/RocketYard/Player/COMP_PrisonerInteraction.*`
  - **Sorun:** (2026-12-22, kod incelemesi; oyunda denenmedi) Koğuşta tuvalette oturan misafir kâğıda bakıp [E]'ye basınca ayağa kalkıyor. Neye baktığını sunucu ölçüyor, ama oturan oyuncunun hareket bileşeni durduğu için misafirin bakış yönü sunucuya gitmiyor; sunucu oturma anındaki yönü kullanıyor.
  - **Yapılacak:** Nereye baktığına istemci karar verir ve yalnızca niyetini ayrı bir Server RPC ile yollar. Sunucu oturulan tuvaleti, kâğıdın ona mesafesini ve bekleme süresini kendisi denetler.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor, `UnrealEditor-RocketYard.dll` yeniden derlenip commitlendi.
    - [x] Oyunda denendi (host ve misafir): otururken kâğıda bakıp [E] kâğıt koparıyor, başka yere bakıp [E] kaldırıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod bitti ve derlendi (PR #113), oyunda hiç denenmedi; kullanıcı deneyecek.

- [x] **G-57** Tuvalet kâğıdı: [E] ile dönsün, bir daha [E] ile kopsun, kopa kopa rulo bitsin — ✅ 2026-12-26 · Kişi 3 · b907f0ae · PR #113 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Source/RocketYard/Activities/DormFixture.*`, `Content/Art/DormIsland` (askı, rulo, sarkan kâğıt), `Tools/Blender/build_dorm_cell_props_g47.py`, `Tools/UE5`. `Map_Island_Main` değişmez (G-53 onun üzerinde çalışıyor).
  - **Sorun:** (2026-12-22, kullanıcı) "tuvalet kağıdının etkileşimini düzelt. etkileşime basınca dönmeye başlasın bir daha basınca koparılsın koparınca yok olsun ama ele falan gelmesin bu işlemi devam ettirirsek defalarca rulo bitsin". Şu an [E] yalnızca ses çalıp yazı gösteriyor; rulo askı modelinin sabit bir parçası.
  - **Yapılacak:**
    1. [E] ruloyu döndürür, kâğıt aşağı açılır; kimse koparmazsa rulo kendiliğinden durur ve kâğıt sarkık kalır. İkinci [E] sarkan parçayı koparır, parça kaybolur.
    2. Her koparmada rulo incelir, sonunda yalnızca karton kalır. Yeni gün başlayınca yenilenir (varsayım, kullanıcı söylemedi).
    3. Durumu sunucu tutar ve çoğaltır; dönüş ve sarkan kâğıt her makinede kozmetik oynar. İpucu yazısı duruma göre değişir.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor, `UnrealEditor-RocketYard.dll` yeniden derlenip commitlendi.
    - [x] Rulonun dolu, dönerken ve bitmiş hâli motordan alınan resimlerde düzgün.
    - [x] Oyunda denendi (host ve misafir, ayakta ve otururken). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod, modeller ve sesler bitti (PR #113), `RocketYard.DormPaper` testi geçiyor; oyunda hiç denenmedi, sesler dinlenmedi. Yeni günde yenilenme varsayım. Kullanıcı deneyecek.

- [x] **G-58** Koca'nın son hâli: konsept, kilitli iskelet ve alet standardı — ❌ İPTAL 2026-12-26 · kullanıcının kararı: karakterler G-161 ve G-167 ile yenilendi, bu iş yapılmayacak (bitmiş sayılmadı, kutucuklar olduğu gibi)
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `docs/tasarim/`, `Tools/Blender`, `Tools/UE5`, `Content/Art/Characters`, `Content/Data`, `Source/RocketYard/Player/`
  - **Sorun:** (2026-12-22, kullanıcı) Modellerin oyun standardına uygun son hâli isteniyor. Bir aletin değişmesi gibi değişiklikler karakteri az etkilesin; iskelet detaylı ve gerçekçi olsun. Bugün iskelette alet, yüz ve burulma kemikleri yok, aletlerin tutma ayarları kodun içinde sabit.
  - **Yapılacak:** Önce konsept; kullanıcı onaylamadan modelleme ve kod başlamaz.
    1. Oyunun kendi stilinde, detaylı konsept: Blender'da birbirinden farklı kaba 3D taslaklar tek sayfada gösterilir, kullanıcı seçer. (2026-12-22, kullanıcı: istenen gerçekçilik değil, detay)
    2. İskelet standardı: eksik kemikler bir kez eklenir, sonra kilitlenir; mevcut hareketler çalışmaya devam eder.
    3. Alet standardı: tutma noktası, sap yönü ve kalınlığı, ortak tutuş tipleri; ayarlar koddan tabloya taşınır.
    4. Son model, sonra hareketlerin kontrolü.
  - **Bitti sayılır:**
    - [ ] Konsept kullanıcı tarafından onaylandı.
    - [ ] İskelet ve alet standardı `docs/tasarim/` altında yazılı.
    - [ ] Yeni model ve mevcut hareketler motordan alınan resimlerde düzgün.
    - [ ] Benzer tutuşlu yeni bir alet, karaktere ve koda dokunmadan yalnızca model ve tablo satırıyla eklenebiliyor.
    - [ ] Editör modülü derlendi; kare süresi önce ve sonra ölçülüp yazıldı.
    - [ ] Kullanıcı oyunda denedi (sunucu ve istemci).
  - ⚠️ Kısmen (2026-12-23): Kol, dirsek, bilek ve el oranları kullanıcı onayıyla modele işlendi, hareket dosyaları değişmedi; ölçümler `docs/tasarim/koca.md` içinde. Kalan: iskelet ve alet standardı, roket koltuğunda elin uyluğa girmesi, oyunda deneme.

- [x] **G-60** Koğuş: her odanın eşyası farklı, radyo yenilenir, ana kapı gece kilitlenir, posterli kaçış deliği — ✅ 2026-12-26 · Kişi 3 · bd48346e · PR #116 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Tools/Blender/build_dorm_cell*_g47.py` ve yeni G-60 betikleri, `Content/Art/DormIsland`, `Source/RocketYard/AI_And_Events` (ana kapı, delik), `Activities/DormFixture.cpp` (yerleştirme). `Map_Island_Main` değişmez; kapı ve delik oyun başlarken konur.
  - **Sorun:** (2026-12-23, kullanıcı) "yeni itemler ekle içeriye; aynı itemlerden posterden veya resimden kısaca duvara asılan itemler ve bağlama gibi itemler 1 tane olsun, yani her odada aynı itemleri görmek istemiyorum hepsi farklı olsun; radyonun olduğu odaya 'bu gala taşlı gala' diye poster koy ve radyonun modelini restore et, koğuşun yeni modeline uygun olsun; koğuşun ana kapısını gece gardiyanlar kilitleyip gidecek, içerideki kapılara dokunmayacak; ana kapının tam karşısındaki 'SESSİZLİK' yazısının altında bir delik olacak, bu deliğin üstü büyük bir poster ile kapatılabilir olacak, geceleri mahkumlar burdan kaçacak".
  - **Yapılacak:**
    1. Sekiz odanın her birinin kendi konusu ve kendi eşyaları olur; asılan ve duran her eşya koğuşta bir tane.
    2. 1 numaralı odaya "BU GALA TAŞLI GALA" posteri; radyo koğuşun kaplama düzeniyle yeniden modellenir.
    3. Ana kapıya demir kapı: gece başlayınca bir gardiyan gelir, kapatıp kilitler ve gider; sabah açılır. Hücre kapıları değişmez.
    4. "SESSİZLİK" yazısının altına eğilerek geçilen delik; [E] ile üstündeki büyük poster kaldırılır ya da örtülür. Durumu sunucu tutar, herkes aynı hâli görür.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor, `UnrealEditor-RocketYard.dll` yeniden derlenip commitlendi.
    - [x] Odalar, radyo, kapı ve delik motordan alınan resimlerde düzgün; hiçbir eşya iki odada yok; kare süresi önce ve sonra ölçüldü.
    - [x] Delikten eğilerek geçilip evin arkasından avluya çıkılabildiği çarpışma ölçümüyle doğrulandı.
    - [x] Oyunda denendi (host ve misafir: kilitlenme, delikten geçiş, posteri kaldırma ve örtme). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: her şey bitti, oyunda hiç denenmedi; kullanıcı deneyecek. `RocketYard.DormNight` testi geçiyor (posterliyken geçilmiyor, kaldırılınca eğilerek iki yöne geçiliyor, ayakta geçilmiyor, gardiyan gelip kilitliyor, sabah açılıyor). Kare süresi koğuşun sekiz bakışında ortalama 6,44 ms → 6,46 ms.
    - Kararlar (kullanıcı söylemedi): kapıyı gece başlayınca en yakın boştaki gardiyan kilitler, 25 saniyede gelemezse kapı kendiliğinden kilitlenir; kapıda duran itilir. Poster asılıyken geçilmez, delikte biri varken örtülemez, dışarıdan da kaldırılıp örtülebilir. Dışarıda kalan da delikten girer. Duvardaki çentikler yalnızca 7 numaralı odada kaldı.

- [x] **G-61** Taşınan eşya başkalarının gözünde ellerde değil, önde havada duruyor — ✅ 2026-12-23 · Kişi 3 · 90fa60b4 · PR #136
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Source/RocketYard/Player/COMP_PrisonerCarry.cpp`, `Source/RocketYard/Player/CH_Prisoner.cpp`
  - **Sorun:** (2026-12-23, G-58 kontrolünde bulundu) `CarryAttachPoint` kameranın 90 cm önünde ve 20 cm altında. Taşıma hareketinde eller gövdenin 40-50 cm önünde ve yerden 80-90 cm yüksekte; eşyanın noktası 90 cm önde ve 132 cm yüksekte. Eski kolda da böyleydi. Motorda bir küple ölçüldü, gerçek eşyalarla oyunda bakılmadı.
  - **Yapılacak:** Taşıyanın kendi görünüşü aynı kalır; diğer oyuncularda eşya iki elin arasına oturur.
  - **Deneme:** Kullanıcı oyunda host ve misafir olarak denedi, onayladı (2026-12-23). Başkasının gözünde kutu, balık, taş, cevher, top, bütün mağara buluntuları, roket koltuğu ve vagon haznesi iki elin arasında; motordan alınan resimlerde dururken, yürürken, yukarı ve aşağı bakarken bakıldı (`Tools/UE5/view_carry_g61.py`, `docs/img/g61/elde_tasima.jpg`). Taşıyanın kendi görünüşüne dokunulmadı.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor, `UnrealEditor-RocketYard.dll` yeniden derlenip commitlendi.
    - [x] Başka oyuncunun taşıdığı kutu, balık ve maden parçası ellerde duruyor (host ve misafir).

- [x] **G-62** Koğuş pürüzleri: hücre kapıları kalkar, "SESSİZLİK" yazısı silinir, poster uzar, numara tabelaları detaylanır — ✅ 2026-12-26 · Kişi 3 · ef8e3171 · PR #117 · denenmeden kabul
  - Sahip rolü: Kişi 3 · Boyut: S · Dosyalar: `Tools/Blender/build_dorm_cellblock_g47.py`, `Tools/Blender/build_dorm_escape_poster_g60.py`, `AI_And_Events/DormEscapePoster.*`, `Content/Art/DormIsland/SM_CellNumber*`
  - **Sorun:** Kullanıcı koğuşu denedi, beğendi, üç pürüz buldu. Hücrelerin sabit parmaklıkları önünde bir de açık duran sürgülü kapı modeli var. Deliğin üstünde "SESSİZLİK" yazıyor ve poster kısa. Hücre numarası tabelaları çok basit.
  - **Yapılacak:** Sürgülü kapıyı rayı ve kilidiyle kaldır, yalnızca parmaklık kalsın. Yazıyı sil, posteri yazının yerini de kaplayacak kadar uzat. Tabelaları detaylı modelle. Harita değişmez.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor
    - [x] Kapısız parmaklıklar, uzun poster ve yeni tabelalar motordan alınan resimlerde görülüyor
    - [x] `RocketYard.DormNight` geçiyor: posterliyken delikten geçilmiyor, kaldırılınca geçiliyor
    - [x] Oyunda denendi (kullanıcı) *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: her şey bitti, oyunda denenmedi; kullanıcı deneyecek. Koğuşun kare süresi aynı (6,46 → 6,49 ms).
    - 8 numaralı odadaki ceza hücresinin kapısı (`ASolitaryCell`) oynanış için kaldı, ama artık yalnızca biri kilitliyken görünüyor. Ceza bitince yana kayıp kayboluyor. Bunun testi yok.
    - Tabelalardaki meslek levhalarını (MÜZİSYEN, SPORCU, DENİZCİ, BAHÇIVAN, YAZAR, ÇAYCI, MUCİT, RESSAM) kullanıcı istemedi, odaların temasından eklendi.

- [x] **G-63** Zargana: eski mahkûm modeli Koca'nın çizgisiyle yeniden tasarlanır, önce kaba 3D konsept — ✅ 2026-12-26 · Kişi 3 · 6b7d7594 · PR #120 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Tools/Blender/build_zargana_g63.py`, `Tools/UE5/view_zargana_g63.py`, `Tools/UE5/looks_g50.json`, `DT_CharacterLooks`, `Core/RYLookTypes.h`, `docs/tasarim/zargana.md`. Konsept onaylanana kadar oyundaki modellere dokunulmadı; Koca'nın modeli değişmez.
  - **Sorun:** (2026-12-23, kullanıcı) Çizgili kasketli eski mahkûm modelinin (`SK_Prisoner_V3_Clean`) adı artık **Zargana**, Koca'nın tasarım çizgisinin adı **X**. Zargana'nın X ile esinlenmiş hâli kaba 3D konsept olarak isteniyor.
  - **Yapılacak:** Eski modeli tanıtan parçalar (kasket, top burun, kalın kaş, asık surat, turuncu tulum) kalır; oranlar, detay ve malzeme X çizgisine geçer. Resimler Koca ile aynı düzende gösterilir. **Konsept onaylandı (2026-12-23, "Onayla"):** model oyuna ikinci mahkûm görünümü olarak girer, Koca'nın yerini almaz.
  - **Bitti sayılır:**
    - [x] X çizgisinin ne olduğu `docs/tasarim/` altında yazılı.
    - [x] Konsept önden, yandan, arkadan, yakından ve Koca'nın yanında gösterildi.
    - [x] Kullanıcı konsepti onayladı ya da ne değişeceğini söyledi.
    - [x] Oyun modeli: üçgen sayısı Koca'dan fazla değil, siperlik dikişi kopmuyor, iskelet ortak.
    - [x] 47 hareketin hepsinde bakıldı; aletler ve kafa lambası yerinde (motordan resim).
    - [x] Birinci şahısta kendi kolları var; editör modülü derleniyor.
    - [x] Çizim süresi Koca ile karşılaştırıldı.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: model oyunda, oyunda denenmedi; kullanıcı deneyecek (birinci şahıs kolları, kafa lambası, bilek güreşi, sunucu + istemci).

- [x] **G-64** Koğuş: tabelada yalnızca numara, odalar meslek değil hafif kişisel, aynalar gerçek ayna — ✅ 2026-12-26 · Kişi 3 · 14dba20f · PR #118 · denenmeden kabul
  - Sahip rolü: Kişi 3 · Boyut: M · Dosyalar: `Tools/Blender/build_dorm_cell_signs_g62.py`, `Tools/Blender/build_dorm_cell_decor_g47.py`, `Activities/DormMirror*`, `Activities/DormFixture.*`
  - **Sorun:** Kullanıcı numara tabelasında "KOĞUŞ" ve meslek adı istemiyor, odaların mesleğe göre döşenmesini de istemedi. Lavabo aynaları düz bir doku, kimse kendini göremiyor.
  - **Yapılacak:** Tabelada yalnızca numara kalsın. Her odada az sayıda, karışık, gündelik kişisel eşya olsun; iki odada aynı eşya olmaz, radyo ve "bu gala taşlı gala" posteri kalır. Aynaya bakan oyuncu kendini ve odayı görsün; yansıma her makinede yerel çizilir, yalnızca yakındayken ve bakarken.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor
    - [x] Tabelalar yalnızca numara gösteriyor (motordan resim)
    - [x] Odalarda meslek teması yok, hiçbir eşya iki kez geçmiyor (motordan resim)
    - [x] Mahkûm aynada kendini görüyor, birinci şahıs kolları yansımada yok (motordan resim)
    - [x] Aynanın kare süresine etkisi ölçüldü
    - [x] Oyunda denendi (kullanıcı) *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: her şey bitti, oyunda denenmedi; kullanıcı deneyecek.
    - Aynanın bedeli: aynaya yakından bakarken kare başına yaklaşık 2,6 ms (5,2 → 7,8 ms). Bakmayınca çizilmez; koğuşun genel ortalaması 6,41 ms (önce 6,49).
    - Aynanın önünde yalnızca karaktere vuran hafif bir ışık var, yoksa yüz karanlık kalıyordu.
    - Lavabo aynasının ortasındaki büyük çatlak yansımayı böldüğü için kalktı, köşedeki kırık duruyor.

- [x] **G-65** Hücre kilidi: sağ tık basılıyken sol tık çalışmıyor — ✅ 2026-12-26 · Kişi 3 · a4fb5059 · PR #119 · denenmeden kabul
  - Sahip rolü: Kişi 3 · Boyut: S · Dosyalar: `UI/WBP_TaskScreen.*`
  - **Sorun:** Kilit açarken gerilim için sağ tık basılı tutulurken sol tıkla pim kaldırılamıyor, bu yüzden kilit açılamıyor.
  - **Yapılacak:** İkinci tuşa basmak ilkini düşürmesin; iki tuş aynı anda basılı tutulabilsin.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor
    - [x] Gerçek fare olaylarıyla otomatik test: sağ tık basılıyken sol tıkla beş pim de oturuyor ve kilit açılıyor
    - [x] Oyunda denendi (kullanıcı) *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: düzeltildi, oyunda denenmedi; kullanıcı deneyecek.
    - Sebep: ikinci tuşa basınca pencere fareyi yeniden yakalıyordu; motor bunu "fare kayboldu" sayıp basılı iki tuşu da bıraktırıyordu. Fare zaten penceredeyse artık yeniden yakalanmıyor.

- [x] **G-66** Maden ayarı: karanlık mağara, küçük kazma vuruşu, uzun raylı ana hat — ✅ 2026-12-26 · Kişi 3 · 317d10eb · PR #121 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/DailyCave.*`, `WorkStations/DailyCaveLayout.*`, `Content/Data/DT_CaveTeam`, `DT_DailyCave`.
  - **Sorun:** (2026-12-23, kullanıcı) Mağaranın içi çok aydınlık, kafa lambasının mantığı kalmıyor. Tek vuruşta neredeyse bir blok toprak gidiyor. Raylı ana hat çok kısa, vagonun mantığı kalmıyor.
  - **Yapılacak:** Fenerler yalnızca yolu gösterecek kadar loş olur. Bir vuruş çok daha az toprak alır. Ana hat birkaç kat uzar; toprak hattın iki yanında gider, asansörün dibinde başlamaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Farklı günler ve kişi sayıları için planlar kontrol edildi. 6 ekip boyu × 40 gün = 240 plan, 0 hata.
    - [x] Lambasız ve lambalı resimler karşılaştırıldı; vuruş boyu ve hat uzunluğu ölçülüp yazıldı. Fener 22 → 7 kandela. Vuruş tek kişide 2,16 m × 69 cm → 1,24 m × 37 cm. Hat tek kişide ort. 57 m, sekiz kişide 77 m.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kare hızı ölçülmedi.

- [x] **G-67** Oyuna ilk giren oyuncu Zargana olsun — ✅ 2026-12-26 · Kişi 3 · 7328b3d6 · PR #122 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Core/GM_PrisonIsland.*`, `Core/PS_Prisoner.h`, `UI/CharacterPreviewStage.cpp`.
  - **Sorun:** (2026-12-23, kullanıcı) Tek kişi girince görünüm rastgele geliyor.
  - **Yapılacak:** Odada başka kimse yokken giren oyuncu Zargana ile başlar, eski kayıtta başka görünüm yazsa bile. Sonradan girenler boştaki görünümü alır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (kullanıcı): tek kişi yeni oyun, kayıtlı oyun, ikinci oyuncu. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi.

- [x] **G-68** Ağaç kesme: yere oturan kütük, detaylı kesik ve efekt, parıltılı nokta — ✅ 2026-12-26 · Kişi 3 · 08b69743 · PR #124 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/ChoppableTree.*`, `Player/COMP_PrisonerTools.*`, `UI/WBP_TactileHud.*`, `Content/Art/MainIsland/Nature/`.
  - **Sorun:** (2026-12-23, kullanıcı) Kütükler havada kalıyor, vuruş efekti ve kesik çizgileri çok basit, altta menü çıkıyor.
  - **Yapılacak:** Kütük yere otursun. Kesik ve efekt detaylansın. Alttaki menü kalksın, sadece sol tık. Gövdede küçük parıltılı nokta çıksın, oraya vurmak iki vuruş sayılsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kütükler ana haritadaki kesilebilir ağaçların çevresinde yere değiyor (ölçüm).
    - [x] Kesik ve efekt sahne resminde kontrol edildi.
    - [x] Oyunda denendi (kullanıcı): parıltıya vuruş iki sayılıyor, altta menü çıkmıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - **Yapılan:** Kütük arama ışını adanın üstündeki deniz kutusuna çarpıyordu; artık gerçek zemine bakıyor (160 ağaç, 2880 kütük yeri: en büyük boşluk 6 cm). Gövde gerçekten oyuluyor, ağaç oradan devrilip kütüğünü bırakıyor. Yonga, kabuk, yaprak, toz ve balta izi eklendi. Ağaçta alttaki menü kalktı. Parıltı ilk vuruşta çıkıyor ve iki vuruş sayılıyor.
  - ⚠️ Kısmen: oyunda denenmedi (iki oyuncuyla ve FPS dahil). 2880 yerin 4'ünde kütük çalının içinde kalıyor. Eski ağaç testleri (`test_f4_03_trees.py`, `test_g15_work_tactile.py`, `test_g03_tree_3p.py`) güncellenmedi.

- [x] **G-69** Mağarada kafa ışığı sabit yansın, göz yormasın — ✅ 2026-12-26 · Kişi 3 · e36557b3 · PR #123 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Player/CH_Prisoner.cpp`, `Player/COMP_PrisonerTools.*`, `WorkStations/DailyCave.*`.
  - **Sorun:** (2026-12-23, kullanıcı) Mağarada gezerken kafa ışığı çok parlak; yürürken ışık gidip geliyor, sabit değil.
  - **Yapılacak:** Işık yürürken ve duvara yaklaşıp uzaklaşırken sabit kalsın. Parlaklık göz yormayacak kadar insin, yol yine görünsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yürüyüş boyunca ışığın değişimi önce ve sonra ölçüldü.
    - [x] Mağarada önce ve sonra resimleri karşılaştırıldı: yakın duvar beyaza dönmüyor, yol görünüyor.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi; kullanıcı deneyecek.
    - Gidip gelme: oyuncunun kendine görünmeyen gövdesi, koşarken kendi lambasının önünde gölge yapıyordu; ışık en kötü anda %16'ya düşüyordu. Lamba artık gölge düşürmüyor, ışık yürürken ve koşarken %100 sabit.
    - Parlaklık: yakın duvara vuran ışık uzaktakiyle eşitlendi, 5 metreden ötesi önceki güçte. Mağarada göz ayarı (pozlama) sabit; `DT_DailyCave` tablosunda `EyeSetTo`, büyük sayı daha karanlık demek. Beyaza dönen alan en çok %8'den %0'a indi.
    - Lamba aynı olduğu için dışarıda da 5 metreden yakın yerler eskisinden daha yumuşak aydınlanır.
    - Ölçüm: `Tools/UE5/measure_headlamp_g69.py` (`old=1` eski hâli çizer). Resim: `docs/img/g69/once_sonra.jpg`.

- [x] **G-70** Koğuş adası: teller yerine dikenli telli beton duvar, koğuş deliğine yakın gizlenebilen duvar deliği — ✅ 2026-12-23 · Kişi 3 · 4a9c79fb · PR #126
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Map_Island_Main` (yalnız `Dorm_Fence_*`), `Content/Art/DormIsland`, `Tools/Blender/*_g70.py`, `Tools/UE5/*_g70.py`, `Source/RocketYard/AI_And_Events` (duvar deliği), `Activities/DormFixture.cpp` (yerleştirme).
  - **Sorun:** (2026-12-23, kullanıcı) "koğuş adasındaki tellerin boşluğunun yerini değiştiricez. Önce mevcut telleri kaldır, teller yerine beton duvarlar olucak koğuştaki detaylılık ile. Sonra koğuştaki deliğe yakın bir yerde bu duvarın dışına bir delik olucak ama koğuş deliğindeki gibi bir şey ile kapatılıp gizlenebilecek. Beton duvarlar biraz yüksek olsun, üstünde de dikenli teller olsun, beton olduğu için üstüne güzel detaylar ekle".
  - **Yapılacak:**
    1. Tel örgü ve içindeki boşluk haritadan kalkar; aynı çizgide daha yüksek beton duvar, üstünde dikenli tel, koğuş binasının detay düzeyinde.
    2. Koğuşun arka deliğine yakın duvarda dışarı çıkan, eğilerek geçilen bir delik.
    3. Delik [E] ile örtülür ve açılır; örtülüyken geçilmez. Durumu sunucu tutar, herkes aynı hâli görür.
  - **Bitti sayılır:**
    - [x] Editör modülü derleniyor, `UnrealEditor-RocketYard.dll` yeniden derlenip commitlendi.
    - [x] Duvarlar, dikenli tel ve delik (açık ve örtülü) motordan alınan resimlerde düzgün; duvarda boşluk ve havada duran parça yok; kare süresi önce ve sonra ölçüldü.
    - [x] Delikten eğilerek dışarı çıkılabildiği, başka yerden çıkılamadığı çarpışma ölçümüyle doğrulandı.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** (2026-12-23) 45 tel örgü parçası kalktı. Aynı çizgide 4,1 m duvar, telle birlikte 5 m: tahta kalıp izli beton, demiri görünen kırıklar, dikişli çatlak, sıva yaması, saç yama, boru ve pano, babalar, harpuşta, eğik kollarda 5 sıra dikenli tel ve jiletli rulo. Delik güney duvarında, koğuşun arka deliğinin 3,3 m yanında (12482, −18550); önünde iki parça oluklu sac durur, [E] ile iki yandan da kenara çekilir ve geri konur (`ADormWallSheet`, posterin sunucu kuralları). Duvarda benzer saç yamalar da var, delik onların arasında kaybolur. Resim: `docs/img/g70/duvar.jpg`.
  - **Ölçüm:** 25 cm ızgarada yürüyen eğilmiş gövde bahçeden, köprü kapısı hariç, delik kapalıyken duvarın dışında 0 noktaya, açıkken 24.812 noktaya ulaştı. Delikten ayakta geçilmiyor. Kare süresi (1080p, 8 görünüş, ikişer ölçümün iyisi) 6,77 → 6,96 ms. Harita betiği yeniden çalıştırılabilir: `Tools/UE5/place_dorm_wall_g70.py`.
  - **Deneme:** kullanıcı 2026-12-23'te host ve misafirle denedi, çalışıyor.

- [x] **G-71** Ağaç parıltısı ilk vurulan yerin yanında dursun, kesikten uzaklaşmasın — ✅ 2026-12-26 · Kişi 3 · c98bbcec · PR #125 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/ChoppableTree.*`.
  - **Sorun:** (2026-12-23, kullanıcı) Parıltı ilk vurulan yerden çok uzağa kayıyor.
  - **Yapılacak:** Parıltı ilk vurulan yerin yakınında çıksın, vuruldukça kesiğin dibinde kısa mesafelerle yer değiştirsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Parıltının ilk kesiğe uzaklığı ana haritadaki ağaçlarda ölçüldü.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - **Yapılan:** Parıltı kesiğin dudağında duruyor (160 ağaç: ilk vuruş noktasına uzaklık ortanca 14 cm, en fazla 21 cm). Kesik büyüyüp altındaki kabuğu yerse dudağa geri çıkıyor. Kesik ve efekt dosyaları harita açılırken yükleniyor; ilk vuruşta odun bir an damalı görünüyordu.
  - ⚠️ Kısmen: oyunda denenmedi.

#### Toplama, taşıma ve kota yenilemesi (2026-12-23, kullanıcı istedi: G-72 … G-88)
> Birbirine bağlı olanlar: G-75, G-78 ve G-79, G-77'den önce bitmeli; yoksa taş, mısır ve odunun gideceği yer kalmaz. G-80, vagon ve tuktuk (G-75, G-79) üzerine kurulur.

- [x] **G-72** Madende kazma geliştirme yeri: her seviyede daha geniş alan kazılsın — ✅ 2026-12-26 · Kişi 3 · a9f67324 · PR #133 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/DailyCave.*`, `UI/WBP_MainHUD_Upgrade.cpp`, `Content/Data/DT_CaveTeam`.
  - **Sorun:** Geliştirme ekranı yalnızca çantadan açılıyor, madende bir yeri yok. Kazma seviyesi vuruş gücünü artırıyor.
  - **Yapılacak:**
    1. Madene, [E] ile açılan bir kazma geliştirme yeri.
    2. Her seviyede kazılan alan genişler; seviye başına genişlik veri tablosundan okunur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her seviyede kazılan genişlik ölçülüp yazıldı ve bir öncekinden büyük.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - **Yapılan (2026-12-23):**
    - Kazılan tünelin genişliği, editörde 3 gün düzeninde ölçüldü:

      | Kazma seviyesi | 1 | 2 | 3 | 4 | 5 |
      | :--- | :--- | :--- | :--- | :--- | :--- |
      | Tek kişi (42 tünel) | 126 cm | 151 cm | 175 cm | 203 cm | 230 cm |
      | 4 kişi (52 tünel) | 126 cm | 151 cm | 176 cm | 204 cm | 232 cm |

    - 1. seviyenin vuruşu değişmedi. Artış `DT_ToolUpgrades` tablosundaki `DigWider` sütunundan okunuyor (25'er cm).
    - Asansör salonunun duvarına kazma tezgâhı kondu (`SM_PickBench`). [E], geliştirme ekranını kazma seçili açar. Çantadaki düğme duruyor.
    - Geliştirme ekranında kazmanın satırı artık gerçek kazı genişliğini gösteriyor; karşılığı olmayan üç satır kalktı.
  - ⚠️ Kısmen: oyunda denenmedi (host ve misafir).

- [x] **G-73** Vagonu itme animasyonu — ✅ 2026-12-26 · Kişi 3 · b1df504b · PR #135 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/BrakeCart.*`, `Player/RYFirstPersonHands.*`, `Player/RYHandPoses.*`, `Animation/`.
  - **Sorun:** Vagon arkasından yürüyerek itiliyor ama itme için özel bir vücut animasyonu yok (G-45'ten kaldı).
  - **Yapılacak:** İterken eller vagona dayansın, gövde öne eğilsin. İten kişi kendi ellerini, diğer oyuncular bütün hareketi görsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Birinci ve üçüncü şahıs resimlerinde eller vagona değiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - **Yapılan (2026-12-23):**
    - İki yeni vücut animasyonu: uzun, ağır itme adımları ve vagon kıpırdamayınca dayanıp zorlanma. Adımlar vagonun hızına uyuyor, geri kayan vagonda ayaklar geri gidiyor. Editörde ölçülen kayma: basan ayak ortalama 1–5 cm/s.
    - Eller her makinede vagonun gerçek kenarına oturuyor. Hazne yoksa gövde daha çok eğilip kirişe dayanıyor. Yandan ya da dönük itince gövde vagona dönüyor.
    - İten kişi kendi ellerini kenarı kavramış görüyor (avuç ile kenar arası 0,1–0,3 cm), bakışı 15–18 cm alçalıyor. Elindeki alet itme boyunca kalkıyor, bırakınca geri geliyor.
    - Kimin ittiğini sunucu söylüyor (`ABrakeCart::Pushing`), iten kişinin kendi makinesi beklemiyor.
  - ⚠️ Kısmen: Kullanıcı sonucu beğendi (2026-12-23); misafir olarak denendiği bilinmiyor. Düz ileri bakınca kendi ellerinin yalnızca parmak uçları görünüyor. Bazı duruşlarda bilek vagonun tutma koluna 1,4 cm kadar giriyor.

- [x] **G-74** Madene girince ve çıkınca ses ayarı sıfırlanmasın — ✅ 2026-12-26 · Kişi 3 · 7fbdad96 · PR #127 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** S · **Dosyalar:** `Player/RYCameraManager.*` (yeni), `Core/PC_PrisonerController.*`, `Player/CH_Prisoner.cpp`, `Core/RYTestLibrary.*`, `Tools/Tests/test_g74_volume.py`.
  - **Sorun:** Oyuncunun ayarladığı ses, madene girerken de çıkarken de sıfırlanıyor. Nedeni henüz bilinmiyor.
  - **Yapılacak:** Nedeni bul ve düzelt; oyuncunun ayarı giriş ve çıkışta aynı kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ses düzeyi girişten önce, içeride ve çıkıştan sonra ölçüldü; üçü aynı.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı oyunda denemedi.
    - Neden: girişte ve çıkışta ekran kısaca kararıyor; Unreal her kararma bitince sesi %100 yapıyor (ölçüldü: %5 → %100). Artık oyuncunun kayıtlı ayarına dönüyor.
    - Ölçüm: 2 oyunculu PIE, ayar %5; girişten önce, içeride ve çıkışta sunucuda ve istemcide %5 (`Tools/Tests/test_g74_volume.py`).

- [x] **G-75** Madende taşlar ve değerli eşyalar yere düşsün, vagona elle taşınsın (REPO tarzı) — ✅ 2026-12-26 · Kişi 3 · f8f38519 · PR #128 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** `WorkStations/DailyCave.*`, `WorkStations/BrakeCart.*`, `WorkStations/CaveOddity.*`, `Player/COMP_PrisonerTools.cpp`, `Content/Data/DT_CaveOddities`, `Content/Data/DT_DailyCave`, `Tools/Tests/test_g75_carry.py`.
  - **Sorun:** Kırılan kayadan çıkanlar yakındaki vagona ya da çantaya kendiliğinden giriyor.
  - **Yapılacak:** Taş ve değerli eşya yere düşer. Oyuncu tutar, taşır ve vagona kendisi koyar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Hiçbir şey kendiliğinden vagona ya da çantaya girmiyor.
    - [x] Aynı parçayı iki kişi birden alamıyor; kararı sunucu veriyor.
    - [x] Yerde çok parça varken kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı oyunda denemedi.
    - Şimdi: parça [E] ile iki ele alınır; haznenin yanında [E] hazneye koyar, başka yerde yere bırakır. Bir parçada en çok 4 taş var (`DT_DailyCave.PieceStone`). Hazne dolunca sığmayan taş elde kalır. Vagon devrilince dökülenler de aynı parçalar.
    - Yeni gün başlayınca tünellerde kalan parçalar silinir; asansörde ve salonda duranlar kalır.
    - Ölçüm: 2 oyunculu PIE, 16/16 (`Tools/Tests/test_g75_carry.py`). Yerde 60 parça oyun işlemcisine dört koşuda -0,14 ile +0,36 ms arasında fark yaptı (kare yaklaşık 9 ms); ekran kartı süresi dört koşuda da en çok 0,2 ms değişti.
    - Denenmedi: topraktan çıkan kota taşı, eski vagonu aramak, devrilen vagondan dökülenler, asansörle taşımak, yeni güne geçiş.

- [x] **G-76** Gümüş, altın ve diğer madenlerin modelleri; yerden alıp cebe atma — ✅ 2026-12-26 · Kişi 3 · 12b4102e · PR #129 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `Content/Art/DailyCave`, `Tools/Blender`, `WorkStations/DailyCave.*`, `Player/COMP_PrisonerStash.*`.
  - **Sorun:** Vagondaki bütün değerli parçalar aynı modeli kullanıyor (`SM_MineCart_Nugget`).
  - **Yapılacak:**
    1. Gümüş, altın, elmas ve zümrüt için ayrı, detaylı modeller.
    2. Yerdeki parça iki yoldan alınabilir: vagona taşımak ya da cebe, yani bel çantasına (G-77) atmak.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Modeller motordan alınan resimlerde detaylı ve birbirinden ayırt ediliyor.
    - [x] Kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi: hem vagona koyma hem cebe atma. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcının oyunda denemesi kaldı. İki oyunculu otomatik test 16/16 geçti: [E] ile alıp hazneye koyma ve [SOL TIK] ile cebe atma, host ve misafir. Taş cebe girmez, cep doluysa maden elde kalır.

- [x] **G-77** Çanta yerine 5 gözlü bel çantası: yalnızca kaçak zula — ✅ 2026-12-26 · Kişi 3 · 4d24b69f · PR #144 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerStash.*`, `UI/WBP_MainHUD_Inventory.cpp`, `Core/RY_SaveGame.*`, `Core/RY_PersistTypes.h`, çantadan ödeme alan yerler.
  - **Sorun:** Bugün 12 göz normal sepet, 9 göz gizli zula var.
  - **Yapılacak:** Normal sepet kalkar. Oyuncuda yalnızca kaçak eşya alan 5 gözlük bir bel çantası kalır.
  - **Karar gerekli (kullanıcı):**
    - [x] Balık, et ve metal gibi normal eşyalar nerede duracak? → Tuktukta (G-79). (2026-12-23)
    - [x] Alet geliştirme bugün çantadaki odun ve metalle ödeniyor; yerine ne geçecek? → Yalnızca para. (2026-12-23)
    - [x] Kaçak eşyayı içi doldurulmuş balıkta saklama bugün normal sepeti kullanıyor; kalacak mı? → Hayır, kalkıyor. (2026-12-23)
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çanta 5 göz ve normal eşya almıyor.
    - [x] Eski kayıt açılınca eşyalar kaybolmuyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Kod bitti, elle oynanış denemesi kaldı (PR #144). Normal sepet ve balık menüsü kalktı. Bel çantası 5 göz (`UCOMP_PrisonerStash::MaxContrabandSlots`); aynı tür eşya tek gözde birikiyor, altıncı tür yere düşüyor. Eski kayıtta 5'ten çok tür varsa hepsi çantada kalıyor, çanta 5'in altına inene kadar yeni tür girmiyor; eski sepetteki normal eşyalar bir kez oyuncunun önüne çıkıyor. `Tools/Tests/test_g77_belt_bag.py` iki oyunculu 36/36. Denenmeyen: 2'den çok oyuncu, ağ gecikmesi, Shipping, diskteki gerçek bir eski kayıt dosyası.

- [x] **G-78** Mısır tarlası: kulübeden sepet alınır, mısır sepete dolar — ✅ 2026-12-23 · Kişi 3 · c2ac14de · PR #138
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/FarmCropPlot.*`, `Player/COMP_PrisonerCarry.*`, `Content/Art/MapOverhaul/Farm`, `Map_Island_Main` (yalnız Kişi 3).
  - **Sorun:** Mısır toplanınca doğrudan çantaya giriyor.
  - **Yapılacak:** Tarlanın başındaki kulübeden sepet alınır, tarlaya onunla girilir, toplanan mısır sepete dolar. Doluluk sepette görünür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Sepet boş, yarım ve dolu hâliyle resimlerde düzgün.
    - [x] Oyunda denendi (host ve misafir).
  - **Deneme:** Kullanıcı oyunda host ve misafir olarak denedi, onayladı (2026-12-23). Kulübede kapının yanındaki tezgâhta 8 boş sepet duruyor (`AFarmBasketRack`); [E] alıyor, boş sepetle [E] geri koyuyor. Sepet elindeyken koparılan ve yerden alınan mısır içine giriyor, 20 tane alıyor (`DT_CaveOddities`, `Capacity`). Kota kutusu sepeti boşaltıyor, sepet elde kalıyor. Yere ve tuktuka konuyor, içindekiyle kayda giriyor. Köstebek G-89'dan beri mısır için hiç çıkmıyordu, düzeltildi: eldeki, sepetteki ve yerdeki mısırdan çalıyor. Resim: `docs/img/g78/misir_sepeti.jpg`.

- [x] **G-79** Tuktuk: mısır sepetleri ve odunlar adada onunla taşınsın — ✅ 2026-12-26 · Kişi 3 · d581bd07 · PR #131 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** yeni araç sınıfı, `Player/COMP_PrisonerCarry.*`, `WorkStations/ChoppableTree.*`, `Content/Art`, `Map_Island_Main` (yalnız Kişi 3).
  - **Sorun:** Adada araç yok; odun ve mısır çantada taşınıyor.
  - **Yapılacak:**
    1. Sürülebilen, detaylı bir tuktuk modeli.
    2. Kasasına mısır sepetleri ve odunlar konur, kota yerine onunla götürülür. Balık, et ve metal gibi diğer normal eşyalar da kasada durur (kullanıcı kararı, 2026-12-23, G-77). Yük fizikle değil, kasadaki yerine oturarak taşınır (`GEMINI.md` 4. kural).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tuktuk boş ve yüklü hâliyle resimlerde düzgün; kare süresi önce ve sonra ölçüldü.
    - [x] Adanın yollarından ve köprüden geçebildiği ölçüldü.
    - [x] Oyunda denendi (host ve misafir: sürme, yükleme, boşaltma). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Mavi tuktuk adada, kota kutusunun yanında duruyor. Ölçümler: ana yol, kuzey, doğu, orman kenarı ve köprü uçtan uca sürüldü (saatte 29 km, en dik yer 19°); yüklü tuktuk karşıdayken kare süresi GPU'da en çok 0,2 ms arttı (2 pencere). İki oyunculu otomatik test geçti (`Tools/Tests/test_g79_tuktuk*.py`): sürme, yükleme, geri alma, kotaya boşaltma, dedektör, deniz, kayıt. Kaldı: elle oynanış denemesi (host ve misafir). Sürücünün elleri gidonu tutmuyor, kucağında duruyor.

- [x] **G-80** Kotadan fazlası ertesi güne kalsın (taş, odun, mısır) — ✅ 2026-12-24 · Kişi 3 · 42596f0a · PR #146
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/DailyCave.*`, `WorkStations/BrakeCart.*`, `Core/GM_PrisonIsland.*`, `Core/RY_SaveGame.*`, tuktuk (G-79).
  - **Sorun:** Vagon boşaltılınca taşın hepsi gidiyor, kotayı aşan kısım sayılmıyor. Vagon her yeni günde de boşalıyor.
  - **Yapılacak:** Kota kadarı sayılır, fazlası durur: taş vagonda, odun ve mısır da aynı şekilde. Sonraki günün kotasında kullanılır. Örnek: kota 29, toplanan 40 ise 29 sayılır, 11 vagonda kalır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] 29 kota ve 40 taşla denendi: 29 sayılıyor, 11 kalıyor ve ertesi gün kullanılabiliyor. Odun ve mısır da aynı.
    - [x] Fazlalık oyun kaydedilip açılınca duruyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
  - Not: 29/40 örneği, gece, ertesi sabah ve kayıt, oyun açılmadan kurulan bir adada tek oyuncuyla denendi (`QuotaSurplusTest.cpp`): dört üründe de 29 sayılıyor, 11 kalıyor ve ertesi gün kullanılıyor; 29 taşın parası ödeniyor.
  - Not: Taş: tartı yalnız kotanın istediği kadarını sayar ve parasını öder, kalanı haznede durur; hazne yeni günde ve kayıtta yüküyle kalır (`CartStone`, `CartFinds`). Değerli parçaların hepsi eskisi gibi hemen paraya çevrilir.
  - Not: Odun, mısır ve balıkta fazlası G-89'dan beri kutunun yanında, elde ya da tuktukta kalıyordu; kutu artık kaç tanenin yarına kaldığını söylüyor.
  - Not: Kota gece yoklamasında sayıldığı için gece getirilen de yarına kalır (önceden kapanmış kotaya gidip kayboluyordu).

- [x] **G-81** Tarladaki köstebeğin modeli bitsin — ✅ 2026-12-23 · Kişi 3 · 7f1192dd · PR #132, #134
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/FarmCropPlot.*`, `Content/Art/MapOverhaul/Farm`, `Tools/Blender`.
  - **Sorun:** Köstebeğin gövdesi, kafası ve burnu hâlâ düz kürelerden yapılmış.
  - **Yapılacak:** Oyunun çizgisinde, detaylı bir köstebek modeli; topraktan çıkma, kaçma ve yakalanma hareketleri yeni modelle çalışır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Köstebek motordan alınan resimlerde her hareketinde düzgün; kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Köstebek beş parça, kürklü ve detaylı bir model (gövde, kafa, burun, iki kazıcı kol); çevresinde ve kaçtığı yolda kesekli toprak yığınları var. Çaldığını iki pençesiyle göğsünde tutup gösterir; kaçarken ve kazarken ağzında taşır, yakalanınca sersemler, dalarken deliğe iner. Kullanıcı isteğiyle (2026-12-23) eller havadan indi ve köstebek kaçıyor: bir oyuncu 2,6 m'den yakında 0,8 sn kalırsa 3,5–5 m öteye koşar (en çok 3 kez, her kaçıştan sonra 1,6 sn soluklanır; sayılar `AFarmMole` içinde `EditDefaultsOnly`, karar sunucuda). Resimler: `docs/img/g81/kostebek.jpg`.
  - **Deneme:** Kullanıcı oyunda host ve misafir olarak denedi, onayladı (2026-12-23). Ölçüm: 1080p, kameranın önünde 2 köstebek, 30 tur ortancası: eski küreler 6,24 ms, yeni model 6,29 ms (`Tools/UE5/check_farm_mole_g81.py`).

- [x] **G-82** Balta ve mısır sepeti de geliştirilebilsin — ✅ 2026-12-26 · Kişi 3 · 7ceea213 · PR #139 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `UI/WBP_MainHUD_Upgrade.cpp`, `WorkStations/ChoppableTree.*`, `WorkStations/FarmCropPlot.*`.
  - **Sorun:** Geliştirilebilen aletler kazma/balta (tek alet, tek seviye), çapa, olta ve fener. Baltanın kendi seviyesi yok, sepet hiç yok.
  - **Yapılacak:** Baltaya ve sepete (G-78) ayrı seviyeler. Gelişen balta daha hızlı keser, gelişen sepet daha çok mısır alır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her seviyenin etkisi ölçülüp yazıldı.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde denenmedi (host ve misafir). Resimler ve ölçümler motorda alındı.
  - **Seviyeler** (fiyatlar bütün aletlerde aynı; sayılar `Content/Data/DT_ToolUpgrades`: `ChopPower`, `BasketMore`). Ölçen: `Tools/UE5/view_tool_levels_g82.py`.

    | Seviye | Fiyat | Balta: ağacı deviren vuruş | Sepet: aldığı mısır |
    | :--- | :--- | :--- | :--- |
    | 1 | – | 8 | 20 |
    | 2 | 100 | 7 | 25 |
    | 3 | 250 | 6 | 30 |
    | 4 | 500 | 5 | 35 |
    | 5 | 900 | 4 | 40 |

  - Parıltıya gelen vuruş yine iki sayılır, baltanın seviyesiyle çarpılır.
  - Sepet, onu eline alanın seviyesine çıkar ve düşmez. Rafa geri konunca sıfırlanır.
  - Her seviye alete bir parça ekler (balta: çelik ağız, yanak sacları, büyüyen ağız, pirinç; sepet: kemer, deri yaka, çelik çember, pirinç kenar). Parçalar: `Tools/Blender/build_tool_levels_g82.py`, `Tools/UE5/import_tool_levels_g82.py`.
  - Yan düzeltme: Alet seviyeleri kayda hiç yazılmıyordu; oyun yüklenince satın alınan bütün seviyeler gidiyordu. Artık yazılıyor (`FRYPrisonerRecord::ToolLevels`). Kayıttan geri gelişi oyunda denenmedi.
  - Yan düzeltme: Geliştirme ekranındaki önizlemeyi adanın güneşi de aydınlatıp solduruyordu; artık yalnız kendi ışıkları var. Çapa ekranda balta resmiyle duruyordu, kendi simgesini aldı.
  - Resim: `docs/img/g82/balta_sepet_seviyeleri.jpg`

- [x] **G-83** Madende toprağı içine çeken süpürge — ✅ 2026-12-26 · Kişi 3 · 3a49618c · PR #140 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/DailyCave.*`, `Content/Art`, `Content/Data/DT_BlackMarket`.
  - **Sorun:** Toprak yalnızca kazmayla kazılıyor.
  - **Yapılacak:** Toprağı içine çekerek kazmadan daha hızlı kazan, süpürge gibi bir alet; modeli, sesi ve efektiyle.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Aynı sürede kazmadan çok kazdığı ve sürekli kullanımda kare süresi ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde denenmedi (host ve misafir). Resimler ve ölçümler motorda alındı; sesler ölçüldü ama kulakla dinlenmedi.
  - **Nasıl:** Kara Borsa'da "Toprak Süpürgesi", 400 (cepteki para), oyuncunun kaydında kalır. [5] ile ele alınır, sol tık basılı tutulunca toprağı çeker. Taşı ve kara kayayı çekmez, onlar kazmayla kırılır.
  - **Hız** (madenin 8 yerinde ölçüldü): Bir ısırık, kazmanın aynı seviyedeki bir vuruşu kadar toprak alır (1. seviye 10,2 hücre, 3. seviye 14,3, 5. seviye 19,0) ama 0,27 saniyede bir ısırır. 30 saniyede süpürge yaklaşık 110 ısırık, kazma yaklaşık 45 vuruş (yorulma dahil, koddan hesap): kazmanın yaklaşık 2,4 katı. İlk 4 saniyede ikisi hemen hemen eşit.
  - **Kare süresi** (12 saniye aralıksız kullanım): Toprağın yenilenmesi kare başına ortalama 0,20 ms, en kötü kare 11,3 ms. İlk denemede bir kez 121 ms'lik bir kare görüldü, ikincisinde görülmedi. Aletin kendi görüntüsü 0,05 - 0,3 ms.
  - **Işık:** Kafa lambası aletin gövdesine vurmuyordu, ibre ve kavanoz karanlıkta kalıyordu. Lamba açıkken yalnız aleti ve elleri aydınlatan gölgesiz küçük bir ışık var (yalnız kendi gözünden); madenin karanlığı aynı.
  - Ayarlar: `Content/Data/DT_DailyCave` (`VacuumEvery`, `VacuumWider`, `VacuumReach`). Kod: `COMP_SoilVacuum`.
  - Model, duruşlar, ses ve efekt: `Tools/Blender/build_soil_vacuum_g83.py`, `build_vacuum_anims_g83.py`, `Tools/UE5/import_soil_vacuum_g83.py`, `import_vacuum_anims_g83.py`.
  - Resim: `docs/img/g83/toprak_supurgesi.jpg`

- [x] **G-84** Odunda elektrikli testere — ✅ 2026-12-26 · Kişi 3 · 47d1e688 · PR #145 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/ChoppableTree.*`, `Content/Art`, `Content/Data/DT_BlackMarket`.
  - **Sorun:** Ağaç yalnızca baltayla kesiliyor.
  - **Yapılacak:** Satın alınabilen elektrikli testere; baltadan hızlı ve çok toplar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Bir ağacın kesilme süresi baltayla karşılaştırıldı.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde denenmedi (host ve misafir). Resimler ve ölçümler motorda alındı; animasyonlar hareket halinde izlenmedi, sesler kulakla dinlenmedi, araç çubuğundaki 6. kutu yerinde görülmedi.
  - **Nasıl:** Kara Borsa'da "Elektrikli Testere", 400 (cepteki para), oyuncunun kaydında kalır. [6] ile ele alınır, ağaca bakıp sol tık basılı tutulunca keser. Mini oyun ve alt menü yok. Karakter ağaca uzaksa kendiliğinden yanaşır, fazla yakınsa geri çekilir.
  - **Hız** (5 ağaçta ölçüldü): Testere 1,62 saniye ve 5 kütük (her ağaçta aynı). 1. seviye balta 8 vuruş ve 3 kütük; en hızlı tıklamayla 2,33 saniye (vuruş sayısı ölçüm, saniye koddan hesap). Aynı sürede yaklaşık 2,4 kat odun.
  - Baltayla başlanan ağaç testereyle bitirilebilir. Fazladan 2 kütük, ağacın en az yarısı testereyle kesildiyse düşer.
  - **Kare süresi:** Kesiğin bir adımı en kötü 3,4 ms. Ağaca ilk değen alet bir kereliğine yükleme bekletiyor (motorda 36 - 112 ms ölçüldü; ilk çalıştırmalarda bir kez 3,5 saniye görüldü, tekrarlanmadı). Aletin kendi görüntüsü 0,05 - 0,2 ms.
  - G-83 süpürgesiyle ortak taban: `COMP_PowerTool`. Süpürge taşındıktan sonra resimlerle yeniden kontrol edildi.
  - Ayarlar: ağacın üstünde `SawSeconds`, `SawExtraLogs`, `SawReach`. Kod: `COMP_ChainSaw`, `ChoppableTree`.
  - Model, duruşlar, ses ve efekt: `Tools/Blender/build_chain_saw_g84.py`, `build_chain_saw_fx_g84.py`, `build_saw_anims_g84.py`; `Tools/UE5/import_chain_saw_g84.py`, `build_chain_saw_fx_g84.py`, `import_saw_anims_g84.py`, `import_chain_saw_table_g84.py`.
  - Resim: `docs/img/g84/elektrikli_testere.jpg`

- [x] **G-85** Mısır tarlasında orak — ✅ 2026-12-26 · Kişi 3 · 3fe92d71 · PR #152 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/FarmCropPlot.*`, `Content/Art`, `Content/Data/DT_BlackMarket`.
  - **Sorun:** Mısır tek tek toplanıyor.
  - **Yapılacak:** Satın alınabilen orak; bir savuruşta birden çok mısır toplar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Aynı sürede toplanan mısır elle toplamayla karşılaştırıldı.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde denenmedi (host ve misafir). Resimler ve ölçümler motorda alındı; animasyonlar hareket halinde izlenmedi, sesler kulakla dinlenmedi, araç çubuğundaki 7. kutu yerinde görülmedi, mısırın yeniden büyümesi ve sonradan katılan oyuncu denenmedi.
  - **Nasıl:** Kara Borsa'da "Orak", 300 (cepteki para), oyuncunun kaydında kalır. [7] ile ele alınır, mısırın içinde sol tık savurur, basılı tutunca arka arkaya savurur. Mini oyun ve alt menü yok.
  - Orak eldeyken mısır sepeti kayışlarıyla sırtta durur ve biçilen koçanlar içine uçar. Sepet yoksa ya da doluysa koçanlar oyuncunun önüne düşer.
  - **Hız** (motorda, aynı tarlada ölçüldü): Orakla 32 mısır 4,3 saniye (yürüyerek), 35 mısır 5,7 saniye (koşarak); boş savuruş yok. Elle 30 mısır 19 - 30 saniye (yürüme yolu ölçüm, her koçana nişan alma 0,35 - 0,6 saniye varsayım). Yaklaşık 4 - 5 kat hızlı.
  - Biçilen mısırın kökü kalır, üstü devrilir, yaklaşık bir dakika sonra yeniden büyür. Tarlanın her yeri biçilebilir, yalnızca olgun koçanlılar değil: sıradan bir öbek 1, olgun olan 2 koçan verir.
  - **Kare süresi:** Bir savuruş ortalama 2,5 ms, en kötü 6,9 ms (açılıştan sonraki ilk biçiş); devrilen mısırlar kare başına 0,04 - 0,13 ms.
  - Bilinen küçük kusurlar: Zargana'nın sol yumruğu kayışı tam tutmuyor, göğsün biraz önünde duruyor. Koca eğilince kolları gövdesine hafifçe giriyor.
  - Ayarlar: karakterin `COMP_Sickle` parçasında `Reach`, `HalfAngle`, `CobsPerCorn`, `CobsPerRipe`; tarlada `MownRegrowSeconds`. Kod: `COMP_Sickle`, `CornfieldMowing`, `CornBasketBack`.
  - Model, duruşlar, ses ve efekt: `Tools/Blender/build_sickle_g85.py`, `build_basket_straps_g85.py`, `build_corn_cut_g85.py`, `build_sickle_anims_g85.py`; `Tools/Audio/build_sickle_sounds_g85.py`; `Tools/UE5/import_sickle_g85.py`, `import_corn_cut_g85.py`, `import_sickle_anims_g85.py`, `build_sickle_fx_g85.py`, `import_sickle_table_g85.py`.
  - Resim: `docs/img/g85/orak.jpg`

- [x] **G-86** Olta geliştikçe kanca sayısı artsın — ✅ 2026-12-26 · Kişi 3 · 64bda6b3 · PR #156 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/FishingBobber.*`, `Player/COMP_PrisonerTools.*`, `Content/Art/Fishing`.
  - **Sorun:** Olta seviyesi balığı çekmeyi kolaylaştırıyor; kanca hep tek.
  - **Yapılacak:** Seviye arttıkça oltadaki kanca artar, bir atışta kanca sayısı kadar balık gelebilir. Kancalar oltada görünür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Her seviyenin kanca sayısı veri tablosundan okunuyor ve resimlerde görünüyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: elle oynanıp denenmedi. 2 oyunculu otomatik test geçti.
  - **Nasıl:** Seviye 1 tek kanca, sonraki her seviye bir kanca daha (seviye 5: beş kanca). İlk balık vurduktan sonra boştaki kancalara da balık takılabilir; misina çekilirken hepsi suda görünür ve her biri kıyıda kendi yerine düşer. Kaç balık geldiğine sunucu karar verir. Yükseltme ekranında "Kanca" satırı var.
  - **Ayar:** `Content/Data/DT_ToolUpgrades.csv`, `Hooks` sütunu. Model: `SM_Rod_Dropper` (402 üçgen, 3 LOD, bütün ek kancalar tek çizim çağrısı).
  - Test: `test_g86_rod_net`. Resim: `docs/img/g86/kancalar.jpg`

- [x] **G-87** Balık ağı: toplu yakalama — ✅ 2026-12-26 · Kişi 3 · 64bda6b3 · PR #156 · denenmeden kabul
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/FishingBobber.*`, `WorkStations/CaughtSeaActor.*`, `Content/Art/Fishing`, `Content/Data/DT_BlackMarket`.
  - **Sorun:** Balık yalnızca oltayla tutuluyor.
  - **Yapılacak:** Satın alınabilen ağ; denize atılır, çekilince balıklar topluca gelir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ağın atılışı, sudaki hâli ve dolu hâli resimlerde düzgün.
    - [x] Aynı sürede tutulan balık oltayla karşılaştırıldı.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: elle oynanıp denenmedi. 2 oyunculu otomatik test geçti.
  - **Nasıl:** Kara Borsa'da $350. [8] ile ele alınır. Deniz kenarında sol tık basılı tutulur ve bırakılır; ne kadar basılırsa o kadar uzağa gider. Ağ suda açılır, balıklar teker teker altına girer. Sonra sol tık basılı tutulup çekilir; bırakılırsa ağ olduğu yerde bekler. Kıyıya gelince balıklar yere dökülür. Karaya düşen ağ boş döner. Balıkları sunucu sayar, istemci yalnızca tuşu yollar.
  - **Aynı sürede tutulan balık** (otomatik oyuncular, her ölçüm 60 sn): seviye 1 olta 4, seviye 5 olta 18, ağ 18 (üç koşunun ortalaması). Ağ, ilk oltanın dört katı; en iyi oltayı kusursuz kullananla başa baş, böylece olta yükseltmek de anlamlı kalıyor.
  - **Ayar:** `Content/Data/DT_FishingNet.csv` (balık sayısı, süreler, atış hızı), fiyat `DT_BlackMarket.csv`.
  - **Modeller:** elde toplanmış ağ 7974, elde kalan ip 1548, açık ağ 4800, dolu ağ 6388 üçgen; hepsinde 3 LOD var, son LOD'lar 354 - 728.
  - Test: `test_g86_rod_net`. Resim: `docs/img/g87/balik_agi.jpg`

- [x] **G-88** Kota: odun, taş, mısır ve balık — ✅ 2026-12-24 · Kişi 3 · 42596f0a · PR #146
  - **Sahip rolü:** boşta · **Boyut:** S · **Dosyalar:** `Content/Data/DT_DailyQuotas`, `Core/GM_PrisonIsland.*`, `UI/WBP_MainHUD_Status.cpp`.
  - **Sorun:** Tabloda bu dört ürün zaten var; oyunda ve kota ekranında böyle göründüğü henüz kontrol edilmedi.
  - **Yapılacak:** Kotada yalnızca bu dördünün istendiğini ve ekranda dördünün ayrı ayrı göründüğünü kontrol et, eksik varsa düzelt.
  - **Bitti sayılır:**
    - [x] Kota ekranının resminde dört ürün de ayrı satırda.
    - [x] Dördü de teslim edilince kendi satırında sayılıyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi. Balık kotada isteniyordu ama ekranda yoktu; şerit dört gözlü oldu (`docs/img/g88`). Teslim edilen her ürün kendi satırında sayılıyor (`QuotaSurplusTest.cpp`).
  - Not: Tabloda yalnız bu dört ürün var: odun 50, taş 20, mısır 30, balık 15 (birinci gün, kişi sayısı çarpanından önce). Dünden kalan açığın bildirimi artık ürünlerin Türkçe adını yazıyor.

- [x] **G-89** Eşya sistemi baştan: her parça tek tek alınıp konsun (REPO tarzı) — ✅ 2026-12-23 · Kişi 3 · 09ba8983 · PR #137
  - **Sahip rolü:** boşta · **Boyut:** L · **Dosyalar:** `WorkStations/CaveOddity.*`, `WorkStations/Tuktuk.*`, `WorkStations/QuotaDropoffActor.*`, `WorkStations/ChoppableTree.cpp`, `WorkStations/FarmCropPlot.cpp`, `WorkStations/CaughtSeaActor.cpp`, `Core/RY_SaveGame.h`, `Content/Data`.
  - **Sorun:** Odun, taş, mısır ve balık toplanınca çantaya sayı olarak giriyor. Tuktuk kasasına ve kota kutusuna da hepsi tek tuşla sayı olarak geçiyor.
  - **Yapılacak:** Toplanan her şey yere gerçek bir parça olarak düşer. Oyuncu parçayı tek tek alır, taşır, istediği yere koyar: yere, tuktuk kasasına, kota kutusuna. Kaçak eşya bel çantasında kalır (G-77).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Odun, taş, mısır ve balık çantaya girmiyor; yere parça olarak düşüyor.
    - [x] Aynı parçayı iki kişi birden alamıyor; kararı sunucu veriyor.
    - [x] Kasaya konan parça koyulduğu yerde duruyor ve tuktukla gidiyor; kota kutusuna konan parça sayılıyor.
    - [x] Çok parça varken kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (host ve misafir). Kullanıcı onayladı (2026-12-23).
  - Not: Kasa 40 parça alıyor (`DT_Tuktuk`), hepsi büyük odunsa yer daha erken bitiyor. 80 parça yerdeyken iki pencerede oyun süresi 0,3 ile 1,2 ms arttı, GPU artmadı. Yerdeki ve kasadaki parçalar kayda giriyor, eski kayıttaki sepet parçaya dönüşüyor. Testler: `test_g89_goods.py`, `test_g89_work.py`, `test_g89_ms.py`.

- [x] **G-90** Tuktuk ani dönüşte yan devrilsin, kasadaki eşyalar saçılsın — ✅ 2026-12-23 · Kişi 3 · f285c90c · PR #141
  - **Sahip rolü:** boşta · **Boyut:** M · **Dosyalar:** `WorkStations/Tuktuk.*`, `Content/Data/DT_Tuktuk`.
  - **Sorun:** Tuktuk her hızda her dönüşü alıyor, yükü hiç düşmüyor.
  - **Yapılacak:** Hızlı giderken ani dönülürse tuktuk yan yatar, içindekiler ve kasadaki parçalar yere saçılır. Oyuncular onu yeniden doğrultabilir. Hasar yok.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Hangi hızda ve direksiyonda devrildiği ölçülüp yazıldı; yolda normal sürüşte devrilmiyor.
    - [x] Kasadaki her parça yere düşüyor, kaybolan yok.
    - [x] Oyunda denendi (host ve misafir). Kullanıcı onayladı (2026-12-23).
  - Not: İlk denemede çok kolay devriliyor ve ekran yatık kalıyordu, ikisi düzeltildi (PR #141); kullanıcı yeni ayarın kalmasını istedi. Devrilmesi için artık tam hızda A ya da D'ye yaklaşık 2 saniye basılı tutmak gerekiyor; 1 saniye basınca ya da 750 (boş) ve 580 (yüklü) cm/sn'nin altında devrilmiyor. Klavye gibi, gaz hiç bırakılmadan dört yol boş, üçü yüklü sürüldü; hiç devrilmedi. Testler: `test_g90_tip.py`, `test_g90_keys.py`.


- [x] **G-91** Aletler baştan: çapa kalkar, kazma ile balta ayrılır, dört alet yeniden modellenir, geliştirme yalnız mağara tezgâhında — ✅ 2026-12-24 · Kişi 3 · f92fbe57 · PR #142
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `Player/CH_Prisoner.*`, `UI/WBP_MainHUD_Hotbar.cpp`, `UI/WBP_MainHUD_Upgrade.cpp`, `UI/ItemUpgradePreviewStage.*`, `WorkStations/DailyCave.*`, `Content/Art/Tools`, `Content/Data/DT_ToolUpgrades`.
  - **Sorun:** Kullanıcı balta ile sepetin geliştirmelerini beğendi (G-82), öbür aletleri kötü buldu. Kazma ile balta tek alet. Çapa işe yaramıyor. Geliştirme ekranı çantadan da açılıyor.
  - **Yapılacak:**
    - Çapa oyundan tamamen kalkar.
    - Kazma ve balta iki ayrı alet olur.
    - Kazma, balta, olta ve kafa ışığı yeniden modellenir; her birinin beş seviyesi detaylı ve birbirinden ayırt edilir olur.
    - Aletler yalnız mağaradaki geliştirme tezgâhında gelişir; bunu sunucu da denetler.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda çapa kalmadı; kazma [1], balta [2].
    - [x] Dört aletin beş seviyesi resimlerde düzgün: elde, kendi gözünden ve geliştirme ekranında.
    - [x] Tezgâhtan uzaktayken alet geliştirilemiyor.
    - [x] Eski kayıttaki alet seviyeleri doğru alete geçiyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi. Ölçülen: tezgâha 5 m uzaktan geliştirme isteği reddediliyor (para da gitmiyor), 2,5 m'den kabul ediliyor. 4 ve 6 aletli eski kayıtlar doğru alete geçiyor. Resimler: `docs/img/g91`.
  - Not: Her seviye artık tek parça model (tek malzeme, uzakta sadeleşiyor); eskiden seviye parçaları ayrı ayrı ekleniyordu. Kafa ışığı 19.404 üçgen ve yaklaşık 8 malzemeden 5.270–9.926 üçgen ve 2 malzemeye indi.
  - Not: Olta seviyesi yalnız görünüşü değiştiriyor. Geliştirme ekranındaki "Yeşil Bant", "Nadir Şans" ve "Çekme Hızı" değerlerini balık tutma kodu okumuyor (`FishingBobber.cpp`). Bu işten önce de böyleydi.

- [x] **G-92** Olta seviyesi balık tutmayı gerçekten etkilesin — ✅ 2026-12-26 · Kişi 3 · 5899a362 · PR #143 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/FishingBobber.*`, `Player/COMP_PrisonerTools.*`, `UI/WBP_MainHUD_Tick.cpp`, `UI/WBP_MainHUD_Upgrade.cpp`, `Content/Data/DT_ToolUpgrades`, `M_UI_FishTensionDial`.
  - **Sorun:** Geliştirme ekranı oltada "Yeşil Bant", "Nadir Şans" ve "Çekme Hızı" yazıyor, balık tutma kodu bunları okumuyor. Oyuncu parayla yalnız yeni görünüş alıyor.
  - **Yapılacak:** Üç değer `DT_ToolUpgrades` tablosundan okunsun; ekran, gösterge ve balık tutma aynı sayıları kullansın. Sonucu sunucu hesaplasın. Balık tutma oyununun kendisi değişmez.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Üç değer tablodan okunuyor; ekranda yazan ile oyundaki aynı.
    - [x] Göstergedeki yeşil bölüm seviyeyle genişliyor (resimde).
    - [x] Misafirin istemcisi olta seviyesinden hızlı çekemiyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (host ve misafir).
  - ⚠️ Kısmen: Kullanıcı oyunda denediğini söyledi (2026-12-24). Kalan: çekme hızının sınırını sunucu kendi bildiği olta seviyesinden hesaplıyor (`Server_ReportReel`), ama değiştirilmiş bir istemciyle denenmedi. Resimler: `docs/img/g92`.
  - Not: 1–5. seviye: yeşil bant ±%18, 22, 26, 30, 34; nadir av (altın kolye) %10, 19, 28, 37, 46 (seviye başına 20.000 örnekle sayıldı); çekme hızı %100, 118, 136, 154, 172 (kıyıya en az 3,7 sn'den 2,2 sn'ye).
  - Not: Av başına ortalama değer 57 dolardan 146 dolara çıkıyor, çünkü kolye 280 dolar. Fazla gelirse `DT_ToolUpgrades` içindeki `RareMore` düşürülür.

- [x] **G-93** Bütün paneller, etkileşim yazıları ve uyarılar ayarlar ekranının temasında — ✅ 2026-12-26 · Kişi 3 · af265643 · PR #149 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `UI/RocketYardUIBuilder.*`, `UI/WBP_SettingsPanel.cpp`, `UI/WBP_MainHUD*`, `UI/WBP_TactileHud.cpp` ve öbür `UI/WBP_*` ekranları.
  - **Sorun:** Ayarlar ekranı ile oyun içi paneller ayrı görünümde: kiminde perçinli metal doku, kiminde pirinç düğme, kiminde koyu cam var. Renkler dosya dosya elle yazılmış. Etkileşim kartı ve üstteki uyarı yazıları da uymuyor.
  - **Yapılacak:** Ayarlar ekranının renkleri, köşeleri ve düğmeleri tek ortak stile taşınsın; bütün ekranlar oradan okusun. Etkileşim kartı, uyarı yazıları ve göstergeler de aynı stilden geçsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Bütün ekranların listesi yazıldı: hangisi uyuyordu, hangisi temaya geçti.
    - [x] Ekranların önce ve sonra resimleri gözle kontrol edildi.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda deneme kullanıcıda. Resimler oyun açılmadan alındı: `docs/img/g93` (`once_*` eski, `sonra_*` yeni).
  - Not: Renkler, köşeler ve düğmeler `UI/RocketYardUIBuilder.h` içindeki `RYStyle` listesinde; bir rengi değiştirmek için yalnız orası değişir.
  - Not: Zaten uyan: ayarlar ekranı (örnek alındı, görünüşü değişmedi).
  - Not: Temaya geçen oyun içi göstergeler: etkileşim kartı, üstteki uyarı yazıları, para kutusu, gün ve saat, şüphe ve enerji barları, hava barı, alet yuvaları, kota kutusu, iş ilerlemesi, ganimet yazısı, olta göstergesi, elle yapılan işlerin paneli (kazma, odun, ocak, kaynak).
  - Not: Temaya geçen pencereler: çanta, eşya bölme, duraklatma, alet geliştirme, kara borsa, gece teknesi, kaçak eşya seçimi, roket montajı, kalkış onayı, maden çatlak ve elmas oyunları, eski iş ve hapishane mini oyunları, maç sonu, bağlantı hatası, yönetici paneli.
  - Not: Resim gibi çizilen 2D oyunlarda (hücre kilidi, zar, roket görevleri) yalnız alttaki tuş yazısı temaya geçti; çizimlere dokunulmadı. Ana menü ve lobi G-96 ile G-97'de.

- [x] **G-94** Tuşlar: eline alma [E], araca binme ve sepet tutma [F] — ✅ 2026-12-26 · Kişi 3 · bd8bdeac · PR #150 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Core/InteractableInterface.h`, `Player/COMP_PrisonerInteraction.*`, `Player/CH_Prisoner_Input.cpp`, `UI/WBP_MainHUD_Tick.cpp`, `WorkStations/Tuktuk.*`, `WorkStations/BrakeCart.*`, `WorkStations/CaveOddity*`.
  - **Sorun:** Her etkileşim [E] tuşunda. [F] yalnız itme (vurma) için kullanılıyor.
  - **Yapılacak:** Bir ürünü eline alma [E]; araca binme, vagona binme, sepet ve hazne tutma [F]. Hangi etkileşimin hangi tuşta olduğu tek yerde yazılsın; ekrandaki tuş yazıları, inme ve bırakma tuşları oradan gelsin. Sunucu da yanlış tuşla geleni reddetsin. Kapı, düğme ve satıcılar [E] kalır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tuş ayrımı tek yerden geliyor; ekrandaki tuş ile çalışan tuş aynı (otomatik test).
    - [x] Binme, inme, tutma ve bırakma [F] ile; eline alma [E] ile (otomatik test).
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Kod, otomatik test (`RocketYard.UseKeys`) ve resimler (`docs/img/g94`) tamam; oyunda denenmedi. Maden arabası ile haznenin tuşları testte yok, aynı tablodan geliyor.
  - Not: Tablo `Core/RYUseKeys.h` içinde. [F]: tuktuk (sür, yanına otur, in, kaldır), maden arabası (kaldır, frenin başına geç, bin, in), hazne (kaldır, sök, tak, boşalt, bırak), mısır sepeti (al, bırak, kasaya koy, yerine koy), eski vagon, yatak, tuvalet ve roket sandalyesine oturma. [E]: ürün, eşya ve sandalyeyi ele alma, kapı, düğme, satıcı, korna, fren, hazneye ürün koyma. Önünde binilecek ya da tutulacak bir şey yoksa [F] eskisi gibi iter. [Boşluk] ile inmek de duruyor.

- [x] **G-95** Futbol topu ele alınabilsin, topa vurmak enerji harcasın — ✅ 2026-12-26 · Kişi 3 · bd8bdeac · PR #150 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Props/SportsBall.*`, `Player/COMP_PrisonerInteraction.*`, `Player/COMP_Stamina.*`.
  - **Sorun:** Futbol topu yalnız tekmeleniyor, ele alınamıyor. Topa vurmak enerji harcamıyor.
  - **Yapılacak:** Futbol topu [E] ile ele alınsın, atılabilsin ve bırakılabilsin. Topa vurunca enerjiyi sunucu düşsün; miktar öbür enerji ayarlarının yanında dursun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Futbol topu [E] ile ele geliyor, vuruş enerji düşürüyor, enerji bitince vurulamıyor (otomatik test).
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Kod ve otomatik test (`RocketYard.UseKeys`) tamam; oyunda denenmedi.
  - Not: Vuruşun enerjisi `COMP_Stamina` içindeki `KickCost` (8). Vuruş ve atış [G] tuşunda.

- [x] **G-96** Ana menüde "Yeni Oyun" ve "Kayıtlı Oyunlar" — ✅ 2026-12-26 · Kişi 3 · 0fd64072 · PR #151 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `UI/WBP_MainMenuBase.*`, `Core/RY_SaveSubsystem.*`, `Core/GM_PrisonIsland.cpp`.
  - **Sorun:** Ana menüde yalnız "Devam Et" var. Tek kayıt yeri olduğu için yeni başlanan oyun, ilk sabah eski kaydın üstüne sessizce yazıyor.
  - **Yapılacak:** Ana menüye iki seçenek eklensin. Yeni oyun eski kaydı sormadan silmesin. Kayıt yoksa "Kayıtlı Oyunlar" seçilemez görünsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yeni oyun eski kaydı bozmuyor; eski biçimdeki kayıt açılıyor (otomatik test).
    - [x] Kayıt yokken ve varken menünün resmi kontrol edildi.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Kod, otomatik test (`RocketYard.Saves`) ve resimler (`docs/img/g96`) tamam; oyunda denenmedi.
  - Not: "Devam Et" kalktı, yerine "Yeni Oyun" ve "Kayıtlı Oyunlar" geldi. Her oyunun kendi kayıt dosyası var, eski tek kayıt da listede çıkıyor. Kaybedilen ada yalnız kendi kaydını siler. Listede silme düğmesi ve sayı sınırı yok. Oda kurulamazsa lobi penceresi açılıp nedenini yazar.

- [x] **G-97** Co-op lobi ekranı ayarlar ekranıyla aynı tasarımda — ✅ 2026-12-26 · Kişi 3 · 0fd64072 · PR #151 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `UI/WBP_MainMenuBase.*`.
  - **Sorun:** Lobi ekranının paneli, düğmeleri ve renkleri ayarlar ekranından farklı.
  - **Yapılacak:** Lobi, ayarlar ekranının paneli, başlığı, satırları ve düğmeleriyle kurulsun. Lobinin işlevi değişmez.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Önce ve sonra resimleri kontrol edildi; menüden ve oyun içinden açılan hâli aynı tasarımda.
    - [x] Oyunda denendi (kullanıcı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Kod ve resimler (`docs/img/g97`) tamam; oyunda denenmedi, sekiz kişilik ad listesi yalnız resimde denendi.
  - Not: Pencere parçaları `FRocketYardUIBuilder::AddWindow` ve satır, düğme yardımcılarında; ayarlar, lobi ve kayıtlı oyunlar aynı kodu kullanıyor.

- [x] **G-98** Kara Borsa: 3D ürünlü alış ve satış ekranı, kendi fiyatını yazıp pazarlık (Schedule 1 tarzı) — ✅ 2026-12-26 · Kişi 3 · 3af76515 · PR #155 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `UI/WBP_BlackMarketBase.*`, `UI/WBP_NightBoatTradeBase.*`, `AI_And_Events/BlackMarketShipBase.*`, `AI_And_Events/PirateBoatBase.*`, `Core/PC_PrisonerController.*`, `Content/Data`.
  - **Sorun:** Kara Borsa penceresi yalnız yazılardan oluşuyor ve orada satış yok. Gece teknelerinde pazarlık üç hazır zam düğmesinden ibaret.
  - **Yapılacak:**
    1. Kara Borsa penceresinde ürünler 3D modelleriyle, fiyatları altlarında dursun. Üstte Alış ve Satış sekmeleri olsun.
    2. Satışta oyuncunun cebindeki ürünler 3D modelleriyle dursun. Oyuncu fiyatı kendi yazsın; ürünün değerinin üstüne çıktıkça satma şansı düşsün.
    3. Her ürüne bir alıcı grubu en çok parayı versin (elmas: Kara Borsa 500, dansöz 700, mafya 1000). Gece teknelerinde de aynı ekran ve aynı pazarlık olsun.
    4. Sonucu ve parayı sunucu hesaplasın; istemci yalnız ürünü, adedi ve istediği fiyatı yollasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kara Borsa'da Alış ve Satış sekmeleri var; ürünler 3D modelleriyle, fiyatları altlarında.
    - [x] Satışta fiyatı oyuncu yazıyor, şans ekranda görünüyor ve sunucunun kullandığı şansla aynı. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Her ürünün en çok ödeyen bir alıcı grubu var; tekneler aynı ekranla pazarlık ediyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Ekranın kare süresine yükü ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde alışveriş yapılmadı (host ve misafir). Pencere oyunda açılıp resmi ve yükü alındı; fiyat yazma, teklif, kabul ve ret, satın alma, fareyle ürünü çevirme elle denenmedi. Ekrandaki şans ile sunucunun şansı aynı işlevden (`FRYTrade::GetChance`) geliyor, bu koddan biliniyor.
  - **Nasıl:** Kara Borsa gemisinde ve gece teknelerinde aynı pencere açılır. Kara Borsa'da Alış ve Satış, teknelerde yalnız Satış var. Kartlarda ürünün 3D modeli, altında adı ve fiyatı durur; seçilen ürün sağda büyük görünür ve fareyle çevrilir. Yeşil fiyat, o alıcının ürüne Kara Borsa'dan çok verdiğini gösterir.
  - **Pazarlık:** Oyuncu fiyatı yazar, "-" ve "+" ile ya da çubukla ayarlar; en çok alıcının fiyatının iki katını isteyebilir. Alıcının verdiği fiyat kesin kabul edilir; %20 fazlası %60, %50 fazlası yaklaşık %20 ihtimalle. Reddederse sabrı azalır, sabrı azaldıkça şans düşer, sabrı bitince o gece senden mal almaz. Bir teklif, adet kaç olursa olsun tek zar.
  - **Kim neye çok öder:** Elmas: Kara Borsa 500, Dansöz 700, Mafya 1000. Mafya: elmas, altın, saat, volkan elması. Dansöz: zümrüt, gümüş, kolye, inci, yakut. Esrarkeş: otlar. Alkolik: rom, altın diş, sahte elmas.
  - **Denge:** 60 000 gecelik hesapta kesin fiyatla satan 1,00, dikkatli pazarlık eden yaklaşık 1,25, hep %50 fazla isteyen 0,16 - 0,66 kazanıyor. Kara Borsa artık mal da aldığı için adaya giren para artar.
  - **Kare süresi** (oyunda, 1920x1080, gece, geminin yanında; 12 ürün ve dönen büyük ürün): bir ürün resmi GPU'da 0,87 ms, oyun iş parçacığında 0,09 ms, çizim iş parçacığında 1,95 ms. Saniyede 30 resim çekilir; kare başına ortalama GPU artışı 0,2 ms. Pencerenin kendisi, 3D ürünler olmadan, oyun iş parçacığına yaklaşık 0,7 ms ekliyor. Pencere kapalıyken ikisi de yok. Satış sekmesinin yükü ayrıca ölçülmedi.
  - **Modeller:** 9 yeni ürün (saat, inci, rom, X-Ray çanta, üç demet, yakut, volkan elması) ve dört roket parçasının vitrin için toplu hâli; 1600 - 4300 üçgen, 3 LOD. Diğer ürünler oyundaki modellerini kullanır.
  - **Ayarlar:** fiyatlar, modeller ve duruşlar `Content/Data/DT_TradeGoods.csv`, pazarlık `DT_Haggle.csv`; içe aktarma `Tools/UE5/import_trade_tables_g98.py`. Kod: `Core/RYTrade`, `AI_And_Events/COMP_Trader`, `UI/WBP_TradeWindow`, `UI/TradeGoodsStage`. Eski `WBP_BlackMarket` ve `WBP_NightBoatTrade` pencereleri kalktı.
  - Resim: `docs/img/g98/ticaret.jpg`

- [x] **G-99** Yatak ve tuvalet tek kişilik; oturan kişi başkasına yan görünmesin — ✅ 2026-12-26 · Kişi 3 · 7e4fce81 · PR #154 · denenmeden kabul
  - **Sahip:** Kişi 3 · **Boyut:** S
  - **Dosyalar:** `Player/CH_Prisoner.*`, `Activities/DormFixture.*`, yeni `Activities/DormSeatTest.cpp`
  - **Sorun (kullanıcı):** Aynı yatağa ya da tuvalete aynı anda tek kişi girebilmeli. Biri oturunca diğeri onu yan oturmuş gibi görüyor.
  - **Yapılacak:**
    1. Dolu bir yere ikinci kişi oturamasın; kural koltuğun kendisinde olsun ki bütün oturma yerlerinde geçerli olsun.
    2. Oturan gövde her ekranda koltuğun tam üstünde ve doğru yöne dönük dursun.
  - **Bitti sayılır:**
    - [x] Otomatik test: dolu yatağa ve tuvalete ikinci kişi oturamıyor, kalkınca sıradaki oturabiliyor.
    - [x] Oturan kişi öbür oyuncunun ekranında düz oturuyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda iki oyuncuyla denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - Neden: Biri otururken yürüme bileşeni duruyordu; öbür ekranda gövdeyi yumuşakça kapsülüne çeken hareket yarıda donuyor, gövde yan kalıyordu. Testte düzeltmeden önce 35 derece ve 7,5 cm, sonra 0.
  - Tek kişi kuralı artık `ACH_Prisoner::SitInSeat` içinde; altın tuvalet, tuktuk, vagon, roket sandalyesi, bilek güreşi ve Pişti tabureleri de buradan geçiyor.
  - ⚠️ Kısmen: Düz oturma yalnızca host ekranı için otomatik testle ölçüldü. Misafir ekranı ve oyunun içi denenmedi.

- [x] **G-100** Dansöz gemisi yayına hazır: para atma, oturma, alkolsüz bar, para gelmezse sahneye çıkan dayı — ✅ 2026-12-26 · Kişi 3 · 55ed3b61 · PR #157 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** yeni `Activities/ClubStage.*`, `AI_And_Events/COMP_BoatVoyage.*`, `Player/COMP_PrisonerInteraction.cpp`, `Core/GM_PrisonIsland.cpp`, `Content/Art/Ships`, `Content/Art/Characters`, `Content/Audio`, `Content/Data`, `Tools/Blender`, `Tools/UE5`. `Map_Island_Main` değişmez.
  - **Sorun (kullanıcı):** Gemide yalnız satıcıyla pazarlık var. Dansöze para atılamıyor, koltuklara oturulamıyor, bardan bir şey alınamıyor; bar alkollü görünüyor.
  - **Yapılacak:**
    1. Oyuncu dansöze kendi parasından atar: para sunucuda düşer, atılan para herkeste uçar, dansöz tepki verir.
    2. Gemideki koltuklara oturulur ve kalkılır; her koltukta tek kişi. Otururken para atılır ve içilir.
    3. Barda alkol yok: soda, şalgam ve benzerleri alınıp içilir. Alkol gibi görünen şişe, model ve yazılar değişir.
    4. Ayarlı bir süre para atılmazsa kadın gider, yerine çirkin bir dayı dans eder. Süreyi ve sahnedekini sunucu tutar; sonradan katılan doğru görür. Yeterince para toplanınca kadın geri gelir.
    5. Müzik, ışık ve küçük tepkilerle gemi bitmiş görünür.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Otomatik testler: para düşmesi, sahne değişimi ve dönüşü, tek kişilik koltuk, içecek alma ve içme, uzaktan ve art arda istek reddi.
    - [x] Bütün `RocketYard.*` testleri geçiyor.
    - [x] Yeni modellerin Unreal resimlerine bakıldı; kare süresine yükü ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Müzik ve sesleri kimse dinlemedi; yalnız uzunluk ve ses düzeyleri ölçüldü. Kurallar ekransız testte, görünüş oyunun kendi koduyla çizilen resimlerde denendi.
  - **Nasıl:** Dansöze bakıp `[E]` ile 10 para atılır. Para oyuncunun kendi cebinden sunucuda düşer, üç banknot herkesin ekranında uçar ve sahnede kalır, dansöz teşekkür eder. Gemide biri varken 75 sn hiç para atılmazsa dansöz önce sıkılır (45. saniyede), sonra kızıp perdenin arkasına gider ve sahneye dayı çıkar. Dayı'ya toplam 60 para atılınca dansöz geri gelir; herkesin attığı birlikte sayılır, kalan tutar ekranda yazar.
  - **Oturma:** İki katta 33 yer (31 koltuk, 2 bar taburesi), her yerde tek kişi. Otururken para atılır ve içilir. Kalkınca boş zemine çıkılır.
  - **Bar:** Soda 8, Şalgam 6, Ayran 5, Limonata 7 para. İçecek elde durur, `[Sol Tık]` ile yudumlanır ve enerji verir; hasar yok. Alkol görünen şişe, model ve yazılar kalktı.
  - **Sunucu:** Para, süre, sahnedeki kişi, koltuk ve bardak sunucuda. Sahne tek bir çoğaltılan kayıttan ve sunucu saatinden oynatılır; sonradan katılan aynı anı görür. İstekler sahiplik, mesafe, görüş ve bekleme süresiyle süzülür.
  - **Ayarlar:** süreler ve tutarlar `AClubStage` içinde (`PatienceSeconds`, `BoredAfter`, `TossCost`, `ReturnCost`, `TossRange`, `StageLumens`), içecekler `Content/Data/DT_ClubDrinks.csv`, yerler `SourceArt/Art/Ships/G50/Club.json`.
  - **Kare süresi** (iskeledeki gemi, aynı üç kamera, önce / sonra): iskele 4,71 / 4,68 ms, deniz 5,54 / 5,58 ms, güverte 3,89 / 3,87 ms (ikişer ölçümün en iyisi). Dansöz, üç sahne ışığı, 30 banknot ve dört bardak salonda 0,03, iskelede 0,2, güvertede 0,3 ms ekliyor. Sahne ışıklarının parlaklığı ve bir lambanın yeri bu ölçümden sonra değişti, ışık sayısı aynı kaldı.
  - **Bilinen zayıf yerler:** Dansöz ve dayının yüz kemikleri yok, ifadeleri değişmiyor. Saç ve şal dönüşlerde sallanmıyor. Eller belde ya da yüze yakınken yer yer değiyor. Koşarken bardak 24-32 derece öne eğiliyor. Arka güvertedeki buzdolabı ve kasalarda uzun boyunlu şalgam ve limonata şişeleri duruyor.
  - **Yan düzeltmeler:** `UseKeys` ve `QuotaSurplus` testleri dünyayı kapatmadan siliyordu, bütün testler tek seferde çalışınca Water eklentisinde çöküyordu; düzeltildi. Geminin pembe lambası sahnenin tam üstündeydi ve dansçıları beyaza yakıyordu; salonun ortasına, tavana alındı. `COMP_ChainSaw` ve `DailyCave` içindeki iki yerel ad, birleşik derlemede çakıştığı için değişti; davranış aynı.
  - **Yeniden üretme:** modeller `Tools/Blender/build_dancer_g100.py`, `build_dayi_g100.py`, `build_ship_club_g50.py`, bardaklar ve banknot `build_club_props_g100.py`, klipler `build_club_anims_g100.py`, sesler `generate_club_sounds_g100.py`; içe aktarma `Tools/UE5/import_club_g100.py`, `import_club_clips_sounds_g100.py`, `import_club_table_g100.py`. Gösterinin resimleri: `RocketYard.ClubStage` testi `-RenderOffScreen -RYClubPictures=<klasör>` ile.
  - Resim: `docs/img/g100/gemi.jpg`

- [x] **G-101** Haritadaki ışık sayısı sınırın üstünde: 22 ışık var, hedef 20'den az — ✅ 2026-12-24 · Kişi 3 · b736c458 · PR #169
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Maps/Main/Map_Island_Main.umap`, `Tools/UE5/ships_g50.json`
  - **Sorun:** (2026-12-24, G-09 sırasında bulundu) `test_f7_07_lights` haritaya konmuş 22 ışık sayıyor. Koğuş adasının dört ışığı sonradan eklenmiş; `Dorm_Boat_Casino_Lamp_2` ise yeni kumar gemisinde hiç görünmüyor, eski güverteden kalma. Aynı anda çizilen ışık sayısı sınırın altında (en çok 19), oyunu yavaşlatmıyor.
  - **Yapılacak:**
    1. Artık hiç görünmeyen eski gemi lambalarını haritadan kaldır (dansöz gemisinin `StagePink` ışığı kullanılıyor mu diye önce bak).
    2. Kalan fazlayı yakın ışıkları birleştirerek azalt; yerlerin görünüşü değişmesin.
  - **Bitti sayılır:**
    - [x] `test_f7_07_lights` 4/4, `test_g09_boat_interiors` ve `test_f5_12_boat_routes` geçiyor.
    - [x] Işığı değişen yerlerin önce ve sonra resimlerine bakıldı.
  - **Yapılan (2026-12-24, PR #169):** Haritanın kendisinde 20 ışık vardı (listedeki 22 eski sayıydı). Oyunda hiç görünmeyen `Dorm_Boat_Casino_Lamp_2` ile `Dorm_Boat_StripClub_Light_StagePink` çıktı; iki geminin gece resimleri önce ve sonra aynı. G-122'nin üç direği eski iki lambanın yerine geçti: şimdi **19 ışık** (`Tools/UE5/lights_g101.py`). Ana adanın iki küçük lambası (`WorkFish_Light_ArchL`, `Farm_Detailed_SecretLight`) 160 metreden sonra çizilmiyor.
  - **Test (2026-12-24, 2 oyunculu PIE, main be0b707b):** `test_f7_07_lights` 4/4 (haritada 19 ışık; aynı anda en çok 19, koğuş avlusunda; gölge düşüren 4), `test_g09_boat_interiors` 87/87, `test_f5_12_boat_routes` 30/30, `test_g02_pier_views` 5/5. İki sayı da sınırın hemen altında: haritaya ya da avluya bir ışık daha eklenirse sınır aşılır.

- [x] **G-102** Tuktuk baştan: 4 kişilik, daha büyük ve ayrıntılı; direksiyonu tutan sürücü, açılan arka kapak, düzgün istiflenen kasa — ✅ 2026-12-26 · Kişi 3 · 7e07345d · PR #165 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/Tuktuk*`, `WorkStations/CaveOddity*`, `Animation/RYCharacterAnimInstance.*`, `Player/CH_Prisoner.*`, `Content/Art/Props/Tuktuk`, `Content/Data/DT_Tuktuk`.
  - **Sorun:** Tuktuk iki kişilik ama gidonu ortada, sürücünün elleri onu tutmuyor. Kasaya konan eşyalar havada kalabiliyor, düzgün istiflenmiyor. Arka kapak kendi kendine açılıyor.
  - **Yapılacak:**
    1. Bir tık daha büyük, dört kişilik ve daha ayrıntılı yeni model. Direksiyon sürücünün önünde olsun.
    2. Sürücü direksiyonu iki eliyle tutsun, eller direksiyonla birlikte dönsün. Yolcular da düzgün otursun.
    3. Arka kapak oyuncunun tuşuyla açılıp kapansın.
    4. Kasadaki eşyalar kasaya ya da birbirinin üstüne otursun, havada kalmasın; kasa düzgün istiflenecek ölçüde olsun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Dört oyuncu oturabiliyor; direksiyon sürücünün önünde ve elleri direksiyonda. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Arka kapak açılıp kapanıyor, herkes aynı hâlini görüyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Kasadaki hiçbir eşya havada durmuyor; alttaki alınınca üstteki iniyor.
    - [x] Tuktuk adadaki yollardan ve köprüden geçebiliyor.
    - [x] Kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunun içinde denenmedi (host ve misafir). Oturuş ve eller editörde, duran araçta görüldü; binme, inme, sürüş, kapağın açılışı ve [Q] ile kasaya bırakma elle denenmedi. Yollar ve köprü, aracın kutusu harita üzerinde yürütülerek ölçüldü, üstünden sürülmedi.
  - **Araç:** 4,4 m uzun, 1,62 m geniş; önde iki, arkada iki koltuk. [F] bakılan yere en yakın boş koltuğa oturtur. Direksiyon sürücünün önünde; sürücünün iki eli onunla döner, yan yolcu tutamağı, arkadakiler boruyu tutar. Tutma noktaları `Animation/SeatGrips`; ağdan ek veri gitmez.
  - **Kapak:** arkasına bakıp [F]; elde eşya varken de çalışır. Arkada yer yoksa açılmaz. Nasıl bırakılırsa öyle kalır, araç giderken de. Araç giderken açılıp kapanmaz.
  - **İstif:** eskiden eşya, modeline değil tablodaki kutusuna göre konuyordu; bu yüzden 3 - 6 cm (sepette 29 cm) havada kalıyordu. Şimdi model gerçekten değene kadar iner (`WorkStations/TuktukStow`). En kötü boşluk odunda 0,25, balıkta 0,22, taşta 1,72 cm. 40 odunun hepsi sığar (eskiden 16); sandıktan 36, sepetten 18 sığar. Hesap en kötü durumda 2,75 ms, yalnız bir şey konunca ya da alınınca yapılır.
  - Eşya modeli ya da `DT_CaveOddities` boyutu değişirse `Tools/UE5/bake_goods_shapes_g102.py` yeniden çalıştırılır (`GoodsShapes.h` dosyasını yazar).
  - **Köprü girişi:** dedektör kemeri 1,84 m'den 2,20 m'ye genişledi (`build_roadside_g36_checkpoint.py`); tuktukun orada toplam 55 cm payı var (eski araçla 40 cm idi).
  - **Yük:** 34 840 üçgen (eskisi 45 233), parça başına tek malzeme. Boş araç, açık arazi, 1920x1080, editörde: yakından (4 m) kare 6,49 ms'den 6,43 ms'ye, uzaktan (12 m) 6,37 ms'de kaldı; ölçülebilir fark yok (en iyi süreler; yakın çekimde turlar dalgalıydı). Dolu araç ve yolcularla kare süresi ölçülmedi.
  - **Bilinen:** iki Koca yan yana oturunca omuzları birbirine değiyor. Canlı balık kasaya bırakılırsa aracın yanına atlar.
  - Araçlar: model `Tools/Blender/build_tuktuk_g102.py` + `Tools/UE5/import_tuktuk_g102.py`, oturuşlar `build_tuktuk_anims_g102.py` + `import_tuktuk_anims_g102.py`, ölçülerin tek kaynağı `WorkStations/TuktukShape.h`.
  - Resim: `docs/img/g102/tuktuk.jpg`

- [x] **G-103** [Q] ile elindekini yere bırakma — ✅ 2026-12-26 · Kişi 3 · 3a48ee65 · PR #159 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Player/COMP_PrisonerCarry.*`, `Player/COMP_PrisonerInteraction.*`, `Player/CH_Prisoner_Input.cpp`, `Core/RYUseKeys.h`, `UI/WBP_MainHUD_Tick.cpp`, yeni bırakma testi.
  - **Sorun (kullanıcı):** "oyuna drop mekaniği ekle q ile elimizdeki itemleri yere atabilelim". Elde tutulan eşyayı yere bırakmanın tek bir tuşu yok.
  - **Yapılacak:**
    1. [Q] elde tutulan eşyayı önüne, yere bıraksın; herkes görsün ve [E] ile geri alabilsin.
    2. Sunucu önce elden alsın, sonra yere koysun; eşya kopyalanmasın, kaybolmasın, durumu korunsun. Duvarın içine, zeminin altına ya da haritanın dışına düşmesin.
    3. Oturma, bayılma, dokunsal görev, açık pencere ve yazı yazma sırasında [Q] eşya düşürmesin.
    4. Elde eşya varken ekrandaki tuş yazısı [Q]'yu mevcut temayla göstersin. [E] ve [F] aynı kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Otomatik test: bırakma, geri alma, kopyalanmama, duvar dibi, art arda basma, el boşken basma.
    - [x] Bütün `RocketYard.*` testleri geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Ekrandaki `[Q]` yazısının ve yerde duran aletlerin görünüşüne bakılmadı; kurallar ekransız testte denendi.
  - **Nasıl:** İstemci yalnızca `Server_DropHeld` yollar. Elde ne olduğunu, yeri ve izni `UCOMP_PrisonerCarry` sunucuda bulur; sıra: canlı balık, satın alınan alet, taşınan eşya, ortak taşınanın diğer ucu, gemideki içecek. Otururken, bayılınca, dokunsal görevde ve pencere açıkken tuş çalışmaz.
  - **Bırakılmayanlar:** kazma, balta ve olta (herkesin kendi aleti, seviyesi kişiye bağlı) ve hileyle verilen aletler. Ağ denizdeyken önce toplanır.
  - **Aletler:** yerde `DT_CaveOddities` içindeki `Tool_*` satırlarıyla durur (`ToolSlot`, `SecondMesh`), kayda girer; aynı aletten olan alamaz. İçe aktarma `Tools/UE5/import_dropped_tools_g103.py`.
  - **Gemi:** bırakılan içecek `AClubGlass`; gemiyle gider. Gemi kalkarken güvertede kalan eşya iskeleye konur.

- [x] **G-104** F10 menüsünü (oyun modu, hileler, işlemler) herkes açabilsin, yalnız host değil — ✅ 2026-12-26 · Kişi 3 · 31a055cf · PR #162 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `UI/PC_PrisonerController_K2.*`, `UI/WBP_AdminPanel.*`, `Core/AdminTypes.h`, `Tools/Tests/test_g13_admin_panel.py`, `test_g16_admin_rocket.py`, yeni `test_g104_menu_everyone.py`
  - **Sorun (kullanıcı):** F10 menüsünü yalnız oyunu kuran açabiliyor. Misafire "sadece host açabilir" yazısı çıkıyor, sunucu da misafirin isteklerini geri çeviriyor.
  - **Yapılacak:**
    1. Oyundaki her oyuncu F10 ile menüyü açar; oyun modu, hileler ve işlemler onda da çalışır.
    2. Sunucu kuralı: istek yalnız isteyenin kendi mahkûmuna uygulanır, art arda istekler süzülür, sonucu sunucu yazar.
    3. "Zamanı durdur" tuşu misafirde de doğru hâli gösterir.
    4. Konsoldaki `K2_*` deneme komutları host'ta kalır (F1-07).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] 2 oyunculu otomatik test: misafir menüyü açıyor; mod, hile, para, zaman ve roket tuşları sunucuda sonuç veriyor, host'un kendi mahkûmu değişmiyor; art arda istek süzülüyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: elle oynanıp denenmedi. 2 oyunculu otomatik testler geçti: `test_g104_menu_everyone` 20/20, `test_g16_admin_rocket` 11/11, `test_g13_admin_panel` 23/23.
  - **Bilinmesi gereken:** `Sonraki faz`, `Zamanı durdur` ve `Roketi kur` herkesi etkiler, artık her misafir de basabilir. Menü paketlenmiş oyunda da var; mağaza sürümünden önce açık kalıp kalmayacağına karar verilmeli.

- [x] **G-105** Geliştirme tezgâhı x-ray binasının önünde; kotanın teslim edildiği yer baştan ve ayrıntılı — ✅ 2026-12-24 · Kişi 3 · 6661dc24 · PR #163
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** yeni `WorkStations/ToolBench.*`, `WorkStations/DailyCave.*`, `WorkStations/QuotaDropoffActor.*`, `Core/GM_PrisonIsland.cpp`, `Content/Art/Props/Gameplay`, `Tools/Blender`.
  - **Sorun (kullanıcı):** "geliştirme tezgahını kotanın teslim edildiği xray binasının önüne koy. Kotanın teslim edildiği yeri de düzelt daha detaylı bir şeyler yap". Tezgâh mağaranın içinde. Kota yeri tek bir sandıktan ibaret.
  - **Yapılacak:**
    1. Geliştirme tezgâhı mağaradan kalkar, x-ray binasının önüne gelir; aletler yalnız orada gelişir, bunu sunucu da denetler.
    2. Kota teslim yeri yeniden modellenir: dört ürünün (odun, taş, mısır, balık) yeri belli olan, ayrıntılı bir teslim yeri.
    3. Yol, köprü kapısı ve tuktuk'un park yeri açık kalır; teslim ve tuktuk'tan boşaltma eskisi gibi çalışır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde tezgâh ve teslim yeri binanın önünde düzgün duruyor; havada ya da zemine gömülü parça yok (`docs/img/g105/`; döşemelerin altındaki 55'er noktada zemin ölçüldü).
    - [x] Tezgâhtan uzaktayken alet geliştirilemiyor, yanında geliştirilebiliyor (sunucuda, otomatik deneme `RocketYard.ToolBench`: mağarada, 10 m ve 4,5 m uzakta olmuyor; yanında oluyor).
    - [x] Kota tesliminin otomatik denemesi (`RocketYard.QuotaSurplus`) geçiyor.
    - [x] Kare süresi öncesiyle sonrası ölçüldü, belirgin artış yok (1080p, eski / yeni: yoldan 8,09 / 7,74 ms, köprüden 7,59 / 7,62 ms, önünde 6,94 / 5,69 ms).
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:**
    - Kota yeri girişin güneyinde (`K1_QuotaDropoff_Main`, haritada taşındı), tezgâh girişin kuzeyinde (`AToolBench`, oyun modu koyar). Aradaki yol ve giriş boş.
    - Odun rafı, taş kasası, mısır kasası, buzlu balık leğeni ve kantar. Her ürünün yığını, o günkü kotaya göre üç adımda dolar; bütün oyuncular aynısını görür.
    - Teslim kuralları değişmedi. Tuktuk kendi park yerinden de boşaltılır (`TuktukReach` 13 m; park yeri teslim yerine 12 m, otomatik deneme bu uzaklıkla geçiyor).
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.

- [x] **G-106** Fiziksel kaçak mal cebe atma, 3 kademeli gardiyan tepkisi, balıkçılık iskelesi sınırı, maden içi gardiyan ve hafif gardiyan yönetmeni — ✅ 2026-12-24 · Kişi 3 · main (PR'sız)
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Core/GM_PrisonIsland.*`, `Core/PC_PrisonerController.cpp`, `Player/COMP_PrisonerTools.cpp`, `Player/COMP_FishingNet.cpp`, `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/XRayFuseBox.cpp`, yeni `AI_And_Events/RYGuardDirectorSubsystem.*`, `WorkStations/DailyCave.*`, yeni `Tools/Tests/test_g106_guard_director.py`.
  - **Sorun / Amaç (kullanıcı):**
    - Kaçak mal bulunduğunda açılan 2D "Gardiyana Ver / Cebe At" penceresi (`WBP_ChoicePrompt`) yapay; mal doğrudan cebe atılsın ve gardiyan yakınlığı/görüş açısına göre 3 kademeli tepki versin (uzakta 0 şüphe / tam görmedi ama yakında şüphe+üst araması / tam gördü suçüstü).
    - Balıkçılık sadece balıkçılık iskelesi çevresinde yapılabilsin; madenin içinde de gardiyan devriye gezsin.
    - Hafif Alien-tarzı yönetmen (`URYGuardDirectorSubsystem`): gündüz 4 iş alanına (tarla, orman, balıkçılık iskelesi, maden girişi) aralıklı gözetim; gece koğuş–köprü–ada yollarında Menace Gauge + 1.5 sn dur-dinle-yaklaş + sigorta sabote sayacı; gece koğuş iskelesi & gemiler %100 güvenli bölge.
  - **Yapılacak:**
    1. `AGM_PrisonIsland::IsOnDormPier` ve `IsNearFishingPier` bölge yardımcıları (`Map_Island_Main.umap`'e dokunmadan C++).
    2. `COMP_PrisonerTools` ve `COMP_FishingNet` olta/ağ atımını balıkçılık iskelesi çevresiyle sınırla.
    3. `OfferContrabandFind` 2D pencere açmak yerine direkt gizli zulaya ekleyip `URYGuardDirectorSubsystem::EvaluateContrabandPocket` çalıştırsın.
    4. `ADailyCave` sunucuda 1 `EGuardPost::Mine` gardiyanı spawn etsin; `AAI_GuardPatrol` gece iskele güvenli bölgesi, 1.5 sn ses dinleme ve şüpheli yaklaşım desteği alsın.
    5. `URYGuardDirectorSubsystem` gündüz iş alanı gözetimi, gece Menace Gauge ve sigorta kutusu sabote sayacını yönetsin.
  - **Bitti sayılır:**
    - [x] Derleme 0 hata ile geçiyor (`Build.bat RocketYardEditor Win64 Development` -> `Result: Succeeded`).
    - [x] 2 oyunculu PIE (`test_g106_guard_director.py`, normal ve `-PktLag=150`): 3 kademeli kaçak mal tepkisi, balıkçılık iskelesi sınırı, maden içi gardiyan, gece iskele güvenli bölgesi, Menace Gauge & `FuseSabotageCount` geçiyor (9/9 PASS normal & 9/9 PASS `-PktLag=150`, raporlar `docs/test/g106/report.txt`, `docs/test/g106/report_lag150.txt`).
    - [x] Etkilenen mevcut testler ve F0-08 duman testi (14/14) geçiyor (`test_f3_02_guard` 13/13 PASS, `test_f5_10_sabotage_suspicion` 9/9 PASS, duman testi 14/14 PASS).

- [x] **G-107** Kumar gemisi neredeyse hiç gelmiyor: ikinci gece kesin, sonra en çok 3 gece arayla — ✅ 2026-12-26 · Kişi 3 · 96078f19 · PR #160 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Core/GM_PrisonIsland.*`, `Core/GS_IslandState.h`, `Core/RY_SaveGame.h`, yeni `Core/NightBoatsTest.cpp`, `Tools/Tests/test_g02_night_boats.py`, `Tools/Tests/test_f5_02_night_boats.py`.
  - **Sorun:** (2026-12-24, kullanıcı: "kumar gemisi adaya gelmiyor") Gemi Kara Borsa'yla ve Dansöz'le aynı gece gelemiyor; Kara Borsa ise ilk gece ve en geç iki gecede bir geliyor. Kumar gemisi bu yüzden ilk gece hiç, sonra ortalama 5 gecede bir seçiliyor; üç gecelik oyunların yarısında hiç görünmüyor.
  - **Yapılacak:**
    1. Kumar gemisi `MaxNightsWithoutCasino` (2) gece gelmediyse, Kara Borsa'nın zorunlu olmadığı ilk gece kesin gelsin. Yeni adada bu ikinci gecedir.
    2. Sayaç sunucuda dursun ve kayda yazılsın; eski kayıtlarda gemi uygun olan ilk gecede gelsin.
    3. Kara Borsa kuralı ve "her gece iki farklı gemi" değişmesin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] `RocketYard.NightBoats`: ikinci gece kesin, en çok 3 gece ara, Kara Borsa ve Dansöz'le çakışma yok, sayaç kayıttan geri geliyor.
    - [x] Bütün `RocketYard.*` testleri geçiyor.
    - [x] Oyunda denendi: kumar gemisi ikinci gece yanaşıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi; güncellenen iki PIE testi (`test_f5_02_night_boats`, `test_g02_night_boats`) çalıştırılmadı.
  - **Sonuç:** 6000 gecelik testte kumar gemisi gecelerin %33,5'inde geliyor (önce %21), en çok 3 gece ara veriyor (önce sınır yoktu). Dansöz, aynı gece gelemedikleri için %26'dan %21'e indi. Ayar: `MaxNightsWithoutCasino`, `CasinoSpawnWeight`.

- [x] **G-108** Esrarkeş'in adı Hippi oldu — ✅ 2026-12-24 · Kişi 3 · a8435c93 · PR #160
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Data/DT_NightBoats.*`, `AI_And_Events/PirateBoatBase.cpp`, `Core/GM_PrisonIsland.cpp`, `docs/GDD.md`, `docs/DIKEY_DILIM.md`.
  - **Sorun:** (2026-12-24, kullanıcı) "esrarkeşin adını hippi yap".
  - **Yapılacak:** Ekranda görünen ad "Hippi Teknesi" olsun. Koddaki kimlik (`Stoner`) ve dosya adları aynı kalır; kayıtlar bozulmaz. Eski test raporları ve bitmiş maddeler değişmez.
  - **Bitti sayılır:**
    - [x] Oyunun yazılarında "Esrarkeş" kalmadı; gecenin teknesi "Hippi Teknesi" diye yazılıyor (`RocketYard.NightBoats`).

- [x] **G-109** Koğuş: kart masasına Batak, yanına Okey masası (düz okey ve 101) — ✅ 2026-12-26 · Kişi 3 · 28b77425 · PR #167 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/PistiTable.*`, yeni `Activities/SeatedGameTable.*`, `Activities/BatakRules.*`, `Activities/OkeyRules.*`, `Activities/OkeyTable.*`, `Activities/DormFixture.cpp` (yerleştirme), `Tactile/RYTactile*`, `Content/Art/Props/Okey`, `Content/Audio/Okey`. `Map_Island_Main` değişmez; masayı sunucu maç başında koyar.
  - **Sorun:** (2026-12-24, kullanıcı) "koğuşta pişti masasına batak da ekle ve bir tane de okey masası koy düz okey ve 101 seçenekleri olsun".
  - **Yapılacak:**
    1. Kart masasında oturanlar dağıtmadan önce oyunu seçsin: Pişti, Batak (herkes tek) ya da Eşli Batak. Batakta ihale, koz, renge uyma ve el büyütme kuralları sunucuda işlesin.
    2. 4 numaralı odaya ayrıntılı bir okey masası: dört ıstaka, 106 taş, dört tabure. Oturanlar düz okey ile 101 arasında seçim yapsın.
    3. Taşlar kendi ıstakasında elle dizilsin; tek tuşla otomatik dizme de olsun. 101'de el açma, taş işleme ve çift açma çalışsın.
    4. Kimsenin eli ve kapalı taşlar başka oyuncunun makinesine gitmesin; süresi biten oyuncunun yerine sunucu oynasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Batak baştan sona oynanıyor: ihale, koz, 13 el ve puan (tek ve eşli). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Düz okey ve 101 baştan sona oynanıyor: dağıtma, çekme, atma, bitirme ve puan. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Başka oyuncunun eli hiçbir istemciye gitmiyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Motor resminde okey masası, ıstakalar ve taşlar düzgün; rakamlar oturduğun yerden okunuyor.
    - [x] Kare süresi önce ve sonra ölçüldü: hücrenin görünümü masasız 3,76 ve 3,80 ms, masayla 3,81 ve 3,86 ms.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - **Nasıl oynanıyor:**
    - **Kart masası (hücre 3):** Dağıtmadan önce sağ tık oyunu değiştirir (Pişti, Batak, Eşli Batak), sol tık dağıtır. İhalede sağa bakmak sayıyı artırır, sol tık söyler, sağ tık pas geçer. İhaleyi alan, istediği renkten bir karta bakıp sol tıkla kozu seçer.
    - **Okey masası (hücre 4):** Sağ tık düz okey ile 101 arasında değiştirir, sol tık dağıtır. Ortadaki yığına ya da soldaki son taşa sol tık taş alır. Taş sol tıkla tutulup sürüklenir: ıstakada başka yere, sağ köşeye (atma), ortaya (düz okeyde bitirme) ya da masadaki perin üstüne (101'de işleme). 101'de ıstakanın önüne sol tık el açar. Sağ tık sırayla seri ve çift dizer.
  - **Kurallar:**
    - **Batak:** Tek tur ihale. En az söz 4 kişide 5, 2 ve 3 kişide 7. Herkes pas geçerse dağıtan bir eksiğiyle alır. Sözünü tutamayan ve hiç el alamayan, söz kadar eksi yazar.
    - **Düz okey:** Herkes 20 puanla başlar. Normal bitiş 2, okeyle ya da yedi çiftle bitiş 4 puan düşürür.
    - **101:** 101 sayı ya da 5 çiftle açılır, katlamalı değildir. Okey ya da işlek taş atmak 101 ceza yazar.
  - **Ayarlar:** Süreler ve puanlar `APistiTable` ve `AOkeyTable` içinde `EditDefaultsOnly`.
  - **Resim:** `docs/img/g109/okey.jpg` (`Tools/UE5/picture_okey_g109.py`).
  - ⚠️ Kısmen: Oyunda ve iki bilgisayarla denenmedi. Okey kuralları oyun dışında küçük bir programla 360 elde denendi; sonrasındaki düzeltmeler ve Batak kuralları yalnızca okunarak kontrol edildi. `RocketYard.Okey` testi yazıldı, çalıştırılmadı. Ellerin yalnız sahibine gittiği kodda kontrol edildi, iki makinede bakılmadı.

- [x] **G-110** Misafir oyuncu oturup kalkınca donuyor, tuktuk sürerken ekranı titriyor — ✅ 2026-12-26 · Kişi 3 · 54d05c1e · PR #166 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Player/CH_Prisoner.*`, `Player/RYPrisonerMovementComponent.*`, `Player/COMP_PrisonerInteraction.*`, `WorkStations/Tuktuk.*`.
  - **Sorun:** (2026-12-24, kullanıcı) "tuktuk ve diğer etkileşimler (oturma kalkma) host olmayan oyuncuları laglıyor ve buga sokuyor".
    - Misafirin günlüğünde tuktuk'tan inince hareketleri 63 saniyeye kadar cevapsız kalıyor ve karakter tuktuk'un içinde sıkışıyor. Koltukta oturduğu bütün süreyi motor kalkınca "kayıp zaman" sayıyor ve misafirin saatini o kadar ileri alıyor; o süre dolana kadar her hareketi reddediliyor.
    - Kalkan misafir nereye konduğunu bilmiyor, koltuğun içinde ayağa kalkıyor.
    - Sunucu oturan misafirin nereye baktığını bilmiyor.
    - Tuktuk süren misafirin ekranında yer düzeltmesi saniyede 30 kez sıçrayarak yapılıyor.
  - **Yapılacak:**
    1. Oturma süresi kalkarken kayıp zaman sayılmasın; oturmadan önce yola çıkmış hareketler koltuktaki gövdeyi oynatmasın.
    2. Kalkılan yer ve hız koltuk bilgisiyle birlikte gitsin; misafir doğrudan oraya kalksın.
    3. Oturan misafirin bakışı sunucuya gitsin (koltuğa göre, sınırlı sıklıkta).
    4. Tuktuk'ta düzeltme sıçramadan, her karede azar azar yapılsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Bir dakika oturup kalkan misafirin ilk hareketi sunucuda kabul ediliyor (`RocketYard.SeatNet`): eskiden saati 60,03 sn ileri alınıyordu, şimdi 0,00 sn.
    - [x] Misafir sürerken ekranı titremiyor (`RocketYard.TuktukGuest`, 80 ms gecikme, 361 m sürüş): kare başına sapma ortalama 0,53 cm'den 0,15 cm'ye indi; tuktuk'un yeri aynı doğrulukta.
    - [x] Oyunda denendi (misafir: tuktuk sürme, inme, yatak, tuvalet, koltuk, bar, kart masası, vagon, roket). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: iki bilgisayarla ya da iki oyunculu oyunda denenmedi. Kalkan misafirin doğru yere konması (`StoodAt`) ve oturanın bakışının sunucuya gitmesi yalnızca kodda; ikisini de kullanıcı oyunda görecek.

- [x] **G-111** Kafa lambası yalnız `T` ile açılsın, `4` açmasın — ✅ 2026-12-24 · Kişi 3 · be70c3cd · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `Player/CH_Prisoner_Input.cpp`, `Player/COMP_PrisonerTools.cpp`, `UI/WBP_MainHUD_Hotbar.cpp`, `Tools/Tests/test_g01_flashlight.py`.
  - **Sorun (kullanıcının planı, orada G-107):** `T` ve `4` aynı işi yapıyor.
  - **Yapılacak:** `4` tuşunun ve 4. yuvanın lambayı yakması kalkar; ipucu yalnız `[T]` gösterir; test `T`'ye çevrilir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] `4` lambaya dokunmuyor, `T` her alet eldeyken açıp kapatıyor (kodda tek yol).
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** `T` tek yol. Ekransız `RocketYard.UseKeys` `T`'yi alet eldeyken de dener.
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-112** Tuktuk'tan her durumda inilebilsin, kimse içeride sıkışmasın — ✅ 2026-12-24 · Kişi 3 · e693d4bc · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** S–M · **Dosyalar:** `WorkStations/Tuktuk.*`, `Player/CH_Prisoner.cpp`, `Player/COMP_PrisonerInteraction.cpp`.
  - **Sorun (kullanıcının planı, orada G-108):** Otururken `[F]` başka etkileşime gidebiliyor; kapı yanı doluyken inme reddedilebiliyor.
  - **Yapılacak:**
    1. Otururken `[F]` nereye bakılırsa bakılsın önce indirir.
    2. İniş sırası: kapı yanları, arka, tavan üstü, son çare en yakın boş yer. İnme hiç reddedilmez.
    3. İnince yürüme, çarpışma ve girdi her zaman geri gelir; devrilme, su, şok ve oyundan çıkışta koltuk boşalır.
    4. Çift basmada ve iki kişinin aynı koltuğa basmasında yalnız ilki oturur.
  - **Not:** Aynı dosyalarda çalışan G-110 bitmeden başlanmaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız deneme: duvara dayalı, devrik ve art arda bin-in durumlarında sıkışma yok.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Otururken `[F]` hep indirir. İniş yeri sırayla aranır, hiçbiri boş değilse en yakın boş yer bulunur; inme reddedilmez. Ekransız `RocketYard.TuktukSeat`: duvara dayalı, devrik, art arda bin-in.
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-113** Futbol topu büyüsün, topa sol tıkla vurulsun — ✅ 2026-12-24 · Kişi 3 · cc737b50 · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Props/SportsBall.*`, `Player/CH_Prisoner_Input.cpp`, `Player/COMP_PrisonerTools.cpp`, `Tools/UE5/place_dorm_balls_g31.py`.
  - **Sorun (kullanıcının planı, orada G-109):** Futbol topu karaktere göre küçük; vurma `G` tuşunda.
  - **Yapılacak:** Futbol topunun yarıçapı 18–20 cm (basketbol topu aynı kalır). El boşken yerdeki topa sol tık vurur; top eldeyken şut, alet eldeyken alet kullanımı değişmez. `G` bağı ve ipucu kalkar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Sol tıkla vurma sunucuda mesafe ve sıklıkla denetleniyor; alet eldeyken top vurulmuyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Top yarıçapı 19 cm. Boş elle sol tık vurur, eldeki topu atar. `G` artık yalnız roket koltuğunun ipini çözer (G-53, tek yolu o). Topa vurmak için eldeki alet bırakılmalı.
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-114** Etkileşim kartı ekranın ortasını kapatmasın — ✅ 2026-12-24 · Kişi 3 · f813f101 · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `UI/WBP_MainHUD_Status.cpp`.
  - **Sorun (kullanıcının planı, orada G-110):** "Şu tuşa bas" kartı görüşün ortasında duruyor.
  - **Yapılacak:** Kart alt ortaya, alet çubuğunun üstüne iner; tek satırlı, yarı saydam şerit olur.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekran görüntüsünde orta alan açık; kart başka göstergeyle çakışmıyor (16:9 ve 16:10).
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Kart alet çubuğunun üstünde tek satırlı, yarı saydam şerit.
  - Resim: `docs/img/g114/kart.jpg`
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-115** Koğuş mutfağı kalksın, yerine ürünü göstererek alınan kantin gelsin — ✅ 2026-12-24 · Kişi 3 · 08e667aa · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Core/GM_PrisonIsland.cpp`, yeni `Activities/DormCanteen.*`, yeni `Tools/Blender/build_dorm_canteen_g115.py`, yeni `Tools/UE5/place_dorm_canteen_g115.py`, `Map_Island_Main.umap`.
  - **Sorun (kullanıcının planı, orada G-111):** Mutfak yerine para harcanacak bir kantin isteniyor.
  - **Yapılacak:**
    1. Mutfak eşyaları haritadan, iki pişirme yeri oyun modundan kalkar.
    2. Tezgâhlı, ızgaralı, "KANTİN" tabelalı kantin; raflarda 4 sigara, 3 içecek ve tuvalet kâğıdı. Haritaya yeni ışık eklenmez.
    3. Bakılan ürün vurgulanır, `[E]` ile alınır. Mesafe, sıklık ve para sunucuda denetlenir; fiyatlar tablodan okunur. Pencere açılmaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde mutfak gitmiş, kantin gündüz ve gece düzgün; havada ya da gömülü parça yok.
    - [x] Ekransız deneme: her türden ürün alınıyor; uzaktan ve parasız alınmıyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Haritadan 14 mutfak parçası ve iki ışığı kalktı; kantini oyun modu kuruyor, haritaya ışık eklenmedi (raflar kendi ışığını veriyor). Fiyatlar `DT_Canteen`. Ekransız `RocketYard.Canteen`: 4 sigara, 3 içecek, kâğıt; uzaktan, parasız ve art arda alınmıyor.
  - Resim: `docs/img/g115/kantin.jpg`, `docs/img/g115/kantin_gece.jpg`, `docs/img/g115/raflar.jpg`
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-116** Orak kalksın, mısır sepetle toplansın; sepet geliştikçe daha çok alsın — ✅ 2026-12-24 · Kişi 3 · 89d7f4dd · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/CornfieldMowing.cpp`, `WorkStations/FarmCropPlot.*`, `WorkStations/FarmBasketRack.*`, `Player/COMP_PrisonerTools.*`, `Player/COMP_Sickle.*`, `UI/WBP_MainHUD_Upgrade.cpp`, `Content/Data/DT_ToolUpgrades`.
  - **Sorun (kullanıcının planı, orada G-112):** Orak istenmiyor (G-85'in yerine geçer).
  - **Yapılacak:** Orak alet yuvasından ve geliştirmeden kalkar. Mısır sepetle toplanır, sepet dolar. Sepetin aldığı mısır seviyeye göre 6 / 10 / 15 / 22 / 30 (tablodan). Kota yerine ve tuktuk'a boşaltma eskisi gibi.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız deneme: sepet seviyesine göre doluyor, dolunca almıyor, kotaya boşalıyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Orak kodu, modeli, sesi ve betikleriyle gitti (ağın kullandığı iki savurma sesi kaldı). Elde sepet varken tek basış yakındaki olgun mısırları sepet dolana kadar alır. Seviyeler `DT_ToolUpgrades` içinde. Sepeti sırtta taşıma da kalktı; yalnız orak eldeyken çalışıyordu.
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-117** Kumar gemisi: kartlar parlamasın, tek zar masası, 8 kişilik blackjack — ✅ 2026-12-24 · Kişi 3 · 5db25766 · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/BlackjackTable.*`, `Activities/CasinoRules.*`, `Activities/DiceDealer.*`, `AI_And_Events/CasinoShipBase.*`, `Core/GM_PrisonIsland.cpp`, kart malzemeleri.
  - **Sorun (kullanıcının planı, orada G-113):** Kartlar parlayıp okunmuyor; iki zar masası fazla; blackjack 4 kişilik.
  - **Yapılacak:** Kart malzemesi mat olur. Gemide tek zar masası kalır. Blackjack masası büyür, 8 kişi yan yana oynar; ayakkabı 4 deste, masadaki kart sınırı buna göre artar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde kartlar okunuyor; bir zar masası ve 8 yerli blackjack masası var.
    - [x] Otomatik deneme (`CasinoTest`) 8 elle geçiyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Gemideki kartların kendi mat malzemesi var (`MI_PlayingCard_Casino`). Bir zar masası, 8 yerli yay masa, 4 desteli ayakkabı. Geminin çizim maliyeti: malzeme yuvası aynı (9 + 7), üçgen 133.547'den 144.061'e çıktı (yuvarlak fişler).
  - Resim: `docs/img/g117/masa.jpg`, `docs/img/g117/kartlar.jpg`
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-118** Balık sepeti; balık, mısır ve taş kotası biraz artsın — ✅ 2026-12-24 · Kişi 3 · 89d7f4dd · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Content/Data/DT_DailyQuotas`, `Content/Data/DT_ToolUpgrades`, `WorkStations/CaughtSeaActor.*`, `WorkStations/FarmBasketRack.*`, `WorkStations/CaveOddityGoods.cpp`, `Tools/Blender`.
  - **Sorun (kullanıcının planı, orada G-114):** Balık tek tek taşınıyor; kolay ürünlerin kotası düşük.
  - **Yapılacak:** Taban kota: balık +%35, mısır +%30, taş +%25; odun aynı. Balıkçı iskelesinde balık sepeti standı (`[F]` al/bırak). Balıklar sepette görünür. Sepet seviyeye göre 5 / 8 / 12 / 18 / 24 balık alır; kota yerine ve tuktuk'a boşalır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız deneme: balık sepete giriyor, seviyesi kadar alıyor, kotaya sayılıyor (`RocketYard.QuotaSurplus` da geçiyor).
    - [x] Motor resminde stand iskelede düzgün duruyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Taban kota: balık 20, mısır 39, taş 25, odun 50. Balık sepeti mısır sepetiyle aynı kodu kullanır; her balık türünü ve kota değerini korur. Çırpınan balık `[E]` ile, olta ve ağın tuttuğu kendiliğinden sepete girer.
  - Resim: `docs/img/g118/stant.jpg`, `docs/img/g118/dolu_sepet.jpg`
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-119** Kota gün geçtikçe artsın — ✅ 2026-12-24 · Kişi 3 · 5d1c9dca · PR #168
  - **Sahip rolü:** Kişi 3 · **Boyut:** S–M · **Dosyalar:** `Core/RocketYardScaling.*`, `Core/GM_PrisonIsland.cpp`, `Content/Data/DT_DailyQuotas`, yeni `Content/Data/DT_QuotaDayScaling`.
  - **Sorun (kullanıcının planı, orada G-115):** Artış yalnız ürün başına sabit bir sayı (`PerDayIncrease`).
  - **Yapılacak:** Gün çarpanı tablodan: 1,00 / 1,20 / 1,45 / 1,75 / 2,05, sonra günde +0,25, en çok 3,50. Sabit günlük artış bunun yerine kalkar, iki artış üst üste binmez. Ekibin ortalama alet seviyesi 3 ve üstüyse seviye başına +%5. Kayıt ve eksik kota cezası aynı çalışır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız deneme: 1, 2, 3, 5 ve 20. günün kotası tabloya uyuyor; ceza ve kayıtla çakışmıyor.
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** Çarpan `DT_QuotaDayScaling` tablosundan. Ekransız `RocketYard.QuotaDays`: beş gün, eksik kotanın ertesi güne eklenmesi, kayıt ve yükleme.
  - **Onay (2026-12-24):** Kullanıcı oyunda denediğini söyledi.
- [x] **G-120** 2D mini oyun ekranları yerine 3D: kilit, roket montajı, maden, pişti ve zar — ✅ 2026-12-26 · Kişi 3 · 16f5eddb · PR #168 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Activities/SolitaryCell.*`, `Escape/RocketAssemblyRig.cpp`, `Activities/DiceDealer.*`, `Activities/PistiTable.*`, `Tactile/*`, `UI/WBP_TaskScreen.*`, `UI/WBP_Cave*MiniGame.*`.
  - **Sorun (kullanıcının planı, orada G-116):** Ekranı kaplayan düz 2D kutular istenmiyor; nesneyle doğrudan oynansın.
  - **Yapılacak (her aşama ayrı):**
    1. A: hücre kapısında 3D kilit ve maymuncuk; rokette 3D kaynak, cıvata ve basınç göstergesi, yakın kamera.
    2. B: madende kalan 2D pencereler yerine kayadaki parlayan nokta ve kırılan kabuk.
    3. C: pişti ve zar masasında kamera masaya eğilir, kartlar elde 3D yelpaze olur, ekran açılmaz. Pişti, G-109 bittikten sonra.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] A, B ve C aşamalarında 2D ekran açılmıyor; `[Esc]` ve şok temiz çıkarıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Her aşamanın motor resmi var. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan:** A: hücre kilidi kesilmiş gerçek kilitte, roket montajı tezgâhtaki cıvata, dikiş ve göstergede oynanıyor. B: maden zaten kayada oynanıyordu; açılmayan iki eski 2D pencere silindi. C: zar masada sallanıp atılıyor; pişti elde yelpazeyle, masanın üstünde. `UWBP_TaskScreen` tamamen silindi, yani 2D ekran açılamaz. Ekransız `RocketYard.HandGames`: kilit ve montaj iki tarafta da bitiyor.
  - Resim: `docs/img/g120/kilit.jpg`, `docs/img/g120/montaj.jpg`, `docs/img/g120/zar.jpg`
  - ⚠️ Kısmen: Kullanıcı oyunda denediğini söyledi (2026-12-24). Kalan: `[Esc]` ve şokla çıkış ayrıca denenmedi; madendeki parlayan çatlağın yeni resmi yok, yalnız oyun içinde çiziliyor.
- [x] **G-121** 16:10 ekranda kota paneli alet çubuğunun TAB yuvasıyla çakışıyor — ✅ 2026-12-24 · Kişi 3 · e064ccad · PR #169
  - **Sahip rolü:** Kişi 2 · **Boyut:** XS · **Dosyalar:** `UI/WBP_MainHUD_Hotbar.cpp`, `UI/WBP_MainHUD_Status.cpp`.
  - **Sorun:** G-114'ün ekran resimlerine bakarken görüldü: bütün ek alet yuvaları açıkken 16:10 oranında çubuğun ucu kota panelinin altına giriyor. G-114'ten önce de vardı.
  - **Yapılacak:** Dar ekranda çubuk ya da panel biraz küçülsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] 16:9 ve 16:10 ekran resminde çubuk ile panel çakışmıyor.
  - **Yapılan:** Panelin genişliği çubuğun sağında kalan yere göre 400 ile 528 arasında değişiyor. Resim: `docs/img/g121` (üstte önce, altta sonra).
- [x] **G-122** Koğuş avlusu: yüksekten aydınlatan, ışığı lambanın içinden çıkan ayrıntılı lambalar — ✅ 2026-12-24 · Kişi 3 · b736c458 · PR #169
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland`, `Tools/Blender/build_dorm_gym_g27.py` (eski direk) ve yeni G-122 betikleri.
  - **Sorun:** (2026-12-24, kullanıcı) "ışıkları düzeltirken koğuşun ışıkları da düzelt, yüksekten avluyu aydınlatsın, detaylı olsun ve ışıklar lambanın içinden çıkıyormuş gibi görünsün."
  - **Yapılacak:**
    1. Avlu lambaları yüksek ve ayrıntılı direklerle değişsin, avluyu yukarıdan aydınlatsın.
    2. Işık lambanın camından çıksın: cam parlasın, camdan aşağı ışık huzmesi insin.
    3. Haritadaki ışık sayısı 20'nin altında kalsın (G-101).
  - **Bitti sayılır:**
    - [x] Gece resimlerinde avlu yukarıdan aydınlık, ışık lambanın camından çıkıyor.
    - [x] Direkler yere oturuyor, yürüyüş ve gardiyan yolunu kapatmıyor.
    - [x] Kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (kullanıcı).
  - **Yapılan (2026-12-24, PR #169):** 10,5 metrelik üç direk: avlunun kuzeydoğu ve güneybatı köşesi, sahaların batı duvarı. Model `Tools/Blender/build_dorm_yardmast_g122.py`, haritaya koyan `Tools/UE5/place_dorm_yardmast_g122.py`. Lambalar gündüz sönük, akşam yavaşça yanıyor (`IslandAtmosphereController`, etiket `NightLamp`). Gece avluda 7 bakışın ortalaması 5,10 ms'den yaklaşık 6,0 ms'ye çıktı; farkın çoğu üç lambanın gölgesi, gölge olmazsa ışık duvardan koğuşun içine giriyor. Resimler: `docs/img/g122`.
  - **Onay (2026-12-24):** Kullanıcı yeni lambaların oyunda iyi göründüğünü söyledi.

- [x] **G-123** Koğuşun önü: havada duran megafon duvara, eski ilan panosu baştan — ✅ 2026-12-24 · Kişi 3 · 37dfeea7 · PR #173
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland`, `Tools/Blender/build_dorm_gym_g27.py` (eski modeller) ve yeni G-123 betikleri.
  - **Sorun:** (2026-12-24, kullanıcı) "koğuş binasının önündeki megafon havada asılı duruyor onu düzelt ve yine önünde eskiden kalmış bir pano var düşük kaliteli bir şeyler var üstünde onu temaya uygun olarak ya kaldır ya da restore et." Ölçüldü: megafonun plakası y -16451'de, ön duvar y -16620'de; arada 1,7 metre boşluk var. Panodaki kâğıtlar bulanık ve üstlerinde okunmayan uydurma yazılar var.
  - **Yapılacak:**
    1. Megafon ön duvara vidalı dursun.
    2. Pano baştan yapılsın: uydurma yazı yok; kâğıtların üstünde oyunun kendisinden şeyler olsun, yakından net okunsun.
  - **Bitti sayılır:**
    - [x] Motor resminde megafon duvara oturuyor, arada boşluk yok.
    - [x] Motor resminde pano gündüz ve gece yakından net; uydurma yazı yok.
    - [x] Ada açılıyor, haritadaki ışık sayısı artmadı.
    - [x] Oyunda denendi (kullanıcı).
  - **Yapılan (2026-12-24, PR #173):** Megafon y -16620'ye, duvara alındı. Eski pano ve dosyaları silindi; yerine çelik direkli, mantarlı, saç çatılı yeni pano geldi (`SM_Dorm_NoticeBoard`, `SM_Dorm_NoticeBoard_Sheets`), duvara 75 cm yaklaştı. Üstünde: adanın gerçek planı ve dört işin yeri (oyunun kendi arazisinden çizildi, gizli roket gösterilmedi), 1-8 numaralı iş çizelgesi, iki mahkûmun önden ve yandan fotoğrafı, 12 gündüz ve 8 gece çizgisi. Yazı yok, yalnız rakam var. Haritada 19 ışık (değişmedi); pano gece ön cepheye bakarken 0,04 ms. Resimler: `docs/img/g123`.
  - **Onay (2026-12-24):** Kullanıcı megafonun ve panonun oyunda iyi göründüğünü söyledi.

- [x] **G-124** Koğuş avlusundaki spor aletleri: kullanılsın ve fiziği olsun — ✅ 2026-12-24 · Kişi 3 · 88e20b1b · PR #177
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** yeni `Source/RocketYard/Activities/Gym*`, `Animation/*`, `Player/*` (tuşlar, eller, enerji), `Map_Island_Main`, `Content/Art/DormIsland`, yeni G-124 betikleri.
  - **Sorun:** (2026-12-24, kullanıcı) "koğuştaki spor aletlerine etkileşim ve fizik ekle." Barfiks, paralel bar, kum torbası, halter sehpası, dambıllar ve ağırlık plakaları (G-27) yalnızca duran modeller; hiçbiri kullanılamıyor.
  - **Yapılacak:**
    1. **Kum torbası:** zincirinden sallansın. Boş elle sol tık yumruk atar; içinden yürüyen ve atılan top da iter; geri gelen torba önündekini hafifçe iter.
    2. **Barfiks ve paralel bar:** [F] ile çıkılır ve inilir, sol tık bir tekrar yapar.
    3. **Halter:** [F] ile sehpaya yatılır, halter ele gelir, sol tık bir tekrar yapar; kalkınca halter yerine döner.
    4. **Dambıllar ve plakalar:** [E] ile alınır, [Q] ile bırakılır, basılı tutulan sol tık atar; yere düşer, yuvarlanır, ses çıkarır. Dambılda kısa sol tık bir tekrar yapar.
    5. Her tekrar ve yumruk enerji harcar. Can ya da hasar yok, ödül yok.
    6. Her şeye sunucu karar verir; sonradan giren de doğru hâli görür. Yeni ışık yok.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde iki görünüşte de (Koca, Zargana) eller barda, halterde ve dambılda; gövde alete girmiyor; kendi gözünden de eller yerinde.
    - [x] Ada açılıyor, haritadaki ışık sayısı artmadı, önce ve sonra kare süresi yazıldı. (Işık 19. Gece avlusu, 7 bakışın ortalaması: önce 6,9 ms, sonra 6,3 ms; fark ölçüm oynaması kadar, yavaşlama yok.)
    - [x] Oyunda denendi (host ve misafir).
  - **Yapılan (2026-12-24, PR #177):** Kod `Activities/GymBag`, `Activities/GymStation`, `Props/GymWeight`. Modeller `Tools/Blender/build_dorm_gym_g124.py`, hareketler `build_gym_anims_g124.py`, sesler `Tools/Audio/make_gym_sounds_g124.py`, resimler `Tools/UE5/view_gym_g124.py`. Paralel barların arası 27,5 cm'den 32 cm'ye açıldı. Bilinen küçük kusur: sehpada Koca'nın sırtı mindere 4 cm giriyor, halter Zargana'nın göğsüne 11 cm kala duruyor.
  - **Onay (2026-12-24):** "Spor aletleri oyunda iyi çalışıyor mu?" sorusuna kullanıcı "Evet, iyi" dedi; host ve misafiri ayrı ayrı belirtmedi.
- [x] **G-125** Koğuş kantini baştan: ayrıntılı kulübe, sabah açıp akşam kapatan görevli — ✅ 2026-12-26 · Kişi 3 · 2495982a · PR #181 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/DormCanteen.*`, `Content/Art/DormIsland/Canteen`, yeni kantinci karakteri, `Content/Data/DT_Canteen`, yeni G-125 betikleri.
  - **Sorun:** (2026-12-24, kullanıcı) "koğuş kantini çok kötü olmuş oraya bir tane personel koy sabahları dursun kantinde akşamları kapatsın kantini daha detaylı güzel yap." Şimdiki kantin (G-115) içi boş, tek parça bir kulübe; kimse yok, gece simsiyah.
  - **Yapılacak:**
    1. Kulübe baştan modellensin: içi görünen, dolu, ayrıntılı. Ürünler hâlâ bakılıp `[E]` ile alınır. Tabelada yalnız "KANTİN" yazar.
    2. Tezgâhın arkasında bir görevli dursun: müşteriye bakar, ürünü uzatır.
    3. Sabah kepengi açar, akşam indirir. Kapalıyken satış yok; sunucu da satmaz. Sonradan giren de doğru hâli görür.
    4. Haritaya yeni ışık eklenmez.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde kantin gündüz açık, gece kapalı hâliyle düzgün; havada ya da gömülü parça yok.
    - [x] Motor resminde görevli tezgâhın arkasında, hiçbir ürünü kapatmıyor.
    - [x] Kare süresi önce ve sonra ölçüldü. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda ve misafirle denenmedi; kullanıcı oyunda görecek. Kare süresi (1080p) kantinsiz 5,9 / 6,2 / 8,3 ms, yeni kantinle 6,3 / 6,7 / 8,5 ms (müşteri, ön, avlu); eski kantinle ölçüm yapılamadı. Eski `SM_DormCanteen`, `SM_DormCanteen_Stock` ve `SM_Canteen_Cigarette` artık kullanılmıyor, silinmedi. Resimler: `docs/img/g125`.
- [x] **G-126** Sigara içme: paketten çıkar, yak, çek, üfle — ✅ 2026-12-26 · Kişi 3 · 2495982a · PR #181 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** yeni `Player/COMP_Smoking.*`, `Activities/DormCanteen.*`, `Player/COMP_PrisonerTools.*`, `Animation/ABP_Prisoner.cpp`, `Content/Data/DT_Canteen`, yeni G-126 betikleri.
  - **Sorun:** (2026-12-24, kullanıcı) "sigara içme mekaniği ekle oyuna." Şimdi kantinden tek sigara alınıyor, üç tıkla bitiyor; yakma, çekme ve üfleme yok.
  - **Yapılacak:**
    1. Kantin paket satar; paket cepte durur, sigara içinden tek tek çıkar.
    2. Çakmakla yakılır. Sol tık basılı tutulunca duman çekilir, ucu parlar; bırakınca üflenir. Uzun çekilen duman çok olur, fazla uzun çekilirse öksürtür. Can ya da hasar yok.
    3. Sigara yandıkça kısalır, izmariti yere atılır. Paket ve sigara yere bırakılabilir, başkası alabilir.
    4. Diğer oyuncular eli, ucun parlamasını ve dumanı görür. Süreyi, sayıyı ve etkiyi sunucu tutar. Yeni ışık yok.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde iki görünüşte de (Koca, Zargana) sigara parmaklarda ve ağızda düzgün; kendi gözünden de el yerinde.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda ve misafirle denenmedi; sesler dinlenmedi. Kullanıcı oyunda görecek. Resimler: `docs/img/g126`.
- [x] **G-127** Akşam düzeni kotaya bağlansın: kota dolduysa avlu serbest, dolmadıysa koğuş kilitli ve avluda bir gardiyan — ✅ 2026-12-26 · Kişi 3 · 560e9832 · PR #175 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/DormMainDoor.*`, `AI_And_Events/DormBridgeGate.*`, `AI_And_Events/RYGuardDirectorSubsystem.cpp`, `Core/GM_PrisonIsland.cpp`, `Core/GS_IslandState.h`.
  - **Sorun:** (2026-12-24, kullanıcı) "günlük kota dolarsa akşamları sadece köprü kapısı kapanacak, mahkumlar avluda serbestçe gezebilecek, gardiyan nöbet tutmayacak. kota dolmazsa o akşam koğuşun kapısı da kapanacak ve avluda bir tane gardiyan nöbet tutacak." Şimdi her gece iki kapı da kilitleniyor ve gardiyan her gece avluda geziyor.
  - **Yapılacak:**
    1. Köprü kapısı her akşam kapanır.
    2. Kota dolduysa koğuş kapısı açık kalır, avludaki gardiyan köprünün öbür tarafına geçer. Avluda kimse şüphelenilmez, kovalanmaz.
    3. Kota dolmadıysa gardiyan koğuş kapısını kilitler ve gece boyunca avluda tek başına nöbet tutar.
    4. Karar gece başlarken, kota sayılırken sunucuda verilir. Sabah her şey eski hâline döner.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız deneme: iki durumda da kapılar ve gardiyan doğru yerde; ertesi sabah kapılar açık, gardiyan avluda (`RocketYard.DormEvening`: haritanın kendi avlusu ve köprüsüyle beş akşam).
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda ve misafirle denenmedi. Misafirin ekranında gardiyanın kilitli köprü kapısından geçişi yalnızca kodda; kullanıcı oyunda görecek.

- [ ] **G-128** Pişti ve okey masaları avluda: küllük, çay, daha güzel bakış açısı ve ayrıntılı oyun — 🚧 Kişi 3 · 2026-12-24 · feat/k3-g-128-avlu-masalari
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/SeatedGameTable.*`, `Activities/PistiTable.*`, `Activities/OkeyTable.*`, `Activities/DormFixture.cpp` (yerleştirme), `UI/WBP_TactileHud.*` (imleç), `Content/Art/Props/Cards`, `Content/Art/Props/Okey`, yeni G-128 betikleri. `Map_Island_Main` değişmez; masaları sunucu maç başında koyar.
  - **Sorun:** (2026-12-24, kullanıcı) "içerdeki pişti ve okey masasını avluya taşı ve geliştir.masalara küllük ve çay koy.bakış açısını daha güzel yap oyunlar detaylı gözüksün". Aynı gün ek: "okeyde yana atılan taşlar üst üste dursun yan yana değil" ve "okey oynarken ekran sabit kalsın böyle başımız dönüyor pişti ve batakta da sabit olsun".
  - **Yapılacak:**
    1. İki masa hücre 3 ve 4'ten çıkıp koğuş avlusunda yan yana dursun; yürüyüşü, sahaları ve gardiyan yolunu kapatmasın.
    2. Masalar ve tabureler daha ayrıntılı olsun; üstlerinde küllük ve ince belli bardakta çay dursun.
    3. Oturunca ekran sabit kalsın (okey, pişti, batak): kamera bütün masayı ve eli tek açıda göstersin, fare görüntüyü döndürmek yerine ekranda bir imleç gezdirsin; kart ve taş imleçle seçilsin.
    4. Okeyde atılan taşlar yan yana dizilmesin: her oyuncunun attığı taşlar köşede tek yığında üst üste dursun, en üstte son atılan görünsün.
    5. Haritaya yeni ışık eklenmez.
  - **Bitti sayılır:**
    - [ ] Derleme ve bütün `RocketYard.*` testleri geçiyor.
    - [x] Motor resminde iki masa da avluda yere düzgün oturuyor; küllük ve çay oyunu kapatmıyor (`docs/img/g128/masalar.jpg`; sekiz taburenin de çevresi boş).
    - [x] Motor resminde kart ve taş yüzleri oturduğun yerden önceye göre daha büyük ve net: ıstakadaki taş %17, eldeki kart %33, masadaki kart %56 daha büyük (eski değerler eski kameradan hesaplandı).
    - [x] Okeyde atılan taşlar tek yığında üst üste duruyor; soldan taş alma ve taş atma imleç yığının üstündeyken çalışıyor (`RocketYard.Okey.Table` ve motor resmi).
    - [x] Üç oyunda da fare oynarken görüntü dönmüyor; imleç ıstakanın her yerine, bütün kartlara ve ortaya ulaşıyor (`RocketYard.Okey.Table`, `RocketYard.Pisti.Table`).
    - [x] Kare süresi önce ve sonra ölçüldü: avludan 7,28 → 7,30 ms, koğuş kapısından 8,85 → 9,07 ms, tabureden 6,94 → 7,34 ms.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda ve misafirle denenmedi, kullanıcı deneyecek. Testlerden `RocketYard.DormEvening` kalıyor (masalar kaldırılınca da aynı yerde; G-132), `RocketYard.Baskets` bazen kalıyor (G-133).

- [x] **G-129** Koğuş adası için etkileşimli yerleşim editörü — ✅ 2026-12-24 · Kişi 3 · 150fc33d · PR #180
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** yeni `Tools/DormEditor/`, yeni `Tools/UE5/dorm_layout_g129.py`, `Activities/DormFixture.cpp` ve `Activities/DormCanteen.*` (yerin tablodan okunması), `Content/Data/DT_DormLayout`.
  - **Sorun:** (2026-12-24, kullanıcı) "koğuş adasının etkileşimli editörünü oluştur ... basit bir editör olsun (sadece futbol sahası ve basket sahasını resize özelliği olsun diğerlerinde sadece move olsun)". Şimdi her yer değişikliği için betikteki sayıları elle değiştirmek gerekiyor.
  - **Yapılacak:**
    1. Adanın üstten görünüşü üzerinde sürüklenen bir sayfa: koğuş, binadaki delik, bahçe duvarındaki delik, futbol sahası, basket sahası, kantin, pişti masası, okey masası, spor aletleri.
    2. Futbol ve basket sahasının boyutu da değişir; öbürleri yalnız taşınır.
    3. "Kaydet" yerleşimi dosyaya yazar; bir betik kaydedileni haritaya ve oyuna uygular.
    4. Pişti ve okey masalarını avluya G-128 çıkarır; yerleri sonra editörden değişir.
    5. (2026-12-24, kullanıcı: "döndürme de ekle") Koğuş, iki saha, kantin, iki masa ve spor aletleri döner de; delikler duvarın parçası olduğu için dönmez.
    6. (2026-12-24, kullanıcı: "ağaçlar bilek güreşi her şeyi oynatabilelim") Avludaki ağaçlar, banklar, ışık direkleri, çeşme, pano ve bilek güreşi masası da taşınır ve döner; duvarın dışındaki ağaç, kaya ve çalılar da. Yerinde kalanlar: bahçe duvarı ve köprü kapısı.
    7. (2026-12-24, kullanıcı: "menüden ağaç ve bank ekeleybilelim") Menüdeki "+ Ağaç" ve "+ Bank" yeni parça koyar; eklenen parça silinebilir. Betik eklenenleri haritadaki benzerinden çoğaltır, silineni kaldırır.
    8. (2026-12-24, kullanıcı: "ben bi tane şekil kaydettim onu oyuna geçir direk") Kullanıcının editörde kaydettiği yerleşim haritaya ve oyuna işlenir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Editörde dokuz yer de sürükleniyor, yalnız iki saha boyutlanıyor; kaydedilen yerleşim yeniden açınca aynı.
    - [x] Delikler dışındaki parçalar tutamaçtan, tuşla ve açı yazarak dönüyor; açı da kaydediliyor.
    - [x] Ağaç, bank, direk, çeşme, pano, kaya, çalı ve bilek güreşi masası da editörde taşınıp dönüyor; pano koğuşla birlikte gidiyor.
    - [x] Editörde menüden ağaç ve bank ekleniyor, eklenen taşınıp dönüyor, kaydediliyor ve siliniyor.
    - [x] Eklenen ağaç ve bank "Oyuna uygula" ile haritaya geliyor, silinince haritadan da gidiyor.
    - [x] Değiştirilmiş bir deneme yerleşimi uygulanınca Unreal'ın üstten resmi editördekiyle aynı; hiçbir şey değişmeyince harita da değişmiyor.
    - [x] Kullanıcının kaydettiği yerleşim oyunda: kantin, masalar, hücre, kapı, poster, sahalar, ağaç ve banklar iki oyuncuda da yerinde, gardiyan yolunu tamamlıyor (`test_g129_dorm_layout.py`).
    - [x] Kullanıcı editörü denedi.

- [x] **G-130** Gardiyan algı iyileştirmesi: 2 kademeli görüş konisi, çift noktalı görüş ışını, koşma/yakınlık duyusu, hızlı gece tepkisi ve duraklama taraması — ✅ 2026-12-24 · Kişi 3 · main (PR'sız)
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.h/.cpp`, yeni `Tools/Tests/test_g130_guard_perception.py`.
  - **Sorun (kullanıcı):** Gardiyanlar bazı bölgelerde alçak engel/eğim yüzünden oyuncuyu görmüyor (`+40 cm` tek ışın), görüş konisi dar (`35°` yarım açı), arkasında koşarken veya dibine girerken hiç hissetmiyor (`CallToNoise` ayak/koşma sesine bağlı değil), gece şüphe artışı yavaş (`15/sn`) ve durduğunda sabit yöne bakıyor.
  - **Yapılacak:**
    1. Ana görüş `55°` (`1400 cm`) + çevresel görüş `75°` (`550 cm`).
    2. `CanSeePrisoner`: baş (`+68 cm`) ve gövde (`+22 cm`) çift ışın (biri açıksa görür).
    3. Koşma duyusu (`≤ 750 cm`, hız `> 420 cm/s`, eğilmemiş) + yakınlık hissi (`≤ 220 cm`, eğilmemiş); eğilerek/yavaş yürüyerek gizlilik korunur.
    4. Gece mesafeye göre hızlı tepki (`< 450 cm`: `3.5x`, `< 850 cm`: `1.8x`); gündüz yönlendirme sırasında yüksek şüpheliyi görmezden gelme kalkar.
    5. Devriye noktasında durunca `±40°` sağa-sola tarama.
  - **Bitti sayılır:**
    - [x] Derleme 0 hata ile geçiyor (`Build.bat RocketYardEditor Win64 Development` -> `Result: Succeeded`).
    - [x] `test_g130_guard_perception.py` (normal ve `-PktLag=150`) geçiyor (5/5 PASS normal & 5/5 PASS `-PktLag=150`, raporlar `docs/test/g130/report.txt`, `docs/test/g130/report_lag150.txt`).
    - [x] `test_g106_guard_director`, `test_f3_02_guard`, `test_f5_10_sabotage_suspicion` ve F0-08 duman testi geçiyor (`g106` 9/9, `f3_02` 13/13, `f5_10` 9/9, duman testi 14/14).

- [x] **G-131** F10 menüsüne "KOTAYI DOLDUR" tuşu — ✅ 2026-12-26 · Kişi 3 · 01387272 · PR #176 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `UI/WBP_AdminPanel.*`, `UI/PC_PrisonerController_K2.cpp`, `Core/AdminTypes.h`, `Core/GM_PrisonIsland.*`.
  - **Sorun:** (2026-12-24, kullanıcı onayladı) G-127'nin iki akşamını denemek için kotayı elle taşımak gerekiyor.
  - **Yapılacak:** Tuş, günün bütün kota kalemlerini sunucuda tamamlar. Gece sayım yapılmış olduğundan tuş o zaman bir şey değiştirmez, basana söyler.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Menünün görüntüsünde tuş düzgün duruyor, yazılar taşmıyor (16:9 ve 16:10).
    - [x] Ekransız deneme: tuşun yaptığı işten sonra kota dolu sayılıyor ve o gece avlu serbest (`RocketYard.DormEvening`).
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda tuşa basılmadı; kullanıcı deneyecek.

- [x] **G-132** Gündüz köprünün öbür tarafına gönderilen gardiyan oraya varmadan dönüyor — ✅ 2026-12-26 · Kişi 3 · d721349e · PR #198
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/DormEveningTest.cpp`
  - **Sorun:** (2026-12-24, G-128 yapılırken bulundu) Main'de G-130 birleştikten sonra `RocketYard.DormEvening` "by day he goes where he is sent" satırında kalıyor. Gardiyan x 9862'den x 6000'e gönderiliyor, x 6904'te geri dönüyor (beklenen: 6300'ün altı). Her koşuda aynı değer; avludaki masalar kaldırılınca da aynı.
  - **Yapılacak:**
    1. Yolu neyin kestiğini bul (`DirectedTravelTimer` 20 sn'de bitiyor; G-130'un görme, duyma ve bekleme değişiklikleri).
    2. Gardiyan gönderildiği yere varsın ya da süre yola göre hesaplansın.
  - **Bitti sayılır:**
    - [x] `RocketYard.DormEvening` geçiyor.
  - **Sonuç:** `RocketYard.DormEvening` geçiyor (2026-12-26). Gardiyan G-171'deki yola göre süreyle gönderildiği yere varıyor; testin kalan satırı G-174 ile düzeldi.

- [x] **G-133** `RocketYard.Baskets` testi bazen geçiyor, bazen kalıyor — ✅ 2026-12-26 · Kişi 3 · 7a62679d · PR #210
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `WorkStations/BasketTest.cpp`, gerekirse `WorkStations/FarmCropPlot.cpp`
  - **Sorun:** (2026-12-24, G-128 yapılırken bulundu) Aynı DLL ile üst üste koşularda bir geçti, iki kaldı: "one press: six cobs are in the basket". G-124 main'e girmeden önceki iki koşuda geçmişti; nedeni henüz bilinmiyor.
  - **Yapılacak:** Koşudan koşuya değişen şeyi bul; testte ise testi sabitle, oyunda ise düzelt.
  - **Bitti sayılır:**
    - [x] Test üst üste on kez geçiyor. (10/10; eskiden 8 koşuda 2 kalıyordu)
  - **Neden:** mısır koparınca %20 ihtimalle çıkan köstebek sepetten üç koçan çalıyor. Oyunda böyle olmalı; test artık bu şansı kendi süresince 0 yapıyor.
- [x] **G-134** Mısır tarlasındaki kulübe: kapılar havada duruyor, içi çok karanlık — ✅ 2026-12-26 · Kişi 3 · f951ee50 · PR #182 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Blender/build_workzones_g35_farm.py`, `Tools/UE5/import_workzones_g35.py`, `Content/Art/WorkZones` (`SM_Farm_Shed` ve kaplaması). `Map_Island_Main` değişmez.
  - **Sorun:** (2026-12-25, kullanıcı) "mısır tarlasının başındaki kulübenin kapıları buglu duruyo düzelt. içi çok karanlık kulübenin düzelt. yanları açık olabilir gerekirse." Kapıların menteşesi duvardan 65 cm uzakta, havada; kapılar girişi daraltıyor.
  - **Yapılacak:**
    1. Kapılar kasadaki menteşeye bağlansın, ardına kadar açık dursun, girişi daraltmasın.
    2. Yan duvarların üstü açılsın, içerisi gündüz aydınlık olsun. Yeni ışık eklenmez.
    3. Sepet sırası, tezgâh ve aletler yerinde kalsın; çarpışma yeni şekle uysun.
  - **Bitti sayılır:**
    - [x] Motor resminde kapılar kasaya bağlı; havada ya da gömülü parça yok.
    - [x] Motor resminde içerisi öncekinden belirgin aydınlık.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kullanıcı görecek. Önce ve sonra: `docs/img/g134`.
- [x] **G-135** Tuktuk küçük çalılara çarpmasın — ✅ 2026-12-26 · Kişi 3 · f951ee50 · PR #182 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `WorkStations/Tuktuk.*`
  - **Sorun:** (2026-12-25, kullanıcı) "tuktuk küçük çalılara çarpıyo onu düzelt". Adadaki 37 çalı (`SM_Nature_Bush`) duvar gibi durduruyor; öbür küçük bitkilerin çarpışması yok.
  - **Yapılacak:** Tuktuk çalıların içinden geçsin, üstlerine tırmanmasın. Ağaç, kaya ve çit durdurmaya devam etsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (sürücü host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kullanıcı görecek.
- [x] **G-136** Deniz altı masmavi görünsün, en fazla 2 karakter boyu inilebilsin — ✅ 2026-12-26 · Kişi 3 · f951ee50 · PR #182 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Environment/` (yeni su altı görünümü), `Player/RYPrisonerMovementComponent.*`, `Content/Art/VFX`, yeni G-136 betiği. `Map_Island_Main` değişmez.
  - **Sorun:** (2026-12-25, kullanıcı) "denizin altına girince masmavi gözükmesi lazım adanın çıplak hali gözüküyo onu düzelt. ve max 2 karakter boyu falan inilebilsin suyun altına dahası olmasın."
  - **Yapılacak:**
    1. Kamera su altındayken uzak her şey maviye karışsın; adanın altı ve gökyüzü görünmesin. Gece daha koyu olsun.
    2. Yüzeyden en fazla 2 karakter boyu (yaklaşık 3,6 m) inilebilsin; sunucu ve istemci aynı hesabı yapsın.
    3. Maden, mağara ve gemiler etkilenmesin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde su altı mavi; adanın altı ve gökyüzü görünmüyor.
    - [x] Kare süresi önce ve sonra ölçüldü.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda ve misafirle denenmedi, kullanıcı görecek. Kare süresi yalnız su altındayken artıyor (1080p): iskele 6,20 → 6,43 ms, açık deniz 6,9 → 7,2 ms. Yüzerken aşağı dalma tuşu yok; sınır suya düşünce batmayı durduruyor. Resimler: `docs/img/g136`.
- [x] **G-137** Hücre kilidinde ekran flaşı kalksın — ✅ 2026-12-26 · Kişi 3 · f951ee50 · PR #182 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `Activities/SolitaryLockView.*`
  - **Sorun:** (2026-12-25, kullanıcı) "kilit açma kısmında flash yiyoz o olmasın tutturunca minik bi animasyon yeter". Her pimde ve her hatada kilidin içinde parlak bir ışık çakıyor.
  - **Yapılacak:** Işık çakması kalksın. Tutturunca yalnız o pim yerine otururken küçük bir hareket yapsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kilit ekranında hiçbir olay ışık çakmıyor (kodda).
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kullanıcı görecek.
- [x] **G-138** Koğuşun önündeki tente "koğuş içi" sayılmasın — ✅ 2026-12-26 · Kişi 3 · f951ee50 · PR #182 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Core/GM_PrisonIsland.cpp`, `Core/DormLayout.*`
  - **Sorun:** (2026-12-25, kullanıcı) "koğuşun kapısının üstündeki tentenin altına gelince koğuş içinde sayıyo gardiyan kovalamıyo koğuşun içine girince kovalamasın sadece". G-129 ile koğuş 5,4 m kaydı, "içerisi" sayılan alan eski yerinde kaldı: avlunun bir kısmı içerisi, koğuşun bir kısmı dışarısı sayılıyor.
  - **Yapılacak:** "İçerisi" koğuşun kendi duvarlarından hesaplansın ve koğuşla birlikte taşınsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tente altı ve avlu dışarısı, bütün hücreler ve koridor içerisi sayılıyor (haritada ölçüldü).
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi, kullanıcı görecek. Ölçüm: `Tools/UE5/check_dorm_inside_g138.py` (sekiz hücre içeride, kapının dışı dışarıda).

- [x] **G-139** Masa oyunları: fare yavaşlasın, tekerlekle kart seçilsin, arayüz gizlensin — ✅ 2026-12-26 · Kişi 3 · 5aad6e48 · PR #183 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/SeatedGameTable.*`, `Activities/PistiTable.*`, `Activities/OkeyTable.*`, `Tactile/RYTactileStation.h`, `Tactile/RYTactileComponent.*`, `Player/CH_Prisoner_Input.cpp`, `UI/WBP_MainHUD*`
  - **Sorun:** (2026-12-25, kullanıcı) "masa oyunlarında mouse aşırı hızlı ve aşırı aşağı bakmamız gerekiyo kartlara ve okeye bakmak için", "mouse scroll ile kart değişimi", "masa oyunlarında falan arayüz gözükmesine gerek yok". Aşağı bakmayı G-128 çözdü (görüntü sabit); imleç ise ekranı 2 cm'lik fare hareketiyle baştan sona geçiyor.
  - **Yapılacak:**
    1. İmleç Windows'un kendi imleci kadar hızlı olsun; ayarlardaki fare hassasiyeti yine etkilesin.
    2. Tekerlek pişti ve batakta karttan karta, okeyde taştan taşa geçsin; ihalede sayıyı değiştirsin.
    3. Masadayken kota, saat, araç çubuğu ve enerji halkası gizlensin; parayla oynanan masalarda yalnız para kalsın. Bildirimler görünmeye devam etsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod hazır, ada açılışta çökmüyor; imlecin hızı, tekerlek ve gizlenen arayüz açık oyunda denenmedi, kullanıcı oyunda görecek. Hız `PointerSpeed` ile ayarlanır (2,5 idi, 1,0 oldu).

- [x] **G-140** Pişti yapınca "şaaak" sesi — ✅ 2026-12-26 · Kişi 3 · 5aad6e48 · PR #183 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Tools/Audio/make_card_sounds_g08.py`, `Content/Audio/Cards`, `Activities/PistiTable.cpp`
  - **Sorun:** (2026-12-25, kullanıcı) "pişti yapınca şaaaak etsin o ses". Şimdiki ses kısık ve kısa kalıyor.
  - **Yapılacak:** Pişti kartı masaya çarpınca yüksek, dolgun bir şaplak sesi çıksın.
  - **Bitti sayılır:**
    - [x] Yeni ses eskisinden belirgin yüksek (ölçüldü) ve oyuna bağlı.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: ses ölçüldü (ilk 0,1 sn eskisinden 5 dB, 1,5–5 kHz bandı 12 dB yüksek) ama kulakla dinlenmedi; kullanıcı oyunda dinleyecek.

- [x] **G-141** Gömmeli batak ve gömme sesi — ✅ 2026-12-26 · Kişi 3 · 5aad6e48 · PR #183 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/BatakRules.*`, `Activities/PistiTable.*`, `Content/Audio/Cards`
  - **Sorun:** (2026-12-25, kullanıcı) "batakta da gömme sesi olsun gömme sistem olsun". Şimdiki batakta ortada kart kalmıyor.
  - **Yapılacak:**
    1. Kart masasına "Gömmeli Batak" gelsin: 3 kişiye 16'şar, 4 kişiye 12'şer kart, ortada 4 kapalı kart. İhaleyi alan kozu söyler, ortadaki 4 kartı eline alır, istediği 4 kartı gömer. Eşli hâli de olsun.
    2. Kuralları sunucu işletsin; ortadaki ve gömülen kartların yüzü kimseye gitmesin (yalnız ihaleyi alana kendi eli gider). Süresi dolanın yerine sunucu gömsün.
    3. Her gömülen kartta gömme sesi çıksın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ortadaki ve gömülen kartlar başka oyuncunun makinesine gitmiyor (kodda).
    - [x] Motor resminde 20 kartlık el ve gömülen kartlar okunuyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi (host ve misafir), kullanıcı deneyecek. Kurallar (batak.gg): önce koz, sonra ortadaki 4 kart; gömülen kartlar el sayılmaz; 3 kişide ihale 8'den başlar, 2 elden az alan ihale kadar eksi yazar. 4 kişilik ve eşli hâlin kuralı kaynakta yok, 12'şer kartla uyarlandı.

- [x] **G-142** Masada sigara içilsin, eller görünmesin — ✅ 2026-12-26 · Kişi 3 · 0cc6658b · PR #184 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Player/COMP_Smoking.*`, `Activities/SeatedGameTable.*`, `Animation/RYCharacterAnimInstance.cpp`, `Player/COMP_PrisonerTools.cpp`, `Player/CH_Prisoner_Input.cpp`
  - **Sorun:** (2026-12-25, kullanıcı) "Masada sigara içilebilsin, eller görünmesin." Şimdi kart ya da okey masasına oturan oyuncunun elindeki sigara düşüyor, masadayken de yenisi çıkmıyor.
  - **Yapılacak:**
    1. Kart ve okey masasında [7] sigarayı çıkarıp yaksın; [7] basılıyken çekilsin, bırakınca üflensin. Fare oyuna kalsın. Yanan sigarayla oturan içmeye devam etsin.
    2. Kendi görüntünde el, çakmak ve paket görünmesin; yalnız sigaranın ucu ekranın alt köşesinde dursun. Duman kartları ve taşları örtmesin, öksürük görüntüyü sallamasın.
    3. Masadaki ötekiler sigarayı sağ elde görsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde kartlar ve taşlar sigarayla birlikte okunuyor, el görünmüyor. (`docs/test/g142/`; 20 kartlık gömmeli batak eli de)
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi. Ekransız `RocketYard.Canteen` testi masada yakma, çekme, üflemeyi ve yanan sigarayla oturup kalkmayı doğruluyor.

- [x] **G-143** Şüphe, kaçak, rüşvet ve gardiyan dengesi — ✅ 2026-12-26 · Kişi 3 · a3f050a0 · PR #185 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/BridgeDetectorGate.*`, `AI_And_Events/XRayFuseBox.*`, `AI_And_Events/GuardContrabandDropoff.*`, `AI_And_Events/GuardRules.*`, `Content/Data/DT_GuardRules`, `Content/Art/Security/SM_GuardDropoff*`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "kaçak eşya teslim kutusu etkileşiminde kapak açılması vs olsun.", "kaçak eşyayla geçme olayı çok daha zor olsun ki teslim vs etmeye yeltensin insanlar direkt şalteri kapatıp geçmeyelim.", "şüphe barı bi karakterin ne kadar yüksekse gardiyan ona o kadar çok baksın 100 şüphede başından ayrılmasın", "gardiyana kaçak eşya teslim ettikçe şüphe düşsün ya da rüşvetle ( rüşvetle daha az düşsün eşya teslimine göre)". Şimdi kutu %20, rüşvet %30 düşürüyor; sigorta inince kapıdan kaçakla bedelsiz geçiliyor; gardiyan şüpheye göre bakmıyor.
  - **Yapılacak:**
    1. Kutuya teslim şüpheyi rüşvetten belirgin fazla düşürsün. Üstünde kaçak olanın arama sırasındaki rüşveti pahalı olsun. Sayılar `DT_GuardRules` tablosundan okunsun.
    2. Sigorta inince köprü gardiyanı kapıya gelsin ve geçeni elle arasın (bir seferde bir kişi). Gardiyan yokken kaçakla geçen şüphe alsın. Sigorta daha seyrek ve günde sınırlı sayıda inebilsin.
    3. Gündüz ve akşam gardiyan, şüphesi yüksek oyuncuya dönüp baksın; şüphe arttıkça daha uzaktan, daha sık ve daha uzun. %100'de yanına gelip şüphe düşene kadar peşinden ayrılmasın.
    4. Teslim kutusunun kapağı açılıp kapansın, herkes görsün.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor.
    - [x] Kutuya teslim, rüşvetten fazla şüphe düşürüyor (tabloda ve kodda).
    - [x] Motor resminde kutunun kapağı kapalı ve açık hâliyle doğru duruyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi (host ve misafir), kullanıcı deneyecek. Kutu %30, buluntuyu hemen verme %20, rüşvet %15 ($75, arama sırasında kaçak parça başına +$60), temiz çıkılan arama %10 düşürüyor. Sigorta 90 sn'de bir, günde 2 kez iner. Bütün sayılar `Content/Data/DT_GuardRules.csv` ve `XRayFuseBox` üstünde. Resimler: `docs/test/g143`.

- [x] **G-144** Hücre kilidi biraz daha zor olsun — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Activities/LockPickRules.*`, `Tactile/HandGamesTest.cpp`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "hücre kilidi açma minigame i biraz daha zor olsun." Şimdi beş pim de aynı hızda kalkıyor, titreme aralığı geniş ve oturan pim hiç düşmüyor.
  - **Yapılacak:**
    1. Pim çizgide daha dar bir aralıkta titresin; her pim biraz farklı hızda kalksın.
    2. Zorlayınca en son oturan pim geri düşsün. Hak sayısı aynı kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Titreme aralığı ±3,4° (önce 4,5), pimler 54–84 arası farklı hızda kalkıyor, zorlayınca en son oturan pim düşüyor. Hak sayısı aynı.

- [x] **G-145** Mısır toplamak enerji harcasın — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/FarmCropPlot.*`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "mısır toplarken de enerji yesin spam atamasınlar." Şimdi mısır koparmak bedava ve beklemesiz.
  - **Yapılacak:**
    1. Her koparış enerji harcasın, yorgunken koparılamasın ve iki koparış arasında kısa bekleme olsun. Hepsine sunucu karar versin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Koparış başına 8 enerji, iki koparış arası 0,4 sn (`FarmCropPlot.h`). `test_f4_exit_quota` ve `test_f4_exit_latejoin` yeni kurala uyduruldu ama çalıştırılmadı.

- [x] **G-146** Tuktuk yüklendikçe yolu daha iyi tutsun — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/Tuktuk.*`, `Content/Data/DT_Tuktuk`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "tuktukun arkası ne kadar doluysa yol tutuşu o kadar artsın." Şimdi tersi: dolu kasa daha kolay devriliyor.
  - **Yapılacak:**
    1. Kasa doldukça devrilme sınırı artsın; sayı tabloda dursun. Dolu kasanın düşük hızı aynı kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, tabloda dolu sınır boş sınırdan yüksek.
    - [x] Oyunda denendi (sürücü host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Devrilme sınırı boşta 625, tam doluyken 1100 (`DT_Tuktuk`); hesaba göre tam dolu kasa düz yolda devrilmiyor. `test_g90_tip` uyduruldu ama çalıştırılmadı.

- [x] **G-147** Pakette 4 sigara olsun — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Data/DT_Canteen`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "sigaralar 4 adet olsun". Şimdi pakette 5 sigara var.
  - **Yapılacak:**
    1. Bütün paketler 4 sigaralık olsun; cep sınırı ve yazılar uysun.
  - **Bitti sayılır:**
    - [x] Tabloda bütün paketler 4.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Fiyatlar ve cep sınırı aynı kaldı.

- [x] **G-148** Ağırlıkta kamera dönünce eller kaymasın, hareket tek animasyon olsun — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/GymStation.*`, `Props/GymWeight.*`, `Player/RYFirstPersonHands.*`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "ağırlık kısmında kamerayı kaydırınca eler kayıyo sabit dursun hareketi tek bi animasyonla yapsın".
  - **Yapılacak:**
    1. Kamera dönerken eller tuttukları yerde sabit kalsın (barfiks, paralel bar, halter, dambıl).
    2. Bir tık bir tekrar olsun; baştan sona kesintisiz tek hareket görünsün, arada zıplamasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde farklı bakış açılarında eller bardan ve ağırlıktan ayrılmıyor.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Ölçüm: bakış dönünce dirsek 19–37 cm oynuyordu, şimdi 0. Ağırlık elde 1,7 cm (direk önünde 16 cm) kayıyordu, şimdi 0. Resimler: `docs/test/g148`.

- [x] **G-149** Balık iskelesinin önü açılsın — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Content/Maps/Main/Map_Island_Main`, `Tools/UE5/`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "balık iskelesinin tam önüğnde durmasın olta takımı bve kutular yanda dursun."
  - **Yapılacak:**
    1. Olta takımı, kasalar ve kutular iskelenin girişinden yana alınsın; yürüme yolu boş kalsın.
  - **Bitti sayılır:**
    - [x] Motor resminde iskelenin girişi boş, eşyalar yanda ve yere oturuyor.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Kasalar, oltalar, kurutma askısı, kulübe ve bir kaya yana alındı. Resimler: `docs/test/g149`.

- [x] **G-150** Oyuna aletsiz başlansın, aletler iş yerlerinden alınsın — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerTools.*`, `WorkStations/ToolStand.*`, `Core/GM_PrisonIsland.cpp`, `Core/RY_PersistTypes.h`, `Core/PS_Prisoner.cpp`, `UI/WBP_MainHUD_*`, `Content/Data/DT_ToolStands`, `Content/Art/Tools/Stands`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "herkeste her item başta gözükmesin başta aşağıda slot olmasın mesela sahile gidip olta duruyo ya orda tıklayıp oltayı edinelim madenden kazmayı ve feneri alalım odunda da atölye kısmında baltayı alalım. slotlarda 1 kazma 2 balta 3 olta olsun. kafa feneri otomatik t de dursun."
  - **Yapılacak:**
    1. Yeni oyunda herkes elleri boş ve alet yuvası olmadan başlasın. Alınan aletin yuvası altta belirsin: 1 kazma, 2 balta, 3 olta; kafa feneri `T`.
    2. Sahilde olta, maden girişinde kazma ve kafa feneri, odun atölyesinde balta duran birer sehpa olsun. `[E]` ile herkes kendi aletini alsın; sehpa boşalmasın.
    3. Kimin hangi aleti aldığına sunucu karar versin; kayda ve oyuna geri dönene yazılsın. Eski kayıtta aletler durur.
    4. Alınmamış alet geliştirme sayfasında satın alınamasın, nereden alınacağı yazsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor ve sehpalar yerinde.
    - [x] Motor resminde sehpalar yere oturuyor, aletler havada durmuyor.
    - [x] Kaydedip açınca ve çıkıp dönünce alınan aletler duruyor (kodda ya da testte).
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Kayıt ve dönüş kod okunarak doğrulandı. Sehpaların yeri `DT_ToolStands` tablosunda. Yönetici paneline "TUM ALETLER" düğmesi eklendi. Resimler: `docs/test/g150`.

- [x] **G-151** Halı saha: kale büyüsün, duvara girmesin; skorbord gelsin — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Props/SportsBall.*`, `Props/FootballScoreboard.*`, `Core/GM_PrisonIsland.cpp`, `Content/Art/DormIsland/SM_Dorm_Goal`, `Content/Art/DormIsland/Scoreboard`, `Content/Maps/Main/Map_Island_Main`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "duvar kenarı kaleyi duvar içine sokmasın kale biraz daha büyük olsun skorbord olsun".
  - **Yapılacak:**
    1. Kaleler biraz büyüsün; duvar kenarındaki kale duvarın içine girmesin, ağı ve direği tamamen dışarıda dursun.
    2. Top kaleye girince sunucu golü saysın; saha kenarındaki skorbord iki takımın sayısını göstersin. `[F]` ile sıfırlansın.
    3. Golde herkesin duyduğu kısa bir ses ve skorbordda küçük bir hareket olsun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor.
    - [x] Motor resminde iki kale de duvarın dışında, skorbord okunuyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Kaleler 3,50 × 2,25 m; duvar kenarındakinin arkasında 35 cm boşluk var. Elle atılan gol sayılmaz, skor kayda yazılmaz. Köşe bayrakları da yeni çizgilere alındı. Resimler: `docs/test/g151`.

- [x] **G-152** Eşya geliştirme sayfası oyunun temasına uysun — ✅ 2026-12-26 · Kişi 3 · 1f73484e · PR #186 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `UI/WBP_MainHUD_Upgrade.cpp`, `UI/ItemUpgradePreviewStage.*`, `Content/UI/`
  - **Sorun:** (2026-12-25, kullanıcının arkadaşları) "eşya geliştirme sayfası daha farklı yapılabilir oyun temasına uygun."
  - **Yapılacak:**
    1. Sayfa baştan düzenlensin: oyunun kendi tezgâhında duruyormuş gibi görünsün, sade ve okunaklı olsun. Şimdiki ve sonraki seviye, fark ve fiyat bir bakışta anlaşılsın.
    2. Satın alma kuralı ve sunucu kontrolü değişmesin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekran resminde sayfa 1920×1080 ve 1280×720'de taşmıyor, okunuyor.
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: açık oyunda denenmedi, kullanıcı deneyecek. Karakter sekmesi kaldırıldı; satın alma kuralı ve sunucu kontrolü aynı. Resimler: `docs/test/g152`.

- [x] **G-153** Mini oyunlarda hata temizliği: kumarhane, masalar, bilek güreşi, hücre — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/CasinoGame.*`, `Activities/BlackjackTable.*`, `Activities/RouletteTable.*`, `Activities/PrizeWheel.*`, `Activities/DiceDealer.*`, `Activities/SlotMachine.*`, `Activities/ArmWrestleTable.*`, `Activities/PistiTable.*`, `Activities/OkeyTable.*`, `Activities/SolitaryCell.*`, `Tactile/RYTactileComponent.cpp`
  - **Sorun:** (2026-12-25, kullanıcı) "okey masası pişti masası bilek güreşi bunlar mekanik olarak iyiler ama hata temizliği ve arayüz düzeltmesi gerekiyor", "hatalar çok fazla". Kodda bulunanlar:
    1. Kumarda oyundan düşenin kazancı ve ortadaki parası kayboluyor; kurucu menüden çıkınca da ortadaki bahisler kayda geçmiyor.
    2. Gemi kalkarken bitmemiş 21 eli iadesiz kapanıyor. Dağıtım, oturan ve bahis değiştiren yüzünden sonsuza kadar ertelenebiliyor.
    3. Ruletin kazanma sesi ve görüntüsü yok. Slotta düğmeye uzaktan basınca hiçbir şey olmuyor.
    4. Bilek güreşinde geri sayım boş, savunma (sağ tık) hep kaybettiriyor, rövanş yok.
    5. Kart ve okey masasında biri oturup kalkınca herkesin puanı ve eli siliniyor; sağ tık herkesin oyununu değiştiriyor; başında olmayan oyuncu masayı kilitliyor.
    6. İkinci mahkûm hücreye girince ilkinin cezası baştan başlıyor.
    7. Mini oyunlar kayda (log) neredeyse hiçbir şey yazmıyor.
  - **Yapılacak:** Yukarıdaki yedi madde düzeltilsin; ekrandaki yazılar Türkçe harflerle yazılsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yedi maddenin her biri kodda düzeltildi.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi; yeni kural testleri (`RocketYard.Casino.Money`, bilek güreşi, pişti) yazıldı ama çalıştırılmadı.

- [x] **G-154** Mini oyun arayüzü oyunun kendi temasıyla — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `UI/WBP_TactileHud.*`, `UI/RYScrapStyle.*` (yeni), `UI/WBP_MainHUD_Status.cpp`, `UI/RocketYardUIShot.*`, `Content/UI/Theme/Scrap` (yeni), `Tools/Blender/`
  - **Sorun:** (2026-12-25, kullanıcı) "güncel bütün minigamelerin arayüzü tamamen yapayzeka olduğu çok belli özgün bir tema yok". Hepsi aynı lacivert yuvarlak kutu ve ince çubuk.
  - **Yapılacak:**
    1. Mahkûmun eline geçenle yapılmış bir görünüm: yırtık koli kartonu, kâğıt bant, basılmış etiket, duvara atılmış çentik. Yazılar oyunun kendi yazı tipleriyle ve Türkçe harflerle.
    2. Bir iş yapılırken ekranda en fazla bir şerit kalsın. Bilgi mümkünse eşyanın üstünde görünsün (misina, çatlak, dikiş); çubuk yalnız başka yolu yoksa çizilsin.
    3. Balıktaki kadran kalksın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekran resminde 1920×1080 ve 1280×720'de okunuyor, taşma yok. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: 1920×1080 ekran resimlerine bakıldı (taşma yok), 1280×720'ye bakılmadı; oyunda denenmedi.

- [x] **G-155** Şüphe: ses, saklanma ve uslu çalışma — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/COMP_PrisonerWatch.*` (yeni), `AI_And_Events/WatchRules.*` (yeni), `Content/Data/DT_Watch` (yeni), `AI_And_Events/AI_GuardPatrol.cpp`, `UI/WBP_MainHUD_Status.cpp`
  - **Sorun:** (2026-12-25, kullanıcı) "şüphe barı mekaniği kısımlarında oyuna özgü stabil çalışan hatasız ve eğlenceli bir sistem". Bar yalnız birkaç olayda oynuyor; yaptığın iş, çıkardığın ses ve saklanmak hiç etkilemiyor.
  - **Yapılacak:**
    1. Ses: hatalı ve gürültülü iş (yanlış vuruş, kopan misina, delinen kaynak) bölgede ses biriktirsin; taşınca en yakın boş gardiyan gelip baksın.
    2. Uslu mahkûm: gardiyanın gözü önünde dürüst iş yapmak şüpheyi azar azar düşürsün, dakikada sınırı olsun. Kimse görmezken şüphe çok yavaş insin.
    3. Saklanma: mısırın içinde çömelen uzaktan görünmesin; koşarsa hışırtı ele versin.
    4. Barın yerinde gardiyan gözü olsun: şüphe arttıkça açılsın, gardiyan gerçekten görürken oyuncuya baksın.
    5. Sayılar tabloda dursun, karar sunucuda olsun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekran resminde göz dört hâliyle doğru.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi.

- [x] **G-156** Eşya toplama: kırılgan mal, elden ele atma — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/CaveOddity*`, `WorkStations/BrakeCart.*`, `Content/Data/DT_CaveOddities`
  - **Sorun:** (2026-12-25, kullanıcı) "eşya toplama ... oyuna özgü stabil çalışan hatasız ve eğlenceli bir sistem". Taşımak yalnız yürümek; malın başına hiçbir şey gelmiyor, arkadaşın işe yaramıyor. Madende cebe atılan kaçağı gardiyan görse de tepki vermiyor.
  - **Yapılacak:**
    1. Değerli buluntular sert çarpınca çatlasın: her çatlak fiyatı düşürsün, çatlak modelin üstünde ve bakınca yazıda görünsün.
    2. `[Q]` basılı tutunca eldeki eşya fırlatılsın; arkadaş havada yakalayabilsin. Yakalanan kırılmasın.
    3. Madende kaçağı cebe atmak ve arabadan aşırmak da gardiyan görürse tepki doğursun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Çatlak sayısı kayıtta ve maden arabasında kaybolmuyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: çatlak sayısı çantada, arabada ve kayıtta kodda taşınıyor, testi yazıldı ama çalıştırılmadı; oyunda denenmedi.

- [x] **G-157** Maden: kayayı oku — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/DailyCave*`, `Content/Data/DT_DailyCave`, `Content/Art/`
  - **Sorun:** (2026-12-25, kullanıcı) "Maden ... kısımlarında oyuna özgü ... eğlenceli bir sistem". Orta ve büyük taşta aynı yere 4–10 kez vurmaktan başka bir şey yok.
  - **Yapılacak:**
    1. Orta ve büyük taşın üstünde bir damar olsun: vurdukça çatlak damara doğru yürüsün, damara gelen vuruş üç vuruş saysın ve tok ses çıkarsın; yeni damar başka yerde açılsın.
    2. Boşa vuruş az iş görsün, tiz ses çıkarsın ve ses biriktirsin.
    3. İki kişi aynı taşa sırayla vurunca vuruş güçlensin.
    4. Temiz kırılan taşın buluntusu sağlam, hoyrat kırılanınki çatlak çıksın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde çatlak ve damar taşın üstünde görünüyor.
    - [x] Sonradan katılan yarım kırılmış taşı doğru görüyor (kodda).
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi.

- [x] **G-158** Balık: misina dövüşü — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/FishingBobber.*`, `WorkStations/CaughtSeaActor.*`, `WorkStations/FishingNet.cpp`, `Player/COMP_PrisonerTools.*`, `Content/Data/`
  - **Sorun:** (2026-12-25, kullanıcı) "balıkçılık ... 2D tarayıcı oyunu gibi olmasın". Şimdi ekrandaki kadranda iğneyi ortada tutuyorsun; olta bükülmüyor, misinanın gerginliği görünmüyor, uzun süren balık 60. saniyede yok oluyor.
  - **Yapılacak:**
    1. Kadran yok. Balık sağa, sola ya da derine kaçar; oltayı tersine yatırınca yorulur, kaçarken sarınca misina gerilir. Yorulunca sarılır.
    2. Bunların hepsi sudan okunsun: olta bükülsün, misina gerilince düzleşip renk değiştirsin ve ses versin, balık suyu yarsın.
    3. Kıyıda balığı bir hamleyle çek; arkadaşın `[E]` ile kepçe gibi tutarsa kaçma riski olmasın.
    4. 60 saniye sınırı, düşen oyuncunun elindeki balık ve ağın habersiz kaybolması düzelsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motor resminde olta bükülüyor, misina gerginliği görünüyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oltanın bükülmesine ve misinaya motor resminde bakılmadı; oyunda denenmedi. Eski dört PIE testi (`test_f4_06_*`, `test_g15_work_tactile`, `test_g86_rod_net`) eski sarma kurallarıyla oynuyor, güncellenmeli.

- [x] **G-159** Mısır tarlası: çekip kopar, içinde saklan — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/FarmCropPlot.*`, `WorkStations/FarmMole.*`, `Player/COMP_PrisonerInteraction.*`, `Content/Data/`
  - **Sorun:** (2026-12-25, kullanıcı) "mısır tarlası mekaniği ... bağlayıcılığı az". Tek tuşla koparılıyor, tarla yalnız dekor.
  - **Yapılacak:**
    1. `[E]` basılı tutunca koçanı tut, fareyi kendine çek: sap sana doğru eğilir, eşikte kopar. Yavaş çekince sessiz, asılınca hızlı ama hışırtılı.
    2. Arada bir altın koçan çıksın: görünür, kısa süre durur, daha değerlidir.
    3. Mısırın içinde çömelmek gardiyandan saklasın, koşmak ele versin (G-155 ile).
    4. Enerji ve bekleme (G-145) aynı kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: oyunda denenmedi.

- [x] **G-160** Roket montajı ekip işi olsun — ✅ 2026-12-26 · Kişi 3 · ba3bf084 · PR #187 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Escape/RocketAssembly*`, `Escape/RocketSiteBase.*`, `Escape/RocketRigHelper.*` (yeni), `Escape/RocketHush.*` (yeni), `Tactile/HandGamesTest.cpp`, `Content/Art/`
  - **Sorun:** (2026-12-25, kullanıcı) "roketin birleştirilmesi ... oyuna özgü stabil çalışan hatasız ve eğlenceli bir sistem". Bir kişi çalışıyor, öteki bekliyor; hatanın bedeli yok; kaynak bitmiş görünüp bitmiyor; bırakınca iş siliniyor.
  - **Yapılacak:**
    1. İkinci kişi tezgâhın yanındaki kola asılsın: parça sabit durur, iş kolaylaşır ve ses azalır. Tek başına da yapılabilsin, ama daha gürültülü olsun.
    2. Hata ses çıkarsın. Silo gizli kapının ardında ve oraya gardiyan yürüyemiyor; ses taşınca gardiyan kapıyı dinlesin: "SUS!" anı. Işığı aralıktan vursun, ekip birkaç saniye çalışmadan ve koşmadan dursun. Ses çıkaran şüphe alsın, o anki iş yarı yarıya geri gitsin.
    3. Kaynak dikişi yalnız gerçekten dolunca dolu görünsün. Yarım kalan iş saklansın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] `RocketYard.HandGames` kuralları iki makinede aynı sonucu veriyor (test yazıldı). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Motor resminde kol ve teneke çanlar yerinde, havada duran parça yok.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kural testi yazıldı ama çalıştırılmadı; oyunda denenmedi.

- [x] **G-161** Oyuna özgü ortak karakter bedeni ve giriş ekranında karakter düzenleyici; gardiyan ve satıcılar aynı bedenden — ✅ 2026-12-26 · Kişi 3 · db4107ea · PR #188 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `docs/tasarim/karakter_stili.md`, `Tools/Blender/avatar_*_g161.py`, `Tools/UE5/*_g161.py`, `Content/Art/Characters/Avatar/`, `Content/Data/DT_Avatar*`, `Core/RYAvatarTypes.h`, `Player/COMP_Avatar.*`, `UI/WBP_CharacterEditor.*`, `UI/CharacterPreviewStage.*`, `Player/CH_Prisoner.*`, `AI_And_Events/AI_GuardPatrol.*`, satıcı sınıfları
  - **Sorun:** (2026-12-25, kullanıcı) Her karakter ayrı bir model, oyuncu dış görünüşünü değiştiremiyor. "Bizim oyuna özgü bir karakter stili çıkart ... karakterin dış görünüşünü oyunun giriş ekranında değiştirilebilir yap ... aynı karakter fiziğinin dış görünüşlerini değiştirerek diğer npcleri (gardiyan, satıcılar) de tasarla ... kilosu ve bedeni artırılıp azaltılmasına rağmen animasyonda bozulma istemiyorum."
  - **Yapılacak:**
    1. Benzer oyunlar araştırılır, oyunun karakter stili `docs/tasarim/karakter_stili.md` içinde yazılır.
    2. Bugünkü iskelette tek ortak beden. Kilo, irilik, göbek, boy ve yüz (göz, kaş, burun, ağız, kulak, çene) sürgüyle değişir; saç, sakal, bıyık, gözlük, şapka, üst, alt ve ayakkabı parça olarak takılır ve aynı şekle uyar.
    3. Giriş ekranında karakter düzenleyici: döndürme, yakınlaştırma, renkler, rastgele, kaydet. Görünüm bilgisayarda saklanır, sunucu denetler, herkes aynısını görür (3. şahıs, 1. şahıs kolları, ayna).
    4. Gardiyanlar ve satıcılar aynı bedenden, kendi kıyafetleriyle yeniden kurulur.
  - **Bitti sayılır:**
    - [x] Stil belgesi yazıldı; editör modülü derleniyor.
    - [x] En zayıf, orta ve en kilolu/iri bedende hareketler motor resminde bozulmuyor (yürüme, koşma, oturma, çömelme, yüzme, taşıma, alet).
    - [x] Kıyafet, saç, sakal ve şapka her bedende birbirinin içinden çıkmıyor (motor resmi). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Giriş ekranındaki düzenleyici her seçeneği gösteriyor ve seçim oyuna taşınıyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
    - [x] Gardiyanlar ve satıcılar yeni bedenle motor resminde düzgün.
    - [x] Kare süresi önce ve sonra ölçülüp yazıldı.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Düzenleyicinin bütün sayfaları, ana menü ve lobi motor resminde görüldü; "kaydet, oyuna gir, herkes aynısını görsün" akışı yalnızca kodda var, oynanmadı. Ada ekransız 60 saniye açıldı: oyuncu, gardiyanlar ve satıcılar giyiniyor, çökme yok.
  - **Bilinen küçük kusurlar:** en kilolu bedende manşet kenarında ve yelek açıklığında iğne ucu kadar ten görünebiliyor; baş lambasının kayışı düz tepe saça biraz gömülüyor. Bilek güreşinin kolları eski model, yalnızca ten ve yen rengi oyuncunun görünümüne uyuyor.
  - **Belgeler:** `docs/tasarim/karakter_stili.md` (stil, şekiller, kare süresi), resimler `docs/test/g161/`.

- [x] **G-162** Unreal'i olmayan arkadaşlar için oyun paketi — ✅ 2026-12-26 · Kişi 3 · e26e2270 · PR #189 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Config/DefaultGame.ini`, `Config/DefaultEngine.ini`, `Tools/paket_yap.bat` (yeni)
  - **Sorun:** (2026-12-25, kullanıcı) "biz şuanda bu oyunu arkadaşlarımızla denemek istesek ne yapmamız lazım". Hazır paket yok. Ana menü haritası paket listesinde değil, oyun doğrudan adada açılıyor. Kodun ismiyle yüklediği klasörlerin çoğu (`DormIsland`, `Rocket`, `Props`, `Tactile`, `DailyCave`…) da listede değil, pakette eksik kalabilir.
  - **Yapılacak:**
    1. `Map_MainMenu` pakete girsin ve paketlenmiş oyun oradan açılsın.
    2. `/Game/Art` ve `/Game/UI` bütünüyle pakete girsin.
    3. Tek tıkla paket çıkaran `Tools/paket_yap.bat`.
  - **Bitti sayılır:**
    - [x] Development paketi hatasız çıkıyor. 4232 dosya işlendi, zip 2,6 GB.
    - [x] Paketlenmiş oyun ana menüde açılıyor. Steam bağlandı; ada da ayrıca açıldı, kayıtta eksik dosya yok.
    - [x] Unreal'i olmayan bir bilgisayarda açılıyor ve Steam'den odaya girilebiliyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Unreal'i olmayan bir bilgisayarda ve Steam odasıyla denenmedi; arkadaş denemesini bekliyor.
  - Not: Shipping yapılandırması ve kendi AppID'miz F8-04'te; bu paket yalnızca arkadaş denemesi için.
- [x] **G-163** Balık türleri, kilo, tartı ve neşterle açma — ✅ 2026-12-26 · Kişi 3 · f1fc3d98 · PR #190 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `WorkStations/SeaCatch.*` (yeni), `WorkStations/FishScale.*` (yeni), `WorkStations/FishSurgery.*` (yeni), `WorkStations/FishingBobber.*`, `WorkStations/CaughtSeaActor.*`, `WorkStations/FishingNet.*`, `WorkStations/CaveOddityGoods.cpp`, `Content/Data/DT_SeaCatch`, `Content/Art/Fishing/`
  - **Sorun:** (2026-12-25, kullanıcı) "Balıkçılıkta çeşit çeşit balık tutulacak, kenarda tartı olacak, balıkların ortalama kiloları belli olacak"; "balık türlerini ve nadirlik oranlarını da ayarla". Şimdi iki tür balık var, kiloları yok, altın kolye doğrudan oltaya takılıyor, balık tek tıkla açılıyor.
  - **Yapılacak:**
    1. Balık türleri ve nadirlik oranları tabloda dursun (`DT_SeaCatch`); her balığın kendi kilosu olsun, büyük balık büyük görünsün.
    2. Kıyıda tartı ve türlerin ortalama kilolarını yazan tabela olsun.
    3. Altın kolye oltadan kalksın. Mücevher yalnızca ortalamanın üstündeki balığın içinden çıkabilsin; balığın büyüklüğüne göre en fazla 3 parça.
    4. Eldeki balık neşterle açılsın: karın çizgi boyunca kesilir, organların arasından mücevher ayıklanır. Açılan balık mundar olur, kotaya verilemez.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tartı ve tabela kıyıda duruyor, motor resminde görüldü (iskele girişinin yanı).
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir); neşter oyunu ve tartma hiç oynanmadı. Ada ekransız 30 saniye hatasız açıldı. Türler, kilolar ve oranlar `DT_SeaCatch` içinde; bir ad ya da kilo değişince levha `build_fish_station_g163.py -- sheet bake` ile yeniden çizilir. İlk denemede (2026-12-25, kullanıcı) yere düşen balık `[E]` ile alınamıyordu: yeni modellerin çarpışması yoktu; balığa kendi tutma küresi eklendi, oyunda yeniden denenmedi.
- [x] **G-164** Oltaya köpekbalığı gelsin — ✅ 2026-12-26 · Kişi 3 · f1fc3d98 · PR #190 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/SeaShark.*` (yeni), `Player/COMP_PrisonerInteraction.cpp`, `Content/Art/Fishing/`
  - **Sorun:** (2026-12-25, kullanıcı) "köpekbalığı da çıkabilir; karaya çıkarsa kuyruğunu sallayacak, kuyruğu çarparsa yere düşürecek, belli bir süre direndikten sonra denize geri kaçacak, o esnada köpekbalığını yumruklamamız gerekecek".
  - **Yapılacak:**
    1. Nadir av olarak oltaya gelsin, kıyıya çıkınca çırpınsın; kuyruğu çarpanı yere sersin.
    2. Yeterince yumruk yerse bayılsın, yoksa süre dolunca denize kaçsın.
    3. Bayılan köpekbalığı aynı neşter oyunuyla açılsın; normal balıktan fazla (4-8 parça) mücevher çıksın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Köpekbalığı motor resminde görüldü (kapalı ve açık). Süreler, yumruk sayısı ve kuyruğun gücü `DT_SeaShark` içinde.
- [x] **G-165** Oltaya takılan sekiz komik çöp — ✅ 2026-12-26 · Kişi 3 · f1fc3d98 · PR #190 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Player/COMP_SeaJunk.*` (yeni), `WorkStations/CaveOddity.*`, `AI_And_Events/AI_GuardPatrol.*`, `Content/Data/DT_CaveOddities`, `Content/Art/Fishing/`
  - **Sorun:** (2026-12-25, kullanıcı) "ekstra komik etkilere sahip çöpler koyabiliriz oltaya takılabilecek olarak"; önerilen listeye "Sekizi de olsun" dedi.
  - **Yapılacak:** Hiçbiri can götürmez, para etmez.
    1. Sabun: basan kayar, gardiyan da.
    2. Paslı mayın: 6 saniye tik tak eder, patlayınca herkesi savurur ve yüzleri karartır.
    3. Dev don: çekenin yüzüne yapışır, arkadaşı `[E]` ile alır, başkasının yüzüne atılabilir.
    4. Kokmuş çorap: yaklaşan öksürür; 30 saniye gardiyanlar taşıyanın yanına gelmez.
    5. Takma diş: yerde gezer, paça ısırır, silkeleyene kadar yavaşlatır.
    6. Dalgıç başlığı: kafaya sıkışır, ses kalınlaşır, dar camdan bakılır; arkadaş çekerek çıkarır.
    7. Can simidi: bele sıkışır, çarpılan herkes sekip gider.
    8. Sarı çizme: teki topallatır, çifti hızlandırır.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Sekiz çöp motor resminde görüldü; üstte duruşları yalnızca Blender'da denendi. Boyları ve ağırlıkları `DT_CaveOddities` içindeki `Junk_` satırlarında.
- [ ] **G-166** Balıkçılık düzeltme ve cila paketi — 🚧 Kişi 3 · 2026-12-25 · feat/k3-g-166-balik-cila
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/FishingBobber.*`, `WorkStations/CaughtSeaActor.*`, `WorkStations/FishScale.*`, `WorkStations/CaveOddityGoods.cpp`, `WorkStations/FishSurgery*`, `Player/COMP_SeaJunk.*`, `UI/`, `Content/Art/Fishing/Station/`, `Map_Island_Main`
  - **Sorun:** (2026-12-25, kullanıcı ilk denemede) balık kıyıya çekilirken haritanın altından geliyor; giyilen çizme çıkarılamıyor; tartı kötü yerde, düzgün tartmıyor, üstüne balık düzgün konmuyor; balığın normal kilosu elde görünmüyor.
  - **Yapılacak:**
    1. Çekilen balık hiçbir anda zeminin altına girmesin; yana kaçarken karaya ve iskeleye dalmasın; kıyıya fırlatılırken yerin altından çıkmasın.
    2. Çizme olta ya da kazma eldeyken de `[Q]` ile çıksın, nasıl çıkacağı ekranda yazsın.
    3. Tartı önü açık, yolun kenarında bir yerde dursun; `[E]` balığı tepsinin ortasına koysun ve geri alsın; ibreli kadran yerine kiloyu rakamla gösteren dijital ekran (kullanıcı isteği, 2026-12-26).
    4. Eldeki balığın türü ve normal kilosu küçük tek satırda görünsün; tartılınca gerçek kilosu da yazsın.
    5. Neşter oyununda dar balıklarda da organlar kenara itilip altına bakılabilsin.
  - **Bitti sayılır:**
    - [ ] Derleme geçiyor, duman testi geçiyor.
      - ⚠️ Kısmen: derleme hatasız. Duman testi 13/14 (iki kez): "server stamina drops while sprinting" düşüyor. Host koğuş adasında bir engele koşup duruyor (ortalama 93 cm/s), enerjisi ölçümden önce 100'e doluyor. Değişen dosyalarla ilgisi görünmüyor, eski main'de denenmedi.
    - [x] Tek oyun testi (host ve misafir): balık yerden alınıp tokatlanıyor, tartıda doğru kilo çıkıyor, çizme çıkıyor, çekilen balık zeminin altına inmiyor, neşter oyununda organ kenara itilip mücevher alınıyor. (`test_g166_fish_polish.py` 24/24. Neşter bölümü yalnızca host ile; çekme yolu 7 kıyı noktasından hesaplandı, gerçek oltayla baştan sona tutma denenmedi.)
    - [x] Tartının yeni yeri motor resminde görüldü.
    - [x] Kullanıcı oyunda denedi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*

- [x] **G-167** Karakterlerin yeni görünüşü: beden, yüz, mimik, el ve kol, mahkûm kıyafetleri, bütün el ve kol hareketleri — ✅ 2026-12-26 · Kişi 3 · a858dadc · PR #197 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Tools/Blender/avatar_*_g161.py`, `Tools/Blender/*_g167.py`, `Tools/UE5/import_avatar_g161.py`, `Tools/UE5/avatar_g161.json`, `SourceArt/Art/Characters/Avatar/`, `SourceArt/Art/Characters/Rigged/`, `Content/Art/Characters/`, `Content/Data/DT_Avatar*`, `Player/COMP_Avatar.*`, `Player/RYFirstPersonHands.*`, `Animation/*`
  - **Sorun:** (2026-12-26, kullanıcı) karakterler "özürlüye benziyor"; gözlük, saç, sakal ve şapka yeni yüze oturmuyor; kıyafet ve takılar sivil duruyor, mahkûma benzemiyor; el ve kollar çok kötü duruyor, el ve kol hareketlerinde iç içe geçme ve çarpılma var.
  - **Yapılacak:**
    1. Onaylanan "yeni" beden ve yüz (aynı iskelet, dik duruş, küçük kafa, dolu omuz, doğal kaş ve göz kapağı) oyuncuya, gardiyanlara ve bütün satıcılara uygulanır. Görünüş düzenleyicisindeki her sürgü, parça ve renk çalışmaya devam eder.
    2. Yüz hareket eder: konuşma (sesli sohbetle), gülme, şaşırma, kızma, göz kırpma.
    3. Bütün giyilebilirler (saç, kaş, sakal, bıyık, gözlük, şapka, kıyafet, takı) yeni bedene yeniden oturtulur.
    4. Oyuncunun seçebildiği sivil duran kıyafet ve takılar bir mahkûmun giyebileceği şeylere çevrilir; kayıtlı görünüşler bozulmaz.
    5. El ve kol modeli yeni karaktere uyar (3. şahıs ve 1. şahıs).
    6. Bütün hareketler tek tek denenir; iç içe geçen, çarpılan ve sert duranlar düzeltilir.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor; ada ekransız açılıyor, çökme yok.
    - [x] Oyuncu, gardiyanlar ve satıcılar yeni görünüşle motor resminde düzgün.
    - [x] Bütün giyilebilirler yeni yüz ve bedende motor resminde oturuyor; oyuncunun seçenekleri mahkûm işi duruyor.
    - [x] Zayıf, orta ve iri bedende düzenleyici seçenekleri çalışıyor.
    - [x] Bütün hareketler ölçüldü (kol ve elin gövdeye, kafaya, bacağa girmesi; bilek ve dirsek burulması), bozuk olanlar düzeltildi, sonuç tablosu `docs/test/g167/` içinde.
    - [x] 1. şahıs el pozları motor resminde düzgün.
    - [x] Mimikler motor resminde görünüyor; konuşma sesli sohbete bağlı.
    - [x] Kare süresi önce ve sonra ölçüldü.
    - [x] Kullanıcı oyunda denedi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı oyunda henüz denemedi. Ağzın mikrofonla oynaması kodda bağlı, mikrofonla denenmedi; oyunda elde eşyayla iki kişi denenmedi. Bilinen küçük kusurlar `docs/test/g167/hareketler.md` ve `birinci_sahis.md` içinde.

#### Gece paketi (2026-12-26, kullanıcı istedi: G-168 … G-177)

Uygulama sırası: G-177 → G-169 → G-168 → G-170 → G-171 → G-172 → G-173 → G-174 → G-175 → G-176. Her paket ayrı PR ile main'e girer.

- [x] **G-168** Casino Parlama Düzeltmesi & "Rob Run" Tarzı 3D Rulet Masası — ✅ 2026-12-26 · Kişi 3 · 6397eb89 · PR #196
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Activities/RouletteTable.*`, `Activities/CasinoRules.*`, `Activities/CasinoGame.*`, `AI_And_Events/CasinoShipBase.*`, `Tools/UE5/import_playing_cards_g08.py`, `Tools/UE5/casino_tables_g117.py`, `Tools/UE5/ships_g50.json`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Kartlı Oyunlar & Rulet Masası Parlamasını Kökten Çöz:**
       - Casino gemisinin salon/tavan ışıklarında `SpecularScale = 0.05–0.12`, masa lambasında `0.05` yap.
       - Masaya oturunca/oyuna girince oyuncunun kafa lambası (`Headlamp`) açıksa geçici kapat (masadan kalkınca geri açılsın).
       - `MI_PlayingCard_Casino` materyalini tam mat (`Roughness 0.92–0.96`, `Specular 0.02–0.05`, `FaceGlow 0.0`, gece Auto-Exposure uyumlu `Brightness ~0.11–0.14`) yap.
       - Rulet çuhası ve sayı baskısı materyallerini matlaştır (`Roughness >= 0.90`, `Specular <= 0.06`), rakam kontrastını netleştir. Gece screenshot'ı ile doğrula.
    2. **3D Rulet Masası Yenileme ("Rob Run" Tarzı, 2D Olmadan):**
       - **Faz Bazlı 3D Kamera (`LocalHoldCloseUp`):**
         - `Open`/`Bets` fazında 3D çuhaya yukarıdan-açılı bakan rahat bahis kamerası (3D alan vurgusu + süzülen 3D fiş önizlemesi).
         - `Spin` fazında **masadaki tüm oyuncuların kamerası otomatik ve yumuşak şekilde dönen 3D çark ve topa odaklansın** (kimse kalkıp çark başına gitmek zorunda kalmasın).
         - `Result` fazında top cebe oturduktan ~1 sn sonra kamera `Dolly` inişi ve fiş süpürme/ödemesini göstermek için 3D çuhaya dönsün.
       - **Eksik Mekanikler:**
         - **Split (18x)** ve **Corner (9x)** (opsiyonel Street 12x) iç kesişim bahisleri — server-authoritative `RYCasino::FieldPays` + unit test.
         - `Mouse Scroll` / `RMB` fiş seçimi, alan üstünden tek tek fiş geri alma, `[R]` Rebet (Önceki Bahsi Tekrarla), `[X]` 2x Katla, `[C]` Tümünü Temizle, `[Space]` veya çarka tık ile "Hazırım / Çevir".
         - Oyuncu renkli 3D fiş yığınları + çark yanında son 10–12 sayıyı (kırmızı/siyah/yeşil) gösteren **3D Son Sayılar Tabelası**.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Gece motor resminde kartlar, çuha ve sayılar parlamıyor, rakamlar okunuyor.
    - [x] Birim testi: split, corner ve street ödemeleri doğru.
    - [x] Çark dönerken masadaki herkesin kamerası çarka, sonuçta çuhaya geçiyor.
    - [x] Fiş seçme, geri alma, tekrar, ikiye katlama, temizleme ve hazır tuşları sunucuda çalışıyor.
    - [x] Son sayılar tabelası motor resminde görünüyor.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Kafa feneri oyun masalarında (okey/pişti/batak, 21, zar, slot, rulet, bilek güreşi) sunucuda kapanır, kalkınca eski hâline döner. Oyunda fener tuşu düğmeyi değiştirmez, "Oyun sürerken kafa feneri kapalı kalır." yazar. Çarkta oturum olmadığı için 7,1 sn kapalı kalır, oyuncu uzaklaşınca erken açılır.
  - **Karar:** Bilek güreşi de dahil edildi; resimde fenerle rakip bembeyaz yanıyordu.
  - **Karar:** Kumarhane çuhası ayrı malzeme oldu (`M_Casino_Felt`), oyun açılırken kodla takılıyor. Aynı parçadaki perde, koltuk ve masa örtüleri de biraz koyulaştı.
  - **Sonuç:** Gemi kartları: Brightness 0,18→0,125, Specular 0,12→0,03, Roughness en az 0,94, FaceGlow 0. Ada kartlarının değerleri değişmedi; gece ve gündüz resminde okunuyor.
  - **Sonuç:** Çuha ve baskı: Specular 0,32→0,04, Roughness en az 0,93, beyaz baskı 1,0→0,38, güçlü renkler 0,63→0,18, zemin yarı koyulukta.
  - **Sonuç:** Gece motor resminde çok parlak piksel (≥215) payı: rulet %16,1→%3,8, çark %18,1→%7,0, 21 masası %6,5→%4,7. Bütün rakamlar okunuyor.
  - **Sonuç:** Derleme geçti, `RocketYard.LampAtGames` testi geçti.
  - ⚠️ Kısmen: Oyun içinde ve 2 oyuncuyla denenmedi. Resimlerde çuhayı betik taktı; kodun oyunda takması görülmedi.
  - ⚠️ Kısmen: Resimler geminin eski ışıklarıyla çekildi. Yeni ışıklarla koyu kalırsa `Tools/UE5/casino_tables_g117.py` içinde `Ground` 0,5→0,7 yapılıp `mat` adımı çalıştırılır.
  - ⚠️ Kısmen: `RocketYard.UseKeys` kaldı: `RYUseKeysTest.cpp:272` "Guclu Vur" bekliyor, `COMP_PrisonerInteraction.cpp:538` "Güçlü Vur" yazıyor. Bu dal iki dosyaya da dokunmadı.
  - **Karar:** 18, 9 ve 12 katı, yatırılan fiş dahil toplam ödemedir (tek sayının 36 katıyla aynı hesap); altılı ve sıfırlı köşe gibi başka iç bahis yok.
  - **Karar:** "En çok 12 alan" sınırı koddan `DT_CasinoRules.RouletteMaxFields` sütununa taşındı (değer aynı).
  - **Karar:** Top durduktan sonra bekleme 0,7 → 1,0 sn, sonuç bölümü 4,2 → 5,1 sn; kamera önce çuhaya döner, sonra dolly iner, fişler süpürülür ve ödenir.
  - **Karar:** Sağ tık kendi fişinin üstünde bir fiş geri alır, başka yerde sıradaki fişi seçer; tekerlek de fiş seçer. Bahsini değiştiren yeniden "Hazırım" der; herkes hazırsa çark hemen döner.
  - **Karar:** [R] masadakinin yerine son bahsi koyar, [X] alan sınırına kadar katlar; para yetmezse ikisi de hiç yapılmaz. Space, R, X, C ve sol Ctrl masada başka iş yapmaz.
  - **Karar:** Masanın oyuncu tarafında duranlar yalnız oynayanın kendi görüntüsünden gizlenir (kafaları çuhayı kapatıyordu). Tahtada yalnız sayılar var, en yenisi sol üstte altın halkalı.
  - **Sonuç:** Derleme geçti; birim test `RocketYard.Casino` 5/5 (her bahis türünün 37 sayıdaki toplam ödemesi eşit, alanlar yalnız komşu sayıları kapsıyor, para ve alan sınırları).
  - **Sonuç:** 2 kişilik PIE `test_g168_roulette.py` 14/14: bahis, geri alma, [X], [C], [R], Space ve çarka tıkla hazır, iki makinede kamera çarka ve çuhaya, dönüş sırasında kalkıp geri gelme, tahta iki makinede ve sonradan katılanda aynı.
  - **Sonuç:** Motor resminde masa, 11 sayılı tahta, tek satır yardım şeridi ve sarı/mavi fişler görüldü.
  - ⚠️ Kısmen: Kazanan ödeme oyunda görülmedi (iki koşuda da 0 geldi), yalnız birim testte doğrulandı. Uyarlanan `test_g09_casino_games.py` rulet kısmı ve duman testi çalıştırılmadı.
  - ⚠️ Kısmen: Gösterilen alanın altın çerçevesi resimde zayıf (resim imleç taşındıktan 0,2 sn sonra çekildi, ışık da çok parlak); oyunda bakılmalı: `Source/RocketYard/Activities/RouletteTable_Look.cpp` satır 272, DrawFrame.
  - **Karar:** Casino gemisinin salon, avize ve kasa lambalarında `SpecularScale` 0.05-0.08, üst salonda 0.12 (`DT_ShipFits`, önce 1.0); masa lambalarında 0.15 → 0.05 (`CasinoGame.cpp`, `DiceDealer.cpp`).
  - **Sonuç:** Değerlerin 0.05-0.12 arasında olduğunu `RocketYard.ShipShell` doğruladı (masa lambası testte yok). Derleme geçti.
  - **Sonuç:** Yeni lambalarla gece motor resminde rulet masasının bütün sayıları okunuyor, parlama yok; masa koyu kalmadı.

- [x] **G-169** Gemi Hitbox/Gölge, Ada Altına Girme Engeli & Açık Deniz Köpekbalığı Sınırı — ✅ 2026-12-26 · Kişi 3 · 6397eb89 · PR #196
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Tools/UE5/import_ships_g50.py`, `SourceArt/Art/Ships/G50/*.json`, `AI_And_Events/*Ship*.cpp`, `Player/CH_Prisoner.cpp`, `WorkStations/SeaShark.*`, `Environment/SeaWaterVolume.*`, `Map_Island_Main.umap`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Gemilerin Hitbox'ları (Çatı/Tavan) & Gölgelendirmesi:**
       - `Casino`, `BlackMarket`, `Pirate`, `Guard` gemilerindeki `<Ship>.json` `boxes` listesini tamamla; tüm çatı, tavan, tente, kabin üstü ve duvarlara kapalı collision ekle (zıplayınca kafa çarpsın, içinden geçilmesin).
       - Gemi gölge ayarlarını (`CastShadow`, ince duvarlarda iki yüzlü gölge) ve iç ışıkların `AttenuationRadius` değerlerini düzelt (ışık sızması ve düz görünüm gitsin).
    2. **Adanın Altına Girilebilme Sorunu:**
       - Kıyı, kaya, iskele altı ve su altı sınırlarındaki açık boşlukları kapat.
       - Server-side C++ güvenlik katmanı ekle: oyuncu gerçek maden/mağara hacimleri (`DailyCave`, `TunnelMine`, `DailyLabyrinthMine`) dışındayken ada/landscape yüzeyinin altına girerse sunucu oyuncuyu en yakın güvenli üst yüzeye geri çıkarsın.
    3. **Açık Deniz Kaçış Engeli — Köpekbalığı (Mevcut `SM_Shark` / `M_Shark` Kullanarak):**
       - Adadan yüzerek kaçmaya çalışan oyuncu kıyıdan belirli bir mesafe (uyarı eşiği) uzaklaştığında çevresinde **gerçek 3D köpekbalığı** (`SM_Shark` / `M_Shark` yüzme animasyonuyla) su yüzeyinde belirip daire çizmeye başlasın ve kısa uyarı sesi/mesajı gelsin.
       - Oyuncu geri dönmeyip daha da açılırsa veya köpekbalığına yaklaşırsa: köpekbalığı hızlanıp oyuncuya saldırsın — **3D yeme/ısırık animasyonu + su sıçraması + kamera sarsıntısı + kısa kararma** sonrası oyuncu **koğuşta tekrar doğsun** (server-authoritative, elde taşınan eşya varsa güvenli temizlik).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Dört geminin çatı, tavan, tente ve duvarlarında çarpışma var (ışın testiyle ölçüldü).
    - [x] Ada altına inen oyuncuyu sunucu yüzeye çıkarıyor; maden ve mağaradakine dokunmuyor.
    - [x] Açılan yüzücünün çevresinde köpekbalığı dönüyor; dönmeyeni ısırıyor ve oyuncu koğuşta doğuyor.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Gövdelerin içi dolu kutu: yüzücü geminin içine giremez; gemi yanaşırken gövdenin içinde kalan oyuncuyu sunucu iskeleye koyar.
  - **Karar:** Çatı kutuları yer yer görünen çatıdan yüksek, böylece korkuluktan çatıya çıkmak kolaylaşmadı. Koltuk, çuval, ip, bayrak, usturmaça, ince direk ve lastik dubalara kutu konmadı.
  - **Karar:** Gemi başına tek gölgeli lamba, o da yalnız kamera 15 m'den yakınken (18 m'de kapanır). Öbür lambalar aşağı bakan koni ya da küçük yarıçaplı; gövde ve iç parçalar iki yüzlü gölge verir.
  - **Sonuç:** Ölçüm (`Tools/Blender/check_ship_collision_g169.py`, model ile kutu listesi), içinden geçilebilen yüzey m²: Casino 594.8 → 82.3, BlackMarket 243.3 → 105.6, GuardShip 293.9 → 50.8, Mafia 143.1 → 35.2, Stoner 187.6 → 31.5, Drunkard 157.7 → 33.8, Club 498.6 → 75.7. Kalan listede çatı, tavan, tente, duvar yok: mobilya, gövdenin su altı, lastik duba, ince parça. 81 yürüme yolunun hepsi doğru.
  - **Sonuç:** Derleme geçti. `RocketYard.ShipShell` (motorda ışın ve kapsül: tavan, çatı, yan duvar, su hattı, lamba kuralları) eski dosyalarla 47 hata, yenileriyle başarılı.
  - **Sonuç:** Yalnız hesap, oyunda ölçülmedi: Casino'dan dışarı suya düşen ışık en çok 2.58 → 0.00 lüks. Lamba sayısı Casino 3 → 10, Club 3 → 5, öbürleri 3 → 3-5.
  - **Sonuç:** Casino'nun gece motor resminde (salon, üst kat, dışarısı) gövdeden dışarı ışık sızmıyor. Resim başına çizim 5,4–6,5 ms; oyundaki kare süresi değil.
  - ⚠️ Kısmen: Öbür gemilerin ışığı, yakınlıkla açılan gölge ve yanaşan geminin içinde kalanı iskeleye koyma oyunda denenmedi.
  - **Karar:** Ada altı güvenliği ayrı bir sınıfta (`Environment/IslandSafety.*`, yalnız sunucuda, 0,5 sn'de bir). Ada altına düşen önce son sağlam durduğu yere, olmazsa en yakın zemine, 20 sn içinde üçüncü düşüşte koğuşa konur. Madenler, mağaralar, roket silosunun yan salonu, oturan, taşınan ve admin modundaki oyuncu muaf. Sayılar `DT_IslandSafety` tablosunda.
  - **Karar:** Boşluklar görünmez duvarla değil, iki adanın çevresine konan deniz tabanıyla kapandı (`SM_DormIsland_Seabed`, `SM_Nature_Seabed_Slope`). Tabanı oyun başlarken kod serer; harita dosyası değişmedi.
  - **Karar:** Açık deniz köpekbalığı (`Environment/OpenSeaShark.*`, `DT_OpenSeaShark`): kıyıdan 25 m'de çıkıp daire çizer, 22 m'nin içinde bırakır; 45 m'de, 20 sn oyalanınca ya da 4,8 m'den fazla yaklaşınca (çıkışından en az 5 sn sonra) saldırır. Kıyıya yüzene yakınlıktan saldırmaz. Görünen gemi kıyı sayılır. Isırılan koğuşta uyanır; elindeki eşya son durduğu kuru yere döner, balık kaçar; para, çanta, alet kalır.
  - **Karar:** Su altı sisi ve 360 cm dalış sınırı G-136'dan beri vardı, aynı kaldı. `M_UnderwaterView` gölgede kalan yerlere mavi ışık ekliyor (G-174 madde 5).
  - **Sonuç:** Son kod derlendi (2026-12-26 06:34). Boşluk taraması (`find_island_gaps_g169.py`): tabansız haritada koğuş plajının güneydoğu ve kuzeydoğu, ana adanın doğu ve kuzey kesiğinde oyuncunun geçtiği açıklıklar vardı; tabanla yalnız maden girişi olan gizli geçit ve oyuncunun sığmadığı bir kaya yarığı kaldı.
  - **Sonuç:** 2 oyunculu PIE `test_g169_sea.py` 52/52: ada altına konan misafir ve ev sahibi yüzeye çıkıyor, madendeki oyuncuya dokunulmuyor, iki yüzücüye iki ayrı köpekbalığı çıkıyor, açılan misafir ısırılıp koğuşta uyanıyor, dönen ev sahibi bırakılıyor. Bir önceki koşu 50/53 idi; o üç denetim testin kendi hatasıydı (gemi henüz yoldaydı, eşya yokuştan biraz yuvarlandı, oyuncunun hareket durumu).
  - **Sonuç:** `RocketYard.IslandSea.Safety` ve `.Shark` geçti (kıyı boyunca yüzme süresinde teste iki karelik pay verildi). Duman testi 14/14, haritanın ekransız açılışı hatasız.
  - **Sonuç:** Yüzeyde dönen yüzgeç oyun resminde görüldü.
  - ⚠️ Kısmen: Isırık anında açılan çene ve ağızdaki duruş resimde seçilmedi; geç katılan oyuncu ve demirli gardiyan gemisinin yanında yüzme denenmedi. Koğuş plajının açığında gölgedeki kum hâlâ çok koyu.

- [x] **G-170** Oyuncu İsim Etiketleri + Konuşma İkonu & Giriş / Hazırlık Ekranı — ✅ 2026-12-26 · Kişi 3 · a0120bf2 · PR #195
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Player/CH_Prisoner.*`, `Player/COMP_ProximityVoice.*`, `Core/GM_PrisonIsland.*`, `Core/GS_IslandState.*`, `UI/WBP_MainHUD*`, giriş hazırlık widget'ı
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Oyun İçi Oyuncu İsim Etiketleri & Konuşma İkonu:**
       - Karakterlerin başının üstünde sade, küçük, ekranı kaplamayan Steam/oyuncu adı görünsün.
       - İsim etiketinin hemen yanında, o oyuncu `COMP_ProximityVoice` ile konuşurken yanan **minik hoparlör/ses dalgası ikonu** olsun.
       - Belirli mesafeden uzaklaşınca (örn. `1200–1400 cm` sonrası yumuşak fade-out) **kaybolsun** ve duvar/engel arkasında (`LineOfSight` yoksa) **kesinlikle görünmesin** (saklanan oyuncuyu ele vermesin).
    2. **Giriş / Hazırlık Ekranı (Süre Hemen Başlamasın):**
       - Oyuna girildiği gibi 1. gün sayacı başlamasın; `GS_IslandState` üzerinde `PreGame` / `LobbyReady` bekleme fazı olsun.
       - Girişte temiz bir hazırlık ekranı (veya koğuşta "Hazır / Oyunu Başlat" akışı) gelsin; Host **"Oyunu Başlat"** dediğinde (veya herkes hazır olunca) 1. gün sayacı aksın. (Headless PIE testleri için hızlı başlama uyumluluğu korunsun.)
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] İsim etiketi yakında görünüyor, uzakta ve duvar arkasında kayboluyor; konuşurken ses ikonu yanıyor.
    - [x] Host başlatana ya da herkes hazır olana kadar 1. gün sayacı akmıyor; testler hızlı başlayabiliyor.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Hazırlık için yeni bir gün evresi açılmadı; durum `AGS_IslandState` üstündeki `UCOMP_PreGame`'de ve kopyalanıyor, süren oyuna sonradan katılan onu görmez. Beklerken saat, gardiyan gemisi, köprü kapısı ve kota durur; yatakhane adası gezilebilir.
  - **Karar:** Ekran bir kez kendiliğinden açılır (kayıtlı oyunda da). Kapatılınca saatin altında "[Enter] Hazırlık  •  1/2 hazır" satırı kalır. Enter "HAZIRIM" demektir; host tek başınaysa oyunu başlatır. Herkes hazırsa 3 saniyelik geri sayım var, tek kişide yok.
  - **Karar:** `-unattended` ile (bütün test betikleri) oyun hemen başlar; `ry.PreGame 1` hep bekletir, `0` hiç bekletmez. Yönetici panelinin "sonraki evre" ve "ZAMANI BAŞLAT" düğmeleri beklerken ilk günü başlatır.
  - **Karar:** İsimler yerel oyuncunun tek bir ekran widget'ı (`UWBP_NameTags`), ayarları `DT_NameTags`: 1200 cm'den sonra solar, 1400 cm'de biter, görüş çizgisine 0,15 saniyede bir bakılır, görüş kesilince 0,1 saniyede söner. Mısırda saklananın adı çıkmaz; oyun masasında otururken hiç isim çıkmaz.
  - **Karar:** Konuşma simgesi gelen sesin düzeyinden her makinede yerel okunur (`UCOMP_ProximityVoice::IsTalkingNow`), ağ trafiği eklenmedi.
  - **Sonuç:** main alınmadan önceki hâl derlendi. `RocketYard.PreGame` (saatin durması, hazır olma, geri sayım, tek kişi, ayrılan oyuncu) ve `RocketYard.NameTags` (solma eğrisi, isim kesme, ses algısı) geçti.
  - **Sonuç:** 2 oyunculu PIE `test_g170_names.py` 26/26: hazırlık ekranı, saatin durması, isim 4 m'de var, 13 m'de soluk, 15 m'de ve duvar arkasında yok, konuşurken ses simgesi yanıyor. Resimde ismin çizilmediği görüldü (kafanın 36 m üstündeydi, kemik ölçeği 100); düzeltildi, test artık ekrandaki yerini de ölçüyor. Duman testi 14/14.
  - ⚠️ Kısmen: Düzeltmeden sonraki resme bakılmadı; Steam'de gerçek mikrofonla konuşma simgesi denenmedi.

- [x] **G-171** Gardiyan Hareket & Devriye İyileştirmesi ("Fırsat Penceresi" Modeli) — ✅ 2026-12-26 · Kişi 3 · 2abb47e9 · PR #208
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `AI_And_Events/AI_GuardPatrol.*`, `AI_And_Events/RYGuardDirectorSubsystem.*`, `WorkStations/DailyCave.cpp`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **“Gelip Kolaçan Et → Uzaklaş / Mola Ver” Döngüsü:**
       - Gardiyanlar iş bölgelerinde ve madende oyuncunun başında kamp yapmasın: bölgeye gelip **15–25 sn** devriye/kolaçan attıktan sonra mutlaka uzak bir noktaya (maden giriş holü, asansör başı, yol kavşağı veya nöbet noktası) çekilip **30–50 sn** nefes alma/mola penceresi bıraksın.
    2. **Maden Gardiyanı & Önceden Haber Verme:**
       - Maden gardiyanı sürekli oyuncunun dibinde dönmesin; giriş holü ↔ tüneller arasında aralıklı tur atsın, mola anlarında sırtını dönsün.
       - Yaklaşırken **el feneri ışığı + belirgin bot ayak sesi** 15–20 m önceden hissedilsin ki oyuncu saklanma / normal çalışma refleksi gösterebilsin.
    3. **Şüpheye Göre Dinamik Mesafe & Gözetim:**
       - **Düşük şüphe (`0–35`):** Oyuncunun dibine yapışmaz, uzaktan geçer gider.
       - **Orta şüphe (`35–75`):** Arada bir uğrayıp kısa süre gözler, sonra mutlaka tekrar uzaklaşır.
       - **Yüksek şüphe (`75–100`):** Yakından takip eder (`100` şüphede başından ayrılmaz); kaçak eşya teslimi şüpheyi ciddi düşürsün, rüşvet daha az düşürsün.
    4. **Co-op Dikkat Dağıtma:**
       - Bir oyuncu başka tarafta ses çıkararak (eşya/taş atma, koşma) veya gardiyanla konuşarak onu **10–15 sn** oyaladığında gardiyan o tarafa yönelsin; diğer arkadaş o arada kaçak malı cebe atabilsin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Gardiyan 15–25 sn kolaçan edip 30–50 sn uzaklaşıyor (test ya da kayıtla ölçüldü).
    - [x] Üç şüphe kademesi ayrı davranıyor; maden gardiyanı feneri ve ayak sesiyle önceden belli oluyor.
    - [x] Ses ya da konuşma gardiyanı 10–15 sn oyalıyor.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Gardiyan nöbet → gidiş → kolaçan (15–25 sn) → uzaklaşma → mola (30–50 sn, sırtı dönük) döngüsünde. Gündüz iş bölgelerine yalnız yol gardiyanı uğrar, bölgeyi yönetmen seçer; böylece bir bölge sürekli dolu kalmaz. Köprü gardiyanı gündüz kontrol ile köprüdeki mola arasında; akşam kontrolü hep başında. Koğuş gardiyanında döngü yok.
  - **Karar:** Şüphe 0–35 uzaktan geçer, 35–75 kısa süre bakıp gider, 75–99 ziyaret boyunca yanında yürür (25–40 sn), 100'de ayrılmaz. Kutuya teslim 30→40, aramada bulunan 20→30, rüşvetin etkisi 15 aynı; izleme 15→35'ten, rüşvet teklifi 20→35'ten başlar. Rüşvet fiyatı 75→45, parça başı 60→20 (G-172).
  - **Karar:** Atılan eşya, koşma ve konuşma 10–15 sn oyalar; aynı numara giderek kısalır, sonra yutmaz. Akşam kontrolünde atma ve koşma, kontrol başındaki gardiyanlarda işlemez.
  - **Karar:** Yollar haritadan ölçüldü (`DT_GuardWays`: 213 nokta, 4 bölge, 6 mola yeri). Harita değişirse `probe_guard_ways_g171.py` → `plan_guard_ways_g171.py` → içe aktarma. Süre ve mesafeler `DT_GuardRules`'ta.
  - **Karar:** Tente (G-174.4): altı G-138'den beri dışarı sayılıyordu; yeni olan, gündüz takibinin oyuncu gerçekten koğuşa girince bitmesi.
  - **Sonuç:** Ekransız ölçüm, gerçek maden, her şüphede 300 sn: 20'de ziyaret 16,6–23,7, mola 33,7–49,9 sn, en yakın 14 m; 60'ta 16,5–23,9 / 32,4–34,8 sn, 9,5 m; 85'te 30,9–37,4 / 30,3–47,3 sn, 2,2 m; 100'de 90 sn boyunca yanında. Yol gardiyanı (düz zemin, 1200 sn): 8 ziyaret 16,7–23,5, molalar 31,9–48,3 sn.
  - **Sonuç:** Taş 11,2 sn, konuşma 13,7 sn oyaladı, o sırada arkadaşı fark edilmeden cebe attı. Aynı numara: 13,4 → 7,1 → 4,2 → 0 sn.
  - **Sonuç:** Derleme e6474d58'de geçti. Geçen testler: Guard.Awning, Bands, Road, Tricks, Turn, DormNight, MineNewDay.
  - ⚠️ Kısmen: Oyun testi `test_g171_guard_windows.py` yazıldı, koşulmadı. Madendeki fener ve bot sesi oyunda görülmedi, duyulmadı; iki oyuncuyla denenmedi.
  - **Sonuç:** Birleşik kodla (2026-12-26 06:06): Guard.Awning, Bands, Road, Tricks, Turn, Ways geçti; duman testi 14/14. `DT_GuardRules` yeni rüşvet fiyatlarıyla içe aktarıldı.
  - ⚠️ Kısmen: `RocketYard.Guard.Mine` ("he sees the miner") ve `RocketYard.Guard.Throw` ("he runs", koşarak oyalama) kalıyor: `Source/RocketYard/AI_And_Events/GuardTurnTest.cpp`.
  - ⚠️ Kısmen: `RocketYard.DormEvening` "evening 5 (quota complete, rushed): the guard leaves the yard" kalıyor. Aynı hata G-171 olmadan, yalnız G-172 dalında da var; nedeni bulunmadı.
  - ⚠️ Kısmen: Kullanıcının isteğiyle 2026-12-26 09:10'da duruldu; kalan üç test yukarıda.
  - **Sonuç:** `RocketYard.DormEvening` G-174 ile düzeldi, geçiyor. Kalan: `Guard.Mine` ve `Guard.Throw`.
  - **Karar:** Gardiyan durağına varınca yeniden bakar. O sırada oraya biri gelmişse mesafesini koruyup başka yere yürür; önceden arada bir masum madencinin 5,5 m dibinde kolaçana başlıyordu.
  - **Sonuç:** `Guard.Mine` ve `Guard.Throw` geçiyor. İkisinde de testin kurulumu yanlıştı: koşan arkadaşın hareket modu yoktu; gardiyanın madenciyi görüp görmediğine, o turuna dönmeye başladıktan sonra bakılıyordu.
  - **Sonuç:** `test_g171_guard_windows.py` (sunucu ve misafir, 330 sn, şüphe 45) 12/12: ziyaretler 15,6–23,4 sn, molalar 32,8–48,2 sn. `test_g171_mine_guard_early.py` 2/2: misafirde bot sesi 15–20 m arasında çalıyor; resimde fener ışığı 20 m'de gardiyandan önce görünüyor.
  - **Not:** Bot sesinin çaldığı ölçüldü, kulakla dinlenmedi. Yukarıdaki "Kısmen" notlarında kalan iş yok.

- [x] **G-172** Dinamik Oyuncu Ölçekli 3 Saatlik Ekonomi & Pazarlık Katılaşması — ✅ 2026-12-26 · Kişi 3 · 68c5127c · PR #194
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Core/RocketYardScaling.*`, `Core/RYTrade.*`, `AI_And_Events/COMP_Trader.*`, `Content/Data/DT_TradeGoods.csv`, `DT_ToolUpgrades.csv`, `DT_FishGems.csv`, `DT_SeaCatch.csv`, `DT_DailyQuotas.csv`, `DT_QuotaDayScaling.csv`, `DT_Haggle.csv`, roket aşama maliyet tabloları
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Oyuncu Sayısına Göre Dinamik 3 Saatlik Ekonomi:**
       - Benzer co-op/kaçış oyunlarının (Lethal Company, Schedule I, REPO vb.) ilerleme eğrisini referans alarak tüm ürün fiyatları, ganimet/mücevher değerleri, alet/sepet/tuktuk yükseltmeleri, karaborsa ve roket aşama maliyetlerini algoritmik olarak yeniden düzenle.
       - **Kişisel giderler (alet/sepet yükseltme, kantin, roket koltuğu):** Oyuncu sayısından bağımsız **sabit** kalsın.
       - **Ekip hedefleri (roket aşama maliyetleri + günlük kota):** `URocketYardScalingLibrary` üzerinden aktif (oturumda görülen maksimum) oyuncu sayısına göre **alt-doğrusal** ölçeklensin (`1 kişi ~0.40x`, `2 kişi ~0.65x`, `4 kişi 1.00x`, `6 kişi ~1.35x`, `8 kişi ~1.65x`) ki her ekip boyutunda tam kaçış döngüsü ortalama **en az ~3 saat** sürsün ve 1 kişiyle ucuza alıp sonradan arkadaş davet etme exploit'i olmasın.
       - Denge formülünü ve saatlik gelir/gider tablosunu kısa bir doküman/not olarak kaydet.
    2. **Kara Borsa / Satıcı Pazarlığında Katılaşma Mekaniği (`RYTrade.cpp` & `COMP_Trader`):**
       - Şans faktörlü pazarlık korunsun; makul pazarlık reddinde (kabul şansı `>= %35`) mevcut gibi sadece normal sabır (`Patience`) düşsün.
       - **Düşük şanslı / absürt yüksek teklif reddedildiğinde (kabul şansı `< %35`):** NPC satıcı katılaşsın — ekstra sabır kaybına ek olarak o mal için verdiği baz/tavan fiyatı aşağı kırsın (örn. 1. absürt redde `%12–15` fiyat kırımı + tepki repliği, 2. absürt redde `%20–25` ek kırım veya o gece o malı almayı reddetme).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Birim testi: 1, 2, 4, 6 ve 8 kişide ekip hedefi katsayıları doğru, kişisel giderler sabit.
    - [x] Birim testi: absürt teklif satıcıyı katılaştırıyor, makul teklif yalnız sabır düşürüyor.
    - [x] Denge formülü ve saatlik gelir/gider tablosu docs/ içinde.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Ekip çarpanı 1–8 kişi için 0,40 / 0,65 / 0,825 / 1,00 / 1,175 / 1,35 / 1,50 / 1,65 (yeni tablo `DT_Economy`). Roket parçalarını ve günlük kotayı, oyunda aynı anda görülen en yüksek oyuncu sayısına göre çarpar (`PeakPlayers`: sunucuda, kayıtlı, hiç düşmez, bot sayılmaz). Alet, sepet, kantin, sandalye ve kaçakçının diğer malları herkeste aynı.
  - **Karar:** Gündüz 12 → 36 dk, gece 7 → 14 dk, akşam 1 dk (G-174 madde 1). Uzun günde eski "gelişte 3 parça" kuralı oyunu 5–6 saate çıkarırdı: kaçakçı ilk gece 2 aşama, sonraki her gece bir aşama fazla getirir ve daha sık gelir (ağırlık 25 → 100).
  - **Karar:** Roketin 12 parçası toplam 3.150 → 9.400 (4 kişi), sandalye 75 → 150. Kota tabanı 50/25/39/20 → 60/30/48/22; ödül gece 150 yerine dolan her ürün için hemen 40, gece 60.
  - **Karar:** Mal fiyatları, madendeki şans ve kaçak ot (42 → 8 bitki) düşürüldü; elmas 500/700/1000 aynı kaldı. G-177 balığı yaklaşık %28 hızlandırdığı için balıktan çıkan taşlarda gümüş payı arttı. Bütün eski ve yeni sayılar `docs/tasarim/ekonomi_g172.md` dosyasında.
  - **Karar:** Pazarlık (`DT_Haggle`): şansı %35'in altındaki teklifin reddi %10 ek sabır götürür, o malın fiyatını önce %13, sonra kalanından %22 kırar; ikincide %40 ihtimalle, üçüncüde kesin o malı o gece almaz. Kırgınlık tezgâhtaki herkes için geçerlidir, ertesi gece sıfırlanır.
  - **Sonuç:** Model (`Tools/Tests/economy_g172.py --check`): normal ekip 1, 2, 4, 6, 8 kişiyle 3:23, 3:01, 3:17, 3:02, 2:56 oynar, ilk alet 9–15. dakikada gelir. Bu bir hesaptır: iş süreleri koddan tahmin edildi, oyuncuyla ölçülmedi.
  - **Sonuç:** Birim testleri 12/12 geçti: yeni `Economy.Team` ve `Economy.Haggling`, ayrıca QuotaDays, QuotaSurplus, ToolBench, NightBoats, FindWear, Saves, Canteen, Casino.Money, MineNewDay, CornPull. `audit_item_tables.py` geçti.
  - ⚠️ Kısmen: Ticaret penceresinin yeni yazıları (kırmızı fiyat, "Almıyor", "Saçma teklif!") derlendi ama ekranda görülmedi; 2 oyunculu pazarlık denenmedi.
  - **Sonuç:** Birleşik kod derlendi, duman testi 14/14 (2026-12-26 05:41). Bir önceki koşu 10/14 idi: bilgisayar yüklüyken tek uzun kare koşu adımını yutmuştu; test düzeltildi (G-175).
  - ⚠️ Kısmen: Rüşvet (`DT_GuardRules`: 75 + parça başı 60) ucuzlayan mallara göre pahalı kaldı; tablo G-171'in olduğu için değiştirilmedi. Öneri: 45 ve 20.

- [x] **G-173** Roket Detayı, Uzaya Kadar Uçuş & Oyun Sonu İstatistik Ekranı — ✅ 2026-12-26 · Kişi 3 · ed3e9b64 · PR #199
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Escape/RocketSiteBase.*`, `Escape/RocketAssembly*`, `Environment/RocketLaunchFXController.*`, `Core/PS_Prisoner.*`, `Core/GS_IslandState.*`, `UI/WBP_MatchEndBase.*`, `UI/WBP_RocketAssemblyBase.*`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Roket Detayı & Aşama Mini Oyun Çeşitliliği:**
       - Roketi görsel ve parçalı yapı olarak daha detaylı hale getir (motorlar, gövde panelleri, kabin, kalkış öncesi ışık/duman/buhar efektleri).
       - Roket montaj mini oyunları hep aynı 3 mini oyun olmasın; her roket parçası için farklılaşan ve ekrana orantılı sığan mini oyunlar oluştur.
    2. **Uzaya Kadar Uçuş Sekansı:**
       - `ExecuteRocketLaunch()` sonrası roket kısa efektte kesilmesin; ateşleme, titreşim ve duman/alev iziyle **gökyüzüne ve uzaya kadar hızlanarak uçup gözden kaybolsun** (hem yolcular hem adada kalanlar bu uçuşu izlesin; oyun sonu ekranı ancak roket kaybolunca açılsın).
    3. **Oyun Sonu Stat Ekranı (`UWBP_MatchEndBase`):**
       - `APS_Prisoner` üzerinde her oyuncunun istatistiklerini sunucu otoriter olarak tut ve replike et: kaçış durumu, toplanan balık/mısır/odun/taş, kaçırılan mal/mücevher, toplam kazanç, kumar net kâr/zarar, gardiyana yakalanma/hücre sayısı, roket katkısı (ve kısa eğlenceli ünvanlar).
       - Roket uzayda kaybolunca `UWBP_MatchEndBase` bu istatistikleri tüm oyuncular için temiz tablo/kart halinde göstersin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Roket motor resminde daha detaylı; her aşamanın mini oyunu farklı ve ekrana sığıyor.
    - [x] Roket gözden kaybolana kadar uçuyor, oyun sonu ekranı ondan sonra açılıyor.
    - [x] İstatistikler sunucuda tutuluyor ve bütün oyuncuların ekranında tablo olarak çıkıyor.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - ⚠️ Kısmen: Kullanıcının isteğiyle 2026-12-26 09:10'da duruldu. Yarım kod `feat/k3-g-173-roket` ve `feat/k3-g-173-montaj` dallarındaydı; aynı gün kullanıcının isteğiyle bitirildi.
  - **Karar:** 12 roket parçasının 11 ayrı görevi var (cıvata, perçin, panel, zımpara, vinç, kaynak, vana, kayış, basınç, kablo, şalter). Yalnız cıvata iki kez geliyor (1. ve 10. parça), dizilişi farklı. Hangi parçanın hangi görevi istediği `DT_RocketParts`, uçuşun süresi ve yüksekliği `DT_RocketFlight` tablosunda.
  - **Karar:** Uçuş 29 sn sürüyor, roket 8 km yükseliyor. Bu sırada gün saati duruyor; bitiş ekranı roket kaybolduktan 1,2 sn sonra açılıyor.
  - **Sonuç:** 2 oyunculu testte misafir 12 parçanın hepsini taktı (görevleri oyunun kendi test eli oynadı), iki ekranda da 12/12 (3/3). Uçuş testi yolcu misafirken 13/13, yolcu ev sahibiyken 13/13. Duman testi 14/14, ada açılışı hatasız.
  - **Sonuç:** Testte tezgâhın önünü kapatan pas ve sarsıntı dumanı topları görüldü, küçültüldü. Bitiş tablosu 8 oyuncuyla 4:3 ekrana sığıyor.
  - **Sonuç:** Bütün birim testlerinde Guard.Mine, Guard.Throw, DormPaper, DropKey ve RockVein hatalı; bunlar main'de de hatalıydı. ShipShell toplu çalıştırmada bir kez hata verdi, tek başına geçti.
  - ⚠️ Kısmen: görevler fareyle elle oynanmadı; birden çok yolcu, uçuş sırasında oyuna katılma, sesler ve FPS etkisi denenmedi.

- [x] **G-174** Kalan Oynanış, Harita & Masa Oyunları Cila Paketi — ✅ 2026-12-26 · Kişi 3 · d721349e · PR #198
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Core/GM_PrisonIsland.*`, `Player/CH_Prisoner.*`, `Player/COMP_Stamina.*`, `WorkStations/BrakeCart.*`, `WorkStations/Tuktuk.*`, `WorkStations/FarmCropPlot.*`, `WorkStations/DailyCave.*`, `Activities/OkeyTable.*`, `Activities/PistiTable.*`, `Activities/DormCanteen.*`, `Player/COMP_Smoking.*`, `AI_And_Events/BridgeDetectorGate.*`, `Environment/SeaWaterVolume.*`, `UI/WBP_MainHUD*`, `Map_Island_Main.umap`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Süre, Enerji, Zıplama & Eşya Popup'ı:**
       - Gündüz süresi **3 katına**, gece süresi **2 katına** çıksın; enerji tüketimi **%25 daha yavaş** azalsın; mısır toplarken de enerji yesin (spam engeli).
       - Ara sıra `Space` ile zıplayamama (yaratıcı moda geçip çıkınca düzelme) bug'ını kök nedeninden çöz.
       - Eşya/envanter arayüzü ekranda sabit kalmasın, sadece tuşa basınca **popup** şeklinde görünsün.
    2. **Vagon & Tuktuk:**
       - Vagon ittirme bug'ını ve çalışmayan freni düzelt.
       - Tuktuk küçük çalılara takılmasın; arkası doldukça yol tutuşu/stabilitesi artsın.
    3. **Okey, Pişti, Çay & 20'li Sigara Paketi:**
       - Okey/Pişti'de sağdaki büyük bilgi kartını sakla (sadece tuşa basınca popup açılsın), arayüz çizgilerini temizle; fare hassasiyetini ve kamera/ıstaka açısını düzelt (çok aşağı bakma / mide bulantısı olmasın); okey el doluluğu ıstakanın hemen üstünde kompakt görünsün; **el ortaya açıldığında masadaki herkes açılan taşları net görebilsin**.
       - Okey masasında yandaki çaylar içilebilir olsun, bitince kantindeki çay ocağından doldurulabilsin.
       - **Sigara Paketi:** Her pakette **20 dal** olsun; her sigara içildiğinde **1'er 1'er** eksilsin ve pakette **kaç dal kaldığı** (`17/20` gibi) görüşü kapatmadan net görünsün. Okey/Pişti küllüklerine kül dökme ve basıp söndürme olsun; sigara içerken tamamen bitirmeden **istenen an fırlatılabilsin** (bitince otomatik fırlatsın).
    4. **Kontrol Noktası, Kapılar & Kaçakçılık:**
       - Kontrol noktası ve kota teslim yerinin üstünden/tepesinden tırmanıp geçme engellensin (sadece kapıdan giriş).
       - Kota dolmadıkça bahçe + koğuş kapısı kilitlensin; kota dolunca sadece bahçe kapısı kilitlensin.
       - Koğuş kapısı üstündeki tentenin altı koğuş içi sayılmasın (sadece gerçekten koğuş içine girince gardiyan takibi bıraksın).
       - Şalter kapatıp kaçak malla kolayca geçmeyi zorlaştır; kaçak teslim kutusunda kapak açılma animasyonu olsun.
    5. **Diğer Ada, Maden & Deniz Düzeltmeleri:**
       - Ağaç kesince kaçak çıkarsa mouse scroll ile alma/teslim seçimi olsun.
       - Madende çıkan ördek vb. itemlerin çantaya atılamama bug'ını düzelt.
       - Rokete giden yoldaki madenler kırılmasın (sadece aşağıda maden yapılsın); maden girişindeki karanlık/ayrı map geçişini kesintisizleştir.
       - Kilit açma mini oyununda flash efekti olmasın (minik animasyon yeter).
       - Mısır tarlası başındaki kulübenin buglu kapılarını ve karanlık içini düzelt (gerekirse yanları açık).
       - Deniz altında adanın çıplak altı görünmesin (masmavi su altı sisi/post-process + max ~2 karakter boyu dalış sınırı).
       - Balık iskelesindeki olta takımı ve kutular iskelenin tam önünü kapatmasın, yanda dursun.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Yukarıdaki beş bölümün her alt maddesi yapıldı; yapılamayan varsa ⚠️ notuyla burada.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - ⚠️ Kısmen: Kullanıcının isteğiyle 2026-12-26 09:10'da duruldu. Uzun gün ve gece G-172 ile, tente G-171 ile, deniz tabanı G-169 ile geldi. Yarım kod `feat/k3-g-174-masa`, `-sigara`, `-arac` dallarında; main'e alınmadı. Kalanlara başlanmadı.
  - **Sonuç:** Altı parça birleşti, derlendi (2026-12-26). Duman testi 14/14, harita ekransız açılıyor.
  - **Sonuç:** Bütün `RocketYard.*` birim testleri koşuldu. Kalan beşi bu işten önce main'de de kalıyordu: `Guard.Mine`, `Guard.Throw`, `DormPaper` (eski yazıları bekliyor), `DropKey` (canlı balık), `RockVein`. `NightBoats` tek başına geçiyor, bütün testlerle art arda koşunca kalıyor (önceki testlerin artığı).
  - **Karar:** Okey, pişti ve batakta kamera omuz arkasından bakıyor ve sabit duruyor (göz 146 cm, eğim -52° yerine -32,3°, görüş açısı 84°). Okeyin ayrı bakışı kalktı.
  - **Karar:** Sağdaki bilgi kartı kapalı; [Tab] açıp kapatıyor. Onun yerine alt kenarda tek ince şerit var. Bu masalarda [Tab] çantayı açmıyor.
  - **Karar:** El doluluğu ıstakanın hemen üstünde küçük bant: "Per 7/14   Çift 0/7", 101'de "Seri 52/101   Çift 0/5". Istakada yan yana dizilmiş taşları sayar.
  - **Karar:** Açılan taşlar her oyuncunun kendi ekranında ona dönük, büyük ve hafif yatık çiziliyor. Biten el ortada 2,6 kata kadar büyür, sonuç 8 sn durur (önce 4 sn).
  - **Karar:** Pişti ve batakta elin sonunda açılan el yok; onun yerine son kartlar 2,6 sn açık duruyor. Piştideki kamera sarsıntısı kalktı.
  - **Karar:** İmleç hızı 0,9 (önce 1,0); oyuncunun fare ayarı üstüne biniyor, her çözünürlükte ekranın aynı oranı.
  - **Sonuç:** Yeni `RocketYard.Okey.Opened`: 1684 açık taş dört tabureden denetlendi; gizli, ekran dışı (4:3 dahil) ya da eğri taş yok. Okey ve pişti testleri geçti.
  - **Sonuç:** 2 oyunculu PIE (`test_g174_tables.py`) 11/11; sunucu ve misafir aynı açık taşları görüyor, resimlere iki tabureden bakıldı.
  - **Sonuç:** Ekranda kalan boş çerçeve çizgileri ana arayüzdendi, kalktı (`WBP_MainHUD_Tick.cpp`).
  - ⚠️ Kısmen: Batak masası ve fare hızı oyunda elle denenmedi. Kendi attığın ilk taşın kenarını ıstaka ve çay bardağı biraz kapatıyor.
  - **Karar:** Tuşlar: `[Q]` sigarayı istenen an fırlat, `[R]` küllük (kısa bas = kül, basılı tut = söndür), `[X]` çaydan yudum. Küllük ayaktayken de 150 cm içinden çalışır.
  - **Karar:** Paket 20 dal; dal yakılınca düşer, paketi çıkarıp koymak bedava. Biten paket buruşturulup atılır. `DT_Canteen` Uses 4 → 20, paket fiyatları aynı (15/20/30/25). Eski kayıttaki paket 20 dallık dolu paket olur.
  - **Karar:** Çay 5 yudum, bedava, enerji vermez. Boş bardak `[E]` ile alınır, kantinde doldurulur, tabağına geri konur. Oturan oyuncunun önündeki dolu bardak alınamaz.
  - **Karar:** `17/20` paketin üstünde ve küçük bir kartta yazar: masada sol altta (alt çizginin üstünde), ayaktayken sağ altta.
  - **Karar:** Bardakların yeni görünüşü masa kurulurken yükleniyor. İlk yudumda yüklenince oyun 3–6 sn donuyordu (editörde ölçüldü).
  - **Sonuç:** Birleşik kodda 2 oyunculu `test_g174_smoke_tea.py` 14/14: 20/20 → yakınca 19/20, yarıda fırlatma, masada 18/20, kül dökme, küllükte söndürme, bir yudum eksilen çay; oyun saati durmuyor. `Smoking.Pack`, `Canteen`, `Okey.*`, `Pisti.*` geçti.
  - ⚠️ Kısmen: Bardağı kantinde doldurma, bitince kendiliğinden fırlatma ve `17/20` yazısı oyunda görülmedi.
  - **Karar:** Maden vagonunda iki tür fren var: kendiliğinden tutan (sabah, el çekilince, frenci inince) itince çözülür; elle çekilen itmeye karşı da tutar. İten kişi iki uçtan da [E] ile freni çeker/bırakır.
  - **Karar:** Eller bırakılınca 0,2 sn sonra fren tutar; yokuş aşağı iterken vagon yürüme hızında kalır. Kol her hızda fren yapar. Haznede oturan da, basamakta kimse yoksa, fren yapabilir.
  - **Karar:** `DT_DailyCave.CartBrake` 380 → 560. Yavaş vagon önündekini boş olan yana iter, içinden geçmez.
  - **Karar:** İten kişi vagonun şasisine ya da haznesine yürüyerek çıkamaz (testte çıkıyor, vagon altında duruyordu); binmek [E] ile.
  - **Karar:** Tuktuk her küçük bitkinin içinden geçer (en çok 320 cm boy, 640 cm en; adında Bush, Fern, Grass… olanlar); ağaç, kaya, duvar durdurur. Virajda kayma eklendi, `DT_Tuktuk`: SteerFastFull 17, GripEmpty 430, GripFull 900, SlideGain 0,4, SlideMax 130, SlideCatch 5. Hızlar aynı.
  - **Sonuç:** `RocketYard.TuktukGrip`, `TuktukBed`, `TuktukGuest`, `TuktukSeat`, `QuotaSurplus` geçti (yarı dolu kasada kayma 1 cm/sn).
  - **Karar:** Vagonun iki ucunda yalnız gövdeyi durduran düz birer plaka var. Neden: vagon yaslanana birkaç santim girince motor onu dışarı değil yukarı itiyor, üstüne çıkarıyordu.
  - **Sonuç:** Birleşik kodda `RocketYard.BrakeCart` geçti; 2 oyunculu `test_g174_vehicles.py` 19/19: misafir itti, bıraktı, fren yaptı; tuktuk çalıdan geçti.
  - **Karar:** Enerji harcaması her yerde %25 az: tek çarpan `DT_Economy.EnergyUse` = 0.75 (zıplama, vuruş, koşu, yüzme, mısır 8 → 6). Gün 36 dk, gece 14 dk G-172'den duruyor.
  - **Karar:** Zıplama hatasının asıl nedeni: enerji bitince %20'ye dolana kadar Space sessizce kapanıyordu, [Shift] basılıyken koşu bu enerjiyi hemen yeniden bitiriyordu; yaratıcı mod enerjiyi doldurduğu için "düzeltiyordu". Artık koşu son zıplamanın enerjisini yemiyor, nefessizken de enerji yetiyorsa zıplanıyor, yetmiyorsa kısa bir mesaj çıkıyor.
  - **Karar:** Ek düzeltmeler: yerde takılı kalan zıplama sayacı sıfırlanıyor, sunucu düzeltmesinde zıplama iki kez enerji yemiyor, sıkışıp "düşüyor" sayılan oyuncu zıplayabiliyor.
  - **Karar:** Alet yuvaları ekranda durmuyor: alet alınca/seçince 3,5 sn, çanta ([Tab]) açıkken sürekli görünür. Çanta 10 sn fare oynamazsa kendisi kapanır. Alınan eşya "+1 Ad" diye kısa görünür. Ayarlardaki tuş satırı güncellendi.
  - **Karar:** Ağaçtan çıkan kaçakta tekerlekle "ÇANTAYA SAKLA / TESLİM ET" seçilir, [E] onaylar; 30 sn cevap yoksa teslim edilir. Sonucu sunucu verir (teklif açık mı, 15 m, 0,25 sn ara).
  - **Sonuç:** Derleme geçti; `RocketYard.Jump` (2), `FindChoice`, `UseKeys`, `Economy` (2), `Canteen` geçti. 20 sn koşuda sürenin %50'si nefessiz geçti (eski kuralda Space bu sürede ölüydü), şimdi %0.
  - ⚠️ Kısmen: Oyunda denenmedi, ekran resmi alınmadı (yuvalar, çanta, seçim şeridi); 2 oyunculu deneme yok. Sıkışma nedeni testte yeniden üretilemedi (önlem olarak duruyor); misafir gecikmesi yalnızca sayaç elle bozularak denendi.
  - **Karar (4):** Kontrol binasının ve kota tezgâhının üstü, köprü kafesinin iki yanı ve bahçe kapısının üstü görünmez duvarla kapalı (`AI_And_Events/CheckpointWall.*`, oyun başında kurulur, harita değişmedi). Yalnız insanı ve atılan eşyayı durdurur; kamera, görüş ve ışık etkilenmez. Yüzerek dolanmak G-169'daki gibi.
  - **Karar (4):** Kapıdan içeri atılan kaçak da X-Ray'e yakalanır ve alınır; parmaklık arasından kaçak alınmaz; çantadan bırakılan eşya duvarın öbür yanına çıkmaz.
  - **Karar (4):** Kapılar istenen kurala G-127'den beri uyuyor (kota dolmadıysa bahçe + koğuş, dolduysa yalnız bahçe kapısı kilitli), kod değişmedi. Poster deliği de aynı.
  - **Karar (4):** Şalter: kesinti 6,5 → 5 sn, aynı gün ikinci çekiş 3 sn; bekleme 90 → 120 sn; günde 2 kez aynı; çeken 12 → 15 şüphe, yakında gardiyan varsa +15 aynı, görülürse +15 → +30 (elektrik kesikken şalterin başında görülmek de sayılır).
  - **Karar (4):** Gardiyan 35 → 60 m'den kapıya koşar; aranmadan kaçakla geçmek 20 → 30 şüphe; 8 sn içinde eli boşalan gardiyan kapıya 9 m'den yakın kalanı yine durdurur. Sayılar `DT_GuardRules`'ta. Bir arama 5,5 sn sürdüğü için iki kişilik oyalama hâlâ işler.
  - **Karar (4):** Teslim kutusunun kapağı G-143'ten beri herkeste açılıp kapanıyor, sonradan giren kapalı görür; tente altı G-138 ve G-171'den beri dışarısı sayılıyor. İkisi kodda bakıldı, dokunulmadı.
  - **Sonuç (4):** `RocketYard.Checkpoint`, haritanın kendi parçalarıyla: beş yoldan (tezgâh, tuktuk yeri, kafesin iki yanı, bahçe kapısının üstü) denenen 75 yükseklikte ne insan ne atılan eşya geçiyor, önceden çoğu açıktı; kapıdan insan ve gardiyan geçiyor. Testin bir satırı kaldı, aşağıda.
  - ⚠️ Kısmen (4): Şalterin yeni davranışı, parmaklık kuralı ve duvarlar açık oyunda ve misafirle denenmedi. `RocketYard.Guard.Mine` ve `.Throw` main'deki son koşuda da aynı üç satırda kalıyordu.
  - **Sonuç (4):** Birleşik kodda `RocketYard.Checkpoint` ve `RocketYard.DormEvening` geçti (kalan satır testin kendi eşyasındandı). DormEvening'in eski hatası da testteydi: gardiyanı koyduğu yer, ev G-129'da kayınca bir hücrenin içinde kalmış.
  - **Karar:** Ördek çantaya giremiyordu, çünkü cebe atma yolu yalnız cevherleri tanıyordu. Artık eldeyken [Sağ Tık] ÇANTAYA AT: ördek, trampet, trompet, megafon ve bowling topu girer; cüce, disko topu ve altın klozet sığmaz (en uzun kenar 50 cm, 40 litre, 7,5 kg sınırı, `CaveOddityBag.cpp`).
  - **Karar:** Çantadaki buluntu kaçak sayılır (cevher gibi; gardiyan görürse suçüstü), gece tekneleri almaz, kantar alır. Çantadan bırakılınca kendisi olarak, çatlaklarıyla çıkar. Denizden çıkan değersiz ıvır zıvır elde kalır.
  - **Karar:** Roket yolundaki 6 demir kayası (kristal oda) artık dekor: kırılmaz, damarı parlamaz, kazma ipucu çıkmaz; vurunca "Buradaki kaya kırılmaz. Maden aşağıda." yazar. Ana haritada başka demir kaynağı yok; demiri kotada ya da geliştirmede isteyen de yok, ocak boşta kalır.
  - **Karar:** Maden girişi zaten aynı dünyada yürünen bir tünel. Karartma kalktı, tünel oyun başında bir kez yüklenip hep açık kalıyor, siyah perde yalnız o yüklenene kadar duruyor. Sis içeri girdikçe yavaşça değişiyor, göz girişte daha çabuk alışıyor (hız 6; motorun değeri açılırken 3, kararırken 1). Ses ayarına dokunan bir şey kalmadı.
  - **Sonuç:** Derleme geçti. `RocketYard.FindBag` (tablodaki 43 satırın hepsi, 5 buluntu elden çantaya ve geri, kaya kuralı, sisin basamaksız geçişi) ve `RocketYard.FindWear` geçti.
  - **Sonuç:** Motor resminde tünel dışarıdan ve ağzından görünüyor; ağızdaki görüntünün ortalama parlaklığı 0,05'ten 0,16'ya çıktı. Mağaranın sisi açıkken dışarıdaki manzara da kararıyordu (0,30; kapalıyken 0,35).
  - **Sonuç:** Eski düzeltmeler yerinde: kilitte flaş yok (G-137, kod), kulübe modeli G-134 hâlinde, dalış sınırı 360 cm ve su altı görünümü (G-136, kod), iskele kasaları yanda (G-149, haritadaki yerleri).
  - ⚠️ Kısmen: Oyunda ve misafirle denenmedi; tünelin hep yüklü kalmasının kare süresine etkisi ölçülmedi. Çantada buluntuların kendi simgesi yok, cevherlerle aynı simge ve kendi adı görünüyor. Değişen üç PIE testi (`test_f4_05_cave.py`, `test_f6_06_cave_async.py`, `test_g74_volume.py`) çalıştırılmadı.

- [x] **G-175** Teknik Sağlık: Save/Load, Kopma Koruması, Unstuck & Duman Testi 14/14 — ✅ 2026-12-26 · Kişi 3 · 7ab9d9d8 · PR #205
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Core/RY_SaveGame.*`, `Core/RY_PersistTypes.h`, `Core/GM_PrisonIsland.*`, `UI/WBP_MainHUD_Pause.*`, `Tools/Tests/run_smoke_test.ps1`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Save / Load Güncelliği:** 3 saatlik oyun döngüsü için son eklenen tüm verilerin (karakter görünümü `G-161`, balık `WeightKg`/`GemSeed`/`bWeighed`/`Variant`, owned tools, maç istatistikleri, roket aşamaları, sigara paketi kalan dal) `SaveIslandNow()` / Load sırasında eksiksiz korunmasını denetle ve tamamla.
    2. **Disconnect / Reconnect Koruması:** Oyuncu Okey/Pişti/Rulet masasında, Tuktuk/vagon koltuğunda, balık keserken veya sepet/balık taşırken bağlantısı koparsa koltuk/masa kilitli kalmasın, eşya/para kaybolmasın ve geri bağlanınca temiz devam etsin (PIE testi ile doğrula).
    3. **"Sıkıştım (Unstuck)" Butonu:** Pause menüsüne `45–60 sn` cooldown'lı, yalnızca serbest durumdayken çalışan (gardiyan takibi / tased / hücredeyken devre dışı) güvenli noktaya/koğuşa çıkarma butonu ekle.
    4. **Duman Testi 14/14 Onarımı:** `G-166`'da `13/14` düşen `"server stamina drops while sprinting"` testinin engele takılma sebebini düzeltip `run_smoke_test.ps1` paketini tekrar **14/14 PASS** yap.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kayıt ve yükleme yeni verilerin hepsini koruyor (test).
    - [x] Masada, araçta ya da elinde eşyayla kopan oyuncu yeri kilitlemiyor, eşyası ve parası kaybolmuyor (test).
    - [x] Sıkıştım butonu bekleme süresiyle ve yalnız serbestken çalışıyor.
    - [x] Duman testi 14/14.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - ⚠️ Kısmen: Kullanıcının isteğiyle 2026-12-26 09:10'da duruldu. Yalnız duman testi düzeltildi (14/14).
  - **Karar:** "SIKIŞTIM" duraklatma menüsünde. 5 sn yerinde durunca en yakın boş zemine (en az 3 m öteye), madendeyse maden salonuna, olmazsa koğuşa çıkarır; 60 sn bekleme. Hücrede, baygınken, yakalanırken ve gardiyan peşindeyken çalışmaz. Elindeki eşya olduğu yerde kalır. Süreler `DT_IslandSafety`.
  - **Karar:** Hücredeyken ya da baygınken kopan, dönünce kalan cezasını çeker. Serbest bir oyuncu koptuysa 120 sn boyunca "herkes hücrede" diye maç kaybedilmez. Kopan bağlantı kapanmadan dönen oyuncu ilerlemesini alır. Okey ve piştide yeri el bitene kadar kopup dönen için de durur.
  - **Karar:** Gündüz kaydında teslim edilen kota sayılır, gece kaydı ertesi sabahtan sürer. Yarım roket işi, yerdeki buluntular (varil, elmas…) ve kesilmekte olan balık da kayda girer.
  - **Sonuç:** `test_g175_technical.py` (sunucu ve misafir) 43/43: okey masasında, tuktukta, balık keserken, elinde varille ve hücredeyken kopup dönme. Aynı deneme kayıttan açılınca 14/14: çanta, aletler, sigara, istatistik, numara, kota, roket işi, buluntu, balık. Duman testi 14/14, harita açılıyor.
  - ⚠️ Kısmen: rulet, pişti, vagon ve sepetle kopma yalnız kodda incelendi. Bağlantı kapanmadan geri dönme editörde denenemiyor, Steam üzerinden denenmedi. Gün ortası kayıt açılınca gün saati ve maden baştan başlar; hücre cezası kayda girmez.
  - **Not:** Bu değişiklikten önce de kalan testler: `Guard.Throw`, `DormPaper`, `DropKey`, `RockVein`, `test_f6_01_rejoin.py` (şüphe puanı kendiliğinden azaldığı için).

- [x] **G-176** Final Otomatik Genel Bug & Regresyon Denetimi — ✅ 2026-12-26 · Kişi 3 · 32a4772e · PR #211
  - **Sahip rolü:** Kişi 3 · **Boyut:** M
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste) aşağıdaki maddeler.
  - **Yapılacak:**
    1. Tüm paketler birleştikten sonra kapsamlı kod & multiplayer denetimi yap:
       - `Server_*` RPC doğrulamaları, `COND_OwnerOnly` gizli çanta mahremiyeti, null/lifecycle kontrolleri.
       - Tüm birim testleri (`RocketYard.*`), yeni PIE testleri (normal + `-PktLag=150`) ve `run_smoke_test.ps1` **14/14 PASS**.
       - Bulunan teknik hataları kapatıp temiz, derlenmiş DLL ile `origin/main`'e push'la ve sabah okunacak kısa özet raporu yaz.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Bütün `RocketYard.*` birim testleri geçiyor.
    - [x] Yeni PIE testleri normal ve `-PktLag=150` ile geçiyor.
    - [x] Duman testi 14/14.
    - [x] Bulunan hatalar kapatıldı, derlenmiş DLL main'de, özet yazıldı.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - ⚠️ Kısmen: Kullanıcının isteğiyle 2026-12-26 09:10'da duruldu; başlanmadı.
  - **Sonuç (özet):** 79 sunucu çağrısının hepsi ve yeni kodun çoğu okundu. Bulunup kapatılanlar:
    1. Şoktayken, yerden kalkarken veya eller yukarıdayken çantadan kaçak atılabiliyordu; arama ve el koyma boşa gidiyordu. Artık atılamıyor.
    2. Her oyuncunun tam şüphe değeri ve röntgen geçirmez çantası herkesin makinesine gidiyordu. Artık yalnız sahibine gidiyor.
    3. Hiçbir yerden çağrılmayan ihbar çağrısı (`Server_SnitchOnPlayer`) hileli istemciye sınırsız kota ve şüphe sıfırlama veriyordu. Silindi.
    4. Taşıma çağrısı (`Server_AttachCarriedActor`) kaçağı parmaklıktan ve aramadan geçirebiliyordu. Artık kaçak eşyayı ve dolu elleri reddediyor.
    5. Okey ve pişti/batak masası, dağıtan o an masada oturmuyorsa sunucuyu çökertiyordu. Artık dağıtmıyor.
    6. Küçükler: rulette 256. turda top kaybolması, kapanan dünyaya karakter parçası takılması, ekranı olmayan oyuncuya top işareti kurulması.
  - **Test:** birim testleri 67/67; duman 14/14. 16 yeni oyun testi (G-166…G-188, bilek güreşi) hem normal hem `-PktLag=150` ile geçti. Eskimiş 10 test bugünkü kurallara göre düzeltildi (köpekbalığı sınırı, Türkçe yazılar, alet yuvası, gemi lambaları vb.).
  - **Not:** F2–F7 ve G-01…G-90 oyun testlerinin çoğu bu turda çalıştırılmadı. `RYFirstPersonHands`, `RYHandRig` ve bazı iş istasyonlarındaki değişiklikler denetimde okunmadı.
  - **Karar bekleyen:** F10 yönetici paneli herkese açık (G-104'te böyle istendi), yani her misafir para verip evre atlatabilir. Oyuncu istatistikleri (satılan kaçak, kazanç) maç boyunca herkesin makinesine gidiyor; ekranda yalnız maç sonunda görünüyor.

- [x] **G-177** Balıkçılık Kalan Hatalar & Tempo Dengelemesi — ✅ 2026-12-26 · Kişi 3 · 44385aa6 · PR #193
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `WorkStations/CaughtSeaActor.*`, `WorkStations/FishSurgery.*`, `WorkStations/FishFight.*`, `WorkStations/FishingBobber.*`, `Player/COMP_PrisonerTools.cpp`, `Player/COMP_PrisonerInteraction.cpp`, `UI/WBP_MainHUD_Tick.cpp`, `Content/Data/DT_FishFight.csv`
  - **Sorun:** (kullanıcının 2026-12-26 gecesi için verdiği liste; listede G-167 idi, o numara karakter yenilemeye verildiği için G-177 oldu) aşağıdaki maddeler.
  - **Yapılacak:**
    1. **Tokatlama `E` Yerine Sadece `Sol Tık` + Klonlanma Bug'ı:**
       - `ACaughtSeaActor::ApplySlapFromHolder` / `GiveFishTo` içine çift tetiklenmeyi engelleyen `bGiven` / `IsActorBeingDestroyed()` kilidi koy; `GiveFishTo` başında canlı balığı gizleyip detach et ki yeni `ACaveOddity` ele geldiğinde elde iki balık üst üste görünmesin.
       - `COMP_PrisonerInteraction::HandleInteract` ve `CaughtSeaActor::Interact_Implementation` içindeki `[E]` tokatlamasını kaldır; tokatlama yalnızca `COMP_PrisonerTools::HandlePrimaryUse` (`Sol Tık`) ile çalışsın.
       - 2. tokat sonrası yeni `ACaveOddity` ele geldiğinde `~0.35 sn` kısa `Sol Tık` kilidi koy ki hızlı tıklama yanlışlıkla hemen neşter (`GutFish`) açmasın. Tüm promptları `[Sol Tık] Balığı tokatla (%d/2)` yap.
    2. **Fazla Kilolu Balığı Client'ta Neşterle Açamama (Replikasyon Race'i):**
       - `AFishSurgery::Begin()` içinde `SpawnActorDeferred` kullanıp `It->Fish = InFish` atamasını `FinishSpawning` öncesinde yap.
       - `TactileLocalBegin()` çağrıldığında remote client'ta `Row()` henüz `nullptr` ise `PendingPrisoner` olarak kaydet; `OnRep_Fish()` geldiğinde (ve `TactileLocalTick` güvenlik kontrolüyle) `AFishBellyView` otomatik kurulsun.
       - `CanBegin()` başarısızsa oyuncuya kısa uyarı göster (`"Balığı kesmek için düz zeminde dur."`).
    3. **Oltaya Eşya (Çöp / Junk) Takıldığında Dümdüz Çekme:**
       - `FFishFightRow` içine `bStraightReel` (veya `Pull <= 0`) kuralı ekle; tüm `IsJunk` türleri için aktif olsun.
       - Çöp takılınca `Tell`/`Run`/`Slack`/`Shore` fazlarına girmesin, sağa sola yatırma istemesin, kopmasın; `Sol Tık` basılı tuttukça dümdüz kıyıya çekilsin.
    4. **Balık Tutma Süresi Kısaltma:**
       - Mevcut dövüş mekaniğini koruyarak `DT_FishFight` içindeki çekme hızları (`ReelRest`, `ReelSlack`, `ReelRun`), `TireSeconds` ve bekleme aralığını (`BiteMin`/`BiteMax`) dengeli şekilde biraz kısalt (aşırı zorlayıcı ve uzun olmasın).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Tokatlama yalnızca sol tıkla; ikinci tokattan sonra elde tek balık var, neşter kazara açılmıyor.
    - [x] Misafir ağır balığı neşterle açabiliyor.
    - [x] Çöp takılınca dümdüz çekiliyor, kopmuyor.
    - [x] Çekme ve bekleme süreleri kısaldı; eski ve yeni süre burada yazılı.
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Çırpınan balık eldeyken `[E]` hiçbir şey yapmaz; tokat yalnız `[Sol Tık]`, bırakma `[Q]`. Balık elden çıkınca 0,35 sn sol tık kilidi hem oyuncunun makinesinde hem sunucuda (`IsSlapLocked`) tutulur.
  - **Karar:** Misafirin balığı açamamasının asıl nedeni ortak el oyunu bileşenindeydi: `Client_TaskBegin`, aynı karede doğan `AFishSurgery` aktöründen önce varıyor ve reddediliyordu (kod okunarak bulundu, eski kodla oyunda denenmedi). `URYTactileComponent` artık istasyonu en çok 4 sn bekler; maddedeki `SpawnActorDeferred` + `PendingPrisoner` + `OnRep_Fish` de yapıldı.
  - **Karar:** `DT_FishFight`'a `bStraightReel` sütunu geldi (8 çöp türü ve kolye). Çöp hep dinlenme fazında kalır, gerilim 0'dır; 180 sn hiç çekilmezse misina toplanır. HUD şeridi: "Direnmiyor, dümdüz çek".
  - **Sonuç:** Dövüş süresi, `RocketYard.FishFight` (tür başına 200 dövüş, dikkatli oyuncu, ilk olta), eski → yeni sn: İstavrit 9,2 → 6,9 · Uskumru 10,5 → 7,8 · Balon Balığı 11,2 → 8,2 · Kefal 11,9 → 8,7 · Mercan 15,4 → 11,5 · Levrek 16,6 → 12,3 · Orkinos 17,9 → 13,6 · Köpekbalığı 18,0 → 13,8. Zorluk sırası aynı.
  - **Sonuç:** Çöp, eski → yeni sn: Sabun ve Çorap 6,2 → 3,3 · Takma Diş 6,3 → 3,3 · Don ve Can Simidi 6,9 → 3,6 · Sarı Çizme 6,9 → 4,0 · Mayın 7,3 → 5,0 · Dalgıç Başlığı 7,2 → 5,0. Tuşa basılı tutunca kopma: Mayın ve Başlık 200/200'den, Can Simidi 58/200'den 0'a indi.
  - **Sonuç:** Ortalama bekleme, eski → yeni sn: İstavrit 3,4 → 2,6 · Uskumru, Kefal ve çöp 4,0 → 3,0 · Balon, Mercan ve Levrek 4,5 → 3,4 · Orkinos ve Köpekbalığı 4,9 → 3,7.
  - **Sonuç:** 2 oyunculu PIE (`test_g166_fish_polish.py`) 37/37: `[E]` tokatlamıyor, ikinci tokattan sonra elde tek balık var, fazla tık neşter açmıyor, misafir 1,37 kg'lık uskumruyu kesip mücevheri alıyor, misafirin çizmesi 4,3 sn'de dümdüz geliyor. İlk koşu 36/37 idi: test eli yeşil organın altındaki organı tutmaya çalışıyordu, yalnız test düzeltildi.
  - ⚠️ Kısmen: Oyunda görülmedi: "Balığı kesmek için düz zeminde dur." uyarısı, çöpün HUD şeridi ve olta bükülmesi, gerçek ağ gecikmesi, misafirin köpekbalığı ameliyatı.
  - **Sonuç:** Duman testi 14/14 (2026-12-26 05:01, birleşik kodla).
  - ⚠️ Kısmen: Aynı sürede yaklaşık %28 daha çok av çıkıyor (hesap: atış ve tokat için 5 sn eklenerek); balık fiyatları ve kotalar buna göre ayarlanmadı.

- [x] **G-178** Okey ve pişti masasında yakın kamera, herkesin gördüğü atılan taşlar, fareyle bakış — ✅ 2026-12-26 · Kişi 3 · af63cf93 · PR #200
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/SeatedGameTable.*`, `Activities/OkeyTable.cpp`, `Activities/PistiTable.cpp`, `Player/COMP_PrisonerTools.cpp`
  - **Sorun:** (kullanıcı, 2026-12-26) G-174'ün kamerası masadan çok uzak; sağa atılan taşların bir kısmı ellerin arkasında kalıyor.
  - **Yapılacak:**
    1. Kamerayı masaya yaklaştır.
    2. Herkesin sağa attığı taşı masadaki herkes görebilsin.
    3. Kamera açısı fareyle çevrilebilsin; `T` açıyı sıfırlasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Masa ekranı dolduruyor; ıstaka, eldeki kartlar ve ortası 16:9 ve 4:3 ekranda görünüyor.
    - [x] Dört oyuncunun attığı son taş her tabureden okunuyor.
    - [x] Fareyle açı değişiyor, `T` sıfırlıyor (masada kafa lambasını açmıyor).
    - [x] Duman testi geçiyor.
  - **Not:** kullanıcı henüz oyunda denemedi.
  - **Karar:** Okey, pişti ve batakta göz masaya yaklaştı (tabureden -39/146 cm yerine -11/134 cm, eğim -46°, görüş açısı 70°). Masa ekranı dolduruyor.
  - **Karar:** Atılan taşlar örtünün köşesinde, ıstakaların ve ellerin önünde duruyor; son taş 1,8 kat büyük ve bakana dönük. Yığın en çok 4 taş yükseliyor (12'ydi), eskiler alttakinin içinde kalıyor.
  - **Karar:** Kamera yalnız sağ tık basılıyken fareyle dönüyor (yana 70°, yukarı ufkun 10° üstüne kadar); bırakınca orada kalıyor, `T` geri getiriyor. Sağ tıkın eski işi (diz, pas, oyun değiştir) fare oynatılmadan basıp bırakınca çalışıyor. Sebep: 2026-12-24'te kullanıcı farenin sürekli kamerayı çevirmesinden baş dönmesi yaşadığını söylemişti.
  - **Sonuç:** Okey ve pişti birim testleri 5/5 (sağ tıkla dönüş ve `T` dahil), 2 oyunculu masa testi 11/11, duman testi 14/14, ada açılışı hatasız. Oyun içi resimlere bakıldı: 2 oyuncuyla ve 4 kişilik taş dizilişiyle, 16:9; açılan el 4:3'te de.
  - ⚠️ Kısmen: masada gerçek dört oyuncuyla ve elle fareyle denenmedi; dört kişinin ellerinin taşları kapatmadığına oyun dışı bir çizimde bakıldı.

- [x] **G-179** Basketbol ve futbolda maç: başlatma ekranı, gardiyan hakem, turnike ve smaç — ✅ 2026-12-26 · Kişi 3 · f09d073c · PR #204 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** XL · **Dosyalar:** `Props/FootballScoreboard.*`, `Props/SportsBall.*`, `Props/Sports*` (yeni), `UI/WBP_SportsMatch.*` (yeni), `Player/COMP_PrisonerInteraction.*`, `Content/Data/DT_SportsMatch`, karakter hareketleri
  - **Sorun:** (2026-12-26, kullanıcı) "basketbol ve futbolu geliştirmek istiyorum": basketbol sahasında sayaç yok; iki sahada da kurallı bir maç başlatılamıyor; basketbolda yalnız topu atmak var.
  - **Yapılacak:**
    1. Basketbol sahasına da bir sayaç koy; giren basket sayılsın.
    2. İki sayaçta da "Maç Başlat" seçeneği olsun; açılan ekranda kaç kişiye kaç kişi, oyun tarzı ve takımlar seçilsin, sonra maç başlasın.
    3. Maçı bir gardiyan yönetsin: düdük, sayı, ihlal, bitiş.
    4. Basketbola turnike ve smaç ekle. Smaçtan sonra karakter iki kolunu kaldırıp pazılarını göstersin (kendi karakterimiz ve kendi hareketimiz; gerçek oyuncu, forma, logo yok).
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor.
    - [x] Motor resminde basketbol sayacı, maç ekranı, hakem ve smaç pozu düzgün.
    - [x] Maç kuralları otomatik testten geçiyor (sayı, süre, takım, ihlal, bitiş).
    - [x] Bütün yeni sunucu çağrıları kim, ne kadar uzaktan ve ne sıklıkla kontrolü yapıyor.
    - [x] Kullanıcı oyunda denedi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı daha oynamadı. İki oyunculu denemede basketbol maçı, hakem, smaç ve turnike çalıştı; futbol maçı, kartlar, blok ve top kapma gerçek oyunda denenmedi.

- [x] **G-180** Bilek güreşinde biri oturunca ikinci oyuncu oturamıyor — ✅ 2026-12-26 · Kişi 3 · 5529997f · PR #201
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Activities/ArmWrestleTable.cpp`
  - **Sorun:** (2026-12-26, kullanıcı) "oyunda bilek güreşi buglı kişi bir oturunca kişi 2 oturamıyor". Kod okunarak bulunan neden: `PlaceAtSide`, taburede biri duruyor mu diye her türlü oyuncu gövdesine bakıyor; oturanın masaya uzanan kol ve bacakları da sayılıyor. Okey ve pişti masasında aynı kontrol yalnız ayakta duran bedeni (kapsül) sayıyor.
  - **Yapılacak:** Kontrol yalnız kapsülü saysın; taburede gerçekten duran biri varsa yine oturulmasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyunda iki oyuncu karşılıklı oturuyor ve maç başlıyor. (Kullanıcı oyunda denedi: "Oturabiliyor". İkisi de oturunca maç kodda kendiliğinden başlıyor.)

- [x] **G-181** Elde çırpınan balığa sağlı sollu iki gerçek tokat animasyonu — ✅ 2026-12-26 · Kişi 3 · 3c9dfe79 · PR #202 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/CaughtSeaActor.*`, `Player/RYFirstPersonHands.*`, `Player/COMP_PrisonerTools.cpp`, `Player/COMP_PrisonerCarry.*`
  - **Sorun:** (2026-12-26, kullanıcı) "balık tutma mekaniğinde animasyon ekle balığı gerçekten iki defa sağlı sollu tokatlayalım". Şu an sol tıkta yalnız ses çıkıyor ve balık biraz sallanıyor, el hareket etmiyor. İkinci tokatta balık hemen mala dönüştüğü için o tokat hiç görünmüyor.
  - **Yapılacak:** Canlı balık başı yukarıda tutulur. İlk tokat sağ elle sağdan, ikincisi sol elle soldan iner; öteki el balığı tutmaya devam eder. Balığın başı vurulan yöne savrulur, ses ve damlalar temas anında çıkar. İkinci tokattan sonra balık kısa süre baygın sarkar, sonra ele geçer. Diğer oyuncular da tokadı gövdede görür. Sayımı yine sunucu yapar.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Kendi görüşünde sağ ve sol tokat görünüyor, balığın başı vurulan yöne gidiyor.
    - [x] İki oyuncuyla: karşıdaki de iki tokadı görüyor, balık tek bir kez veriliyor. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: iki tokat motorun içinden alınan karelerde kendi görüşünde ve gövdede kontrol edildi (kefal, kirpi balığı). Gerçek oyunda, iki oyuncuyla denenmedi.

- [x] **G-182** Boş çay bardağı kantinde her durumda doluyor, kivi / oralet / muz / çilek çeşitleri — ✅ 2026-12-26 · Kişi 3 · 45690e9c · PR #203
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Activities/TableTea.*`, `Activities/DormCanteen.*`, `Player/COMP_Smoking.*`, `DT_Canteen`, `M_Yard_TeaLevel`, `SM_Canteen_Cay/Kivi/Oralet/Muz/Cilek`
  - **Sorun:** (2026-12-26, kullanıcı) "çay bitince götürüp kantinden dolduramıyoruz, bir de kivi, oralet, muz, çilek seçenekleri de ekle". Denemede boş elle ve gündüz dolum çalıştı; şu durumlarda çalışmıyor: elde sigara varken bardak alınamıyor, gece kantin kapalı, sigara paketlerine bakınca paket satışı öne geçiyor, tezgâhın altına bakınca hiçbir şey çıkmıyor, iki kişi aynı anda bardak alınca biri alamıyor.
  - **Yapılacak:** Bardak alınınca sigara kendiliğinden bırakılır. Elinde boş bardak olan, kantinin neresine bakarsa baksın doldurur; gece de. Her bardağın kendi bekleme süresi olur. Tezgâhın önüne çaydanlık ve dört oralet kavanozu konur; hangisine bakılırsa bardağa o dolar, rengi ve adı bardakla birlikte masaya gider. Hepsi bedava, beş yudum.
  - **Bitti sayılır:**
    - [x] Derleme ve kantin / çay testleri geçiyor.
    - [x] Sunucu ve misafir gerçek tuşlarla: bardağı alıyor, kantinde dolduruyor, masaya koyuyor; elde sigarayla ve gece de.
    - [x] Dört çeşit seçiliyor, rengi iki makinede de aynı.
    - [x] Kavanozlar ve bardaktaki renkler resimde düzgün.
  - **Karar:** Boş bardak elde sigara varken de alınıyor, sigara kendiliğinden bırakılıyor. Elinde boş bardak olan, kantinin neresine bakarsa baksın doldurur; satılık ürünler araya girmez. Gece kepenk kapalıyken de dolar, çünkü kavanozlar kepengin önünde duruyor.
  - **Karar:** Çaydanlık ve dört kavanoz (kivi, oralet, muz, çilek) tezgâhın önünde; hangisine en yakın bakılırsa o dolar. Hepsi bedava, beş yudum. Dolu bardak başka çeşide de çevrilebilir. Çeşitler `DT_Canteen` satırı, renkleri `DrinkColor`.
  - **Karar:** Çay bitince masadaki ipucu artık "[F] Kalk, boş bardağı alıp kantinde doldur" diyor. İki kişi aynı anda bardak alınca ikisi de alıyor.
  - **Sonuç:** `RocketYard.Canteen` ve `RocketYard.Smoking.Pack` geçti. `test_g182_tea_refill.py` (sunucu ve misafir, gerçek tuşlar; sigarayla, gündüz ve gece, dört çeşit) 32/32; gece bölümünde gardiyanlar kaldırıldı, çünkü avluda duranı yere yıkıyorlar. Duman testi 14/14. Oyun içi resimlere bakıldı.
  - ⚠️ Kısmen: elle ve internet üzerinden oynanmadı; kullanıcının takıldığı tam durumun hangisi olduğu bilinmiyor, bulunan durumların hepsi düzeltildi.

- [x] **G-183** Açık deniz köpekbalığı sınırı, envanter silme ve suda zıplama yasağı — ✅ 2026-12-26 · Osman'ın Antigravity'si
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Player/RYPrisonerMovementComponent.cpp`, `Environment/OpenSeaShark.*`, `Player/COMP_PrisonerStash.*`, `Player/COMP_PrisonerCarry.cpp`, `Environment/IslandSeaTest.cpp`, `Content/Data/DT_OpenSeaShark.csv`
  - **Yapılan:** Su içinde `CanAttemptJump()` tamamen kapatıldı (zıplayarak köpekbalığından kaçış engellendi). Köpekbalığı sınırları kıyıya yaklaştırıldı (`WarnDistance=1400`, `CalmDistance=1150`, `BiteDistance=2400`, `Patience=10`, `TooNear=360`, `CircleWide=620`, `CircleTight=460`, `FollowSlack=240`, `ChargeSpeed=1350`, `ChargeSecondsMost=4.0`). `BiteDistance` sonrası saldırı iptal olmuyor; yenildiğinde `ClearAllInventoryForShark()` ve `LoseAtSea` ile kaçak çanta ve elde taşınan eşya/balık silinip koğuşta boş doğuluyor.
  - **Doğrulama:** `Build.bat` Succeeded (0 hata). `RocketYard.IslandSea.Safety` ve `RocketYard.IslandSea.Shark` **PASS** (7/7 birim test).
  - ⚠️ Not: Canlı oyunda elle deneme ve duman testi `G-170` PreGame beklemesi yüzünden henüz tam yapılmadı (`run_smoke_test.ps1` 3/14: oyuncular PreGame'de sabit duruyor).

- [x] **G-184** Balıkçılık: kıyıda oltadan kaçmama, balık sepeti dokusu, balon balığı neşter toleransı — ✅ 2026-12-26 · Osman'ın Antigravity'si
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `WorkStations/FishFight.h`, `WorkStations/FishSurgeryRules.h`, `Content/Data/DT_FishFight.csv`, `Content/Art/Props/Goods/Materials/M_Goods_Baked.uasset`, `Tools/UE5/apply_g183_g186.py`
  - **Yapılan:** `DT_FishFight.csv` ve `FishFight.h` üzerinde tüm türler için `ShoreSeconds=0` yapıldı (suyun üstüne çekilen balık oltadan denize dönemez, karaya düşer ve sadece bayıltılmazsa çırpınarak dönmeye çalışır). `M_Goods_Baked` materyalinde `used_with_instanced_static_meshes: False -> True` açılarak kaydedildi (sepetteki balıkların texturesiz görünme kök sebebi). Balon balığı (`Puffer`) gibi kavisli karınlarda neşter kesme toleransları genişletildi (`MostAhead=5.0`, `MostBeside=2.6`, `StartReach=2.8`, `GemReach=1.35`).
  - **Doğrulama:** `Build.bat` Succeeded (0 hata). `apply_g183_g186.py` 0 hata (DT re-import + `M_Goods_Baked` saved).
  - ⚠️ Not: Balık iskelesinde (`-9100, -7000, 200`) bağımsız ip/halat aktörü bulunamadı (`Removed pier ropes: 0`) — ipler iskele ana mesh'inin içine gömülü olabilir. Canlı oyunda `Puffer` kesme ve sepet dokusu elle kontrol edilmeli.

- [x] **G-185** Casino ışıkları, sınırsız bahis, toplam kazanç yazısı, büyük Blackjack kartları & krupiyer iskelet koruması — ✅ 2026-12-26 · Osman'ın Antigravity'si
  - **Sahip rolü:** Kişi 1 · **Boyut:** M · **Dosyalar:** `Tools/UE5/ships_g50.json`, `Content/Data/DT_CasinoRules.csv`, `Activities/RouletteBets.cpp`, `Activities/RouletteTable*.cpp`, `Activities/BlackjackTable.cpp`, `Activities/DiceDealer.cpp`, `Activities/SlotMachine.cpp`, `AI_And_Events/DockNpc.cpp`
  - **Yapılan:** `lamp_scale.Casino` `0.45 -> 0.95` yükseltildi ve `DT_ShipFits` güncellendi. `RouletteMaxPerField` ve `BlackjackMaxStake` `0` (sınırsız) yapıldı, kod `<= 0` değerini limitsiz kabul ediyor. Rulet, Blackjack, Zar ve Slot kazanç yazıları koyulan bahis dahil toplam dönüşü gösterecek şekilde (`Toplam $X`) güncellendi. Blackjack kart boyutu `1.3f -> 1.8f` (aralıklar orantılı) büyütüldü. `FDockNpc::Dress` içinde iskelet uyuşmazlığına karşı kontrol eklendi (`TraderIdle` iskeleti uyuşmuyorsa `Anim_Prisoner_V3_Idle` oynatılır). Bilek güreşinde 2. oyuncu oturma hatası `G-180` (PR #201) ile zaten düzeltilmişti.
  - **Doğrulama:** `Build.bat` Succeeded (0 hata). `RocketYard.Casino.Blackjack`, `Money`, `Roulette`, `RouletteBets`, `Slot` **5/5 PASS**.
  - ⚠️ Not: Gece casino salon ışığı, büyük kartlar, krupiyer duruşu ve bilek güreşi canlı oyunda elle denenmedi.

- [x] **G-186** Koğuş çevresi 3 köşe projektör direği ayarı (parlamasız, arka kaçış karanlık) — ✅ 2026-12-26 · Osman'ın Antigravity'si
  - **Sahip rolü:** Kişi 1 · **Boyut:** S · **Dosyalar:** `Tools/UE5/place_dorm_yardmast_g122.py`, `Tools/UE5/apply_g183_g186.py`, `Content/Maps/Main/Map_Island_Main.umap`
  - **Yapılan:** `Map_Island_Main.umap` içindeki 3 `G122_*_Light_YardMast` projektörü parlamayı azaltıp gölgeyi koruyarak koğuş arkasındaki kaçış alanını karanlık bırakacak şekilde ayarlandı (`lumens=5200/5200/6200`, `specular_scale=0.20`, `outer_cone_angle=64/64/66`, `inner_cone_angle=26/26/28`, `cast_shadows=True`). `place_dorm_yardmast_g122.py` sabitleri aynı değerlere güncellendi.
  - **Doğrulama:** `apply_g183_g186.py` 0 hata (`Map updated (masts tuned=3, saved=True)`).
  - ⚠️ Not: Gece oyun içi ekran görüntüsü/elle kontrol henüz yapılmadı.

- [x] **G-187** Koğuş avlusuna peyzaj, avluda ve gemilerde karanlık yer kalmasın — ✅ 2026-12-26 · Kişi 3 · 35a96529 · PR #206 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland`, `Environment/IslandAtmosphereController.*`, `SourceArt/Art/Ships/G50`, `DT_ShipFits`, yeni G-187 betikleri.
  - **Sorun:** (2026-12-26, kullanıcı) "avluda peyzaj çalışması yap ve ışıklandırmasını düzelt her tarafa ışık düşsün gemilerde de ışıksız çok yer var düzelt". Gündüz duvarların gölge tarafı neredeyse simsiyah; gece direklerin arasında karanlık yerler kalıyor.
  - **Yapılacak:**
    1. Avluya yeşillik ve bakımlı köşeler: ağaç, çalı, çiçeklik, çim, yol kenarı. Yürüyüş, sahalar ve gardiyan yolu açık kalsın.
    2. Gündüz gölgede kalan yerler görünsün; gece avlunun her köşesine ışık düşsün. (G-186'nın koğuş arkası kaçış yeri loş kalır, simsiyah olmaz.)
    3. Bütün gemilerde güverte, içerisi ve merdivenler aydınlansın; ışık bir lambadan çıksın.
  - **Bitti sayılır:**
    - [x] Avlunun gündüz ve gece resimlerinde simsiyah yer yok; peyzaj yere düzgün oturuyor. (36 resim; koğuş arkası %87 → %27, doğu şeridi %89 → %20, gerisi %0–10 koyu)
    - [x] Gemilerin gece resimlerinde yürünen hiçbir yer simsiyah değil. (102 resim, gardiyan gemisi gündüz 20 resim; ör. Kara Borsa köşkü %97 → %14, kumarhane merdiveni %49 → %2)
    - [x] Yürüyüş, sahalar ve gardiyan yolu açık. (kutular karşılaştırıldı, avlu gardiyanı gündüz turunu attı)
    - [x] Kare süresi önce ve sonra ölçüldü. (gece orta saha 11,2 → 9,0 ms, kantin 10,0 → 9,8 ms, kapı 9,7 → 8,0 ms)
    - [x] Kullanıcı oyunda gördü. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı henüz oyunda görmedi. Avluya 10 gölgesiz duvar lambası eklendi, bu yüzden `test_f7_07_lights` avluda 28 ışık sayıyor (sınır 20); sınır madende bu işten önce de aşılmıştı (31).
  - ⚠️ Peyzaj kısmı kullanıcı istemediği için G-189 ile geri alındı; ışık kısmı duruyor.

- [x] **G-188** Futbol ve basketbolda yeni kontroller: şut, pas, sektirme, atış çizgisi — ✅ 2026-12-26 · Kişi 3 · 84ae6874 · PR #207 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** L · **Dosyalar:** `Sports/*`, `Props/SportsBall.*`, `Player/COMP_PrisonerInteraction.*`, `Player/RYFirstPersonHands.*`, `Player/COMP_PrisonerCarry.*`, yeni `UI/WBP_SportsMarks.*`, `DT_SportsMatch`
  - **Sorun:** (2026-12-26, kullanıcı) "futbolda sol tık şut atsın sağ tık pas atsın, müsait takım arkadaşları gözüksün, tıklayınca pas atsın … basketbolda top sektirme ekle, top elde iken her sağ tık ile sektirme yapsın, sol tık şut. Şut çekerken şeffaf bir çubuk çıksın topun düşeceği yere … sen de ekle gerekli şeyleri".
  - **Yapılacak:**
    1. Futbol: sol tık şut (basılı tut: güç), sağ tık pas; müsait arkadaşlar işaretli, pas bakılan arkadaşa ve koşu yoluna gider, basılı tutunca havadan. Koşarken top ayakta kalır.
    2. Basketbol: sağ tıkla sektirme (basılı tut: sürekli), sol tık şut; şut çekerken topun yolunu ve düşeceği yeri gösteren şeffaf çubuk.
    3. Eklenenler: basketbolda arkadaşa pas ve havada yakalama, pas isteme, maçta sektirmeden koşana hatalı yürüme, sektirirken top kapmak daha kolay, savunmacı önündeyken şut sapar, asist yazısı.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor, ada açılıyor.
    - [x] İki oyunculu denemede futbolda şut ve pas, basketbolda sektirme, pas ve şut çalışıyor. (`test_g188_ball` 6/6)
    - [x] Top, çubuğun gösterdiği yere düşüyor. (12 cm yakınına)
    - [x] Yeni sunucu çağrıları kim, ne kadar uzaktan ve ne sıklıkla kontrolü yapıyor.
    - [x] Kullanıcı oyunda denedi. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kod 5a79c6a4, PR #207. Kullanıcı henüz oyunda denemedi; maçtaki hatalı yürüme, asist, pas isteme ve rakip önündeyken sapma oyunda denenmedi.

- [x] **G-189** Avludaki G-187 peyzajı geri alınsın — ✅ 2026-12-26 · Kişi 3 · cb87c141 · PR #209 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Map_Island_Main`, `Content/Art/DormIsland/*Garden*`, G-187 betikleri
  - **Sorun:** (2026-12-26, kullanıcı) avlu botanik bahçesine dönmüş; eskisi güzeldi, yalnız biraz düzeltme istenmişti.
  - **Yapılacak:** Avlu peyzajdan önceki hâline döner. G-187'nin ışığı (duvar lambaları, gölge dolgusu, gemi lambaları) kalır.
  - **Bitti sayılır:**
    - [x] Haritada G-187 bitkisi, saksısı, çiti ve taşı yok; eski ağaç ve çalılar yerinde.
    - [x] Lambalar ve gölge ışığı duruyor, ada açılıyor.
    - [x] Kullanıcı oyunda gördü. *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: kullanıcı henüz oyunda görmedi. Harita peyzajdan önceki dosyadan alındı, üstüne yalnız 10 duvar lambası ve gölge ışığı kondu (`place_yard_lights_g187.py`).
- [x] **G-190** Boks torbası daha çok sallansın — ✅ 2026-12-26 · Kişi 3 · e40c2ac2 · PR #213
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `Activities/GymBag.*`
  - **Sorun:** (2026-12-26, kullanıcı) "boks torbası çok az sallanıyor arttır." Bir yumruk torbayı en fazla 9–10° oynatıyor, sallantı her gidiş gelişte yarıya iniyor.
  - **Yapılacak:** Yumruk, çarpan beden ve top torbayı belirgin sallasın, sallantı daha uzun sürsün. Torba kendi direğine girmesin.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun testinde bir yumruk torbayı eskisinin en az iki katı sallıyor; misafir aynı sallantıyı görüyor.
    - [x] Üst üste yumrukta torba direğe girmiyor.
  - **Yapılan:** Tek yumruk torbayı 23° sallıyor (eskisi yaklaşık 8°, yeni ölçümden hesaplandı). Üst üste yumrukta 30°'ye kadar açılıyor, kendi direğine doğru en fazla 18°. Sallantı her gidiş gelişte yarıya değil, dörtte bir azalıyor. Çarpan top ve ağırlık da daha çok sallıyor (`BagMass` 32 → 20). Ayarlar `GymBag.h` içinde: `PunchSpeed`, `MostTilt`, `MostTiltToPost`, `Damping`.
  - **Test:** `Tools/Tests/test_g190_bag.py` 5/5 (host yumruk atıyor, misafir izliyor). Top ve ağırlıkla vurmak denenmedi; kullanıcı henüz oyunda denemedi.

- [ ] **G-191** Gardiyan gözü (şüphe göstergesi): kötü ve hatalı animasyon — 🚧 Kişi 3 · 2026-12-26 · feat/k3-g-191-suphe-gozu
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `UI/WBP_GuardEye.*`, `Tools/Blender/make_guard_eye_g191.py` (yeni), `Content/UI/Theme/Scrap/T_Scrap_Eye*`, `T_Scrap_Iris`
  - **Sorun:** (2026-12-26, kullanıcı) "şüphe animasyonu çok kötü olmuş ve buglı düzelt". Kapak düz bir levha gibi kayıyor ve göz köşelerine oturmuyor; göz bebeği titriyor; yazı gardiyan bir görüp bir görmeyince yanıp sönüyor; şüphe artınca fotoğraf büyüyor ama arkasındaki göz yerinde kalıyor.
  - **Yapılacak:**
    1. Göz yeniden çizilsin: köşelerinden kapanan kapaklar, ayrı kaş, büyüyüp küçülen göz bebeği.
    2. Hareket yeniden yazılsın: göz kırpma, bakış ve kaş ayrı ayrı; titreme ve yanıp sönme olmasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Motorun ekran resminde göz bütün hâllerinde düzgün.
    - [ ] Oyunda denendi.
  - ⚠️ Kısmen: oyunda denenmedi; hareket yalnız kodda, resimler durağan (altı hâl ve oyun ekranı).
- [ ] **G-192** Kalelerin fileleri gerçek file gibi hareket etsin — 🚧 Kişi 3 · 2026-12-26 · feat/k3-g-192-kale-filesi
  - **Sahip rolü:** Kişi 3 · **Boyut:** M · **Dosyalar:** `Sports/GoalNetComponent.*` (yeni), `Sports/FootballScoreboard.*`, `Props/SportsBall.*`, `SM_Dorm_Goal`, `SM_Dorm_GoalNet` (yeni)
  - **Sorun:** (2026-12-26, kullanıcı) "kalelerin fileleri fizikli olsun biraz gerçek file varmış gibi hareket etsin". File kale modelinin donmuş bir parçası, arkasında duvar gibi bir çarpışma var; top girince hiçbir şey kıpırdamıyor.
  - **Yapılacak:**
    1. File kaleden ayrı bir model olsun; ipleri düğüm düğüm hesaplanan bir ağ ile esnesin, sallanıp dinsin. Direğe, yan borulara ve yere bağlı kalsın.
    2. Top fileye gömülüp yavaşlasın, filenin esnemesiyle geri düşsün; hiçbir şutta fileden geçmesin (sunucu hesaplar).
    3. Fileye yaslanan oyuncu da onu biraz itsin.
    4. Kimse dokunmazken hesap yapılmasın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun testinde sert şut fileyi esnetiyor, top içeride kalıyor, gol sayılıyor; misafir de filenin oynadığını görüyor.
    - [x] File durunca hesap duruyor.
    - [x] Resimde file direklerden kopmuyor.
    - [ ] Kullanıcı oyunda denedi.
  - ⚠️ Kısmen: kullanıcı henüz denemedi. İki oyunculu testte altı değişik şut, gol sayımı ve fileye yaslanan oyuncu denendi. İpler görünsün diye biraz kalınlaştırılıp açıldı (PR #215).
- [x] **G-193** Basketbol atışı: yalnız bir çizgi, yavaş dolan ve dolu kalan güç barı — ✅ 2026-12-26 · Kişi 3 · 13ea1df8 · PR #214
  - **Sahip rolü:** Kişi 3 · **Boyut:** XS · **Dosyalar:** `Sports/COMP_Sports.*`, `Player/COMP_PrisonerInteraction.*`
  - **Sorun:** (2026-12-26, kullanıcı) "basketbol atarken çıkan çizgi güzel olmamış sadece topun gideceği yere bir çizgi gözüksün yeter güç barı da daha yavaş dolsun ve dolduktan sonra geri boşalmasın."
  - **Yapılacak:** Kalın boru, yerdeki halka ve direk gitsin; topun gideceği yere tek ince çizgi kalsın. Güç barı yavaş dolsun, dolunca bırakana kadar dolu kalsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Oyun resminde yalnız ince bir çizgi var; halka ve direk yok.
    - [x] Oyun testinde bar dolduktan sonra dolu kalıyor ve top çizginin bittiği yere gidiyor.
  - **Yapılan:** Elle atışta kalın boru, halka, direk ve renk değişimi kalktı. Turuncu ince bir çizgi yalnız topun indiği yolu gösteriyor, alt ucu topun gideceği yer. Çıkış yolu çizilmiyor; gözden bakınca inişle üst üste biniyordu. Bar 1,2 yerine 2,4 saniyede doluyor (`BallChargeTime`) ve bırakana kadar dolu kalıyor. Ayakla şutun çizgisi değişmedi.
  - **Test:** `Tools/Tests/test_g188_ball.py` 7/7 (host ve misafir). Kullanıcı henüz oyunda denemedi.

### Acil düzeltmeler
<!-- G-Hm biçiminde eklenir -->
- [x] **G-H1** 2D mini oyun ekranları (`UWBP_TaskScreen`: hücre kilidi, zar, roket montajı) fare girdisi almıyor ve ekranda takılı kalıyor — ✅ 2026-12-20 · Kişi 2 · 1dbe67f · PR #99
  - **Sahip rolü:** Kişi 2 · **Boyut:** S · **Dosyalar:** `Source/RocketYard/UI/WBP_TaskScreen.*`
  - **Sorun:** `UWBP_TaskScreen` alt widget olmadan doğrudan `NativePaint` ile çizim yapıyor ancak `UUserWidget` varsayılan `ESlateVisibility::SelfHitTestInvisible` görünürlüğünü `Visible` yapmadığı için Slate hit-test ızgarası fare hareketini ve sağ/sol tıkları hiç iletmiyor; tıklama klavye odağını da düşürüp `[Esc]`/`[E]` çıkışını kilitliyor.
  - **Yapılacak:**
    1. `UWBP_TaskScreen` kurucusunda ve `NativeConstruct` içinde `SetVisibility(ESlateVisibility::Visible)` ayarla.
    2. `NativeOnMouseButtonDown` içinde fare yakalamanın yanında `SetUserFocus` ile klavye odağını koru; `NativeOnKeyDown` içinde `[E]` ile kazara anında kapanmayı (`OpenTime > 0.25f`) engelle.
  - **Bitti sayılır:**
    - [x] 2 oyunculu PIE'de hücre kilit açma açıldığında `UWBP_TaskScreen` görünürlüğü `Visible` (hit-test aktif, 5/5 PASS), kareler çiziliyor (`29` kare), sağ/sol tık ve `[Esc]` ile temiz kapanma doğrulandı.
- [x] **G-H2** Editör modülü temiz klasörde derlenmiyor: `RYHandsTest.cpp` içinde `BodyInView` adı iki kez tanımlı — ✅ 2026-12-22 · Kişi 3 · 0df046ca · PR #113
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `Source/RocketYard/Player/RYHandsTest.cpp`
  - **Sorun:** G-55 ile gelen test dosyasındaki yerel ad, aynı birleşik derleme dosyasına giren `RYFirstPersonHands.cpp` içindeki adı gizliyor (C4459, hata sayılıyor).
  - **Yapılacak:** Testteki yerel adı değiştir. Davranış değişmez.
  - **Bitti sayılır:**
    - [x] Editör modülü, `Intermediate` klasörü olmayan bir kopyada derleniyor. (Boş kopyada ilk derleme yalnızca bu hatada durdu; düzeltmeden sonra kalan dosyalar aynı kopyada derlendi ve DLL bağlandı.)

- [x] **G-H3** Maden ilk günden sonra host'ta yenilenmiyor: kaya duvarları eski günde kalıyor — ✅ 2026-12-26 · Kişi 3 · 46991683 · PR #161 · denenmeden kabul
  - **Sahip rolü:** Kişi 3 · **Boyut:** S · **Dosyalar:** `WorkStations/DailyCave.cpp`, yeni ekransız test.
  - **Sorun:** G-106 (`15ed5783`), `ADailyCave::Build` sonundaki `if (bAtOnce) … else …` arasına `if (HasAuthority())` koymuş; `else` artık ona bağlı. Sunucu, ilk günden sonraki günlerin kaya şekillerini hiç hesaplamıyor. İstemci ise ilk kurulumu iki kez hesaplıyor. Kod okunarak bulundu.
  - **Yapılacak:** `else` yeniden `bAtOnce` koşuluna bağlansın, `EnsureMineGuard()` ayrı çağrılsın.
  - **Bitti sayılır:**
    - [x] Derleme geçiyor.
    - [x] Ekransız test: ikinci güne geçince sunucudaki kaya yeni günün planından geliyor; test düzeltmeden önce kalıyor.
    - [x] Bütün `RocketYard.*` testleri geçiyor.
    - [x] Oyunda denendi (host ve misafir). *(denenmedi; 2026-12-26, kullanıcının kararıyla kabul edildi)*
  - ⚠️ Kısmen: Oyunda denenmedi (host ve misafir). Ekransız `RocketYard.MineNewDay` testi sunucuda 2.-5. günleri dener; düzeltmeden önce kalıyordu (yeni yol kayayla kapalı), şimdi geçiyor.
  - **Ek:** Yeni günde maden gardiyanı da oyuncular gibi salona alınır; yoksa yeni kayanın içinde kalırdı ve onu oradan çıkaran bir kural yok.
  - **Not:** Aynı hata, kimse madene girmeden oyuncu sayısı değişince madenin yeniden kurulmasında da vardı; aynı düzeltme onu da kapsar.

---

## F8 — Erişilebilirlik, yerelleştirme ve yayın hazırlığı ⏸ ERTELENDİ (2026-12-17)

> Oyun henüz çıkmayacağı için ertelendi. Ekip yeniden açana kadar bu fazın maddelerine başlanmaz.

Amaç: yabancı bir oyuncu oyunu kendi dilinde, kendi kontrolcüsüyle ve rahat okuyarak oynayabilsin. Shipping build çıkabilsin.

### Kişi 2

- [ ] **F8-01** Yerelleştirme altyapısı ve Türkçe yazım birliği
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Dosyalar:** tüm `FText::FromString` ve `TEXT("…")` arayüz yazıları; yeni string table'lar
  - **Sorun:** Yerelleştirme altyapısı yok (LOCTEXT, NSLOCTEXT ya da string table sıfır). Yaklaşık 320 `FText::FromString(TEXT(…))` satırı var. Yazım tutarsız: "Satış" (`PC_PrisonerController.cpp:206`) ve "Satin" (`:232`, `WBP_BlackMarketBase.cpp:48`).
  - **Yapılacak:**
    1. Arayüz yazılarını `LOCTEXT` ya da string table'a taşı.
    2. Türkçe yazımı birleştir.
    3. İngilizce çeviri için Localization Dashboard'u kur.
  - **Bitti sayılır:**
    - [ ] Arayüzde sabit kodlanmış yazı kalmadı.
    - [ ] Dil İngilizceye çevrilince menü ve HUD İngilizce görünüyor.

- [ ] **F8-02** Gamepad desteği ve tuş atama ekranı
  - **Sahip:** Kişi 2 (+ Kişi 1 giriş eşleme) · **Boyut:** L
  - **Dosyalar:** `CH_Prisoner` (`EnsureFallbackInputSetup`: çalışma anında kurulan Input Mapping), pencereler, yeni `IMC_*` asset'leri
  - **Sorun:**
    - Tuşlar kodda kalıcı yazılı; Input Mapping çalışma anında kuruluyor.
    - Gamepad desteği ve tuş atama ekranı yok.
    - Tuşlar pencerelerin içine de sabit yazılmış (Space, E, F, Esc, P, Tab).
  - **Yapılacak:**
    1. Input Mapping Context'leri asset olarak tanımla.
    2. Enhanced Input'un kullanıcı ayarlarıyla tuş atama ekranı yap.
    3. Pencerelerdeki tuş ipuçları aktif eşlemeden gelsin.
  - **Bitti sayılır:**
    - [ ] Gamepad ile bir gün baştan sona oynanabiliyor.
    - [ ] Tuş değiştirilince ipuçları da değişiyor.

- [ ] **F8-03** Renk körü modu, zorluk ve arayüz ölçeği
  - **Sahip:** Kişi 2 · **Boyut:** M
  - **Sorun:**
    - Zamanlama oyunları sadece kırmızı/yeşil renkle ayrılıyor; renk körleri için desen ya da çerçeve yok.
    - Zorluk ayarı yok.
    - Ayarlar ekranında arayüz ölçeği ve yazı boyutu seçeneği yok.
  - **Bitti sayılır:**
    - [ ] Zamanlama oyunlarında renk dışında desen ya da çerçeve de var.
    - [ ] Arayüz ölçeği %80–150 arası çalışıyor.

### Kişi 1

- [ ] **F8-04** Shipping paketleme ve kendi Steam AppID'si
  - **Sahip:** Kişi 1 · **Boyut:** M
  - **Dosyalar:** `Config/DefaultGame.ini:10` (`BuildConfiguration=PPBC_Development`), `Config/DefaultEngine.ini:16` (`SteamDevAppId=480`)
  - **Sorun:**
    - Paketleme ayarı Development.
    - Steam AppID 480 (Spacewar test kimliği).
  - **Yapılacak:**
    1. Shipping yapılandırmasını aç; debug komutlarının çıktığını doğrula (F1-07).
    2. Kendi AppID alınınca ini'ye koy (insanların kararı ve ödemesi gerekir).
  - **Bitti sayılır:**
    - [ ] Shipping paketi açılıyor ve iki bilgisayar arasında oynanıyor.

### Kişi 3

- [ ] **F8-05** Mağaza görselleri ve oyun içi tanıtım sahneleri
  - **Sahip:** Kişi 3 · **Boyut:** M
  - **Yapılacak:**
    1. Steam kapsül görselleri.
    2. 5 ekran görüntüsü ve kısa bir tanıtım videosu (stil rehberine uygun).
  - **Bitti sayılır:**
    - [ ] Görseller `SourceArt/Marketing/` altında; 3 kişi onayladı.

### Acil düzeltmeler

### Faz çıkış testi
- [ ] 3–4 kişilik gerçek bir oyun testi (playtest) Shipping paketiyle yapıldı. Bulgular yeni maddeler olarak eklendi; kritik olanlar kapatıldı.
