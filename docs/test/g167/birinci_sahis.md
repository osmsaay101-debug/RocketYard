# G-167: Birinci şahıs eller ve kollar

Bu not yalnızca oyuncunun kendi gördüğü ellerle ilgilidir. Başkalarının gördüğü karakter burada değişmedi.
Oynanış, sunucu kodu ve RPC zamanları da değişmedi.

## Yanlış olan neydi

- **Alet sapları:** Parmaklar kapanmıyordu, sapın içine giriyordu. Kazma, balta ve oltada avuç 1–2 cm sapın içindeydi.
- **Kesik kol ucu:** Kol modeli üst kolun ortasında biter. Bench press'te bu uç ekranın ortasında görünüyordu. Geniş görüş açısında başka yerlerde de görünüyordu.
- **Lastik kol:** Uzaktaki bir şeye yetişmek için kol 1,3 katına kadar uzuyordu.
- **Burkulan bilek:** Yumruk, yüzme, direksiyon ve geniş eşya taşırken bilek 55–110 derece bükülüyordu.
- **Taşıma:** Top, kutu ve kütük taşırken baş parmaklar eşyanın 6–11 cm içine giriyordu. Büyük eşyada eller hiç görünmüyordu.
- **Kart:** Parmak uçları kartın içinden çıkıyordu.
- **Vuruş:** Kazma ve balta geri çekilmeden ileri dürtülüyordu.
- **Boş eller:** Dururken ekranın altında yalnızca ten rengi iki tümsek vardı. Yürürken sadece boğumlar görünüyordu. Kol sallanması adımlardan hızlıydı.

## Ne değişti

- **Kol artık elin peşinden gidiyor.** Önce el eşyaya oturuyor, sonra dirsek yerini buluyor. Bilek en çok 46 derece bükülüyor.
- **Kesik uç:** Üst kol, oyuncunun gerçek görüş açısına göre ekranın dışına çıkıyor. Yetmediği yerde üst kol biraz uzuyor.
- **18 yeni el duruşu:** Farklı kalınlıkta saplar, top, düz yüzey, tabak, kart ve makara kolu için ayrı duruş var. Eski duruşların açıları aynı kaldı.
- **Aletler:** İki el de sapı kavrıyor. Oltada sol el makara kolunu başparmak ve iki parmakla tutuyor.
- **Vuruş:** Kazma, balta ve ağ önce geri kalkıyor, sonra iniyor. Vuruşun değdiği an eskisiyle aynı.
- **Alet çıkarma:** El ve alet aşağıdan birlikte geliyor.
- **Taşıma:** Avuçlar eşyanın yanlarına oturuyor. Kütük, kalas ve balık üstten kavranıyor. Tabak alttan tutuluyor. Büyük eşyada eller daha yukarıda, oyuncu ellerini görüyor.
- **Kart:** Parmaklar kartın arkasında, başparmak önünde.
- **Maden arabası:** Başparmaklar artık havada durmuyor, kenarın üstünde işaret parmağının yanında duruyor.
- **Yumruk:** Bilek artık düz. Kol, kalın montla bile kameranın içine girmiyor.
- **Boş eller:** Dururken görünmüyor. Yürürken ve koşarken ekranın altında adımlarla birlikte sallanıyor.

Üçüncü şahısta tek küçük fark var: Eldeki alet eskisine göre yaklaşık 2 mm kayık duruyor.

Resimler: `el_aletler.jpg`, `el_tasima.jpg`, `el_gunluk.jpg`. Hepsinde solda eski, sağda yeni hâli var.

## Nasıl denendi

- `Tools/UE5/view_hands_g167.py` her durumu gerçek motorla kuruyor, resmini çekiyor ve ölçüyor. Ölçtüğü şeyler: parmakla eşya arasındaki boşluk, bilek açısı, kolun kesik ucu.
- `RocketYard.Hands` otomatik testi çalıştırıldı ve geçti.
- Kısa kollu, kolsuz, zayıf ve iri bedenler de denendi.

## Bilinen eksikler

- En iri bedende kapitone mont giyen oyuncu bench press sırasında aşağı bakarsa montun kol ucu ekranın kenarında biraz görünüyor. Diğer kıyafetlerde görünmüyor.
- Kutu gibi düz yanlı eşyada avuç hâlâ yaklaşık 1,5 cm içeri giriyor. Oyuncunun baktığı yerden belli olmuyor.
- Bench press'in bir aşamasında ve dips'te eller ekranın dışında kalıyor.
- 110 derece görüş açısında kazma vururken sol kolun ucu biraz görünüyor. Uç kapalı, içi boş görünmüyor. Oyunda görüş açısı şu an 90 derece. Mahkûm tulumuyla orada hiçbir durumda görünmüyor.

## Denenmeyen

- Gerçek oyunda elle oynanmadı. İki oyunculu otomatik test (doğma, yürüme, koşma, zıplama) 14/14 geçti, ama elde eşyayla iki kişi denenmedi.
- Oltayı fırlatma ve balığı çekme anının resmi çekilmedi.
- 110 derece görüş açısı resimle denendi. 4:3 ekran yalnızca hesapla kontrol edildi.
