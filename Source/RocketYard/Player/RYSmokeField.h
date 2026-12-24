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
	/** Longer than wide, along the way up: the thread over a resting cigarette */
	float Stretch = 1.f;
	float Life = 2.f;
	float Opacity = 0.4f;
	FLinearColor Tint = FLinearColor(0.8f, 0.8f, 0.82f);

	// ---- filled in by the field
	float Age = 0.f;
	float Roll = 0.f;
	float Spin = 0.f;
	float Phase = 0.f;
	int32 Look = 0;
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

	virtual void Tick(float DeltaSeconds) override;
	/** Pictures in the editor: a moment later, seen from Eye */
	void Debug_Step(float DeltaSeconds, const FVector& Eye);

	/** More than this at once are not shown: the oldest one goes */
	static constexpr int32 MaxPuffs = 140;
	static constexpr int32 MaxButts = 24;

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
		float Age = 0.f;
		bool bLies = false;
	};

	TArray<FRYSmokePuff> Puffs;
	TArray<FButt> Butts;
	// kept to spare allocations
	TArray<int32> Order;
	TArray<FTransform> Places;
	TArray<float> Data;
};
