#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "IslandAmbienceDirector.generated.h"

class UAudioComponent;
class USoundBase;

/**
 * Local-only ambience mixer, one per machine: plays stereo beds (sea, wind, night crickets, cave, pier water)
 * that follow the listener instead of point emitters that pan around the head. Each frame it fades the beds
 * toward targets worked out from where the camera is (how much open water is around, inside the cave or the
 * cellblock, under water) and the time of day. The map's old sea, forest and mine emitters are silenced;
 * the burn barrel crackles stay as positioned sounds.
 */
UCLASS(NotBlueprintable)
class ROCKETYARD_API AIslandAmbienceDirector : public AActor
{
	GENERATED_BODY()

public:
	AIslandAmbienceDirector();

	/** Spawns the director for this machine once (call from a local player controller). */
	static void EnsureForLocalPlayer(APlayerController* LocalController);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	enum EBed : uint8 { Sea, Wind, Crickets, Cave, Harbor, BedCount };

	struct FBed
	{
		TObjectPtr<UAudioComponent> Audio = nullptr;
		float Volume = 0.f;
		float Target = 0.f;
	};

	UAudioComponent* MakeBed(const TCHAR* Name, USoundBase* Sound);
	void SilenceMapEmitters();
	void SampleSurroundings(const FVector& Listener);
	void UpdateTargets(const FVector& Listener);
	bool IsOutdoorWorld() const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> BedComponents;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundBase>> BedSounds;

	FBed Beds[BedCount];

	/** Share of open water around the listener, near (7 m), mid (18 m) and far (40 m) rings. */
	float WaterNear = 0.f;
	float WaterMid = 0.f;
	float WaterFar = 0.f;

	float NightAlpha = 0.f;
	float MuffleHz = 20000.f;
	float AppliedMuffleHz = 20000.f;
	float SampleTimer = 0.f;
	float SilenceTimer = 0.f;
	float StartupTimer = 0.f;
	bool bStarted = false;
};
