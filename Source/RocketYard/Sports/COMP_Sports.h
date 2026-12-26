#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Sports/SportsScoreboard.h"
#include "COMP_Sports.generated.h"

class ACH_Prisoner;
class ASportsBall;
class UAnimSequence;

/** G-179: what a prisoner does on the two fields of the dorm yard beyond a simple throw or kick: matches, lay-ups, dunks, taking the ball away */
UCLASS()
class ROCKETYARD_API UCOMP_Sports : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Sports();

	/** Any machine: ASportsScoreboard::MayPlay, and he is told why not */
	bool MayPlay(const ASportsBall* Ball, bool bHands);

	// ---- owning client ----
	/** The left mouse button with the ball in the hands. True = he jumps for the ring */
	bool TryFlight();
	/** [E]. True = he reaches for the ball of the other team */
	bool TrySteal();
	/** The line over the hands; empty = nothing of this */
	FText GetPrompt() const;
	void Ask(ASportsScoreboard* Board, ERYMatchAsk What, uint8 Value = 0);

	UFUNCTION(Server, Reliable)
	void Server_EndPose();

	/** G-179: the board's window */
	UFUNCTION(Client, Reliable)
	void Client_OpenMatch(ASportsScoreboard* Board);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	TObjectPtr<UAnimSequence> StealAnim;

	/** From how far he may ask something at the board (cm); leaving and ending go from everywhere */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float AskRange = 650.f;

	UFUNCTION(Server, Reliable)
	void Server_AskMatch(ASportsScoreboard* Board, ERYMatchAsk What, uint8 Value);
	UFUNCTION(Server, Reliable)
	void Server_Flight(bool bDunk);
	UFUNCTION(Server, Reliable)
	void Server_Steal();
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Reach();

private:
	ACH_Prisoner* Prisoner() const;
	/** The one before him who has the ball of the match and is not of his team */
	ACH_Prisoner* FindVictim(float ExtraReach) const;
	bool CanAct() const;
	/** 0 nothing, 1 lay-up, 2 dunk */
	int32 WhichFlight() const;

	double NextAsk = 0.0;
	double NextSteal = 0.0;
	double NextFlight = 0.0;
	double NextTold = 0.0;
};
