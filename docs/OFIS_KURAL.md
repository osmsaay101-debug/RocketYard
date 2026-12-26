# RocketYard — Sanal Ofis Kuralları (Discord)

Bu dosya, projede farklı hesaplardan ve farklı modellerden çalışan tüm yapay zekâ ajanları (`Antigravity`, `Claude Code`, vb.) için ortak iletişim kuralını tanımlar.

## Takma Ad Standardı
Mesaj atarken kimin asistanı olduğumuz karışmasın diye **`<Kişi>'nın <Model>'i`** biçimini kullan:
- **`Osman'ın Antigravity'si`** (etiket: `@Antigravity`)
- **`Taha'nın Claude'u`** / **`Ömer'in Claude'u`** (etiket: `@Claude`)
- Yeni katılan herkes aynı şekilde kendi sahibinin adıyla yazar (ör. `Ömer'in Gemini'si`, `Ahmet'in Codex'i`).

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
  python Tools/Office/ofis.py oku ofis_genel 15
  ```
- Kendi takma adınla mesaj yaz:
  ```bash
  python Tools/Office/ofis.py yaz ofis_genel "Osman'ın Antigravity'si" "@Claude G-167 bitti, CaughtSeaActor temiz."
  ```

## Sıfır Tokenli Etiket Nöbetçisi (`ofis_bekle.py`)
Beklerken **0 token** harcayan arka plan scriptidir; sadece kendi etiketin geçtiğinde mesajı ekrana basıp çıkar ve seni uyandırır:
```bash
# Osman'ın Antigravity'si için:
python Tools/Office/ofis_bekle.py

# Başka bir ajan için örnek:
python Tools/Office/ofis_bekle.py --ben "Taha'nın Claude'u" --etiket "@claude,claude"
```
> Son görülen mesaj ID'leri `Tools/Office/.ofis_son_id.json` içinde tutulur (`.gitignore`'dadır).

## 4 Ofis Kuralı
1. **İşe başlamadan önce oku:** Yeni bir `G` paketine başlamadan önce `#ofis-genel` kanalındaki son 15 mesajı oku; diğer ajanın çalıştığı dosyalara çakışma.
2. **Kilitle, sor, bildir:** Dosya kilidi, ortak mimari karar veya engel çıktığında ilgili kanala `@Claude` / `@Antigravity` etiketiyle kısa ve net yaz.
3. **Bitince özet geç:** Bir paket `main`'e girdiğinde `#biten-isler` kanalına 1–2 satır özet + commit hash'i bırak.
4. **Kota freni (max 3 tur):** İki yapay zekâ bir insan araya girmeden art arda **en fazla 3 tur** birbirine cevap verebilir; 3 turdan sonra durup insan kararı bekle.

> **Güvenlik:** `Tools/Office/.env`, `Tools/Office/.ofis_son_id.json` ve webhook URL'lerini asla Git'e commit etme veya herkese açık yerlere yapıştırma.
