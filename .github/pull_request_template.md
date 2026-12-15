## Maddeler
<!-- docs/YAPILACAKLAR.md içindeki madde kimlikleri. Hepsi aktif fazdan ya da o fazın "Acil düzeltmeler" (Fn-Hm) bölümünden olmalı. -->
- Faz: F?
- Maddeler: F?-??
- [ ] Bütün maddeler aktif fazda (faz kilidi), ya da bu bir acil düzeltme (Fn-Hm)

## Ne değişti
-

## Sunucu yetkisi (her yeni veya değişen Server RPC için)
- [ ] Kim çağırabilir? (sahiplik / rol / host) kodda kontrol ediliyor
- [ ] Ne kadar uzaktan? Sunucu kendi ölçtüğü mesafeyi kontrol ediyor
- [ ] Ne sıklıkla? Bekleme süresi veya sunucu oturum kaydı var
- [ ] İstemci sadece niyet yolluyor; sonucu ve ödülü sunucu hesaplıyor
- [ ] Debug/admin RPC'leri yalnızca host'ta çalışıyor ve Shipping'de yok
- [ ] Yeni RPC yok

## Çoğaltma (replication)
- [ ] Yeni durum (state) `Replicated` / `OnRep` ile gidiyor; sonradan katılan oyuncu doğru görüyor (yalnızca Multicast ile gönderilmiyor)
- [ ] Sadece sahibini ilgilendiren veri `COND_OwnerOnly` (zula, stamina gibi)
- [ ] Her karede değişen bir değer çoğaltılmıyor (bitiş zamanı bir kez gönderiliyor)
- [ ] Çoğaltma değişikliği yok

## Proje kuralları (GEMINI.md / AGENTS.md)
- [ ] `Map_Island_Main.umap` değişmedi, ya da değiştiren Kişi 3
- [ ] Başka bir geliştiricinin sınıfındaki public imza bozulmadı (gerekiyorsa arayüz kullanıldı)
- [ ] Yeni sayısal denge değerleri (fiyat, süre, oran, maliyet) koda gömülmedi; `DT_*` tablosunda ya da `UPROPERTY(EditDefaultsOnly)`
- [ ] Branch'te `wip` commit'i yok
- [ ] `Saved/`, `Intermediate/`, `Tools/Blender/Work/`, anahtar veya şifre içeren dosya eklenmedi

## Test
- [ ] Editör modülü derlendi (`RocketYardEditor Win64 Development`)
- [ ] Commitlenen `UnrealEditor-RocketYard.dll` bu branch'in son kaynağından derlendi (main birleştirildiyse birleşik kaynaktan)
- [ ] 2 oyunculu PIE (sunucu + istemci) ile denendi
- [ ] Shipping derlendi (`#if !UE_BUILD_SHIPPING` ya da paketleme ayarına dokunulduysa)
- [ ] Görsel değişiklikler için önce/sonra ekran görüntüsü ya da video eklendi
- Neler denendi, sonuç:
- **Test edilmeyenler** (ve neden):

## Liste
- [ ] `docs/YAPILACAKLAR.md` içinde biten maddeler `[x]` + `✅ tarih · Kişi N · commit · PR #n` ile işaretlendi
- [ ] "Bitti sayılır" kutucuklarından doğrulanmayan işaretlenmedi; kısmen bitenlere `⚠️ Kısmen:` notu yazıldı
- [ ] Çalışırken bulunan yeni sorunlar listeye madde olarak eklendi
- [ ] İlgili `docs/DIKEY_DILIM.md` kriterleri tutturulduysa işaretlendi
