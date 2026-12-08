# Rocket Yard — Global Plugin Rules (`rocketyard-ue5-kit`)

These rules apply when developing **Rocket Yard** in Unreal Engine 5 (`UE 5.4.4` or `UE 5.5.x`, C++ First Person + Blueprint hybrid, 10-player Steam Listen Server).

## 1. Authority & Replication Rules
- **Server-Only State:** Phase progression (`Day 5m -> EveningRollCall 2m -> Night 3m -> LateNight 2m`), quota accounting, guard inspection, haggling outcomes, snitch rewards/penalties, black market purchases, and rocket build stage transitions MUST run on the **Server** (`HasAuthority()`).
- **Hidden Stash Privacy (`COMP_PrisonerStash`):**
  - Replicate the **Legal Basket** (`LegalGold` / quota contribution) to all clients (or via `GS_IslandState`).
  - Replicate the **Hidden Stash** (`HiddenStashItems`, `BlackMarketTokens`) strictly with `COND_OwnerOnly` (`DOREPLIFETIME_CONDITION(..., COND_OwnerOnly)`). Other clients must never receive another prisoner's hidden stash in replicated memory.
- **RPC Validation:** Every `Server_*` RPC invoked by players (`Server_CompleteWorkNode`, `Server_SubmitHaggleOffer`, `Server_PurchaseBlackMarketItem`, `Server_SnitchPlayer`, `Server_ContributeRocketStage`) MUST validate distance, active phase, cooldowns, and inventory bounds on the server before mutating state.
- **Time-of-Day Sync:** Never replicate sun rotation or sky curves per-tick. Replicate phase enum + server timestamp (`PhaseEndServerTime`) in `GS_IslandState` and interpolate visuals client-side.

## 2. Naming Conventions
- `GM_` GameMode (`GM_PrisonIsland`)
- `GS_` GameState (`GS_IslandState`)
- `COMP_` ActorComponent (`COMP_PrisonerStash`)
- `AWorkNodeBase` / `BP_WorkNode_*` (`BP_FishingSpot`, `BP_MiningNode`, `BP_ForestryNode`, `BP_FarmingNode`)
- `AI_` AI Controller / Character (`AI_GuardPatrol`)
- `BP_` Blueprints (`BP_PirateBoat`, `BP_BlackMarketShip`, `BP_RocketSite`)
- `WBP_` UMG Widgets (`WBP_MainHUD`, `WBP_ChoicePrompt`, `WBP_PirateHaggle`, `WBP_BlackMarket`)

## 3. Team Collaboration & Binary Safety
- Use **Git LFS** for all `.uasset`, `.umap`, `.fbx`, `.glb`, `.blend`, `.wav`, `.png`.
- Use **One File Per Actor (OFPA)** / sub-levels on `Map_Island_Main.umap` so World/3D edits do not lock the entire map.
- Prefer C++ base classes + `UDataAsset` / `UDataTable` configs so Gameplay/UI and 3D team members can add content without editing the same Blueprint.
- **Steam Testing:** `OnlineSubsystemSteam` (`AppId=480`) and `VOIPTalker` proximity voice do **not** work in PIE. Always test multiplayer + voice in **Standalone Game** or **Packaged** builds across separate Steam accounts.
