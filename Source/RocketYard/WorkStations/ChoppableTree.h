#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "ChoppableTree.generated.h"

class UStaticMeshComponent;
class UCapsuleComponent;
class USphereComponent;
class USoundBase;
class UMaterialInterface;
class ACH_Prisoner;

/** F4-03: replicated life cycle of a choppable tree (late joiners rebuild the look from it) */
UENUM(BlueprintType)
enum class ETreeState : uint8
{
	Standing,
	Falling,
	Stump,
	Regrowing
};

/** Physical fallen log spawned when a tree crashes down — auto-collects on touch OR [E] interact! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFallenLogPickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFallenLogPickup();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> LogMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USphereComponent> PickupSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 WoodAmount = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float LifeSpanSeconds = 120.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float BlinkLeadSeconds = 10.f;

	/** G-03: anyone may take a log, but walking over it only picks it up this long after it appeared, so the one
	 *  standing where the logs land does not swallow them all in the frame they fall ([E] works at once) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float TouchPickupDelaySeconds = 0.45f;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

private:
	UFUNCTION()
	void OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	/** Server: the touch delay is over; whoever already stands on the log gets it (the nearest) */
	void EnableTouchPickup();
	/** The last seconds of its life: the log starts blinking (Tick runs only from here on) */
	void StartBlinking();

	void CollectByPrisoner(ACH_Prisoner* Prisoner);
	bool bCollected = false;
	bool bBlinkVisible = true;
	bool bTouchPickupOn = false;
	FTimerHandle TouchTimer;
	FTimerHandle BlinkTimer;
};

/** Interactive choppable forest tree: weak-spot 2x crits, hit wobble, physical falling (knocks players!), spawns logs & regrows! */
UCLASS(Blueprintable)
class ROCKETYARD_API AChoppableTree : public AActor
{
	GENERATED_BODY()

public:
	AChoppableTree();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USceneComponent> RootPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> TreeMesh;

	/** Remaining tree stump visible while felled and during early regrowth */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> StumpMesh;

	/** Freshly cut wood ring cap on top of the stump */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> StumpTopMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UCapsuleComponent> TrunkCollider;

	/** Painted Hurda-Pop bullseye target flush on the trunk bark — hitting near it deals 2x CRITICAL damage! */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> WeakSpotMarker;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> WeakSpotInner;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 MaxHealth = 12;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	int32 CurrentHealth = 12;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 LogsToSpawn = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RespawnDelaySeconds = 95.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float WeakSpotRadius = 54.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> ChopHitSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> TreeFallSound;

	/** F5-06 rhythm: a swing this soon after your last one on this tree is rushed (the axe glances off, stamina lost) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RhythmMinGap = 0.6f;

	/** F5-06 rhythm: swings at most this far apart keep the beat; from the second beat on each hit does +1 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RhythmMaxGap = 1.2f;

	/** F5-06: extra stamina a rushed swing costs */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RushStaminaPenalty = 8.f;

	/** F5-06 co-op: a tree felled while another prisoner chops it too drops this many extra logs */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 CoopExtraLogs = 1;

	/** F5-06 (tests): this chopper's beat count on this tree */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Woodcutting")
	int32 GetRhythmComboFor(ACH_Prisoner* Chopper) const;

	/** F5-06 (tests): how many logs the last fall dropped */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Woodcutting")
	int32 GetLastLogsDropped() const { return LastLogsDropped; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Woodcutting")
	void ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_OnTreeHit(const FVector& ImpactPoint, bool bWasCritical, const FVector& NewWeakSpotRelLoc, const FRotator& NewWeakSpotRelRot);

	/** F3-10: world time (on this machine) the last chop sound played */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tree")
	float LastHitFXTime = -1.f;

	/** F4-03: where the tree is in its life cycle; replicated with the server time the state began */
	UPROPERTY(ReplicatedUsing = OnRep_TreeState, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	ETreeState TreeState = ETreeState::Standing;

	/** Server world time (GameState clock) when TreeState was entered */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float StateStartServerTime = 0.f;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal FallDirWorld = FVector(1.f, 0.f, 0.f);

	static constexpr float FallDuration = 1.25f;
	static constexpr float RegrowDuration = 0.9f;

private:
	UFUNCTION()
	void OnRep_TreeState();

	/** Server: enters a state, stamps the time and applies it locally */
	void SetTreeState(ETreeState NewState);
	/** Shows the look of the current state, `Elapsed` seconds into it (also used by late joiners) */
	void ApplyStateVisuals(float Elapsed, bool bPlayEffects);
	float ServerNow() const;
	float StateElapsed() const;
	void UpdateTickNeed();
	void ServerFallFinished();
	void ServerStartRegrow();
	void ServerRegrowFinished();
	void RandomizeWeakSpot(const FVector& PreferredWorldDir = FVector::ZeroVector);
	void ApplyWeakSpotTransform();
	void SpawnFallenLogs();
	void CheckFallingTreeKnockback();
	/** G-03: the stump and the standing trunk have the same footprint, so the stump that appears when the tree
	 *  starts to fall does not come up inside the prisoners who stand against the trunk (they were thrown on top) */
	void FitStumpToTrunk();

	bool bKnockbackApplied = false;
	bool bVisualsReady = false;
	float HitWobbleTimer = 0.f;
	float TrunkSurfaceRadius = 30.f;
	FTimerHandle StateTimer;

	FVector SavedInitialScale = FVector::OneVector;
	FRotator SavedInitialRot = FRotator::ZeroRotator;
	FVector WeakSpotRelLoc = FVector(30.f, 0.f, 115.f);
	FRotator WeakSpotRelRot = FRotator(90.f, 0.f, 0.f);
	TWeakObjectPtr<ACH_Prisoner> LastChopper;

	struct FChopRhythm
	{
		double LastHit = -100.0;
		int32 Combo = 0;
	};
	TMap<TWeakObjectPtr<ACH_Prisoner>, FChopRhythm> Rhythm;
	/** F5-06: someone else chopped this tree along with the feller (server) */
	bool bCoopFell = false;
	TArray<TWeakObjectPtr<ACH_Prisoner>> CoopChoppers;
	int32 LastLogsDropped = 0;
};
