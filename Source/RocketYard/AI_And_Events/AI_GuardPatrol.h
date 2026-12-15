#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;
class UAnimSequence;
class UStaticMeshComponent;
class UPointLightComponent;
class USpotLightComponent;
class USoundBase;
class UMaterialInterface;

/** What a standing guard is busy with; picks the clip on every machine */
UENUM()
enum class EGuardAct : uint8
{
	None,
	Watch,
	Point,
	Search,
	Inspect
};

/** Which part of the island a guard looks after, decided by where the map placed them */
enum class EGuardPost : uint8
{
	Bridge,
	Dorm,
	Road
};

/**
 * Day: patrol, and pat down prisoners with high suspicion. Evening: man the checkpoints and send everyone to the dorm.
 * Night: curfew patrol with a lamp. Runners and attackers are chased and tased; whoever is caught red-handed goes to solitary.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AAI_GuardPatrol : public ACharacter, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AAI_GuardPatrol();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** A bribe ends a pat-down or lowers suspicion; with a clean record the guard just talks */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	static AAI_GuardPatrol* FindNearest(const UWorld* World, const FVector& Location, float MaxDistance);

	UPROPERTY(ReplicatedUsing = OnRep_IsAlerted, BlueprintReadOnly, Category = "RocketYard|Guard")
	bool bIsAlerted = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightConeHalfAngleDegrees = 35.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightDistance = 1200.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	TArray<FVector> PatrolWaypoints;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PatrolMoveSpeed = 240.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float ChaseMoveSpeed = 410.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float WaypointPauseSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseRange = 195.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseMaxHeightDiff = 150.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseStunDuration = 3.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float NightSpotSuspicionPerSecond = 15.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	/** F2-09: 3D distance, <= TaseMaxHeightDiff, and ECC_Visibility line-of-sight check before tasing. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanTasePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	bool PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	void ProvokeByPrisoner(ACH_Prisoner* Offender);

	/** Server: send the guard to a place (sabotaged fuse box, evening gate, a brawl) and keep them busy there for HoldSeconds */
	void DirectToLocation(const FVector& TargetLoc, float HoldSeconds, const FVector& LookAt, EGuardAct ArrivalAct = EGuardAct::Inspect);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTaserZap();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTripAndFall();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayStandUp();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UStaticMeshComponent> TaserMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> TaserBaseMaterial;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UPointLightComponent> TaserSparkLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Audio")
	TObjectPtr<USoundBase> TaserSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> IdleAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> WalkAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> RunAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> TripAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> StandUpAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> TaseAnim;

	/** Standing clips, indexed by EGuardAct */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TArray<TObjectPtr<UAnimSequence>> ActAnims;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<USpotLightComponent> ChestLamp;

private:
	UFUNCTION()
	void OnRep_IsAlerted();

	UPROPERTY(Replicated)
	EGuardAct Act = EGuardAct::None;

	EGuardPost Post = EGuardPost::Road;
	FVector HomeLocation = FVector::ZeroVector;

	FVector DirectedTargetLocation = FVector::ZeroVector;
	FVector DirectedLookAt = FVector::ZeroVector;
	EGuardAct DirectedAct = EGuardAct::Inspect;
	float DirectedTimer = 0.f;
	float DirectedTravelTimer = 0.f;

	// Pat-down
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> FriskTarget;
	bool bSearching = false;
	float FriskTimer = 0.f;
	float FriskCooldown = 0.f;
	float ShoutCooldown = 0.f;
	FVector FriskSpot = FVector::ZeroVector;

	// Walking
	FVector MoveGoal = FVector::ZeroVector;
	float BestGoalDistance = 0.f;
	float NoProgressTimer = 0.f;
	float AttackAnimTimer = 0.f;

	EDayPhase GetPhase() const;
	void TickChase(float DeltaSeconds);
	void TickFrisk(float DeltaSeconds);
	void TickDirected(float DeltaSeconds);
	void TickDuty(float DeltaSeconds);
	void LookForPrisoners(float DeltaSeconds);
	void BeginFrisk(ACH_Prisoner* Prisoner);
	void EndFrisk(float Cooldown);
	void StopChase();

	/** Walks straight at the goal, stepping around whatever is in the way. Returns true on arrival. */
	bool WalkTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds);
	void FaceTowards(const FVector& Location, float DeltaSeconds);
	void HoldPost(const FVector& Spot, const FVector& LookAt, float DeltaSeconds);
	static void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Message, ENotifySeverity Severity = ENotifySeverity::Info);

	void RefreshTaserVisuals();
	void UpdateLocomotionAnimation();
	void SnapToGroundSafe();

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ActiveLocomotionAnim;

	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> ChaseTarget;

	int32 CurrentWaypointIndex = 0;
	float WaypointPauseTimer = 0.f;
	float ChaseGiveUpTimer = 0.f;
	float TaseCooldownTimer = 0.f;
	float TaserFlashTimer = 0.f;
	float NextTripCheckTimer = 4.2f;
	float TripPhaseTimer = 0.f;
	float StandUpPhaseTimer = 0.f;
	bool bHasTrippedThisChase = false;
};
