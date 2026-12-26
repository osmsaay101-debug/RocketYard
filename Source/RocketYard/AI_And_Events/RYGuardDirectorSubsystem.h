#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Core/RocketYardTypes.h"
#include "RYGuardDirectorSubsystem.generated.h"

class ACH_Prisoner;

/** Outcome of pocketing a contraband find in front of / near / away from guards (G-106). */
UENUM(BlueprintType)
enum class EContrabandPocketResult : uint8
{
	/** No guard within hearing/suspicion range (> 1400 cm): +0 suspicion. */
	Clean,
	/** Guard nearby (<= 1400 cm) without line of sight: mild suspicion + comes to frisk. */
	Suspicious,
	/** Guard directly saw the prisoner pocketing contraband: red-handed chase/arrest. */
	CaughtRedHanded
};

/**
 * G-106: lightweight server-only Alien-style guard director.
 *  - Evaluates 3-tier guard reaction when a prisoner pockets contraband (no 2D choice popup).
 *  - Daytime: sends the road's guard from one work place to the next (G-171), each visit followed by a break somewhere else.
 *  - Night: tracks a Menace Gauge (0..100) outside the safe dorm pier and cellblock; if high for too long, pulls the guard away to avoid camping.
 *  - Tracks fuse-box sabotage count so guards inspect the fuse box more often after 2+ sabotages.
 */
UCLASS()
class ROCKETYARD_API URYGuardDirectorSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static constexpr float ContrabandHearRadius = 1400.f;
	static constexpr float ContrabandSuspicionMild = 12.f;
	static constexpr float ContrabandSuspicionCaught = 35.f;
	static constexpr float MenaceRadius = 1500.f;
	static constexpr float MenaceHighThreshold = 80.f;
	static constexpr float MenaceHighHoldSeconds = 15.f;

	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;

	static URYGuardDirectorSubsystem* Get(const UObject* WorldContextObject);

	/** Server: evaluates nearby guards when FoundItem is pocketed straight into the player's hidden stash. */
	static EContrabandPocketResult EvaluateContrabandPocket(UWorld* World, ACH_Prisoner* Prisoner, const FInventoryItemData& FoundItem);

	/** G-155, server: Loudness piles up at Where; when it spills over, the nearest idle guard comes to look. True: one is on his way now.
	 *  The jobs call UCOMP_PrisonerWatch::MakeNoise */
	bool AddNoise(ACH_Prisoner* Who, const FVector& Where, float Loudness);
	/** 0 quiet .. 1 it spills over */
	float GetNoiseAt(const FVector& Where) const;
	/** Whatever was heard there is forgotten, and nobody comes for a while */
	void HushNoise(const FVector& Where);

	/** Server: records that a player sabotaged the X-ray fuse box. */
	static void NotifyFuseBoxSabotaged(UWorld* World);

	UFUNCTION(BlueprintPure, Category = "RocketYard|GuardDirector")
	float GetMenaceGauge() const { return MenaceGauge; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|GuardDirector")
	int32 GetFuseSabotageCount() const { return FuseSabotageCount; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|GuardDirector")
	EContrabandPocketResult GetLastPocketResult() const { return LastPocketResult; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|GuardDirector")
	int32 GetDayWatchDispatchCount() const { return DayWatchDispatchCount; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|GuardDirector")
	int32 GetMenaceRetreatCount() const { return MenaceRetreatCount; }

private:
	void TickDirector();
	void TickDayWatch(float DeltaSeconds);
	void TickNightMenace(float DeltaSeconds);
	void TickFuseHabit(float DeltaSeconds);
	/** G-143: whoever is at 100 has a guard at his side */
	void TickFollowers();

	FTimerHandle DirectorTimerHandle;

	struct FNoisePlace
	{
		FVector Where = FVector::ZeroVector;
		float Level = 0.f;
		double Since = 0.0;     // Level is from then
		double RestUntil = 0.0; // somebody just came to look
	};
	TArray<FNoisePlace> NoisePlaces;
	float LevelNow(const FNoisePlace& Place) const;
	FNoisePlace* PlaceOf(const FVector& Where);

	/** G-143: once at 100, until it is down to FollowUntil (or the cell); one guard may hand him over to the next meanwhile. True: he was told */
	TMap<TWeakObjectPtr<ACH_Prisoner>, bool> Followed;

	UPROPERTY(Transient)
	float MenaceGauge = 0.f;

	UPROPERTY(Transient)
	float MenaceHighDuration = 0.f;

	UPROPERTY(Transient)
	int32 FuseSabotageCount = 0;

	UPROPERTY(Transient)
	EContrabandPocketResult LastPocketResult = EContrabandPocketResult::Clean;

	UPROPERTY(Transient)
	int32 DayWatchDispatchCount = 0;

	UPROPERTY(Transient)
	int32 MenaceRetreatCount = 0;

	float NextDayWatchTimer = 25.f;
	/** G-171: when each area of RYGuardWays had its last visit */
	TArray<double> LastVisits;
	float NextFuseInspectTimer = 20.f;
};
