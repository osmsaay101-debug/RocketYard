# ROCKET YARD — Oyun Tasarım Dokümanı (GDD)

**1–10 Kişilik Co-op Mahkum Adası, Kaçakçılık, Pazarlık ve Roketle Kaçış Simülasyonu**

- **Oyuncu Sayısı:** 1 – 10 Co-op
- **Oyun Motoru:** Unreal Engine 5
- **Görsel Stil:** Stilize / Low-Poly
- **İlham Kaynakları:** Schedule 1, Sea of Thieves (SoT), R.E.P.O, Liar's Bar

---

## 1. Yüksek Konsept (High Concept) ve Amaç
Oyuncular, tropikal fakat yozlaşmış bir ada hapishanesine atılmış 10 kişilik bir mahkum grubudur. Gardiyanlar mahkumları gündüzleri dört farklı iş kolunda (**balıkçılık, madencilik, ormancılık, tarım**) zorla çalıştırır ve akşamüstü günlük üretim kotasını toplar.

Ancak çalışırken sadece sıradan kaynaklar değil; balığın içinden çıkan altın, madendeki ham elmas veya yasaklı egzotik bitkiler gibi **nadir kaçak buluntular** da ortaya çıkar. Oyuncular bu buluntuları gardiyana teslim edip kotayı doldurmak ile **gizlice zulalayıp** gece gelen korsanlara satmak arasında sürekli bir risk-ödül kararı verir.

> **Ana Hedef:** Gece koya yanaşan korsanlara kaçak malları *Schedule 1* tarzı pazarlıkla satmak, günde 1 kez gelen ikmal gemisinin altındaki gizli **Kara Borsa Marketi**'nden roket parçaları satın almak ve gizli mağara hangarında roketi tamamlayıp adadan kaçmak.

---

## 2. Günlük Oyun Döngüsü (4 Fazlı Zaman Çizelgesi)
Bir oyun günü gerçek zamanda yaklaşık **10–12 dakika** sürer ve her faz ekibi farklı bir gerilime sokar:

| Faz | Süre | Oynanış Akışı | Gerilim / Risk Unsuru |
| :--- | :--- | :--- | :--- |
| **1. Gündüz** (Zorunlu Çalışma) | ~5 dk | Oyuncular adanın 4 bölgesine dağılır. Kotayı doldururken nadir buluntu çıkarsa *Teslim Et* veya *Sakla* seçimi yapılır. | Gardiyan devriyesine yakalanmadan nadir malları gizli zulaya taşıma. |
| **2. Akşamüstü** (Sayım & Arama) | ~2 dk | Siren çalar, herkes avluda toplanır. Gardiyan günlük kotayı alır; şüphe yüksekse üst araması başlar. | Üstünde kaçak mal yakalanırsa hücre cezası veya rüşvet zorunluluğu. |
| **3. Gece** (Korsan & Borsa) | ~3 dk | Işıklar söner. Koya korsan teknesi gelir (satış/pazarlık). Günde 1 kez gelen büyük geminin altındaki Kara Borsa açılır. | Sahil güvenlik/gardiyan spot ışıklarından kaçarak gizlice iskeleye ulaşma. |
| **4. Gece Geç** (Hangar & Kaos) | ~2 dk | Gizli mağarada roket parçaları monte edilir. Kalan vakitte koğuşta/barda blöf ve zar oyunları oynanır. | Ortak kasaya mı katkı vereyim, yoksa kendi cebime mi atayım ikilemi. |

---

## 3. Dört İş Kolu ve Kaçak Ganimet Tablosu
Her iş kolunun kendine özgü kısa bir mini mekaniği, normal kota ürünü ve yüksek değerli kaçak buluntusu vardır:

| İş Kolu | Normal Ürün (Kota) | Nadir / Kaçak Buluntu | Mini Mekanik | Özel Co-op Avantajı |
| :--- | :--- | :--- | :--- | :--- |
| **Balıkçılık** | Sıradan balık, yengeç | Altın yutmuş balık, antik sikke, su altı sandığı | Olta gerilimi & zamanlama barı | 2 kişi ağ çekerse nadir buluntu şansı **%20** artar. |
| **Madencilik** | Taş, kömür, demir cevheri | Ham elmas, uranyum parçası, eski roket valfi | Zayıf noktaya ritmik kazma vuruşu | Büyük kayaları 2–3 kişi aynı anda kırıp paylaşır. |
| **Ormancılık** | Kütük, kereste | Nadir reçine, ağaç kovuğu kaçakçı zulası | Balta açısı & devrilme yönü | Ağır kütükleri el arabasıyla birlikte taşıma. |
| **Tarım** | Patates, mısır, pamuk | Yasaklı egzotik bitki (korsanlarda çok değerli) | Ekim, sulama ve hasat zamanlaması | Bitkileri gizlice kurutup değerini katlama. |

---

## 4. Korsan Pazarlığı ve Gemi Altı Kara Borsa

### A. Gece Korsan Teknesi (Dinamik Pazarlık — Schedule 1 Tarzı)
- Gece saatlerinde haritanın belirli koylarından birinde fener yakarak belirir.
- Mahkumlar zulalarındaki altın, elmas ve yasaklı bitkileri tekneye getirir.
- **Pazarlık Mekaniği:** Korsan kaptan başlangıç fiyatı sunar. Oyuncu fiyatı **%10–%25** artırabilir veya ekstra mal ekleyerek paket teklif yapabilir. Kaptanın sabır barı taşarsa teklifi reddeder ve fiyatı düşürür.

### B. Büyük Geminin Altındaki Gizli Kara Borsa Marketi
Günde yalnızca **1 kez** limana yanaşan ikmal gemisinin su seviyesindeki gizli kapağından girilir. Ödemeler sadece korsanlardan kazanılan **Kara Borsa Jetonu** ile yapılır:
- **Roket Parçaları (Ana İlerleme):** Titanyum gövde plakası, itici motor çekirdeği, yakıt hücresi, navigasyon çipi, fırlatma rampası kabloları.
- **İllegal Ekipmanlar:** X-Ray geçirmez zula çantası, gardiyanı 30 saniye başka yöne çeken sahte alarm cihazı, gece görüş gözlüğü, hızlı kazma/olta.
- **Kaos & İhanet Eşyaları:** Arkadaşının cebinden gizlice eşya aşırabilen eldiven, gardiyana sahte ihbar notu.

---

## 5. Risk, Şüphe Sistemi ve Gardiyan Devriyeleri
- **Şüphe Barı (Suspicion):** Nadir buluntuları teslim etmemek, gece koğuş dışına çıkmak veya devriye ışığına yakalanmak şüpheyi artırır.
- **Akşamüstü Üst Araması:** Şüphe eşiği aşıldığında gardiyanlar mahkumları sıraya dizer ve X-Ray/dedektör ile arama yapar. Zula çantası olmayan oyuncuların kaçak mallarına el konur.
- **Hücre & Kurtarma:** Yakalanan oyuncu bir sonraki gün yarım gün hücrede kalır; ancak diğer mahkumlar gizlice kilit açıcı (*lockpick*) kullanarak arkadaşını gece kurtarabilir.
- **İspiyonlama (Snitch):** Bir mahkum, arkadaşının kaçak mal sakladığını gardiyana ihbar ederek kendi şüphesini sıfırlayıp ekstra kota puanı alabilir — bu da grup içinde büyük ihanet kavgaları doğurur.

---

## 6. Roket İnşası, Sosyal Kaos ve Final Kaçışı
Adanın altındaki terk edilmiş deniz mağarası, 10 mahkumun gizli üssüdür. Roket inşası **5 aşamalı** bir süreçtir:
1. **Aşama 1 — İskelet & Rampa:** Maden ve ormandan toplanan temel malzemelerle kurulur.
2. **Aşama 2 — Titanyum Gövde:** Kara borsadan alınan plakalarla kaynaklanır.
3. **Aşama 3 — Yakıt Tankları:** Çift katmanlı tanklar ve basınç valfleri takılır.
4. **Aşama 4 — Motor & İticiler:** En pahalı parça; tüm ekibin ortak kasaya para atmasını gerektirir.
5. **Aşama 5 — Navigasyon Çipi & Ateşleme:** Çip takıldığı anda kaçış geri sayımı başlar.

> **Sosyal Kaos & Koltuk Sınırı Opsiyonu:** Herkes kendi cebinde gizli para tutabilir ve koğuşta *Liar's Bar* tarzı zar/kart blöf oyunlarıyla birbirinin parasını alabilir. Finalde eğer roket kapsülü 10 koltuğa yükseltilmediyse, sirenler çalarken ilk oturanlar kaçar, geride kalanlar adada mahsur kalır!

---

## 7. Unreal Engine 5 Teknik Mimari Şablonu
10 kişilik multiplayer akıcılığı için tüm temel mantık C++ tabanlı `Replicated` sınıflarda, görsel ve etkileşim detayları ise Blueprint alt sınıflarında tutulmalıdır:

```text
Unreal Engine 5 Proje Yapısı (C++ Base + Blueprint Child)
├── Core/
│   ├── GM_PrisonIsland        (Server-only: Gün fazları, kota hesaplama, roket aşamaları)
│   ├── GS_IslandState         (Replicated: Saat, Faz [Gündüz/Akşam/Gece], Roket %, Ortak Kasa)
│   └── PC_PrisonerController  (UI yönetimi, Pazarlık/Market arayüzü, Proximity Voice kontrolü)
├── Player/
│   ├── CH_Prisoner            (Karakter, Proximity Voice Chat, Fiziksel/Attached eşya taşıma)
│   └── COMP_PrisonerStash     (Replicated: Yasal envanter vs. Gizli/Kaçak envanter)
├── WorkStations/
│   ├── BP_WorkNode_Base       (Ana sınıf: Etkileşim, normal drop + % kaçak drop tablosu)
│   └── (Child BP'ler: FishingSpot, MineRock, Tree, FarmPlot)
├── AI_And_Events/
│   ├── AI_GuardPatrol         (Spline/NavMesh devriyesi, görüş konisi, üst arama kontrolü)
│   ├── BP_PirateBoat          (Gece spawn, Schedule 1 tarzı Pazarlık UI tetikleyicisi)
│   └── BP_BlackMarketShip     (Günde 1 kez limana yanaşan gemi + alt güverte dükkanı)
└── Escape/
    └── BP_RocketSite          (Replicated: İnşa aşamaları 1->5, Parça teslimi, Kalkış sekansı)
```

---

## 8. Üretim Yol Haritası, Süre ve Tahmini Maliyet

| Geliştirme Fazı | Kapsam | Tahmini Süre (2–3 Kişi) | Tamamlama Olasılığı |
| :--- | :--- | :--- | :--- |
| **Faz 1: MVP Çekirdek** | 10 kişi Steam lobi, Proximity Voice, küçük ada, Balıkçılık + altın çıkma, Gece korsana satış, 3 aşamalı basit roket. | 1.5 – 2.5 Ay | **%80+** |
| **Faz 2: Tam Döngü** | Maden, Orman, Tarım eklenmesi; Gardiyan devriye/arama sistemi; Gemi altı Kara Borsa Marketi; Ortak kasa vs. gizli cep. | +2 – 2.5 Ay | **%75** |
| **Faz 3: Kaos & Cila** | Koğuş/Bar blöf mini oyunları, ihbar mekaniği, roket kalkış final sinematiği, ses ve optimizasyon. | +1 – 1.5 Ay | **%75 – %80** |

- **Toplam Tahmini Süre:** Steam Erken Erişim seviyesine ulaşmak için ortalama **4 – 6 ay**.
- **Kritik Başarı Kuralı:** Fizik tabanlı araçlarda (el arabası, tekne) tam simülasyon yerine `Attach/Snap` yöntemi kullanın ve ilk 1 ayda sadece MVP çekirdeğini oynanabilir hale getirin.
