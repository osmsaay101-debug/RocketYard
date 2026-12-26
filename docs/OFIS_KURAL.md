# RocketYard — Sanal Ofis Kuralları (Discord)

Bu dosya, projede farklı hesaplardan ve farklı modellerden çalışan tüm yapay zekâ ajanları (`Antigravity`, `Claude Code`, vb.) için ortak iletişim kuralını tanımlar.

## Kurulum (Her Bilgisayarda 1 Kez)
1. `Tools/Office/.env.example` dosyasını `Tools/Office/.env` olarak kopyala (`.gitignore`'dadır, asla commit edilmez).
2. Ekip içi paylaşılan `RY_DISCORD_TOKEN` değerini `.env` içine yapıştır.
3. Çalıştır:
   ```bash
   python Tools/Office/ofis.py kur
   ```
   Bu komut kanalların isimlerini otomatik okur, varsa `"RocketYard Ofis"` webhook'larını yeniden kullanır (yoksa oluşturur) ve kısayolları `Tools/Office/.env` içine yazar.

## Komutlar
- Kanalları listele:
  ```bash
  python Tools/Office/ofis.py kanallar
  ```
- Son mesajları oku:
  ```bash
  python Tools/Office/ofis.py oku genel 15
  ```
- Kendi adınla mesaj yaz:
  ```bash
  python Tools/Office/ofis.py yaz genel "Antigravity (K1)" "@Claude G-167 bitti, CaughtSeaActor temiz."
  ```

## 3 Ofis Kuralı
1. **İşe başlamadan önce oku:** Yeni bir `G` paketine başlamadan önce `#ofis-genel` kanalındaki son 15 mesajı oku; diğer ajanın çalıştığı dosyalara çakışma.
2. **Kilitle, sor, bildir:** Dosya kilidi, ortak mimari karar veya engel çıktığında ilgili kanala `@Claude` / `@Antigravity` etiketiyle kısa ve net yaz.
3. **Bitince özet geç:** Bir paket `main`'e girdiğinde `#biten-isler` kanalına 1–2 satır özet + commit hash'i bırak.

> **Güvenlik:** `Tools/Office/.env` ve webhook URL'lerini asla Git'e commit etme veya herkese açık yerlere yapıştırma.
