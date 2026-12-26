#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Sports/SportsScoreboard.h"
#include "COMP_Sports.generated.h"

class ACH_Prisoner;
class ASportsBall;
class UAnimSequence;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UProceduralMeshComponent;
class UWBP_SportsMarks;

/** G-188: somebody the ball could go to, as the marks on the screen show him */
struct FRYMate
{
	TWeakObjectPtr<ACH_Prisoner> Who;
	/** Nobody and nothing in the way */
	bool bOpen = true;
	/** The one he looks at */
	bool bChosen = false;
};

/** G-179: what a prisoner does on the two fields of the dorm yard beyond a simple throw or kick: matches, lay-ups, dunks, taking the ball away */
UCLASS()
class ROCKETYARD_API UCOMP_Sports : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Sports();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Any machine: ASportsScoreboard::MayPlay, and he is told why not */
	bool MayPlay(const ASportsBall* Ball, bool bHands);

	// ---- owning client ----
	/** The left mouse button with the ball in the hands. True = he jumps for the ring */
	bool TryFlight();
	/** [E]. True = he reaches for the ball of the other team */
	bool TrySteal();
	/** The line over the hands; empty = nothing of this */
	FText GetPrompt() const;

	// ---- G-188, owning client ----
	/** The right mouse button: the football at his feet goes to the team-mate he looks at (held: high), the basketball is bounced once (held: on and on);
	 *  without a ball in a match he calls for it. True = the button is used up */
	bool HandleAltPress();
	void HandleAltRelease();
	/** [E] with a ball in the hands. True = it goes to the team-mate he looks at */
	bool TryHandPass();
	const TArray<FRYMate>& GetMates() const { return Mates; }
	/** Whom a pass would go to now, empty = nobody */
	FString GetChosenName() const;
	/** The ball is in his hands: the pass key is another one */
	bool IsHandPass() const { return bHandPass; }

	/** Every machine: this one has just called for the ball */
	bool IsCalling() const;
	/** Any machine: how much an opponent before him puts his throw off, 0..1 */
	float GetContest() const;

	/** For tests: where the bar on his screen ends now, zero without one; the name of the one a pass would go to */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Sports")
	FVector GetShownEnd() const { return ShownEnd; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Sports")
	FString GetShownMate() const { return GetChosenName(); }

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

	/** G-188: the clear bar that shows a shot's way, and how long the button is held for a high pass (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	TObjectPtr<UMaterialInterface> PathMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float HighPassAfter = 0.25f;
	/** What a pass with the foot costs (energy) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float PassEnergy = 3.f;

	/** To: whom he looks at, the server checks him; null = a touch forward */
	UFUNCTION(Server, Reliable)
	void Server_Pass(ACH_Prisoner* To, bool bHigh);
	UFUNCTION(Server, Reliable)
	void Server_Bounce();
	UFUNCTION(Server, Reliable)
	void Server_CallForBall();
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Call();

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

	// ---- G-188 ----
	/** Might this ball go to him? Without a match everybody near is a team-mate. More: the server's allowance (cm) */
	bool IsMate(const ACH_Prisoner* Other, const ASportsBall* Ball, float More) const;
	bool IsOpen(const ACH_Prisoner* Mate, const ASportsBall* Ball) const;
	/** The ball in his hands, or the football before his feet */
	ASportsBall* FindMyBall(bool& bOutHand) const;
	void FindMates(const ASportsBall* Ball);
	ACH_Prisoner* GetChosen() const;
	void TryBounce(ASportsBall* Ball);
	void TickMarks();
	void TickPath(const ASportsBall* Ball, bool bHand);
	/** Radius: of the marks where a kick comes down; 0 = nothing but a thin line coming down there (G-193: a ball thrown with the hands) */
	void DrawPath(const TArray<FVector>& Path, const FHitResult* End, const FLinearColor& Color, float Radius);

	FVector ShownEnd = FVector::ZeroVector;
	TArray<FRYMate> Mates;
	bool bHandPass = false;
	bool bBounces = false;
	double NextMates = 0.0;
	double PassPressAt = -1.0;
	double NextPass = 0.0;
	double NextBounce = 0.0;
	double NextCall = 0.0;
	double CalledAt = -100.0;
	FTimerHandle PassTimer;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_SportsMarks> Marks;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> PathMesh;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> PathLook;

	double NextAsk = 0.0;
	double NextSteal = 0.0;
	double NextFlight = 0.0;
	double NextTold = 0.0;
};
