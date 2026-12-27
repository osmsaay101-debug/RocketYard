#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "SmeltingFurnace.generated.h"

class APC_PrisonerController;
class UCOMP_PrisonerStash;
class UStaticMesh;
class UStaticMeshComponent;
class UPointLightComponent;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class USoundBase;
class ASmeltingBellows;

/**
 * Cave Stone Smelting Furnace with natural rock chimney (placed in Room 1 corner next to Mine Elevator).
 * - [E] with IronOre (G-25: one key): one ore goes from the basket into the furnace and melts by itself in
 *   SmeltDurationSec; more ore, from anyone, waits in line. The metal (1 MetalSupport) goes to the player who put that ore
 *   in. If that player is away, out or has a full basket, the bar waits in the mould.
 * - [E] when MetalSupport(s) wait here hands them all out first.
 * - Fire, roar, smoke, the bellows beside it (a prop, spawned by the furnace) and the pour play on every machine from
 *   replicated state.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingFurnace : public AActor, public IInteractableInterface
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
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

	/** Seconds one ore takes to melt */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting", meta = (ClampMin = "0.1"))
	float SmeltDurationSec = 6.0f;

	/** How many ores fit in the furnace, the melting one included */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting", meta = (ClampMin = "1"))
	int32 MaxQueuedOre = 8;

	/** How near the player must be to get the metal in hand when it is done (cm); farther away it waits here */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting", meta = (ClampMin = "0"))
	float DeliverRange = 800.f;

	/** Ores in the furnace: the first one melts, the others wait in line */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 QueuedIronOre = 0;

	/** Metal nobody took yet */
	UPROPERTY(ReplicatedUsing = OnRep_ReadyMetal, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 ReadyMetalSupports = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	bool IsMelting() const { return QueuedIronOre > 0; }

	/** How far the first ore has melted, 0..1, on this machine's copy of the server clock */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	float GetSmeltProgress() const;

	// ---------------------------------------------------------------- the fire (looks only)

	/** This machine: how hot the fire looks, 0 (out) .. 1 (white hot) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float Heat = 0.15f;

	/** Where the fire settles while ore melts, and alone (embers) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float MeltHeat = 0.7f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float IdleHeat = 0.15f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float HeatRisePerSec = 0.5f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float HeatFallPerSec = 0.09f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	ASmeltingBellows* GetBellows() const { return Bellows; }

	/** Test / admin hook (server): put Count iron ore in the furnace without a basket; its metal waits here */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_QueueOre(int32 Count);

	/** This machine (tests): the light's current intensity, and "done" rings played here */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	float GetFireLightIntensity() const;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 LocalSmeltDoneFx = 0;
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

	/** Smoke from the chimney while ore melts (null: code smoke) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> ChimneySmokeNiagara;

	/** The fire's roar, rises with Heat (null: procedural) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> FireRoarSound;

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
	void OnRep_ReadyMetal();

	/** Server world time when the first ore began to melt */
	UPROPERTY(Replicated)
	double SmeltStartServerTime = 0.0;

	/** Bars poured so far: a step up plays the pour on every machine */
	UPROPERTY(ReplicatedUsing = OnRep_SmeltsDone)
	int32 SmeltsDone = 0;
	UFUNCTION()
	void OnRep_SmeltsDone();

private:
	/** Server: one ore goes in (By: who gets its metal, may be null) */
	void ServerAddOre(APC_PrisonerController* By);
	/** Server: the first ore begins to melt */
	void ServerStartSmelt();
	/** Server timer: the first ore has melted; its metal goes to its player or waits here */
	void ServerFinishSmelt();
	/** Server: the stash of a player who is upright, not locked up and within Range of the furnace (else null) */
	UCOMP_PrisonerStash* FindStashNear(const AController* Player, float Range) const;
	void SetReadyMetal(int32 NewValue);
	/** Server: whose ore each one is, the melting one first (same length as QueuedIronOre) */
	TArray<TWeakObjectPtr<APC_PrisonerController>> OreOwners;
	FTimerHandle SmeltTimer;
	bool JustJoined() const { return !HasAuthority() && GetGameTimeSinceCreation() < 1.0f; }

	void SpawnBellows();
	void RecheckBellowsSpot();
	bool FindBellowsSpot(FVector& OutLoc, FRotator& OutRot) const;
	bool IsBellowsSpotClear(const FVector& At, const TArray<FBox>& Props, float& OutFloorZ) const;
	void GatherNearProps(TArray<FBox>& Out, float Radius) const;
	void PlaySmeltDoneFx();
	/** Molten metal runs from the mouth into a bar on the ground, which glows and cools (cosmetic, every machine) */
	void PlayPourFx();
	void TickPourFx();
	/** Shows the bar on the ground in front of the mouth; returns where it lies */
	FVector PlaceIngot();
	UStaticMeshComponent* MakePourPart(const TCHAR* Name, UStaticMesh* Mesh);
	void SetIngotCooling(float Cool);
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PourStream;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PourIngot;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> PourIngotMID;
	FTimerHandle PourTimer;
	double PourStartTime = 0.0;
	void UpdateFireLook(float DeltaSeconds);
	FVector MouthLocation() const;
	FVector ChimneyTop() const;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> EmberMID;

	float SmokeClock = 0.f;
	float RoarClock = 0.f;
	FTimerHandle BellowsCheckTimer;
	// G-15: the bellows spot is looked at again only a bounded number of times (the cave props wake once)
	int32 BellowsChecksLeft = 40;
	// G-15: one [E] per player per 0.25 s at the furnace
	TMap<TWeakObjectPtr<AController>, double> LastUseBy;
	float EmberClock = 0.f;
};

/**
 * The bellows next to a smelting furnace: a prop that pumps and whooshes on every machine while ore melts.
 * [E] here is [E] at the furnace.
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
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	/** Server: the furnace this bellows blows into */
	void InitForFurnace(ASmeltingFurnace* InFurnace) { Furnace = InFurnace; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	ASmeltingFurnace* GetFurnace() const { return Furnace; }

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
