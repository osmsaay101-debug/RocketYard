// Rocket Yard — G-346: whoever is not on the dorm's island when the night begins has 30 seconds to get there (DT_GuardHunt). Then a guard has
// him, wherever he is and whatever he does. Whoever was in and sneaks out later falls under the usual rules of the night. Server only.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Curfew.generated.h"

class ACH_Prisoner;

UCLASS()
class ROCKETYARD_API URYCurfewSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(URYCurfewSubsystem, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

	static URYCurfewSubsystem* Get(const UWorld* World);

	/** The night has begun: from now on the time runs for everybody who is still out */
	void Begin();

	/** Somebody still belongs in: the bridge gate stays open for him */
	static bool IsAnyoneOut(const UWorld* World);

	/** His time is running, or he has just come back and is on the way to his cell: nobody chases him, they send him home */
	bool IsLate(const ACH_Prisoner* Prisoner) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Curfew")
	float GetSecondsLeft() const { return Late.Num() > 0 ? SecondsLeft : 0.f; }

private:
	/** Out, and it counts: no admin's ghost, not in a cell, not in a rocket that has left */
	static bool IsOut(const ACH_Prisoner* Prisoner);
	void Send();
	void SeizeAll();
	void Finish();

	TArray<TWeakObjectPtr<ACH_Prisoner>> Late;
	float SecondsLeft = 0.f;
	int32 LastSecond = 0;
	float SendTimer = 0.f;
	/** Who came back in time, and until when he may walk to his cell */
	TMap<TWeakObjectPtr<const ACH_Prisoner>, double> Back;
	/** The ones whose time was up, until they sit in their cells */
	TArray<TWeakObjectPtr<ACH_Prisoner>> Taken;
	float TakenTimer = 0.f;
	bool bRunning = false;
};
