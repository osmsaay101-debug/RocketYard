# Tuşlar: aynı iş, aynı tuş (G-293)

Varsayılan tuşlar. Oyuncu ayarlardan değiştirirse ekrandaki yazılar da onun tuşuna döner (`Core/RYKeys.cpp`).
Kural kodda `Core/RYUseKeys.h` içinde durur; bir şeyin hangi işe girdiğini kendi `GetUseKind` cevabı söyler.

| İş | Tuş | Nerede |
| :--- | :--- | :--- |
| Almak | **E** | odun (devrilen kütükten de), taş, mısır, balık, sepet, vagonun haznesi, sandalye, top, ağırlık, alet standı, sepet rafı, bardak |
| Yerine koymak, vermek | **E** | kota kutusu, tuktuk kasası, tartı, vagon, tezgâh, roket (parça tak, sandalye bağla) |
| Yere bırakmak | **Q** | elde ne varsa; basılı tut: fırlat. Bağlama bakılan yere yatar ya da duvara dayanır |
| Kullanmak | **E** | kapı, düğme, fren, lamba, musluk, satıcı, skor tahtası, poster |
| Ayakta oynanan oyunun başına geçmek, bırakmak | **E** | zar, rulet, blackjack, kollu makine, dart, dürbün, mısır arabası, iş yerleri |
| Oturmak | **F** | oyun masası, bilek güreşi taburesi, tuvalet, altın klozet, roket sandalyesi, yatak, gemilerdeki koltuklar, piyano |
| Masadan, sandalyeden kalkmak | **F** | oturulan her yer |
| Binmek, inmek | **F** | tuktuk, vagon, devrilen kütük (üstünde yürünür; W hızlan, S yavaşla, A ve D dengelen) |
| İtmek, doğrultmak | **F** | devrilen vagon ve tuktuk, maden arabası, boş elle itme |
| Tuktuk kapağını açmak, kapamak | **F** | E orada yükler |
| Roket sandalyesini çözmek | **G** | |
| Eldekiyle iş yapmak | **SOL TIK** | vur, at, iç, çal, bastır |
| İkinci iş | **SAĞ TIK** | sektir, pas, diren, sırtına as |
| Bağlamayı almak | **E** | eldeyken yürünür, kapı ve musluk gibi şeyler **E** ile kullanılır |
| Çalgı çalmak | **1–8** | bağlama, piyano: Do Re Mi Fa Sol La Si Do; piyanoda bu sırada başka tuş işi yoktur, bağlama eldeyken alet tuşları kapalıdır |
| Çanta | **TAB** | |
| Kafa lambası | **T** | |
| Öğreticiyi kapatmak | **CAPS** | |

Ekranda fare hep "SOL TIK", "SAĞ TIK", "FARE", "TEKERLEK" diye yazar (`RYMouse`, `Tactile/RYTactileStation.h`).

Tek istisna, bulunan değerli eşyanın sorusu: orada E ve F iki ayrı cevaptır.
