#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
#include "CookingSpot.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class USoundBase;
class UNiagaraSystem;

/** The fish on the grill, replicated so everyone near sees it brown, smoke and flip (G-22: copied from the server's rules
 *  of the cook's 2D screen a few times a second) */
USTRUCT(BlueprintType)
struct FRYCookState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") bool bActive = false;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") TObjectPtr<APawn> Cook;
	/** 0: first side on the fire, 1: flipped, second side */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") uint8 Side = 0;
	/** Lifted off the grate (in the tongs or in the air) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") bool bHeld = false;
	/** How done the side on the fire is: 0 raw, 0.7 .. 1.05 golden, past 1.25 burnt */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") float Doneness = 0.f;
	/** The side that looks up */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") float TopDoneness = 0.f;
	/** Where it lies on the grate, 0..1 both ways (the middle is hotter) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") float GrateU = 0.5f;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") float GrateV = 0.5f;
	/** Counts over every cook on this grill: a flip is never missed on a client */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking") int32 Flips = 0;
};

/** Grill fish meat over a burn barrel: well done heals, burnt barely helps */
UCLASS()
class ROCKETYARD_API ACookingSpot : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ACookingSpot();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Cooking; }
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	// What the old needle screen (WBP_PrisonMiniGame) reads; cooking no longer opens it
	float GetCurrentNeedleSpeed() const { return 0.35f; }
	float GetCurrentZoneStart() const { return 0.65f; }
	float GetCurrentZoneWidth() const { return 0.14f; }

	virtual void Tick(float DeltaSeconds) override;

	// ---- G-22: cooked on a 2D task screen (UI/TaskScreen/RYTaskCooking) ----
	// [E] puts the fish meat on the grill and opens the screen; the server's copy of the rules decides. Both sides count.
	// What stands here is the world side: one cook at a time, the meat's price and reward, and the meat, smoke and
	// sizzle the other players see.
	virtual ERYTask TaskGame() const override { return ERYTask::Cooking; }
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual float TactileRange() const override { return PlayRange; }

	UPROPERTY(ReplicatedUsing = OnRep_CookState, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FRYCookState CookState;

	/** How done the side on the fire is (0 raw, golden from 0.7, burnt past 1.25), as last replicated */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cooking")
	float GetDoneness() const { return CookState.bActive ? CookState.Doneness : 0.f; }

	/** Where the meat sits over the barrel, relative to the actor */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FVector GrillOffset = FVector(0.f, 0.f, 126.f);

	/** The barrel's rim, where the grate's two legs stand */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float GrillRimHeight = 98.f;

	/** How much a side cooks per second over the hottest coals (golden 0.7 .. 1.05, burnt past 1.25) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float CookSpeed = 0.12f;

	/** A side left on the fire this far is coal: the cook is over */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float CoalDoneness = 1.6f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> MeatMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SizzleSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> SmokeNiagara;

	/** Client: smoke puffs and flips seen here (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking")
	int32 LocalSmokePuffs = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking")
	int32 LocalFlipsSeen = 0;

	/** Server: how the last cook ended (2 perfect, 1 edible, 0 burnt, -1 none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cooking")
	int32 LastServerGrade = -1;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UFUNCTION()
	void OnRep_CookState();
	/** Server: copies what the others see from the rules */
	void SyncCook(const FRYTaskLogic& Logic);
	/** Server: the meat leaves the grill, the next cook may come */
	void ClearGrill();
	/** Server: after curfew the smell brings the nearest guard */
	void SmellAtNight(APC_PrisonerController* PC);
	void UpdateCookVisuals(float DeltaSeconds);

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Meat;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Pan;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> MeatMid;

	TWeakObjectPtr<APC_PrisonerController> TactileCook;
	float SmokeTimer = 0.f;
	float SizzleTimer = 0.f;
	float FlipAnim = 0.f;
	int32 SeenFlips = 0;
	/** Server: until the next copy */
	float SyncTimer = 0.f;
	/** This machine: the replicated values, smoothed */
	float ShownDoneness = 0.f;
	float ShownLift = 0.f;
	FVector2D ShownGrate = FVector2D(0.5f, 0.5f);
};
