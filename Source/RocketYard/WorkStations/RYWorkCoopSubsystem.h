#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Core/RocketYardTypes.h"
#include "RYWorkCoopSubsystem.generated.h"

class AController;

/**
 * F5-06: the island jobs' co-op check, on the server (the F1-02 rule, "someone else is working the same job here
 * right now", for the four world jobs). Every server-side work action notes who worked, which job and where; a job
 * pays its co-op bonus when another prisoner did the same job close by a moment ago. Clients never report this.
 */
UCLASS()
class ROCKETYARD_API URYWorkCoopSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	/** Server: this worker just did some of this job at this place. */
	void NoteWork(AController* Worker, EWorkJobType Job, const FVector& Location);

	/** Server: another prisoner did the same job within Radius of Location in the last WindowSeconds. */
	AController* FindPartner(const AController* Worker, EWorkJobType Job, const FVector& Location, float Radius, float WindowSeconds) const;

	static URYWorkCoopSubsystem* Get(const UObject* WorldContext);

	/** Server helper: note the work and say whether it counts as co-op (both in one call). */
	static bool NoteAndCheck(const UObject* WorldContext, AController* Worker, EWorkJobType Job, const FVector& Location, float Radius, float WindowSeconds, AController** OutPartner = nullptr);

	/** For tests: whether this worker would get the co-op bonus at this place now. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Work")
	bool HasPartnerFor(AController* Worker, EWorkJobType Job, FVector Location, float Radius, float WindowSeconds) const
	{
		return FindPartner(Worker, Job, Location, Radius, WindowSeconds) != nullptr;
	}

	/** Shared co-op numbers per job (also used by the HUD texts). */
	static float CoopRadius(EWorkJobType Job);
	static float CoopWindow(EWorkJobType Job);

	/** The "[CO-OP BONUSU!] +n" text all four jobs show. */
	static FString CoopSuffix(int32 Extra, const AController* Partner);

private:
	struct FWorkNote
	{
		TWeakObjectPtr<AController> Worker;
		EWorkJobType Job = EWorkJobType::Fishing;
		FVector Location = FVector::ZeroVector;
		double Time = 0.0;
	};
	TArray<FWorkNote> Notes;
};
