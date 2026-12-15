# Rocket Yard

**1–10 Kişilik Co-op Mahkum Adası, Kaçakçılık, Pazarlık ve Roketle Kaçış Simülasyonu (Unreal Engine 5)**

## Ekip Rolleri
- **Kişi 1 (Sistem & Multiplayer / C++):** `GM_PrisonIsland`, `GS_IslandState`, Steam Lobi, `COMP_PrisonerStash`, `AI_GuardPatrol`, RPC & Replication.
- **Kişi 2 (Gameplay, Blueprint & UI):** İş istasyonları (`BP_FishingSpot`, vb.), `WBP_MainHUD`, `WBP_PirateHaggle`, `WBP_BlackMarket`, ses efektleri.
- **Kişi 3 (Dünya, 3D Asset & Atmosfer):** `Map_Island_Main.umap`, stilize/low-poly modeller, ışıklandırma, gece-gündüz atmosferi, temel animasyonlar.

## Klasör Yapısı
- `Config/` — UE5 proje, Steam OnlineSubsystem (`AppID 480`), Enhanced Input ve GameMode ayarları
- `Source/RocketYard/` — Server-authoritative C++ temel sınıfları (`Core/`, `Player/`, `WorkStations/`, `AI_And_Events/`, `Escape/`)
- `Content/` — Haritalar, Blueprint alt sınıfları, UMG Widget'lar ve 3D varlıklar
- `docs/` — Oyun Tasarım Dokümanı, 16 Haftalık Plan ve Kurulum Rehberi

## Dokümantasyon
- [Kurulum Rehberi (SETUP_GUIDE)](docs/SETUP_GUIDE.md)
- [Oyun Tasarım Dokümanı (GDD)](docs/GDD.md)
- [Uygulama Planı (IMPLEMENTATION_PLAN)](docs/IMPLEMENTATION_PLAN.md)
- [Yapılacaklar Listesi ve Fazlar (YAPILACAKLAR)](docs/YAPILACAKLAR.md)
- [Yapay Zeka Ajan Kuralları (AGENTS.md)](AGENTS.md)
- [Kodlama & AI Kuralları (GEMINI.md)](GEMINI.md)
