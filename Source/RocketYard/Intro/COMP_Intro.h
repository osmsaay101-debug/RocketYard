// Rocket Yard - G-309: the arrival on the island, a film scene between the preparation (UCOMP_PreGame) and the first day. The server only says when
// it began and who is in it; every machine computes the same pictures from that (AIntroScene). At its end the guards shut everybody into his own cell.
// Part of AGS_IslandState, so nobody is left over: who joins later is not in it and sees nothing of it.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/RYAvatarTypes.h"
#include "COMP_Intro.generated.h"

class AIntroScene;
class APlayerState;

/** One who comes off the ship */
USTRUCT()
struct FRYIntroPassenger
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<APlayerState> Who;

	UPROPERTY()
	FRYAvatar Look;

	/** 1..8 */
	UPROPERTY()
	uint8 Cell = 1;
};

UCLASS()
class ROCKETYARD_API UCOMP_Intro : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Intro();

	static UCOMP_Intro* Get(const UWorld* World);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The first day still waits for the end of it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Intro")
	bool IsPlaying() const { return bPlaying; }

	/** Server: starts it if this is a new game with somebody to look at it. False: the day can begin at once */
	bool Begin();

	/** Server: ends it now; everybody is shut into his cell and the first day begins */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Intro")
	void Finish();

	/** Server: he has seen enough. When all who are in it say so it is over */
	void Vote(const APlayerState* Who);

	/** Seconds since it began, by the server's clock */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Intro")
	float GetSeconds() const;

	const TArray<FRYIntroPassenger>& GetPassengers() const { return Passengers; }
	int32 GetVotes() const { return Votes.Num(); }
	bool HasVoted(const APlayerState* Who) const { return Who && Votes.Contains(Who); }
	/** Those who are in it and still here */
	int32 CountHere() const;

private:
	void ShutCells();

	UPROPERTY(Replicated)
	bool bPlaying = false;

	UPROPERTY(Replicated)
	double StartedAt = 0.0;

	UPROPERTY(Replicated)
	TArray<FRYIntroPassenger> Passengers;

	UPROPERTY(Replicated)
	TArray<TObjectPtr<const APlayerState>> Votes;

	/** This machine's pictures */
	TWeakObjectPtr<AIntroScene> Scene;
	bool bShut = false;
};
