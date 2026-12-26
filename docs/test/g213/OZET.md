# G-194…G-214: ne değişti, nereye bakılacak

2026-12-27 · G-213 raporu

Hepsi aynı derlemede denendi: derleme hatasız, sondaki testler geçti. Sahnelerin çoğu motor resimleriyle kontrol edildi, ama **elle oynanmadı**. Aşağıdaki kutular oyunda gözle bakılacak yerler.

## Gardiyan göstergesi (G-194)
Göz ve kulak hapishane damgası gibi çizildi. Göz görmeyi, kulak duymayı gösterir; bar ve sayı yok. Osman'ın referans resmi depoda olmadığı için karşılaştırılamadı.
- [ ] Gardiyana yaklaş, eğil, koş: yazılar yerinde değişiyor mu?

## Balıkçılık (G-195…G-200)
Tek balık gelir, kesimden yağ çıkmaz. Ortalamadan ağır balıktan kesin mücevher çıkar. Balık karaya gelince çekişme biter. Orkinos sırta asılır ve kotada 4 sayılır. Kulübenin yanında yem öğütücü var, mundar balığa $3–$8 verir. İskeledeki ipler kalktı.
- [ ] İskelede ve kıyıda balık çek: karaya gelince çekişme yazıları kapanıyor mu?
- [ ] İki kişi yan yana balık tutun: herkese bir balık geliyor mu?
- [ ] Orkinosla yürü, yüz, tuk tuka bin, bayıl, teslim et: kaybolmuyor, çoğalmıyor, kota 4 artıyor mu?
- [ ] Öğütücü parayı bir kez veriyor, arkadaşın da görüyor mu?

## Ekonomi (G-201…G-204)
Mal fiyatları dört kademede. Gece alıcısı en çok 1,5 kat öder, pazarlıkla en çok 1,7 kat. Aletlerde üç yükseltme var ($150, $350, $650). Kota ve roket fiyatı oyuncu sayısına göre büyür; 4 kişide eskisiyle aynı.
- [ ] Tek başına bir gün oyna: kota çok mu kolay, çok mu zor?
- [ ] Balıkçılık tarla ve madenin 2–5 katı kazandırıyor (hesapla bulundu). Böyle kalsın mı?

## X-Ray araması (G-205, G-206)
Kaçakla geçince alarm çalar, gardiyan el dedektörüyle tarar. Dedektör cebe gelince `Sol Tık` ya da `E` basılı tutarak eşyayı saklarsın. Yakında gardiyan yoksa ya da geceyse eskisi gibi hemen el konur.
- [ ] 1 ve 3 parça kaçakla geç: zorluk iyi mi, sesler hoş mu?

## Okey, pişti, batak (G-207, G-208, G-209, G-214)
Masa üçte bir büyüdü, ıstakalar düz ve ortada. Bütün taşlar aynı boyda: ıstakada, destede, ortada ve yana atılanlarda. Bakış masaya odaklı; `Tab` tepeden bakar, sağ tık basılıyken bakış döner. Dizme düğmeleri kalktı: kısa sağ tık sırayla seri, çift ve renk dizer. 101'de herkesin açtığı kendi önünde ayrı durur, üstüne gelince sahibinin adı çıkar.
- [ ] Dört kişiyle 101 oyna: atılanlar ve açılanlar rahat okunuyor mu?
- [ ] Kısa sağ tık diziyor, basılı tutunca yalnız bakış dönüyor mu?
- [ ] Avludaki büyük masanın çevresinde rahat yürünüyor mu?

## Kantin (G-210)
İşaret parmağı bakılan ürünü gösterir.
- [ ] Ürünler arasında gez: parmak doğru yeri gösteriyor mu?

## Ağaç (G-211, G-212)
Ağaçtan yalnız odun çıkar. Ağaç vuruşların yönüne devrilir, altında kalan yaklaşık 1,8 saniye yere düşer; hasar yok.
- [ ] Bir arkadaşın yolunda dursun, biri arkanda: yalnız yoldaki mi düşüyor?

## Testler
`Economy` (2), `Checkpoint`, `Okey` (3), `Pisti` (2), `Canteen`, `FishFight`, `IslandSea` (2), `TreeFall`, `Hands`, `Guard` (8), `DormSeats`: hepsi geçti. Okey ve pişti masası iki oyuncuyla da denendi (`test_g174_tables.py`, 11/11). X-Ray araması kendi PR'ında iki oyuncuyla denendi (20/20).
