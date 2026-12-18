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

/** G-15: the fish on the grill, replicated so everyone sees it brown, smoke and flip */
USTRUCT(BlueprintType)
struct FRYCookState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly) bool bActive = false;
	UPROPERTY(BlueprintReadOnly) TObjectPtr<APawn> Cook;
	/** 0: first side on the fire, 1: flipped, second side */
	UPROPERTY(BlueprintReadOnly) uint8 Side = 0;
	/** First side's grade once flipped: 2 perfect, 1 edible, 0 burnt */
	UPROPERTY(BlueprintReadOnly) uint8 FirstGrade = 0;
	/** Server time this side went on the fire, and how fast it cooks */
	UPROPERTY(BlueprintReadOnly) double SideStartServerTime = 0.0;
	UPROPERTY(BlueprintReadOnly) float Speed = 0.35f;
	UPROPERTY(BlueprintReadOnly) float ZoneStart = 0.65f;
	UPROPERTY(BlueprintReadOnly) float ZoneWidth = 0.14f;
	UPROPERTY(BlueprintReadOnly) int32 Flips = 0;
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
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	float GetCurrentNeedleSpeed() const { return CurrentNeedleSpeed; }
	float GetCurrentZoneStart() const { return CurrentZoneStart; }
	float GetCurrentZoneWidth() const { return CurrentZoneWidth; }

	virtual void Tick(float DeltaSeconds) override;

	// ---- G-15: cook on the grill, first person ----
	// [E] puts the fish meat on the grill. It browns on the server's clock (raw -> golden -> burnt, the same needle the
	// old screen showed, now the meat's colour and smoke); LMB flips it, and LMB again takes it off. Both sides count.
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual FText TactileHint() const override;
	/** G-18: the meat on the grill for the HUD (doneness raw -> golden -> burnt with the perfect band, the side) */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	UPROPERTY(ReplicatedUsing = OnRep_CookState, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FRYCookState CookState;

	/** How done the side on the fire is (0 raw .. 1+ burnt), on this machine's view of the server clock */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cooking")
	float GetDoneness() const;

	/** Where the meat sits over the barrel, relative to the actor */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	FVector GrillOffset = FVector(0.f, 0.f, 126.f);

	/** The barrel's rim, where the grate's two legs stand */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float GrillRimHeight = 98.f;

	/** A side left on the fire this far past the zone is coal: it comes off by itself */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cooking")
	float AutoRemoveDoneness = 1.35f;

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
	struct FCookingAttempt
	{
		double StartTime = 0.0;
		float NeedleSpeed = 0.35f;
		float ZoneStart = 0.65f;
		float ZoneWidth = 0.14f;
	};

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Replicated)
	float CurrentNeedleSpeed = 0.35f;

	UPROPERTY(Replicated)
	float CurrentZoneStart = 0.65f;

	UPROPERTY(Replicated)
	float CurrentZoneWidth = 0.14f;

	TMap<TWeakObjectPtr<const APC_PrisonerController>, FCookingAttempt> ActiveAttempts;

	UFUNCTION()
	void OnRep_CookState();
	uint8 GradeOf(float Doneness) const;
	void FinishTactileCook(APC_PrisonerController* PC, uint8 SecondGrade);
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

	// G-18, the cook's machine: when the HUD last saw the meat flipped (cosmetic only)
	mutable int32 HudFlips = -1;
	mutable double HudFlipTime = -100.0;
};
