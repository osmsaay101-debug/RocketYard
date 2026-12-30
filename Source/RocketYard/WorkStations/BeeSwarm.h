// Rocket Yard - G-342: the wild beehive on some trees and its bees. Careful blows leave it whole (it comes down with the tree and can be
// thrown), hard ones bring the bees out: they run after somebody until he is in the sea or they have had enough. A sting makes him
// hop, it never hurts. A hive that is thrown opens where it comes down, a guard runs from the bees like everybody else.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "BeeSwarm.generated.h"

class ACH_Prisoner;
class AChoppableTree;
class APawn;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;

/** The one row ("Default") of DT_Bees */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYBeeRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	/** This part of the trees carries a hive (rolled when the game starts and whenever a tree has grown again) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hive") float NestChance = 0.17f;
	/** The bees come out at this much anger. A blow of the axe beside the sparkle and a second of the saw make so much of it, a blow on the sparkle none */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hive") float Limit = 3.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hive") float BlowAnger = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hive") float SawAnger = 3.f;
	/** ... so much of it goes away every second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hive") float Calm = 0.45f;

	/** They follow somebody for so long (seconds): out of a tree, out of a hive that was thrown */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float ChaseSeconds = 14.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float ThrownSeconds = 13.f;
	/** They gather for a moment before they set out: the head start */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float GatherSeconds = 1.1f;
	/** cm/s; a prisoner sprints at 640 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float Speed = 575.f;
	/** Out of a thrown hive they look for somebody this near (cm); the one who threw it only when there is nobody else */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float FindReach = 900.f;
	/** Whoever comes this near to them while they follow somebody else gets them instead, but not twice within SwitchRest seconds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float SwitchReach = 160.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Swarm") float SwitchRest = 3.f;

	/** They sting from this near (cm), so often (seconds); he hops so fast to the side and up (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float StingReach = 130.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float StingEvery = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float HopSide = 210.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float HopUp = 240.f;
	/** A guard who was stung runs away from them for so long (seconds), so fast (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float GuardSeconds = 3.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Sting") float GuardSpeed = 430.f;

	static const FRYBeeRulesRow& Get();
};

/** How angry a hive is: only arithmetic, every machine asks it with its own copy of the two numbers */
struct ROCKETYARD_API FRYHiveMood
{
	float Anger = 0.f;
	double Since = 0.0;

	float At(double Now, float Calm) const { return FMath::Max(0.f, Anger - Calm * static_cast<float>(FMath::Max(0.0, Now - Since))); }
	void Add(double Now, float More, float Calm)
	{
		Anger = At(Now, Calm) + FMath::Max(0.f, More);
		Since = Now;
	}
};

/** The hive that hangs on a tree */
UCLASS(NotPlaceable)
class ROCKETYARD_API ABeeNest : public AActor
{
	GENERATED_BODY()

public:
	ABeeNest();

	/** Server: rolls whether this tree carries a hive, and hangs one there (null: none). bSurely: without the roll */
	static ABeeNest* Hang(AChoppableTree* Tree, bool bSurely = false);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: a blow of the axe, a bite of the saw, and the tree goes down. After any of them it may be gone */
	void OnBlow(ACH_Prisoner* Chopper, bool bOnSparkle);
	void OnSaw(ACH_Prisoner* Sawyer, float Seconds);
	void OnFell(ACH_Prisoner* Chopper);

	/** 0 = quiet, 1 = they come out */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Bees")
	float GetAnger() const;

private:
	double ServerNow() const;
	void Annoy(ACH_Prisoner* Who, float More, const TCHAR* Hint);
	UFUNCTION()
	void OnRep_Anger();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Bees") TObjectPtr<USceneComponent> Hook;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Bees") TObjectPtr<UStaticMeshComponent> Hive;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Bees") TObjectPtr<UInstancedStaticMeshComponent> Bees;

	UPROPERTY(ReplicatedUsing = OnRep_Anger) float Anger = 0.f;
	UPROPERTY(Replicated) float AngerSince = 0.f;

	/** Server: he has been told what hangs there */
	TArray<TWeakObjectPtr<ACH_Prisoner>> Told;
	bool bWarned = false;
	float Swing = 0.f;
	float SwingSpeed = 0.f;
	double NextHum = 0.0;
	bool bNear = false;
};

/** Bees that run after somebody */
UCLASS(NotPlaceable)
class ROCKETYARD_API ABeeSwarm : public AActor
{
	GENERATED_BODY()

public:
	ABeeSwarm();

	/** Server: out of a hive on a tree, after this one */
	static ABeeSwarm* After(UWorld* World, const FVector& Where, APawn* Who);
	/** Server: out of a hive that By has thrown, after whoever is near */
	static ABeeSwarm* Burst(UWorld* World, const FVector& Where, const ACH_Prisoner* By);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Bees")
	APawn* GetTarget() const { return Target; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Bees")
	bool IsLeaving() const { return bLeaving; }
	/** Tests: how often they have stung */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Bees")
	int32 GetStings() const { return Stings; }

private:
	static ABeeSwarm* Make(UWorld* World, const FVector& Where, float Seconds);
	void ServerTick(float DeltaSeconds);
	void Follow(APawn* Who);
	APawn* FindSomebody(float Reach, const APawn* Except) const;
	bool CanFollow(const APawn* Who) const;
	bool IsWet(const APawn* Who) const;
	void Fly(float DeltaSeconds);
	void Sting();
	void Leave();
	void Draw(float DeltaSeconds);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Sting(APawn* Who);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Bees") TObjectPtr<USceneComponent> Middle;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Bees") TObjectPtr<UInstancedStaticMeshComponent> Bees;

	UPROPERTY(Replicated) FVector_NetQuantize Where;
	UPROPERTY(Replicated) TObjectPtr<APawn> Target;
	UPROPERTY(Replicated) bool bLeaving = false;

	// ---- server
	TWeakObjectPtr<const ACH_Prisoner> Thrower;
	/** Where he ran while they could not see him: they follow the same way round the corner */
	TArray<FVector> Trail;
	float Age = 0.f;
	float Lasts = 14.f;
	float NextSting = 0.f;
	float NextLook = 0.f;
	float SwitchAt = 0.f;
	float WetFor = 0.f;
	bool bSeesHim = false;
	int32 Stings = 0;

	// ---- this machine's eyes
	FVector Shown = FVector::ZeroVector;
	FVector Behind = FVector::ZeroVector;
	float ShownFor = 0.f;
	float Gone = 0.f;
	TArray<FVector> LastAt;
	UPROPERTY(Transient) TObjectPtr<class UAudioComponent> Hum;
};
