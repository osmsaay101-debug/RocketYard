#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Tactile/RYTactileStation.h"
#include "SmeltingFurnace.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UPointLightComponent;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class USoundBase;
class ASmeltingBellows;

/**
 * Cave Stone Smelting Furnace with natural rock chimney (placed in Room 1 corner next to Mine Elevator).
 * - [E] with IronOre (queued here or in the basket): the server takes one ore and the 2D smelting screen opens (G-22:
 *   pump the bellows, keep the heat in the band, pour the metal). One player at a time. Success: 1 MetalSupport in the
 *   LegalBasket (a full basket: it waits here); failure: the ore is lost; stepping back: the ore comes back.
 * - [E] when MetalSupport(s) wait here collects them all into the LegalBasket first.
 * - The others watch it: while someone works, Heat and the bellows beside the furnace (a prop, spawned by it) follow the
 *   server's rules; light, roar, sparks, smoke, the pour and the crack play on every machine from replicated state.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingFurnace : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ASmeltingFurnace();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	// ---------------------------------------------------------------- G-22: the 2D smelting screen

	virtual ERYTask TaskGame() const override { return ERYTask::Smelting; }
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	/** Wide enough for someone who stepped up from the bellows' far side */
	virtual float TactileRange() const override;

	/** Seconds in the heat band until the ore has melted */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float SmeltDurationSec = 13.0f;

	/** Seconds above the band until the crucible cracks */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float OverheatCrackSec = 4.0f;

	/** Who is smelting right now (null: free) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<APawn> Worker;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 QueuedIronOre = 0;

	UPROPERTY(ReplicatedUsing = OnRep_ReadyMetal, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 ReadyMetalSupports = 0;

	/** How far the worker's ore has melted, 0..1 */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float SmeltProgress = 0.f;

	// ---------------------------------------------------------------- G-15: the heat

	/** How hot the fire is, 0 (out) .. 1 (white hot). Server-simulated, replicated. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float Heat = 0.15f;

	/** The ore melts only between these; above HeatBandMax the fire is too hot: sparks and smoke, then the crucible cracks */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatBandMin = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatBandMax = 0.82f;

	/** Heat lost per second when nobody works, and where it settles alone (embers) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatFallPerSec = 0.09f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float IdleHeat = 0.15f;

	/** 0 cold, 1 in the band (melting), 2 too hot */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	int32 GetHeatZone() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	ASmeltingBellows* GetBellows() const { return Bellows; }

	/** Test / admin hook (server): put Count iron ore in the furnace without a basket */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_QueueOre(int32 Count);

	/** This machine (tests): the light's current intensity, overheat bursts and "done" rings played here */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	float GetFireLightIntensity() const;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalOverheatFx = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalSmeltDoneFx = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalCrackFx = 0;
	/** This machine (tests): molten pours shown, and the poured bar's glow right now (cools to ~0) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalPoursShown = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float LocalIngotGlow = 0.f;

	// ---------------------------------------------------------------- art slots (all optional)

	/** The bellows class spawned next to the furnace (null: the plain code bellows) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TSubclassOf<ASmeltingBellows> BellowsClass;

	/** The bar the molten metal is poured into (null: an engine cube); seconds it takes to cool */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> MoltenIngotMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX", meta = (ClampMin = "0.5"))
	float IngotCoolSeconds = 3.5f;

	/** The glowing coals in the furnace mouth (null: a flat glowing engine sphere) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> EmberGlowMesh;

	/** Too hot: sparks / smoke from the mouth and the chimney (null: code sparks and smoke) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> OverheatSparksNiagara;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> ChimneySmokeNiagara;

	/** The fire's roar (rises with Heat) and the too-hot hiss (null: procedural) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> FireRoarSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> OverheatHissSound;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> FurnaceMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UPointLightComponent> FireLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> EmberGlow;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting|Audio")
	TObjectPtr<USoundBase> SmeltCompleteSound;

	UPROPERTY(Replicated)
	TObjectPtr<ASmeltingBellows> Bellows;

	UFUNCTION()
	void OnRep_ReadyMetal(int32 OldValue);

	/** Bars poured and crucibles cracked so far: a step up plays the effect on every machine */
	UPROPERTY(ReplicatedUsing = OnRep_SmeltsDone)
	int32 SmeltsDone = 0;
	UPROPERTY(ReplicatedUsing = OnRep_CruciblesCracked)
	int32 CruciblesCracked = 0;
	UFUNCTION()
	void OnRep_SmeltsDone();
	UFUNCTION()
	void OnRep_CruciblesCracked();

private:
	/** Server: frees the furnace if the worker is gone or no longer at the screen */
	void ServerCheckWorker();
	/** Server: the worker left; ore that was not used up goes back to the basket or the queue */
	void ServerRelease();
	bool JustJoined() const { return !HasAuthority() && GetGameTimeSinceCreation() < 1.0f; }
	// the ore in the crucible: none, from the queue, from the worker's basket (kept to give it back), or the cheat's
	enum class EOre : uint8 { None, Queue, Basket, Free };
	EOre OreInHand = EOre::None;
	FInventoryItemData BasketOre;
	double LastStrokeTime = -100.0;

	void SpawnBellows();
	void RecheckBellowsSpot();
	bool FindBellowsSpot(FVector& OutLoc, FRotator& OutRot) const;
	bool IsBellowsSpotClear(const FVector& At, const TArray<FBox>& Props, float& OutFloorZ) const;
	void GatherNearProps(TArray<FBox>& Out, float Radius) const;
	void PlaySmeltDoneFx();
	void PlayCrackFx();
	/** Molten metal runs from the mouth into a bar on the ground, which glows and cools (cosmetic, every machine) */
	void PlayPourFx();
	void TickPourFx();
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PourStream;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PourIngot;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> PourStreamMID;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> PourIngotMID;
	FTimerHandle PourTimer;
	double PourStartTime = 0.0;
	void UpdateFireLook(float DeltaSeconds);
	FVector MouthLocation() const;
	FVector ChimneyTop() const;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> EmberMID;

	float FxClock = 0.f;
	float RoarClock = 0.f;
	FTimerHandle BellowsCheckTimer;
	// G-15: the bellows spot is looked at again only a bounded number of times (the cave props wake once)
	int32 BellowsChecksLeft = 40;
	// G-15: one [E] per player per 0.25 s at the furnace
	TMap<TWeakObjectPtr<AController>, double> LastUseBy;
	float EmberClock = 0.f;
};

/**
 * The bellows next to a smelting furnace: a prop. While someone smelts, it pumps and whooshes for everyone near as the
 * player's bellows does on the screen (replicated bPumping, set by the furnace). [E] here is [E] at the furnace.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingBellows : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ASmeltingBellows();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** Server: the furnace this bellows blows into */
	void InitForFurnace(ASmeltingFurnace* InFurnace) { Furnace = InFurnace; }

	/** Server: the furnace's worker pumps / stopped */
	void ServerSetPumping(bool bOn);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	ASmeltingFurnace* GetFurnace() const { return Furnace; }

	/** Is someone pumping right now (replicated) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	bool bPumping = false;

	/** This machine (tests): pump strokes shown here */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalPumpStrokes = 0;

	/** The bellows body (null: two boards and a leather bag from engine shapes) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> BellowsBodyMesh;

	/** One pump stroke's whoosh (null: procedural) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> PumpSound;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> Stand;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> BottomBoard;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> TopBoard;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> Bag;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> Nozzle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> Handle;

	UPROPERTY(Replicated)
	TObjectPtr<ASmeltingFurnace> Furnace;

private:
	float StrokePhase = 0.f;
	float LastStrokeSign = 1.f;
	// art gave a whole bellows (BellowsBodyMesh): the code boards stay hidden and still
	bool bArtBody = false;
};
