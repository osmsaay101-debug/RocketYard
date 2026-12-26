// Rocket Yard - G-170: the preparation before the island's first day. Everybody arrives, looks round the dorm and says that he is
// ready. The clock, the guard ship, the bridge and the quota wait until the host starts the game or all of them are ready.
// Part of AGS_IslandState, so whoever joins later sees by himself whether the game is running already.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PreGame.generated.h"

class AGS_IslandState;
class APlayerState;

/** When the preparation is there and when it is over; without a game around it */
struct ROCKETYARD_API FRYPreGameRules
{
	/** Mode is ry.PreGame: 0 never, 1 always, below 0 by itself. A test (nobody is there to press a button) and a map without the island start at once */
	static bool Waits(int32 Mode, bool bUnattended, bool bIsland);

	/** Seconds from now to the start; below 0: somebody is not ready yet. Who is alone waits for nobody */
	static float DelayWhen(int32 Ready, int32 Players, float Countdown);
};

UCLASS()
class ROCKETYARD_API UCOMP_PreGame : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PreGame();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** The one of this world's island; null where there is none */
	static UCOMP_PreGame* Get(const UWorld* World);

	/** The first day has not begun yet */
	UFUNCTION(BlueprintPure, Category = "RocketYard|PreGame")
	bool IsWaiting() const { return bWaiting; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|PreGame")
	bool IsReady(const APlayerState* Who) const { return Who && ReadyPlayers.Contains(Who); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|PreGame")
	bool IsHost(const APlayerState* Who) const { return Who && Who == Host; }

	/** Those who are here, the host first, then as they came */
	UFUNCTION(BlueprintPure, Category = "RocketYard|PreGame")
	TArray<APlayerState*> GetPlayers() const;

	/** Everybody is ready: seconds left to the start. Below 0: somebody is not */
	UFUNCTION(BlueprintPure, Category = "RocketYard|PreGame")
	float GetCountdown() const;

	/** Server, before the first day is set up: from here on everything waits, if somebody is there to start the game by hand */
	void Begin(bool bIsland);

	/** Server: this player is ready, or not any more */
	void SetReady(APlayerState* Who, bool bReady);

	/** Server: the first day begins now */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|PreGame")
	void StartGame();

	/** Seconds from the last "ready" to the start: enough to take it back */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|PreGame")
	float CountdownSeconds = 3.f;

private:
	AGS_IslandState* Island() const;
	/** Server, five times a second while it waits: who has left, is everybody ready, is it time */
	void Look();

	UPROPERTY(ReplicatedUsing = OnRep_Waiting)
	bool bWaiting = false;

	UPROPERTY(Replicated)
	TArray<TObjectPtr<APlayerState>> ReadyPlayers;

	UPROPERTY(Replicated)
	TObjectPtr<APlayerState> Host;

	/** The server's clock when the countdown is over; 0: there is none */
	UPROPERTY(Replicated)
	double StartsAt = 0.0;

	UFUNCTION()
	void OnRep_Waiting();

	FTimerHandle LookTimer;
};
