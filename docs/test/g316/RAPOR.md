# G-316 — Temel ve doku denetimi (2026-12-30)

## Ne yapıldı
- **Ölü kod silindi (yaklaşık 15.000 satır):** eski maden ve mağara sınıfları (VoxelMineGrid, MineElevator, MineOreNode, TunnelMine, DailyLabyrinthMine, WorkNodeBase, MineCreature, on eski `Cave/` sınıfı), eski 2B iş pencereleri (WorkNode_K2, WBP_WorkMiniGameBase, WBP_PrisonMiniGame, WBP_RocketAssemblyBase, WBP_ChoicePromptBase), eski tarla ve kütük sınıfları (FarmCropPlot, HarvestBundlePickup, FallenLogPickup), bunlara bağlı RPC'ler ve satır yapıları.
- **Varlıklar:** 4429 varlıktan 539'u silindi (yaklaşık 900 MB). 520'sinin listesi `silinen_varliklar.txt` içinde; kalanı eski test haritaları, tablolar ve blueprint'ler.
- **Dokular:** ilk haftadan kalıp oyunda hâlâ görünen ahşap, paslı demir, galvaniz ve beton dokuları aynı adla, aynı renklerle yeniden çizildi (512 → 1024 piksel). Zar masası, kıyıya vuran fıçı ve avlu boyası bunları kullanıyor. Önce/sonra: `dokular_once.jpg`, `dokular_sonra.jpg`, `esyalar_once.jpg`, `esyalar_sonra.png`.
- **İki gereksiz büyük doku:** tuvalet sandalyesinin ve kontrol konsolunun 4096 piksellik normal haritaları oyunda 1024 ve 2048 ile sınırlandı.
- **Kod hataları:** taşıma işlevleri artık istemciden çağrılamıyor; bayılan oyuncu sunucuda da duruyor; duraklatma menüsünden çıkınca oda kapanıyor; bağlantı hatasında host menüye düşmüyor; host gündüz dün gecenin teknelerini görmüyor; oyun başlamadan oyuncu sayısı değişince kota doğru hesaplanıyor; dayanıklılık yalnız sunucuda sıfırlanıyor.

## Bilerek bırakılanlar (tarama "kullanılmıyor" diyor)
- `Map_Test_DailyCave`: yaşayan mağara sisteminin test haritası.
- Adı kodda geçtiği için dokunulmayan 13 varlık: `M_Dorm_DirtySteel` ve üç dokusu, `SM_Dorm_WoodPier`, `SM_DormIsland_Beach`, `SM_DormIsland_Grass`, `M_Grass_Tex`, `M_Sand_Tex`, `T_Grass_Stylized`, `T_Sand_Stylized`, `T_Ground_MacroNoise`, `SM_RocketMineSilo_Workshop`.

## Yenilenmeyen eski dokular
Tuvalet sandalyesi, el feneri, kontrol konsolu, kulüp barmeni ve dansçısı, V3 mahkûm ve gardiyan dokuları nesneye özel çizimler; oyunda bakıldı, bozuk durmuyorlar, bırakıldı. Mağara kayası (`T_CaveRock_2K`) iyi görünüyor ama iki dosyası 21 ve 23 MB.

## Denetimde çıkıp düzeltilmeyenler
- Yönetici RPC'lerini her misafir çağırabiliyor (G-104 kararı, bilerek).
- Eller yukarıdayken etkileşim, itme, alet sallama ve alet değiştirme engellenmiyor.
- `Server_TryInteract` ve `Server_BuyBlackMarketItem` için sıklık sınırı yok; ortak kasaya yatırmada mesafe kontrolü yok.
- Taşan eşya duvarın içine düşebiliyor; yerdeki eşyanın yanıp sönmesini misafirler görmüyor.
- "Tekrar oyna" kesintisiz geçişte giriş adımını atlıyor.
- Oyun sırasında takım küçülünce kota malı kırpılıyor (yalnız oyun öncesi kısmı düzeltildi).
- Gece teslim edilen buluntular kotaya sayılıyor.
- Oda sahibiyken Steam daveti kabul edilince ada kaydedilmeden kapanıyor.
- Kayıt dosyası yerinde yazılıyor (yarıda kesilirse bozulabilir).
- Roket koltuğunun parası, koltuk eklenmeden önce alınıyor.
- Sayılar koda gömülü: gardiyan ayarları, tekne yerleri, roket koltuğu değerleri.
- `SteamDevAppId=480`; `Build.cs` içindeki ProceduralMeshComponent eklentisi `.uproject` içinde yazmıyor.

## Doğrulama
- `RocketYardEditor Win64 Development` derlendi, DLL bu kaynaktan.
- Ada penceresiz açıldı; günlükte yüklenemeyen varlık ya da derlenmeyen malzeme yok.
- Tarama yeniden çalıştırıldı: 3890 varlık, yukarıdaki 14'ü dışında ulaşılmayan yok.
- **Denenmedi:** iki oyunculu oyun; düzeltilen kod hataları oyunda tek tek denenmedi.
