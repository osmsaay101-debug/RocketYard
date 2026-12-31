// Rocket Yard — G-366: the lights of the island's watchtowers. Each one goes round the open ground and the ways near its tower; at night
// it stays on whom it finds there, and the nearest guard comes. The places and numbers are in DT_TowerWatch.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "TowerWatch.generated.h"

class AAI_GuardPatrol;
class ACH_Prisoner;
class ASpotLight;

/** One row of DT_TowerWatch: one tower */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FTowerWatchRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Where its lamp is; the row belongs to the light next to this place */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") FVector Lamp = FVector::ZeroVector;
	/** The places the light goes to, one after the other and round again: open ground that no leaves hide from the lamp */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") TArray<FVector> Stops;

	/** How fast it moves over the ground (cm/s), and how long it rests at each place (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float SweepSpeed = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float StopSeconds = 1.6f;
	/** How big the lit circle on the ground is (cm, from its middle), near and far the same */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float PoolRadius = 430.f;

	/** So long somebody has to be in the light before he is noticed (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float NoticeSeconds = 0.6f;
	/** Then the light goes after him at this speed (cm/s): slower than somebody who runs */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float FollowSpeed = 380.f;
	/** Out of the light for so long, and it has lost him (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float LoseSeconds = 2.5f;
	/** From how far a guard comes (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tower") float CallReach = 6000.f;
};

/** One for all towers; the server makes it and moves the lights, everybody sees them at the same place */
UCLASS(NotBlueprintable)
class ROCKETYARD_API ATowerWatch : public AActor
{
	GENERATED_BODY()

public:
	ATowerWatch();

	/** Server: called once when the guards take their posts. Nothing happens on a map without watchtowers */
	static void Man(UWorld* World);
	/** Server: he stands in the light of a tower now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tower")
	static bool IsLit(const ACH_Prisoner* Prisoner);

	/** Where the light of this tower falls (0, 1 ..) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tower")
	FVector GetAim(int32 Tower) const { return Shown.IsValidIndex(Tower) ? Shown[Tower] : FVector::ZeroVector; }

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	/** The server's part of one tower */
	struct FTower
	{
		int32 Stop = 0;
		float Rest = 0.f;
		float Lost = 0.f;  // seconds since he was last in the light
		float Call = 0.f;  // seconds until the guard is told again
		TWeakObjectPtr<ACH_Prisoner> Held;
		FVector LastSeen = FVector::ZeroVector;
		TMap<TWeakObjectPtr<ACH_Prisoner>, float> Seen; // seconds in the light
		TWeakObjectPtr<AAI_GuardPatrol> Comes;
	};

	void FindLamps();
	void Sweep(int32 Tower, float DeltaSeconds);
	void Watch(int32 Tower, float DeltaSeconds);
	bool Falls(int32 Tower, const ACH_Prisoner* Prisoner) const;

	/** Same order everywhere: the rows of the table */
	TArray<const FTowerWatchRow*> Rows;
	TArray<TWeakObjectPtr<ASpotLight>> Lamps;
	TArray<FTower> Towers;
	TMap<TWeakObjectPtr<const ACH_Prisoner>, double> LitAt; // when he was last in a light
	float WatchTimer = 0.f;
	TArray<FVector> Shown;

	UPROPERTY(Replicated) TArray<FVector_NetQuantize> Aims;

	UPROPERTY() TObjectPtr<UDataTable> Table;
};
