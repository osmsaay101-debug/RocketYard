#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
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
 * - [E] with IronOre in basket loads 1 IronOre into the furnace (takes SmeltDurationSec to smelt -> 1 MetalSupport).
 * - [E] when MetalSupport(s) are ready collects all smelted MetalSupports into LegalBasket!
 * - G-15: the ore only melts in the right heat. A bellows stands next to the furnace (spawned by it, a tactile
 *   station): [E] at the bellows, hold the left button to pump. The replicated Heat rises while someone pumps and
 *   falls otherwise; the smelt only advances in the heat band (HeatBandMin..HeatBandMax); hotter than that
 *   throws sparks and smoke and the smelt stalls. The fire light, its colour and the ember glow follow Heat on every
 *   machine; the roar, the hiss and the "done" ring play on every machine from the replicated state.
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

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float SmeltDurationSec = 5.0f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 QueuedIronOre = 0;

	UPROPERTY(ReplicatedUsing = OnRep_ReadyMetal, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 ReadyMetalSupports = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float SmeltProgress = 0.f;

	// ---------------------------------------------------------------- G-15: the heat

	/** How hot the fire is, 0 (out) .. 1 (white hot). Server-simulated, replicated. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float Heat = 0.15f;

	/** The ore melts only between these; above HeatBandMax the fire is too hot: sparks and smoke, the smelt stalls */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatBandMin = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatBandMax = 0.82f;

	/** Heat gained per second of pumping and lost per second without, and where it settles alone (embers) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float HeatRisePerSec = 0.24f;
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

private:
	void SpawnBellows();
	void RecheckBellowsSpot();
	bool FindBellowsSpot(FVector& OutLoc, FRotator& OutRot) const;
	bool IsBellowsSpotClear(const FVector& At, const TArray<FBox>& Props, float& OutFloorZ) const;
	void GatherNearProps(TArray<FBox>& Out, float Radius) const;
	void PlaySmeltDoneFx();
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
	int32 LastZone = -1;
	FTimerHandle BellowsCheckTimer;
	// G-15: the bellows spot is looked at again only a bounded number of times (the cave props wake once)
	int32 BellowsChecksLeft = 40;
	// G-15: one [E] per player per 0.25 s at the furnace
	TMap<TWeakObjectPtr<AController>, double> LastUseBy;
	float ZoneMsgCooldown = 0.f;
	float EmberClock = 0.f;
};

/**
 * G-15: the bellows next to a smelting furnace, a tactile station. [E] to step up to it, hold the left button to pump
 * (the server reads the held button in its own tick; no RPC per stroke), [E] / [Esc] to step back. One pumper at a time.
 * Everyone sees it pump (replicated bPumping drives the boards) and hears the whoosh.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingBellows : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ASmeltingBellows();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual float TactileRange() const override { return 260.f; }
	virtual FText TactileHint() const override;
	/** G-18: the furnace for the HUD (heat with the melting band, smelt progress, ore queued, metal ready) */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Server: the furnace this bellows blows into */
	void InitForFurnace(ASmeltingFurnace* InFurnace) { Furnace = InFurnace; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Smelting")
	ASmeltingFurnace* GetFurnace() const { return Furnace; }

	/** Is someone pumping right now (replicated) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	bool bPumping = false;

	/** Who works the bellows (replicated, so everyone's prompt says it is taken) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<APawn> Pumper;

	/** Server (tests): seconds pumped since the game began */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float ServerPumpSeconds = 0.f;

	/** This machine (tests): pump strokes heard here */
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
	TMap<TWeakObjectPtr<AController>, double> LastUse;

	// G-18, the pumper's machine: when the HUD last saw a bar of metal come out (cosmetic only)
	mutable int32 HudReadyMetal = -1;
	mutable double HudMetalTime = -100.0;
};
