// Rocket Yard — G-155: what the guards know of this prisoner right now: does one see him, does the corn hide him, how loud is it where he
// stands. The server looks a few times a second; only his own machine is told. The jobs report here: MakeNoise and HonestWork.

#pragma once

#include "CoreMinimal.h"
#include "AI_And_Events/WatchRules.h"
#include "Components/ActorComponent.h"
#include "COMP_PrisonerWatch.generated.h"

class ACH_Prisoner;

/** How the guards have him, in the order of danger */
UENUM(BlueprintType)
enum class ERYWatched : uint8
{
	Unseen,  // no guard has him in view
	Hidden,  // he sits in the corn: nobody will from any distance
	Near,    // a guard is close but looks elsewhere
	Seen     // a guard sees him
};

UCLASS(ClassGroup = (RocketYard))
class ROCKETYARD_API UCOMP_PrisonerWatch : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerWatch();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: Who (may be null) made a noise at Where. Scale: louder or quieter than the table says. True: a guard is on his way now */
	static bool MakeNoise(const UObject* World, ACH_Prisoner* Who, const FVector& Where, ERYNoise Kind, float Scale = 1.f);

	/** Server: Who did one piece of honest work (a stone broken, a cob in the basket, a fish landed). Under a guard's eyes it calms him */
	static void HonestWork(ACH_Prisoner* Who, float Scale = 1.f);

	/** Whether the corn covers him from eyes at Eye (server and client) */
	static bool IsCoveredFrom(const ACH_Prisoner* Who, const FVector& Eye);

	/** He stands in the corn and moves slowly enough for it to hide him from somewhere */
	static bool IsInCover(const ACH_Prisoner* Who);

	/** On the server and on his own machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	ERYWatched GetWatched() const { return Watched; }

	/** How loud the place he stands at is: 0 quiet .. 1 a guard comes */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	float GetNoise() const { return Noise / 255.f; }

	/** Goes up by one each time honest work was seen: the HUD answers to it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	int32 GetHonestCount() const { return HonestCount; }

private:
	UPROPERTY(Replicated)
	ERYWatched Watched = ERYWatched::Unseen;

	UPROPERTY(Replicated)
	uint8 Noise = 0;

	UPROPERTY(Replicated)
	uint8 HonestCount = 0;

	// server
	double LastSeen = -1000.0;
	float HonestLeft = 0.f; // of this minute, fills up again by itself
};
