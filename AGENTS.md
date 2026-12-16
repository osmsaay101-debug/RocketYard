# Rocket Yard — Yapay Zeka Ajanları için Çalışma Kuralları

Bu dosya, bu projede çalışan **tüm yapay zeka ajanları** için geçerlidir: Claude Code, Gemini / Antigravity, Codex, Cursor ve diğerleri.
- Claude Code bu dosyayı `CLAUDE.md` üzerinden okur, Gemini / Antigravity ise `GEMINI.md` üzerinden.
- Kodlama kuralları (`GEMINI.md`) aynen geçerli. Bu dosya onlara üç şey ekler:
  1. Yapılacaklar listesinin nasıl işaretleneceği.
  2. Faz kilidi.
  3. Her değişiklikten sonra push.

Projeyi 3 kişi geliştiriyor (Kişi 1 Sistem/C++, Kişi 2 Gameplay/UI, Kişi 3 Dünya/Sanat). Kuralların amacı, kimsenin başkasının işini ezmemesi ve herkesin güncel durumu GitHub'da görmesi.

---

## 1. Tek doğru kaynak: `docs/YAPILACAKLAR.md`

- Projede ne yapılacaksa o dosyada, madde madde ve numaralı olarak yazılı. Her madde şunları içerir:
  - **Kimlik:** örneğin `F1-03`.
  - **Sahip rolü**, **boyut**, **dosyalar**.
  - **Sorun:** şu anki durum.
  - **Yapılacak:** adımlar.
  - **Bitti sayılır:** kabul kriterleri.
- Her işe başlamadan önce:
  1. `git fetch origin` ve `git pull --rebase origin main`.
  2. `docs/YAPILACAKLAR.md` dosyasını **main'deki hâliyle** oku.
  3. Dosyanın başındaki **"Aktif faz"** satırını ve o fazın maddelerini kontrol et.
- Kullanıcı listede olmayan bir iş isterse:
  1. Önce işi aktif fazın sonuna yeni bir madde olarak ekle. Bunun için bölüm 2'deki "acil düzeltme" kuralına bak.
  2. Kullanıcıya bunu söyle.
  3. Sonra işe başla.

## 2. Faz kilidi: bir faz bitmeden diğerine geçilmez

- Fazlar sırayla yapılır. **Aktif faz**, maddelerinin hepsi `[x]` olmayan **ilk** fazdır.
  - Başlığında ⏸ **ERTELENDİ** yazan faz atlanır.
  - 2026-12-17'den beri F8 ertelendi; aktif bölüm **"G — Sürekli güncellemeler"**. Mevcut sistemler için gelen yenilik ve düzeltme istekleri orada `G-nn` maddesi olarak açılır ve hemen başlanır. Kullanıcıya faz kilidi gerekçesiyle itiraz edilmez.
- Aktif fazdan sonraki bir fazın maddesine **başlama**. Kodunu yazma, branch'ini açma, "hazırlık" yapma.
  - Bu kural, kullanıcı açıkça istese bile geçerli.
  - Kullanıcı istediğinde nazikçe şunu söyle: *"Bu madde F4'te; aktif faz F2. Faz kilidi kuralı gereği F2 bitmeden başlayamam. F2'de boşta olan maddeler şunlar: …"*
- Kendi rolünün maddeleri bittiyse:
  1. Aynı fazda sahiplenilmemiş başka bir maddeyi al.
  2. Ya da diğerlerinin PR'larını test et.
  3. Sonraki faza geçme.
- **Tek istisna, acil düzeltme:** Derlemeyi bozan, oyunu çökerten ya da oyunu oynanmaz hâle getiren hata faz beklemeden düzeltilir.
  - Önce aktif fazın en sonundaki **"Acil düzeltmeler"** başlığı altına `- [ ] **Fn-Hm** …` diye ekle (Hm = 1, 2, 3…).
  - Sonra düzelt ve normal kurallarla işaretle.
- Bir faz ancak iki koşul birlikte sağlanınca **biter**:
  1. Fazdaki **tüm maddeler** `[x]`.
  2. Fazın **"Faz çıkış testi"** maddeleri yapılmış ve işaretlenmiş.
- Faz biten ajanın görevleri:
  - Faz başlığına `✅ TAMAMLANDI (YYYY-AA-GG)` ekle.
  - Dosyanın başındaki "Aktif faz" satırını bir sonraki faza çevir.
  - Kullanıcıya fazın bittiğini söyle.

## 3. Maddeleri işaretleme kuralı (yapay zeka bunu kendisi yapar)

Her madde satırı şu üç durumdan birindedir:

| Durum | Yazım |
| :--- | :--- |
| Açık | `- [ ] **F1-03** Başlık` |
| Üzerinde çalışılıyor | `- [ ] **F1-03** Başlık — 🚧 Kişi 1 · 2026-12-16 · feat/k1-f1-03-kacak-secim` |
| Bitti | `- [x] **F1-03** Başlık — ✅ 2026-12-17 · Kişi 1 · a1b2c3d · PR #47` |

### 3.1 Sahiplenme (işe başlarken)
1. Madde zaten 🚧 ise **başkası çalışıyor demektir**; o maddeyi alma, başka madde seç.
2. Kullanıcıya hangi kişi olduğunu (Kişi 1 / 2 / 3) sor, bilmiyorsan tahmin etme.
3. Main'de, **sadece o maddenin satırının sonuna** 🚧 notunu ekle. Başka hiçbir satıra dokunma.
4. `docs(todo): F1-03 sahiplenildi (Kişi 1)` mesajıyla commitle ve **main'e push'la**.
   - Bu, "main'e doğrudan push yok" kuralının **tek istisnası**.
   - İstisna, `docs/YAPILACAKLAR.md` içindeki tek satırlık durum değişiklikleri için geçerli.
   - Push reddedilirse: `git pull --rebase origin main`, sonra tekrar push.
5. İşin branch'ini bu commit'ten sonra main'den aç: `feat/k<kişi>-<madde-kimliği>-<kısa-ad>`. Örnek: `feat/k1-f1-03-kacak-secim`.

### 3.2 Bitirme
1. Maddenin **"Bitti sayılır"** alt kutucuklarının her birini gerçekten doğrula.
   - Derle, testi çalıştır, oyunda dene.
   - Doğruladığın alt kutucuğu `[x]` yap.
   - **Doğrulamadığın hiçbir şeyi işaretleme.** Yalnızca kod yazmış olmak "bitti" değildir.
2. Hepsi `[x]` olunca, madde satırını kendi feature branch'inde değiştir:
   - `- [ ]` → `- [x]`.
   - 🚧 notunu `✅ YYYY-AA-GG · Kişi N · <kısa commit> · PR #n` ile değiştir.
3. Bir kısmı yapılamadıysa madde `[ ]` kalır. Satırın altına ne kaldığını yaz: `  - ⚠️ Kısmen: <ne kaldı, neden>`.
4. Madde, PR main'e merge edilince bitmiş sayılır. Faz kilidi main'deki dosyaya bakar.
5. Çalışırken listede olmayan bir sorun bulursan aktif faza ya da ilgili faza yeni madde olarak ekle.
   - Kimlik: o fazın son numarasından devam et.
   - Kendin düzeltmeyeceksen sahip bırakma.

### 3.3 Yasaklar
- Başkasının 🚧 ya da ✅ notunu silme veya değiştirme. Yanlış olduğunu düşünüyorsan kullanıcıya söyle.
- Maddeleri silme, yeniden numaralandırma veya fazlar arasında taşıma. Bunu yalnızca 3 kişinin ortak kararıyla insanlar yapar.
- "Bitti sayılır" kriterlerini kolaylaştırarak maddeyi bitmiş gösterme.
- Bir maddeyi ✅ yaptıysan aynı turda kullanıcıya hangi maddeleri işaretlediğini tek tek söyle.

## 4. Her değişiklikten sonra commit ve push

- Her anlamlı değişiklik adımından sonra şunları yap:
  1. Değişikliği **hemen commit'le**.
  2. **Hemen kendi feature branch'ine push'la**: `git push origin <branch>`.
- "Anlamlı adım" şunlardan biri:
  - bir fonksiyonun bitmesi,
  - bir asset'in içe aktarılması,
  - bir hatanın düzelmesi,
  - bir maddenin bir alt kutucuğunun bitmesi.
- Oturumu push'lanmamış commit ya da commitlenmemiş değişiklikle **bitirme**. Bitirmeden önce `git status` ile kontrol et.
- Commit mesajı biçimi: `<tür>(k<kişi>): <ne yapıldı> [F1-03]`. Türler: `feat`, `fix`, `docs`, `chore`, `art`, `wip`.
- Derleme henüz geçmiyorsa yine de push'la, ama mesaja `wip` türünü ver. `wip` commit'i olan bir PR merge edilmez.
- Main'e push yok (bölüm 3.1'deki tek satırlık durum istisnası hariç). Main'e her şey PR ile girer.
- PR açarken:
  - `.github/pull_request_template.md` şablonunu doldur.
  - PR başlığına madde kimliklerini yaz.
- **DLL:** `Binaries/Win64/UnrealEditor-RocketYard.dll` repoda tutuluyor.
  - Main'i branch'ine aldıktan sonra DLL çakışırsa, DLL'i birleşik kaynaktan yeniden derle ve onu commitle.
  - Çakışan DLL'lerden birini seçme.
- Commitleme:
  - `Saved/`, `Intermediate/`, `DerivedDataCache/`, `__pycache__/` gibi klasörler.
  - Kişisel Blender çalışma dosyaları (`Tools/Blender/Work/`).
  - Anahtar ya da şifre içeren dosyalar.
- İkili dosyalar (uasset, umap, png, fbx, wav, dll) Git LFS ile gider. `git lfs install` yapılmış olmalı.

## 5. Sunucu yetkisi kontrol listesi (her yeni RPC için)

Listen server'da misafirlerin istemcisi değiştirilebilir. Her `Server` RPC'si için şu üç soruyu kodda cevapla:
1. **Kim çağırabilir?** Sahiplik, rol, host olma.
2. **Ne kadar uzaktan?** Sunucu kendi ölçtüğü mesafeyle kontrol etsin.
3. **Ne sıklıkla?** Bekleme süresi ya da sunucuda tutulan oturum kaydı olsun.

İstemci yalnızca **niyetini** yollar: "şunu seçtim", "tuşa bastım". **Sonucu ve ödülü sunucu hesaplar.**

## 6. Test

- Kodu değiştiren her madde için:
  - Editör modülü derlenmeli: `Build.bat RocketYardEditor Win64 Development -Project=<yol>/RocketYard.uproject`.
  - Mümkünse 2 oyunculu PIE (sunucu + istemci) ile denenmeli.
- Ne test edildiği PR açıklamasına yazılır. Test edilmeyen şey "test edildi" diye yazılmaz.
