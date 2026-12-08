---
name: rocketyard-architecture
description: >-
  Rocket Yard UE5 multiplayer architecture, naming conventions, server-authoritative RPC validation,
  COND_OwnerOnly stash replication, and 3-person Git LFS/OFPA workflow. Use when designing, writing,
  or reviewing any Rocket Yard C++ class, Blueprint, GameMode, GameState, Component, or RPC.
---

# Rocket Yard Architecture & Networking Rules

Use this skill for every Rocket Yard gameplay, multiplayer, AI, or data-modeling task.

## 1. Team & Ownership Boundaries
- **Person 1 (Systems & Multiplayer / C++):** `GM_PrisonIsland`, `GS_IslandState`, Steam Listen Server (`Max 10`) + `VOIPTalker` proximity voice, `COMP_PrisonerStash`, `AWorkNodeBase`, `AI_GuardPatrol`, RPC validation & replication.
- **Person 2 (Gameplay, Blueprint & UI):** `BP_FishingSpot` and work nodes derived from `AWorkNodeBase`, timing-bar minigames, `WBP_MainHUD`, `WBP_ChoicePrompt`, `WBP_PirateHaggle`, `WBP_BlackMarket`, SFX/MetaSounds.
- **Person 3 (World, 3D Assets & Atmosphere):** `Map_Island_Main.umap` (~400x400m Schedule 1 scale: Yard/Cellblock, Dock, Night Cove, Secret Cave), low-poly/stylized models, day-night lighting, animations.

## 2. Mandatory Naming Prefixes
| Prefix / Class | Example | Owner |
| :--- | :--- | :--- |
| `GM_` | `GM_PrisonIsland` | C++ base + BP child if needed |
| `GS_` | `GS_IslandState` | C++ + Replicated properties |
| `COMP_` | `COMP_PrisonerStash` | C++ `UActorComponent` |
| `AWorkNodeBase` | `BP_FishingSpot`, `BP_MiningNode` | C++ base, BP variants |
| `AI_` | `AI_GuardPatrol` | C++ / BT + AI Perception |
| `BP_` | `BP_PirateBoat`, `BP_BlackMarketShip`, `BP_RocketSite` | C++ base + BP visuals |
| `WBP_` | `WBP_MainHUD`, `WBP_ChoicePrompt`, `WBP_PirateHaggle`, `WBP_BlackMarket` | UMG / CommonUI |

## 3. Authority & Replication Matrix
| System | Authority | Replication Strategy | Critical Security Rule |
| :--- | :--- | :--- | :--- |
| Phase Timer (`Day 5m -> EveningRollCall 2m -> Night 3m -> LateNight 2m`) | Server (`GM_PrisonIsland`) | Replicate `CurrentPhase`, `CurrentDay`, `PhaseEndServerTime` in `GS_IslandState` | Never replicate sun rotation per tick; interpolate client-side from `GetServerWorldTimeSeconds()`. |
| Daily Quota & Shared Treasury | Server | Replicate `DailyQuotaTarget`, `CurrentQuotaDeposited`, `SharedTreasury` in `GS_IslandState` | Only server increments quota on verified delivery. |
| `COMP_PrisonerStash` — Legal Basket | Server | Replicated (`DOREPLIFETIME`) | Visible/auditable by game logic. |
| `COMP_PrisonerStash` — Hidden Stash & Black Market Tokens | Server | **`COND_OwnerOnly`** (`DOREPLIFETIME_CONDITION(..., COND_OwnerOnly)`) | Prevents memory-reading cheats from seeing who holds contraband. |
| Guard Patrol & Roll Call Search | Server (`AI_GuardPatrol`) | Patrol state / spotlight replicated; search check server-only | On catch: server clears `HiddenStash`, notifies owner via `Client_NotifyCaught()`, teleports to cell for 60s. |
| `[G] Snitch` Interaction | Server | Server RPC `Server_SnitchPlayer(TargetPlayerState)` | Validate line-of-sight/range, cooldown, and prevent spam/self-snitch. |
| Pirate Haggle (`BP_PirateBoat`) | Server | Only spawns in `Night` phase; `Server_SubmitOffer` validates patience/price | Patience meter & acceptance roll computed strictly on server. |
| Black Market (`BP_BlackMarketShip`) | Server | Docks once per day; `Server_BuyBlackMarketItem(ItemId)` | Verify token balance, item stock, and player proximity to lower-deck shop. |
| Rocket Site (`BP_RocketSite`) | Server | 5 replicated construction stages (`Stage 0..5`) | Trigger island-wide launch alarm (`NetMulticast` or `OnRep_RocketStage`) on stage 5. |
| *Liar's Bar* Dice/Bluff Minigame | Server | Secret dice rolled on server; sent via `Client_ReceiveDiceHand` | Reveal dice to table only on showdown/call-out on server. |

## 4. C++ / Replication Implementation Checklist
1. Always include `"Net/UnrealNetwork.h"` and implement `GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const`.
2. Call `SetIsReplicatedByDefault(true)` in `COMP_PrisonerStash` constructor.
3. For every `Server_*` `UFUNCTION(Server, Reliable, WithValidation)` or checked server RPC:
   - Check `IsValid(InstigatorPawn)` and `FVector::DistSquared(...) <= MaxInteractDistSq`.
   - Check `GS_IslandState->CurrentPhase` allows the action (e.g., Pirate Haggle only during `Night`).
   - Check server-side cooldown timestamps (`GetWorld()->GetTimeSeconds()`).
4. Use `TObjectPtr<T>` for UObject members; never raw pointers on UPROPERTYs.

## 5. 3-Person Git LFS & Binary Safety
- Never edit `Map_Island_Main.umap` without **OFPA / World Partition** or separate streaming sub-levels (`LVL_Yard`, `LVL_Dock`, `LVL_NightCove`, `LVL_Cave`, `LVL_Lighting`).
- Announce binary edits in `#dosya-kilidi` on Discord before opening shared `.uasset` files.
- Store tuning values (fish gold range, haggle patience, rocket part costs, guard speed) in `UDataTable` / `UPrimaryDataAsset`, not hardcoded inside Blueprint graphs.
