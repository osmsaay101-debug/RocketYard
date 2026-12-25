# Ada işleri: tasarım ve ortak kurallar (G-153…G-160)

Karar tarihi 2026-12-25. Kullanıcı kararı bana bıraktı; kaynaklar en altta.

## Fikir
Her iş üç şeyi birbirine bağlar: **elle yapılan 3D iş**, **ses** ve **arkadaş**. Ustaca çalışan sessiz ve kazançlı çalışır; acele eden gürültü yapar, gürültü gardiyanı getirir. Arkadaş işi hep kolaylaştırır ama hiçbir iş tek başına imkânsız değildir. Hata oyunu bitirmez, durumu değiştirir. Can ve hasar yok.

## Ortak kod (hazır, kullan)
- `UCOMP_PrisonerWatch` (`Player/COMP_PrisonerWatch.h`), sunucuda:
  - `MakeNoise(World, Who, Where, ERYNoise::X, Scale)` — ses yerde birikir (0–100), taşınca en yakın boş gardiyan gelir. Sayılar `DT_Watch`.
  - `HonestWork(Who, Scale)` — bitmiş her dürüst iş parçasında bir kez. Gardiyan görüyorsa şüphe azalır; sınırı kendi içinde.
  - `IsCoveredFrom(Who, Eye)`, `IsInCover(Who)` — mısırın içinde saklanma. `GetWatched()`, `GetNoise()`, `GetHonestCount()` yalnız sunucuda ve sahibinde.
- `URYGuardDirectorSubsystem::EvaluateContrabandPocket` — kaçak cebe girince çağrılır.
- `FRYTactileHudState`: `TallyDone/TallyOf` sayılabilen işlerde çentik olarak çizilir. `Meters` yalnız dünyada gösterilemeyen şey için. İş yakından görünüyorsa `bThin = true`. En fazla 1 durum yazısı ve 3 tuş.
- `URYTactileFX` (Burst, Flash, Sound, Kick, HitStop, Paint), `ERYProcSfx`.

## Kurallar
- Sonucu sunucu verir; istemci niyet yollar. Her yeni Server RPC: kim, ne kadar uzaktan, ne sıklıkla.
- Olay değil durum çoğaltılır; sonradan katılan doğru görür.
- Ekrandaki her yazı Türkçe harflerle: "Kirildi" değil "Kırıldı". Test edilen metin varsa testi de güncelle.
- Sayılar tabloya: var olan satır yapısına sütun ekle, CSV'yi yaz; `Tools/UE5/import_tables_g153.py` içindeki `TABLES`'a adı ekle. Yapıdaki varsayılan CSV ile aynı olsun.
- Haritada duran aktörün bileşenini değiştirirken yeni ad ver (eski ad boş yüklenir ve oyun çöker).
- Yeni nokta ışık yok. Yeni görsel ucuz olsun (ortak malzeme, az çizim çağrısı).
- Yorumlar İngilizce ve kısa, var olan dosyanın üslubunda. Eski testlerin çağırdığı adları koru.

## İşler
**G-157 Maden, kayayı oku.** Orta ve büyük taşta bir damar noktası var (tohum + taş + aşama ile her makinede aynı). Vuruş damara ≤ ~22 cm: 3 vuruş sayar, tok ses, büyük kıymık, kısa duraksama; damar başka yere geçer. Boşa vuruş: 1 vuruş, tiz ses, `MineMiss`; çatlak çizgisi vurulan yerden damara doğru uzar, yani her vuruş yeri gösterir. Damar taşın üstünde parlak çatlak olarak görünür, çizim çağrısı 1. İki kişi aynı taşa 1,2 sn içinde sırayla vurursa +1 ("çift vuruş"). Taşın kaçta kaçının damardan kırıldığı buluntunun sağlamlığını verir (≥ %60 sağlam, değilse 1 çatlak). Kısmi hasar çoğaltılır.

**G-156 Eşya, kırılgan mal ve elden ele.** `ACaveOddity` üstünde çoğaltılan `Wear` 0–3; değer %100/75/50/25. İlk alıştan sonra sert çarpınca +1 (0,6 sn'de en çok bir). Yalnız değerli buluntular; odun, taş, mısır, balık kırılmaz. Çatlak modelde ve yazıda ("ALTIN KOLYE, çatlak") görünür, ses ve `GoodsBreak`. `[Q]` kısa: bırak, basılı: fırlat (0,25–0,8 sn arası güç). Havadaki eşyaya `[E]` ile yetişen yakalar; yakalanan kırılmaz. Yere konmuş sepete isabet eden mısır ve balık sepete girer. Arabada ve kayıtta çatlak kaybolmaz.

**G-158 Balık, misina dövüşü.** Kadran yok. Balık sağa, sola ya da derine kaçar; oltayı tersine yatırınca gücü düşer, derine kaçınca yukarı bakılır. Kaçarken sarmak misinayı gerer, 1 olunca kopar (`LineSnap`). Yorulunca (güç 0) 2–3 sn gevşer, o an sar. Göstergeler dünyada: olta bükülür, misina düzleşir ve beyazdan kırmızıya döner, gerilim sesi tizleşir, balık suyu yarar. Kıyıda "çek" hamlesi: fareyi hızla yukarı; arkadaş `[E]` ile tutarsa kaçma yok. Ömür sınırı ve düşen oyuncunun balığı düzelir.

**G-159 Mısır, çekip kopar.** `[E]` basılı: koçanı tut, fareyi kendine çek; sap eğilir, eşikte kopar. Yavaş çekince (≥ 0,45 sn) sessiz, asılınca hemen ama `CornYank`. Fareyi oynatmadan 0,9 sn tutmak da koparır (erişilebilirlik). Altın koçan: tarlada aynı anda en çok 1, 60 sn durur, 4 koçan sayılır. Mısırda çömelen saklanır (ortak kod hazır). Enerji ve bekleme G-145'teki gibi.

**G-160 Roket, ekip montajı.** Tezgâhın yanında ikinci kişi için kol: `[E]` ile tutunur, basılı tuttukça parça sabit. Yardım işçinin kurallarına kendi girdisi olarak girer (`InHelp`, sunucu gerçekten tutan var mı diye bakar), cıvata sınırı, dikiş payı ve yeşil alan genişler; ses %60 azalır. Silo gizli kapının ardında (kapı −1800, 8035; tünel −1760,7845 → −1893,9010; tezgâh −1800, 9560), gardiyan oraya yürüyemez. Ses taşınca **"SUS!"**: 2,5 sn ayak sesi ve tünelden vuran ışık, sonra 6 sn dinleme. O sırada çalışan ya da koşan duyulur: +15 şüphe, o anki iş yarıya iner. Susulursa ses sıfırlanır ve herkes −5. Ses miktarını tezgâhta sallanan teneke çanlar gösterir. Dikiş yalnız dolunca dolu görünür; bırakılan iş saklanır.

**G-155 Şüphe.** Yukarıdaki ortak kod. Göstergesi bar değil gardiyan gözü: kapalı, aralık, açık, kıpkırmızı; gerçekten görülürken oyuncuya bakar. Ses birikince gözün yanında kulak titrer.

**G-154 Arayüz.** Hurda-Pop (sanat rehberi): mahkûmun eline geçenle yapılmış. Yırtık karton zemin, üstüne bantlanmış boyalı sac etiket, Russo One başlık, Barlow Condensed metin, duvara atılmış çentik, basılmış sarı metal tuş etiketleri. Lacivert yuvarlak kutu yok.

**G-153 Hatalar.** Listedeki yedi madde. Oyundan düşenin parası `AArmWrestleTable::PayOut` yolundan gider. Oturum günlüğü tek yerde: `URYTactileComponent::ServerEndSession`.

## Kaynaklar
- The Escapists 2: rutin şüpheyi düşürür, taşkınlık artırır, saklanınca soğur. https://www.team17.com/escapists-2-guide/
- Sea of Thieves: balığın tersine çek, yorulunca sar, yoksa misina kopar. https://seaofthieves.wiki.gg/wiki/Fishing
- R.E.P.O.: değerli eşyayı hoyrat taşımak değerini düşürür. https://game8.co/articles/reviews/repo-gameplay-and-story
- Schedule I: her adım elle ve kısa. https://pcgamer.com/games/sim/schedule-1-is-great-because-it-knows-crafting-sucks-unless-you-turn-everything-into-a-fun-minigame (yalnız başlığı okunabildi)
- FixForce: felaket yeni bir iş çıkarır, oyunu bitirmez. https://news.xbox.com/en-us/2026/07/21/fixforce-the-fun-starts/
- "Peşine takılma tuzağı": ikinci oyuncunun etkin ve gerekli bir rolü olmalı. https://gamedeveloper.com/design/tagalong-trap-part-2-creating-co-op-experiences
- Çalıda beklemek tek çözüm olmamalı, görünmek okunabilir olmalı. https://www.itechguides.com/stealth-games-need-more-than-tall-grass/
- Dünyanın içinde duran arayüz. https://gamedeveloper.com/design/video-designing-i-dead-space-i-s-immersive-user-interface
