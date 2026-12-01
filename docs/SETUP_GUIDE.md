# Rocket Yard — 3 Kişilik Ekip Kurulum Rehberi

Bu rehber, 3 geliştiricinin de aynı Unreal Engine 5 ortamında çakışma olmadan çalışabilmesi için hazırlanmıştır.

## 1. Gereksinimler (3 Kişide de Birebir Aynı Olmalı)
- **Unreal Engine:** `5.8.4` (Epic Games Launcher üzerinden; tüm ekip aynı minor sürümde kalmalıdır)
- **Visual Studio 2022:** *Game development with C++* iş yükü + Windows 10/11 SDK
- **Git & Git LFS:** Büyük `.uasset` ve `.umap` dosyaları için Git LFS zorunludur

## 2. Projeyi Bilgisayara Çekme ve Derleme
1. Repoyu klonlayın ve LFS'i aktif edin:
   ```bash
   git clone https://github.com/osmsaay101-debug/RocketYard.git
   cd RocketYard
   git lfs install
   git lfs pull
   ```
2. `RocketYard.uproject` dosyasına sağ tıklayıp **Generate Visual Studio project files** seçin.
3. Oluşan `RocketYard.sln` dosyasını Visual Studio 2022 ile açın.
4. Yapılandırmayı **Development Editor** + **Win64** olarak seçip derleyin (`Ctrl + Shift + B`).
5. Derleme bitince `RocketYard.uproject` dosyasına çift tıklayarak editörü açın.

## 3. Steam Multiplayer Testi (Ücretsiz AppID: 480)
- Test sırasında bilgisayarınızda **Steam masaüstü uygulaması açık ve giriş yapılmış** olmalıdır.
- Proje `Config/DefaultEngine.ini` içinde `SteamDevAppId=480` (Spacewar) ile yapılandırılmıştır.
- UE5 Editöründe test ederken **Play -> Net Mode -> Play As Listen Server** seçip oyuncu sayısını 2–3 yaparak test edebilirsiniz. Gerçek internet/P2P testi için paketi alıp (`Shipping` veya `Development`) arkadaşlarınıza gönderin.

## 4. Git Branch & Dosya Kilidi Kuralları
- **`main` dalına doğrudan push yapmayın.** Her görev için branch açın:
  - Kişi 1 (Sistem/C++): `feat/kisi1-steam-lobby`
  - Kişi 2 (Gameplay/UI): `feat/kisi2-fishing-hud`
  - Kişi 3 (Dünya/Sanat): `feat/kisi3-greybox-island`
- **`Map_Island_Main.umap` Kuralı:** Ana haritaya sadece **Kişi 3** dokunur. Kişi 1 ve Kişi 2 `Content/Maps/TestMaps/` altında kendi test haritalarında çalışır.
- Bir Blueprint veya `.umap` dosyası üzerinde çalışmadan önce Discord `#dosya-kilidi` kanalına yazın.
