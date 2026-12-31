#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/InteractableInterface.h"
#include "COMP_PrisonerInteraction.generated.h"

class ACH_Prisoner;
class UAnimSequence;
enum class ERYRingKey : uint8;

/** G-124: what the others see of it */
UENUM()
enum class ERYGymMove : uint8 { PunchRight, PunchLeft, Curl, Throw };

/** F3-08, G-94: the prisoner's two use keys (Core/RYUseKeys.h says what each is for), the balls and the shove. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerInteraction : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerInteraction();

	/** bHoldKey: pressed the key that gets on and holds, not the one that takes and uses */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Interaction")
	void Server_TryInteract(bool bHoldKey);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Chaos")
	void Server_MeleeShove();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayShoveAnim();

	/** G-55: an accepted use, seen from outside: the body reaches out. bLow: the thing lies below the knees */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayReachAnim(ERYHandGesture Gesture, bool bLow);

	/** G-145, server: one piece of handwork per Seconds, whatever he does it on; false = too soon */
	bool TakeWorkTurn(double Seconds);

	/** The line the use key traces along (camera forward, InteractRange long). */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Interaction")
	void GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const;

	// Input (owning client)
	void HandleInteract();
	/** G-45: lets go of the mine cart's brake; G-159: and of the cob he pulls */
	void HandleInteractRelease();
	/** G-94: gets on, off, holds, lets go; with nothing like that in front of him it is the shove */
	void HandleHoldKey();
	/** G-113, the left mouse button of a prisoner without a tool: kicks the football before him; with a ball in the hands, hold to charge and let go to throw */
	void HandleBallPress();
	void HandleBallRelease();
	/** G-53: the key that unties the rocket chair he looks at */
	void HandleUntieKey();

	/** G-31: how far the throw is charged, 0..1 (owning client) */
	float GetBallCharge() const;

	/** G-94: what a use key would do right now: to the seat below him, to what he holds or to what he looks at. The one answer
	 *  for both keys, on his machine and on the server. False = there is nothing. */
	bool FindUse(ERYUse& OutUse) const;

	/** G-31: the prompt for a ball in the hands or at the feet, empty when there is none to play */
	FText GetBallPrompt() const;

	/** G-52: the use key belongs to the find in his hands, or to the golden toilet; true = nothing else may happen */
	bool HandleOddityPress();
	void HandleOddityRelease();
	/** G-174: the right mouse button with a find in the hands: into the belt bag; true = the button is used up */
	bool HandleOddityStow();
	/** G-52: how far the roll of the bowling ball is charged, 0..1 (owning client) */
	float GetOddityCharge() const;

	/** G-45: [E] goes down or up while riding the mine cart */
	UFUNCTION(Server, Reliable)
	void Server_CartKey(bool bDown);

	/** G-45: [Space] or [F] gets off the mine cart */
	UFUNCTION(Server, Reliable)
	void Server_LeaveCart();

	/** G-79: the driver's keys, about 30 times a second: gas and steering, -1..1 */
	UFUNCTION(Server, Unreliable)
	void Server_TuktukWish(uint8 Id, float Gas, float Turn);

	/** G-110: where a sitting guest looks, turned from his seat; at most ten times a second and only when it changes */
	UFUNCTION(Server, Unreliable)
	void Server_SeatLook(uint16 Pitch, uint16 Yaw);

	/** G-79: [E] in the tuktuk: the driver honks */
	UFUNCTION(Server, Reliable)
	void Server_TuktukKey();

	/** G-102: [F] at the tailgate of the tuktuk with goods in the hands; with free hands it is an ordinary use */
	UFUNCTION(Server, Reliable)
	void Server_TuktukGate();

	/** G-361: [F] at a felled trunk gets up on it; [Space] or [F] jumps off again */
	UFUNCTION(Server, Reliable)
	void Server_MountLog();
	UFUNCTION(Server, Reliable)
	void Server_LeaveLog();

	/** G-361: the keys of somebody on it, about 25 times a second: walking and leaning, -1..1 */
	UFUNCTION(Server, Unreliable)
	void Server_LogWish(float Walk, float Side);

	/** G-79: [Space] or [F] gets off the tuktuk */
	UFUNCTION(Server, Reliable)
	void Server_LeaveTuktuk();

	/** G-47, G-53: [Space] gets up from a dorm bed or toilet, or from a chair in the rocket */
	UFUNCTION(Server, Reliable)
	void Server_LeaveDormSeat();

	/** G-56: uses the paper roll beside the dorm toilet. A sitting guest's view reaches the server only ten times a second (G-110), so the client says what he looks at */
	UFUNCTION(Server, Reliable)
	void Server_UseSeatPaper();

	/** G-159: how far he has pulled the cob in his hand (255 = all the way), about eight times a second */
	UFUNCTION(Server, Reliable)
	void Server_CornPull(uint8 HowFar);

	/** G-159: lets go of the cob */
	UFUNCTION(Server, Reliable)
	void Server_CornLetGo();

	/** G-159 owning client: the server has his hand on a stalk his own machine did not foresee */
	void CobGripped(class ACornStalkHarvestActor* Cob);

	/** G-100: throws money at who dances on the club ship. The client says only that he throws, not where he looks */
	UFUNCTION(Server, Reliable)
	void Server_ClubToss();

	/** G-100: takes the drink with this number from the club ship's counter */
	UFUNCTION(Server, Reliable)
	void Server_ClubBuy(uint8 Kind);

	/** G-100: a sip from the glass in his hand, or puts it down */
	UFUNCTION(Server, Reliable)
	void Server_ClubSip(bool bPutDown);

	/** G-363: a fist of the ring on the club ship, or his guard. Who, how far, how often: AClubRing::ServerKey */
	UFUNCTION(Server, Reliable)
	void Server_ClubRing(ERYRingKey Key);

	/** G-115: buys the product with this number in DT_Canteen. The aim is the client's, everything else the server checks */
	UFUNCTION(Server, Reliable)
	void Server_CanteenBuy(uint8 Product);

	/** G-115: a sip or a puff of what he holds from the canteen */
	UFUNCTION(Server, Reliable)
	void Server_CanteenUse();

	/** G-52: uses the carried find, flushes, or sits down on the golden toilet */
	UFUNCTION(Server, Reliable)
	void Server_UseOddity(float Charge);

	/** G-174: the find in his hands goes into his belt bag */
	UFUNCTION(Server, Reliable)
	void Server_StowOddity();

	/** G-53: the red button from a rocket chair. A sitting guest's view reaches the server only ten times a second (G-110), so the client says what he looks at */
	UFUNCTION(Server, Reliable)
	void Server_UseRocketButton();

	/** G-53: [G] unties the rocket chair he looks at */
	UFUNCTION(Server, Reliable)
	void Server_UntieChair();

	/** G-95: [E] picks up the ball at his feet or puts down the one in his hands */
	UFUNCTION(Server, Reliable)
	void Server_TakeBall();

	UFUNCTION(Server, Reliable)
	void Server_KickBall(float Charge);

	UFUNCTION(Server, Reliable)
	void Server_ThrowBall(float Charge);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayBallAnim(bool bKick);

	/** G-188, server: a pass has come into his hands */
	void ServerCatchBall(class ASportsBall* Ball);

	/** G-124, the left mouse button at the gym of the dorm yard: a repetition on the bars and the bench, a punch at the bag; with a
	 *  dumbbell in the hand a short click is a curl, a held one a throw. True = the button is used up */
	bool HandleGymPress();
	void HandleGymRelease();
	/** How far the throw of a weight is charged, 0..1 (owning client) */
	float GetGymCharge() const;
	/** For a weight in the hands or the bag before him, empty when there is neither */
	FText GetGymPrompt() const;

	UFUNCTION(Server, Reliable)
	void Server_GymPunch(bool bLeft);
	UFUNCTION(Server, Reliable)
	void Server_GymRep();
	UFUNCTION(Server, Reliable)
	void Server_CurlWeight();
	UFUNCTION(Server, Reliable)
	void Server_ThrowWeight(float Charge);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayGymAnim(ERYGymMove Move);

protected:
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Interaction")
	float InteractRange = 250.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Chaos")
	float ShoveRange = 180.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ShoveAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> KickAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> BallThrowAnim;

	/** G-55: one-shot body clips of a use; a missing one falls back to ReachAnim, without that nothing plays */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ReachAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> PickUpAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> PressAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> PullAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> GiveAnim;

	/** G-124; a missing one is replaced by the shove or by nothing */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> PunchRightAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> PunchLeftAnim;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> CurlAnim;

	/** G-124: a dumbbell's button held shorter than this is a curl, longer a throw; and from there to full power (s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Gym")
	float WeightTapTime = 0.22f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Gym")
	float WeightChargeTime = 0.9f;

	/** G-55: lower than this above the feet he bends down for it (cm) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float KneeHeight = 50.f;

	/** G-55 server: shortest time between two reach clips of one prisoner (s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float ReachAnimInterval = 0.4f;

	/** G-31: holding the button this long is full power, and there it stays until he lets go (s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball")
	float BallChargeTime = 2.4f;

	/** G-179: a shorter press than KickTapTime is a pass; held so long after that it is the hardest kick (s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball")
	float KickChargeTime = 0.6f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball")
	float KickTapTime = 0.12f;

	/** G-31: from the key press to the foot meeting the ball (s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball")
	float KickDelay = 0.14f;

	/** G-31: where in the kick clip the foot meets the ball (s); the clip is sped up to get there after KickDelay */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Ball")
	float KickContactTime = 0.2f;

private:
	friend class UCOMP_Sports; // G-188: the right mouse button and the passes
	ACH_Prisoner* Prisoner() const;
	double NextShoveTime = 0.0;
	/** G-317: server only; the earliest moment the next Server_TryInteract counts */
	double NextInteractTime = 0.0;
	double NextWorkTurn = 0.0;
	double NextReachTime = 0.0;
	/** G-55 owning client: his own hand goes to what he looks at, at once and whatever the server says */
	void ReachLocally();

	/** G-31: may this prisoner play with a ball right now */
	bool CanPlayBall() const;
	class ASportsBall* GetHeldBall() const;
	/** G-31: a menu or the bag is open (owning client) */
	bool IsWindowOpen() const;
	/** G-31: a guest sees the ball a little off its true place; the server checks again */
	class ASportsBall* FindBallForKey() const;
	/** G-113: this ball lies before him to be kicked, and his hands are empty: a tool in them keeps the left mouse button */
	bool MayKick(const class ASportsBall* Ball) const;
	/** G-31 server: the throw cannot be charged longer than the ball has been in the hands */
	double BallHeldSince = 0.0;
	double NextBallTime = 0.0;
	FTimerHandle KickTimer;
	/** G-31 owning client: when the button went down with the ball in the hands, below 0 = not charging */
	double BallChargeStart = -1.0;
	double KickChargeStart = -1.0;
	/** G-52 owning client: when the use key went down with the bowling ball in the hands, below 0 = not charging */
	double OddityChargeStart = -1.0;
	/** G-124 owning client: when the button went down with a weight in the hands, below 0 = it is not down */
	double GymPressTime = -1.0;
	/** G-124 server: the next punch and the next throw */
	double NextPunchTime = 0.0;
	/** G-159: the stalk he pulls at, on the server and on his own machine */
	TWeakObjectPtr<class ACornStalkHarvestActor> PulledCob;
	/** G-159 owning client: the use key went down for a cob and is still down */
	bool bCobKeyDown = false;
};
