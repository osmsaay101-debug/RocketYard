# Rocket Yard — Dikey Dilim: "Bir Tam Gün" Kabul Senaryosu

> **Madde:** F0-05 · **Durum:** taslak, 3 kişinin onayını bekliyor
> Bu belge, oyunun **bir gününün** "bitmiş" sayılması için gereken her şeyi tanımlar. Dikey dilim cilalı hâle gelmeden yeni sistem eklenmez. Bir özelliğin bu güne katkısı yoksa, öncelik sırası bu belgeye göre belirlenir.

## Nasıl kullanılır
- Her adımın üç bölümü var:
  - **Oyuncu ne görür, duyar, ne kazanır:** hedeflenen deneyim.
  - **Şu an:** main'in `fa82187` hâlinde kodda olan.
  - **Kabul kriterleri:** ölçülebilir ve test edilebilir.
- Bir kriter tutturulunca `[x]` yapılır ve yanına onu sağlayan madde ya da PR yazılır (ör. `— F2-02 · PR #52`).
- Kriterleri gevşetmek ya da silmek 3 kişinin kararıyla olur, [AGENTS.md](../AGENTS.md) ile aynı kural.
- Fazların çıkış testleri bu senaryoya dayanır:
  - **F2:** gündüz ve akşam kısmı.
  - **F5:** senaryonun tamamı.

## Test koşulları
- **Oyuncular:** 2 ve 3 kişi; listen server, biri host. Önce PIE'de, sonra F6'da gerçek Steam'de.
- **Gün:** 1. gün, yeni oyun.
- **Başlangıç:** başlangıç paketi kapalı (`ry.DevStarterKit 0`, varsayılan). Zula boş, para 0.
- **Süreler** (`DT_Economy`, değişirse buradaki tablo da güncellenir):

| Faz | Kod adı | Süre |
| :--- | :--- | :--- |
| Gündüz | `EDayPhase::Day` | 2160 sn (36 dk) |
| Akşam geçişi | `EDayPhase::EveningBridgeCheck` | 60 sn (1 dk) |
| Gece | `EDayPhase::Night` | 840 sn (14 dk) |
| **Toplam** | | **51 dk** (G-172 / G-174; önce 20 dk, Karar K1) |

- **1. gün kotası:**
  - Taban değerler `DT_DailyQuotas`: Odun 60, Taş 30, Mısır 48, Balık 22. Sonraki günlerin çarpanı `DT_QuotaDayScaling` tablosunda.
  - Bu değerler ekip çarpanıyla çarpılır (`DT_Economy`): oyunda aynı anda görülen en yüksek oyuncu sayısı belirler (`tasarim/ekonomi_g172.md`).

| Oyuncu | Çarpan | Odun | Taş | Mısır | Balık |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 0,40 | 24 | 12 | 19 | 9 |
| 2 | 0,65 | 39 | 20 | 31 | 14 |
| 3 | 0,825 | 50 | 25 | 40 | 18 |

---

## Adım 1 — Uyanış ve sabah (gündüzün ilk 30 sn'si)

**Oyuncu ne görür, duyar, ne kazanır**
- Oyuncu koğuşta uyanır ve ekranda "1. GÜN — GÜNDÜZ" yazısını, kalan süreyle birlikte görür.
- Günlük kota dört satır olarak görünür: kaynak adı, mevcut / hedef ve çubuk.
- Sabah gardiyan gemisinin geldiğini duyar ve görür. Gardiyan gemisi, ana kara tarafındaki lacivert gemidir (`GuardShip`, Karar K4).
- Kısa bir ipucu, dört iş bölgesinin yönünü gösterir.

**Şu an**
- Gün ve saat sağ üstte görünüyor.
- Kota paneli "GUNLUK KOTA" metni olarak geri geldi, ama sayılar etiketsiz ("0/33" gibi; F2-02).
- Faz adı gizli (`Txt_PhaseName = nullptr`).
- Lacivert gemi haritada duruyor, ama adı yoktu (F0-12 ile `GuardShip` adını aldı). Gelip gitmesi için kod yok (F5-01).

**Kabul kriterleri**
- [ ] HUD'da faz adı ve kalan süre var. Sunucu ile istemci arasındaki fark 1 sn'yi geçmiyor. (F2-02, F6-04)
- [ ] HUD'da dört kota satırı var: kaynak adı, mevcut / hedef ve çubuk. Hedefler yukarıdaki tabloya uyuyor. (F2-02)
- [ ] Haritada gardiyan gemisi `GuardShip` adıyla ve etiketiyle bulunuyor. (F0-12)
- [ ] Gardiyan gemisi sabah iskeleye geliyor ve bunu iki oyuncu da görüyor. (F5-01)
- [ ] Yeni oyuncu ilk 30 sn içinde en az bir iş bölgesinin yönünü ekranda görüyor: tabela, işaret ya da ipucu. (F2-13)

## Adım 2 — Gündüz işi: dört iş kolu (36 dk)

**Oyuncu ne görür, duyar, ne kazanır**
- Oyuncu dört işten birini seçer:
  - **Odun:** balta ile ağaç keser.
  - **Taş:** kazma ile madende çalışır.
  - **Saman:** tarlada çalışır (çapa G-91 ile oyundan kalktı).
  - **Balık:** olta ile balık tutar.
- Her vuruşun sesi, efekti ve animasyonu var; nesne vuruldukça değişir (ağaç sallanır, taş çatlar).
- Ürün yere düşer ya da sepete girer. Ekranda "+1 Odun" gibi bir bildirim çıkar.
- Enerji koşunca ve vurunca azalır; biterse oyuncu yavaşlar ve bunu duyar.
- İki oyuncu aynı işte çalışınca co-op bonusu ekranda görünür.

**Şu an**
- Dört iş de fiziksel olarak oynanabiliyor: 160 ağaç, voksel maden ve mağara, 28 tarla ve mısır tarlası, olta.
- Sorunlar:
  - Stamina yalnızca istemcide hesaplanıyor (F1-10).
  - İş noktaları hileye açık (F1-02, F1-11).
  - Animasyon tek klip (F3).
  - "+1" bildirimleri HUD'da görünmüyor (F2-03).
  - Co-op bonusu hep kapalı (F1-02).

**Kabul kriterleri**
- [ ] 2 oyuncu, 12 dakikada dört kotanın hepsini doldurabiliyor. Ölçülen süreler ve kim neyi topladı PR'a yazılıyor. Süre yetmiyorsa denge değişikliği `DT_*` tablolarından yapılıyor. (F4-08)
- [ ] Her iş kolunda bir vuruşun sesi, efekti ve animasyonu, ilk dokunuştan sonraki 100 ms içinde iki oyuncuda da görülüyor ve duyuluyor. (F3-01, F3-03, F3-10)
- [ ] Ürün alınınca oyuncuya 2 sn içinde bildirim düşüyor ("+1 Odun"). (F2-03)
- [ ] Enerji sunucuda tutuluyor. %0 enerjiyle koşulamıyor, zıplanamıyor, vurulamıyor. Bunun bir ses ya da görüntü geri bildirimi var. (F1-10, F2-07)
- [ ] Aynı iş noktasında iki oyuncu çalışınca bonus ekranda görünüyor, tek oyuncuda görünmüyor. (F1-02, F5-06)
- [ ] Hiçbir iş kolunda oyuncu bir nesnenin içinden geçmiyor ya da takılıp kalmıyor. (F1-16, F4-04)

## Adım 3 — Değerli buluntu: "Gardiyana ver / Sakla"

**Oyuncu ne görür, duyar, ne kazanır**
- Çalışırken ara sıra nadir bir eşya çıkar (altın kesesi, elmas, yasaklı ot). Ayırt edici bir ses çalar ve bir seçim penceresi açılır:
  - **Gardiyana ver:** şüphe azalır, kotaya katkı yapar.
  - **Sakla:** eşya gizli zulaya girer; akşam X-ray'den geçmesi gerekir.
- Pencere oyunu durdurmaz. ESC ile ya da süre dolunca varsayılan seçimle kapanır.

**Şu an**
- Seçim penceresi var, ama:
  - Seçim RPC'si eşyanın tamamını istemciden alıyor; hile açığı (F1-01).
  - Bazı buluntular pencereyi atlayıp doğrudan zulaya giriyor: yerdeki kaçak, maden yakut/elması, asansör mücevheri, çiftlik otu (F4-10).
  - Pencerede ESC ve süre aşımı yok (F2-04).

**Kabul kriterleri**
- [ ] Bir gün içinde dört iş kolunun her birinden en az bir kez seçim penceresi açılıyor (düşme oranları tablodan). (F4-08, F4-10)
- [ ] "Ver" deyince şüphe düşüyor ve kota artıyor; "Sakla" deyince eşya zulada. İkisi de sunucuda hesaplanıyor. (F1-01)
- [ ] Pencere ESC ile ya da 30 sn sonunda "Gardiyana ver" ile kapanıyor. Şoklanınca kapanıyor. Fare imleci doğru durumda kalıyor. (F2-04)

## Adım 4 — Kota teslimi

**Oyuncu ne görür, duyar, ne kazanır**
- Oyuncu ürünü kota teslim kutusuna götürür. Kutu uzaktan tanınır ve üstünde tabela var.
- Teslim edince sesli bir onay alır, kota çubuğu dolar. Kota tamamlanınca tüm ekibe "KOTA TAMAM" bildirimi gider.

**Şu an**
- Kota kutusu materyalsiz beyaz bir küp. Yaklaşınca ekranı beyaz kaplıyor (F1-15).
- Kutu eşyanın kota değerine değil adedine bakıyor (F4-09).

**Kabul kriterleri**
- [ ] Kota kutusu tanınır bir model. Yakınına gidince ekran beyazlamıyor. (F1-15)
- [ ] Teslimden sonra 1 sn içinde iki oyuncunun HUD'ındaki kota çubuğu güncelleniyor. (F2-02)
- [ ] 2 kota değerli eşya kotayı 2 artırıyor. (F4-09)
- [ ] Bir kaynağın kotası dolunca bütün oyunculara bildirim gidiyor; bütün kotalar dolunca ayrı bir "KOTA TAMAM" bildirimi gidiyor. (F2-03)

## Adım 5 — Akşam sireni ve köprü (X-ray) — 60 sn

**Oyuncu ne görür, duyar, ne kazanır**
- Gündüz bitince siren çalar ve ekranda "AKŞAM — KOĞUŞ ADASINA GEÇ" yazar, kalan süreyle birlikte.
- Oyuncu köprüden geçer; X-ray kapısı kontrol eder:
  - **Temiz:** yeşil ışık ve "X-ray temiz" bildirimi.
  - **Kaçak var:** alarm, el koyma, +%25 şüphe ve gardiyan alarmı.
  - **Kaçırma yolları:** X-ray'e dayanıklı çanta, balığın içine saklama, korkuluktan atma, sigortayı indirme (sabotaj).

**Şu an**
- Siren ve X-ray kapısı çalışıyor.
- Kapı mini oyun oynatmadan anında alarm veriyor. Bu, Karar K2 ile kalıcı oldu; GDD güncellendi. Kullanılmayan eski mini oyun F1-06'da silinecek.
- Eski dedektör RPC'si hâlâ açık; hile açığı (F1-06).
- "X-ray temiz" mesajı HUD'da görünmüyor (F2-03).
- Sabotajın şüphe bedeli yok (F5-10).
- Sirenin istemcide bağlanmama riski var (F2-11).

**Kabul kriterleri**
- [ ] Siren iki oyuncuda da çalıyor. Gecikmeli istemcide (`NetEmulation.PktLag 300`) de çalıyor. (F2-11)
- [ ] HUD'da "AKŞAM" fazı ve 60 sn'lik geri sayım var. (F2-02)
- [ ] Temiz geçişte yeşil geri bildirim ve "X-ray temiz" mesajı görülüyor. (F2-03)
- [ ] Kaçakla geçişte alarm, el koyma sayısı ve şüphe artışı ekranda görülüyor. İstemciden "temiz" yollayarak geçmek mümkün değil. (F1-06)
- [ ] Dört kaçırma yolunun her biri en az bir kez test edildi ve çalışıyor. Sabotaj şüpheyi artırıyor. (F5-10)

## Adım 6 — Gecenin başı: kota sonucu ve yoklama

**Oyuncu ne görür, duyar, ne kazanır**
- Gece başlayınca kota sonucu herkese gösterilir:
  - **Tutarsa:** herkese +$60 ve −%20 şüphe. Dolan her ürün gündüz ayrıca hemen $40 verir (`DT_Economy`).
  - **Tutmazsa:** herkese +%15 şüphe. Ayrıca seriye göre ceza (Karar K3, GDD 2):
    - 1. gün: eksik kalan miktar ertesi günün kotasına eklenir.
    - 2 gün üst üste: ödül kesilir (gece gemisi daha az öder ya da Kara Borsa pahalanır).
    - 3 gün üst üste: ertesi gün herkesin maksimum enerjisi düşer.
- Yoklamada koğuş adasında olmayan oyuncu +%30 şüphe alır ve bunu ekranda görür.

**Şu an**
- Hesap doğru ve sunucuda (`EvaluateDailyQuota`, `RunNightRollCall`).
- "Kota tutmadı" ve "kota tamam" mesajları kelime filtresine takılıp görünmeyebilir (F2-03).
- Kota tutmamanın şüpheden başka bir sonucu yok. K3 cezaları F6-02'de yapılacak.

**Kabul kriterleri**
- [ ] Kota sonucu ve ödül ya da ceza, bütün oyuncuların ekranında en az 4 sn görünüyor. (F2-03)
- [ ] Kota tutmayınca ekranda kaçıncı gün olduğu ve ertesi günün cezası yazıyor. (F6-02)
- [ ] Yoklamada adada olmayan oyuncuya kişisel uyarı gidiyor ve şüphesi 30 artıyor. Bu, istemci tarafında da görülüyor.
- [ ] Şüphe değeri HUD'da görülebiliyor; değiştiğinde oyuncu fark ediyor.

## Adım 7 — Gece gemisi: satış (14 dk)

**Oyuncu ne görür, duyar, ne kazanır**
- O gecenin teması belli bir gemi (Mafya, Dansöz, Hippi, Alkolik) açık denizden gelir ve ışıklarıyla uzaktan görülür.
- HUD'da gelen gemi yazar.
- Oyuncu gemideki satıcıyla pazarlık eder ve zuladaki eşyaları **tek tek** satar. Fiyatlar o geminin `DT_NightBoats` satırından gelir.
- Para kişisel cebe ya da ortak kasaya gider.
- Bir oyuncunun pazarlığı diğerinin satışını bozmaz.

**Şu an**
- Gemiler iskeleye ışınlanıyor, gelip gitmiyor (F5-01).
- Gece çok karanlık (F2-12).
- Satış zulanın tamamını satıyor (F5-03).
- Gemi sabrı herkese ortak (F5-03).
- Yeni ot türleri tabloda yok, satılamayabilir (F4-12).
- HUD'da gelen gemi yazmıyor (F2-02).

**Kabul kriterleri**
- [ ] Gece gemisi gelip demirliyor ve sabaha karşı gidiyor. Satış yalnızca demirliyken açık. İki oyuncu da aynısını görüyor. (F5-01)
- [ ] Gece 50 m'den iskele ve gemi seçilebiliyor; ekran görüntüsü PR'da. (F2-12)
- [ ] HUD'da o gecenin gemisi yazıyor. (F2-02)
- [ ] Tek bir eşya satılabiliyor. Fiyat tablodaki satıra eşit. Satış sonucu ("+$500, Elmas") ekranda 3 sn görünüyor. (F5-03, F2-03)
- [ ] Bir oyuncunun pazarlığı ötekinin satışını etkilemiyor. (F5-03)
- [ ] O gün bulunabilen her kaçak eşya, en az bir gemiye satılabiliyor. (F4-12)

## Adım 8 — Kara Borsa ve ortak kasa

**Oyuncu ne görür, duyar, ne kazanır**
- Kara Borsa teknesinde roket parçası ve ekipman satılır.
- Roket parçaları ortak kasadan, kişisel ekipman cepten ödenir.
- Alınan roket parçası gardiyan aramasında kaybolmaz ve roket alanında görünür.
- HUD'da roket ilerlemesi görünür: aşama ve sıradaki parça.

**Şu an**
- Ortak kasa kullanımı istemciden geliyor (F1-09).
- Roket parçaları zulaya giriyor ve el konulabiliyor (F5-04).
- Aynı parça iki kez alınabiliyor (F5-04).
- `DT_RocketParts` okunmuyor (F5-04).
- HUD'da roket ilerlemesi gizli (F2-02).

**Kabul kriterleri**
- [ ] Roket parçası ortak kasadan alınıyor; kişisel ürün ortak kasadan alınamıyor. (F1-09)
- [ ] Alınan parça X-ray ya da aramada kaybolmuyor. Aynı parça ikinci kez alınamıyor. (F5-04)
- [ ] HUD'da roket aşaması ve sıradaki parça görülüyor; alışverişten sonra 1 sn içinde güncelleniyor. (F2-02)

## Adım 9 — Sabah: yeni gün

**Oyuncu ne görür, duyar, ne kazanır**
- Gece bitince ekran kısa bir geçişle sabaha döner ve "2. GÜN" yazar.
- Kotalar artmış olarak yenilenir; dünyadaki ağaçlar, tarlalar ve maden doğru durumda olur.
- Kıyıya bir fıçı vurduğu duyurulur.

**Şu an**
- Yeni gün, kota yenileme ve fıçı çalışıyor (`StartNewDay`).
- Gün geçişinde görsel bir geçiş yok.
- Sonradan katılan oyuncu dünyanın durumunu yanlış görüyor (F4-01, F4-03).

**Kabul kriterleri**
- [ ] 1. gün kota tuttuysa 2. gün kotası `(taban + PerDayIncrease) × çarpan` değerine eşit (2 oyuncuda Odun 39, Taş 16, Saman 23, Balık 13). Tutmadıysa buna 1. günün açığı ekleniyor (K3). HUD'da doğru görünüyor.
- [ ] Gece katılan bir istemci, sabah kesilmiş ağaçları, kazılmış madeni ve biçilmiş tarlayı sunucuyla aynı görüyor. (F4-01, F4-03, F4-13)
- [ ] Gün geçişinde oyuncuya ne olduğunu anlatan bir ekran ya da yazı var.

---

## Bütün gün boyunca geçerli kriterler
- [ ] 2 oyunculu tam bir günde (20 dk) çökme yok, `Ensure` / `Error` logu yok, istemci kopması yok.
- [ ] Oyuncu her an şunları HUD'dan öğrenebiliyor: faz ve kalan süre, kota durumu, kendi parası ve şüphesi, gece gemisi, roket ilerlemesi.
- [ ] Oyuncu can ya da para kaybettiğinde nedenini ekranda görüyor: düşme, itme, el koyma, yoklama. (F2-03, F2-07)
- [ ] Hiçbir pencere başka bir pencereyle üst üste açılmıyor. Bütün pencereler ESC ile kapanıyor. (F2-04)
- [ ] Orta sınıf bir PC'de 2 oyuncuyla 60 FPS altına düşülmüyor. Ölçüm gündüz ormanda ve gece iskelede yapılıyor. (F7-09)
- [ ] Bu belgedeki bütün Server RPC'ler PR şablonundaki üç soruyu (kim, ne kadar uzaktan, ne sıklıkla) karşılıyor. (F1)

## Kapsam dışı (dikey dilimde aranmaz)
- Roketin tamamlanıp kaçış (F5-08, sonraki günler).
- Hücre (solitary), kilit açma, bilek güreşi, zar, yemek pişirme. Bu yan aktiviteler var ama "bir tam gün" için şart değil.
- Kayıt ve yeniden bağlanma (F6), gamepad, yerelleştirme (F8).
- Sanat birliği (F7); dilimde sadece materyalsiz ve kırık görünüm aranır (F1-15).

## Alınan kararlar (2026-12-15, Kişi 3; diğer ikisinin onayı PR'da)
Kararlar `docs/GDD.md` dosyasına da yazıldı.

- **K1 — Gün uzunluğu:** Gün 20 dakika: gündüz 12 dk, akşam köprü geçişi 1 dk, gece 7 dk. Köprünün 1 dakikası geceden düşüldü. Kodda `NightDuration` 480'den 420'ye indi (F0-11).
- **K2 — Dedektör:** Anında alarm ve dört kaçırma yolu kalıyor: çanta, balık, korkuluk, sabotaj. İbreli mini oyun yok; eski kodu F1-06 siler.
- **K3 — Kota tutmazsa:** Ceza var ve seriye göre artıyor:
  - 1 gün: açık ertesi güne eklenir.
  - 2 gün üst üste: ödül kesilir.
  - 3 gün üst üste: maksimum enerji düşer.
  - Ayrıntılar F6-02'de netleşecek: ödülün nasıl kesileceği, enerji ne kadar düşer, seri ne zaman sıfırlanır.
- **K4 — Gardiyan gemisi:** Ana kara tarafındaki lacivert gemi gardiyan gemisi. Haritada `GuardShip` adını ve etiketini aldı (F0-12). Hareketi F5-01'de.

## Onay
PR'da her kişi onayını "Onaylıyorum (Kişi N)" diye yorum ya da review olarak yazar. Üç onay tamamlanınca F0-05 maddesi `[x]` yapılır.
