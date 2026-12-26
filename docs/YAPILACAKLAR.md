# Rocket Yard — Yapılacaklar Listesi

> **Aktif faz: G — Sürekli güncellemeler**
> Oyun henüz çıkmayacak; mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Kurallar: [AGENTS.md](../AGENTS.md).

Liste 2026-12-27'de sıfırlandı. Eski maddelerin tamamı [sıfırlamadan önceki sürümde](https://github.com/osmsaay101-debug/RocketYard/blob/bf30c172ed4a336bbf5a8eeec47cdec4f368025b/docs/YAPILACAKLAR.md) duruyor. Kodda ve commit'lerde eski numaralar geçtiği için numaralar baştan başlamaz: sıradaki madde **G-194**, sıradaki acil düzeltme **G-H4**.

## Nasıl kullanılır (insanlar ve yapay zeka için)

| İşaret | Anlamı |
| :--- | :--- |
| `- [ ] **F1-03** …` | Açık, kimse almadı |
| `- [ ] **F1-03** … — 🚧 Kişi 1 · 2026-12-16 · feat/k1-f1-03-…` | Üzerinde çalışılıyor; başkası almaz |
| `- [x] **F1-03** … — ✅ 2026-12-17 · Kişi 1 · a1b2c3d · PR #47` | Bitti: main'e merge edildi, "Bitti sayılır" kriterlerinin hepsi doğrulandı |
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

---

## G — Sürekli güncellemeler

Oyun henüz çıkmayacak. Bu sürede mevcut sistemlere sürekli yenilik ve düzeltme ekleniyor. Bu bölümün sonu yok: çıkış testi beklenmez, bölüm kapanmaz.

### Maddeler

### Acil düzeltmeler
<!-- G-Hm biçiminde eklenir -->
