---
name: rocketyard-worknode-scaffold
description: >-
  Step-by-step workflow to derive and implement Rocket Yard work stations (Fishing, Mining,
  Forestry, Farming) from AWorkNodeBase with timing-bar minigames, server validation, and
  [E] Deliver vs [F] Stash choice UI. Use when adding or modifying any resource/work node.
---

# Rocket Yard WorkNode Scaffold (`AWorkNodeBase` -> `BP_*`)

Use this skill when building `BP_FishingSpot` (Week 3-4) or deriving Mining, Forestry, and Farming stations (Week 9-12).

## 1. C++ Base Class (`AWorkNodeBase`)
Create `AWorkNodeBase : public AActor` with:
- `bReplicates = true`
- `UBoxComponent` / `USphereComponent` InteractionZone + `UStaticMeshComponent` NodeMesh
- `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly)` `FName WorkNodeId;` (lookup key for `DT_WorkNodeConfig`)
- `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly)` `float MinigameDuration = 3.0f;`
- `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly)` `float NodeCooldownSeconds = 8.0f;`
- `UPROPERTY(ReplicatedUsing=OnRep_NodeState)` `bool bIsOccupied;` and `double CooldownEndServerTime;`
- Blueprint hooks:
  - `UFUNCTION(BlueprintImplementableEvent)` `OnStartMinigame(APawn* Worker);`
  - `UFUNCTION(BlueprintImplementableEvent)` `OnMinigameResolved(bool bSuccess, int32 RewardAmount);`

## 2. Interaction & Minigame Flow (Client -> Server -> Choice UI)
1. **Start:** Player presses `[E]` near `AWorkNodeBase` -> Client calls `Server_TryBeginWork(AWorkNodeBase* Node)`.
2. **Server Checks (`Server_TryBeginWork`):**
   - Distance <= `MaxInteractRange`
   - `!Node->bIsOccupied` and `GetServerWorldTimeSeconds() >= Node->CooldownEndServerTime`
   - `GS_IslandState->CurrentPhase == EIslandPhase::Day` (or allowed phases from `DT_WorkNodeConfig`)
   - Server locks node (`bIsOccupied = true`, stores `ActiveWorker`, `WorkStartTime`) and calls `Client_BeginTimingMinigame(Node, Duration)`.
3. **Client Minigame (`WBP_TimingBar`):**
   - Runs 3-second timing bar locally (smooth 60fps UI, zero per-frame RPCs).
   - Player hits timing zone -> Client sends `Server_SubmitWorkResult(AWorkNodeBase* Node, float NormalizedAccuracy)`.
4. **Server Validation (`Server_SubmitWorkResult`):**
   - Verify `ActiveWorker == SenderPawn` and elapsed server time is plausible (`>= MinExpectedTime`).
   - Roll/compute yield on server (`int32 GoldYield`), release lock, set `CooldownEndServerTime`, and put reward into a **Pending Choice** state on `COMP_PrisonerStash` (prevents duplicate claims).
   - Call `Client_ShowChoicePrompt(GoldYield)`.
5. **Choice Prompt (`WBP_ChoicePrompt`):**
   - `[E] Gardiyana Teslim Et` -> `Server_ResolveWorkChoice(true)` -> adds to `COMP_PrisonerStash::LegalBasket` / `GS_IslandState::CurrentQuotaDeposited`.
   - `[F] Zulaya Sakla` -> `Server_ResolveWorkChoice(false)` -> adds to `COMP_PrisonerStash::HiddenStash` (`COND_OwnerOnly`) + checks stash capacity (upgradeable via Black Market Stash Bag).

## 3. Adding New Work Nodes (Week 9-12)
To add **Mining**, **Forestry**, or **Farming**:
1. Add a row in `DT_WorkNodeConfig` (RowName: `Mining`, `Forestry`, `Farming`) with duration, base yield, suspicion weight, and allowed phases.
2. Create a Blueprint child of `AWorkNodeBase` (e.g., `BP_MiningNode`) — do **not** duplicate C++ networking code.
3. Swap mesh, interaction prompt text, and audio cues (`Cue_WorkStart`, `Cue_WorkSuccess`, `Cue_WorkFail`).
4. Verify in 2-player test: Player A delivers to quota while Player B stashes to hidden inventory without Player A seeing B's stash count.
