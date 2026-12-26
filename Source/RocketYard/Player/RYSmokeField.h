#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RYSmokeField.generated.h"

class UInstancedStaticMeshComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** One soft quad of smoke: how it is born and what becomes of it (cm, s) */
struct FRYSmokePuff
{
	FVector At = FVector::ZeroVector;
	FVector Speed = FVector::ZeroVector;
	/** Speed lost per second (1/s), and how fast it is lifted (cm/s2) */
	float Drag = 2.f;
	float Rise = 6.f;
	/** It wavers sideways by so much when it is old (cm) */
	float Waver = 0.f;
	float Size = 4.f;
	float EndSize = 30.f;
	/** Longer than wide: along the way up, or along Along */
	float Stretch = 1.f;
	/** Pictures of T_SmokePuffs, one of them by chance: 0-7 clouds, 8-9 thick ones, 10-11 strands, 12-15 threads */
	int32 LookFrom = 0;
	int32 LookTo = 7;
	/** A piece of a ring: its long side lies along Along, and it runs round the ring's core, from Out (away from the middle) to Way */
	FVector Along = FVector::ZeroVector;
	FVector Out = FVector::ZeroVector;
	FVector Way = FVector::ZeroVector;
	float RollStart = 0.f;
	/** Where it is in its wave; below 0: by chance. A thread gives it from the clock, so that its pieces lie on one line */
	float Phase = -1.f;
	float Life = 2.f;
	float Opacity = 0.4f;
	FLinearColor Tint = FLinearColor(0.8f, 0.8f, 0.82f);

	// ---- filled in by the field
	float Age = 0.f;
	float Roll = 0.f;
	float Spin = 0.f;
	int32 Look = 0;
};

/** G-174: something that is thrown away: how it leaves the hand and how it lies (cm, s) */
struct FRYThrown
{
	UStaticMesh* Mesh = nullptr;
	FVector From = FVector::ZeroVector;
	FVector Speed = FVector::ZeroVector;
	FVector Scale = FVector::OneVector;
	USoundBase* Lands = nullptr;
	USoundAttenuation* Close = nullptr;
	/** It burns on for a moment, with a thread of smoke */
	bool bGlows = true;
	/** SM_Cigarette: so much of its paper is left; its tip is so far from its origin */
	float Left = 1.f;
	float TipAt = 0.f;
	/** Below 0: it is made to stand where it falls (the butt). Otherwise its long side (+Z) lies along the ground, its middle so far above it */
	float OnItsBack = -1.f;
};

/**
 * G-126: all the tobacco smoke and the thrown away butts of this machine. Only looks: nothing is replicated, a dedicated server
 * has none. One mesh component with one quad per puff, so that a yard full of smokers is one draw call; it does not tick while
 * there is no smoke.
 */
UCLASS(NotPlaceable, Transient)
class ROCKETYARD_API ARYSmokeField : public AActor
{
	GENERATED_BODY()

public:
	ARYSmokeField();

	/** The one of this world, made when it is first wanted; null on a machine that shows nothing */
	static ARYSmokeField* Get(const UObject* WorldContext);

	void Add(const FRYSmokePuff& Puff);
	/** A burning butt flies off, stays where it falls and goes out */
	void ThrowButt(UStaticMesh* Mesh, const FVector& From, const FVector& Speed, USoundBase* Lands, USoundAttenuation* Close);
	/** G-174: the same for a half smoked one or an empty pack */
	void Throw(const FRYThrown& What);
	/** One that was stubbed out: it stays where it is put and is cold */
	void LayStub(UStaticMesh* Mesh, const FTransform& At, float Left);
	int32 NumThrown() const { return Butts.Num(); }

	virtual void Tick(float DeltaSeconds) override;
	/** Pictures in the editor: a moment later, seen from Eye */
	void Debug_Step(float DeltaSeconds, const FVector& Eye);

	/** More than this at once are not shown: the oldest one goes */
	static constexpr int32 MaxPuffs = 200;
	static constexpr int32 MaxButts = 24;
	/** Of a thread: its phase grows so much with every second of the clock */
	static constexpr float ThreadWave = 5.4f;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UInstancedStaticMeshComponent> Quads;

	/** Butts lie there for so long (s), and glow for so long */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoke")
	float ButtSeconds = 90.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoke")
	float ButtGlowSeconds = 5.f;

private:
	void ShowPuffs(const FVector& Eye, const FVector& EyeUp);
	void MoveButts(float DeltaSeconds);

	struct FButt
	{
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		TWeakObjectPtr<USoundBase> Lands;
		TWeakObjectPtr<USoundAttenuation> Close;
		FVector Speed = FVector::ZeroVector;
		FVector Scale = FVector::OneVector;
		float Age = 0.f;
		float TipAt = 0.f;
		float OnItsBack = -1.f;
		/** Until its next puff */
		float PuffWait = 0.f;
		bool bLies = false;
		bool bGlows = true;
	};
	FButt& NewButt(UStaticMesh* Mesh, const FTransform& At);
	/** A trail while it flies, a thread while it glows on the ground */
	void SmokeOf(FButt& Butt, const UStaticMeshComponent& Mesh, float DeltaSeconds);

	TArray<FRYSmokePuff> Puffs;
	TArray<FButt> Butts;
	// kept to spare allocations
	TArray<int32> Order;
	TArray<FTransform> Places;
	TArray<float> Data;
};
