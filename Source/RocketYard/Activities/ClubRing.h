#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "ClubRing.generated.h"

class ACH_Prisoner;
class AClubStage;
class UAnimMontage;
class UAnimSequence;
class UBoxComponent;
class UCapsuleComponent;
class USkeletalMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** G-363: the one row "Ring" of DT_ClubRing */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYClubRingRow : public FTableRowBase
{
	GENERATED_BODY()

	/** So many rounds won win the match */
	UPROPERTY(EditAnywhere, Category = "Match") int32 WinsNeeded = 2;
	/** The ring comes up, everybody goes to his place (s) */
	UPROPERTY(EditAnywhere, Category = "Match") float ReadySeconds = 6.f;
	/** A round without a fall ends after this; who is dizzier loses it (s) */
	UPROPERTY(EditAnywhere, Category = "Match") float RoundSeconds = 75.f;
	/** Counted out after (s) */
	UPROPERTY(EditAnywhere, Category = "Match") float CountSeconds = 8.f;
	UPROPERTY(EditAnywhere, Category = "Match") float RoundEndSeconds = 3.2f;
	/** The dancer brings the card of the next round (s) */
	UPROPERTY(EditAnywhere, Category = "Match") float CardSeconds = 6.4f;
	UPROPERTY(EditAnywhere, Category = "Match") float WinSeconds = 6.5f;
	/** One throw of the audience into the bowl (coins) */
	UPROPERTY(EditAnywhere, Category = "Match") int32 PotToss = 10;
	/** From the house for beating Dayi, once a night and prisoner (coins) */
	UPROPERTY(EditAnywhere, Category = "Match") int32 DayiPrize = 50;

	/** Farthest a fist reaches from middle to middle (cm), how far beside it still hits (degrees) */
	UPROPERTY(EditAnywhere, Category = "Punch") float PunchReach = 125.f;
	UPROPERTY(EditAnywhere, Category = "Punch") float PunchCone = 38.f;
	/** From the click to the hit, between two punches (s) */
	UPROPERTY(EditAnywhere, Category = "Punch") float PunchDelay = 0.13f;
	UPROPERTY(EditAnywhere, Category = "Punch") float PunchCooldown = 0.38f;
	UPROPERTY(EditAnywhere, Category = "Punch") float PunchEnergy = 1.5f;
	/** How dizzy one hit makes, 1 = he falls; the same through his guard; how fast it goes away (1/s) */
	UPROPERTY(EditAnywhere, Category = "Punch") float HitDizzy = 0.15f;
	UPROPERTY(EditAnywhere, Category = "Punch") float GuardDizzy = 0.03f;
	UPROPERTY(EditAnywhere, Category = "Punch") float DizzyFades = 0.05f;
	/** Push of a hit, and so much more the dizzier he is (cm/s) */
	UPROPERTY(EditAnywhere, Category = "Punch") float Push = 170.f;
	UPROPERTY(EditAnywhere, Category = "Punch") float PushDizzy = 260.f;
	/** This dizzy and at the ropes, a hit throws him over them */
	UPROPERTY(EditAnywhere, Category = "Punch") float OverRopesDizzy = 0.8f;

	/** Presses to get up, and so many more for every fall before */
	UPROPERTY(EditAnywhere, Category = "Down") int32 GetUpPresses = 14;
	UPROPERTY(EditAnywhere, Category = "Down") int32 GetUpMore = 9;
	/** How dizzy he still is afterwards */
	UPROPERTY(EditAnywhere, Category = "Down") float DizzyAfter = 0.35f;

	/** Dayi: he draws back this long before he hits (s), rests between two punches (s), walks (cm/s) */
	UPROPERTY(EditAnywhere, Category = "Dayi") float DayiWindup = 0.45f;
	UPROPERTY(EditAnywhere, Category = "Dayi") FVector2D DayiRest = FVector2D(0.7, 1.7);
	UPROPERTY(EditAnywhere, Category = "Dayi") float DayiSpeed = 95.f;
	/** How often he covers himself when somebody hits at him, 0..1 */
	UPROPERTY(EditAnywhere, Category = "Dayi") float DayiGuards = 0.3f;
	/** His hits next to a player's, 1 = the same */
	UPROPERTY(EditAnywhere, Category = "Dayi") float DayiStrength = 1.05f;
	/** He gets up from the first fall so often, from each further one half as often */
	UPROPERTY(EditAnywhere, Category = "Dayi") float DayiGetsUp = 0.7f;
};

UENUM()
enum class ERYRingPhase : uint8
{
	Idle,
	/** One has gloves on and waits for another, or takes on Dayi */
	Waiting,
	Ready,
	Fight,
	/** One is down and is being counted out */
	Count,
	RoundEnd,
	Card,
	Win
};

/** What Dayi does as a boxer */
UENUM()
enum class ERYRingMove : uint8 { Stand, PunchLeft, PunchRight, Guard, Hit, Down, GetUp, Over, Lying };

UENUM()
enum class ERYRingFx : uint8 { PunchLeft, PunchRight, Hit, Block, Fall, Over };

/** What a fighter's keys send */
UENUM()
enum class ERYRingKey : uint8 { PunchLeft, PunchRight, GuardOn, GuardOff };

USTRUCT()
struct FRYRingSide
{
	GENERATED_BODY()

	/** Null on the blue side: Dayi, when bDayi */
	UPROPERTY() TObjectPtr<ACH_Prisoner> Who;
	UPROPERTY() uint8 Wins = 0;
	/** 0 .. 100 */
	UPROPERTY() uint8 Dizzy = 0;
	/** 0 .. 100 of the presses that get him up */
	UPROPERTY() uint8 GetUp = 0;
	UPROPERTY() bool bGuard = false;
};

USTRUCT()
struct FRYRingMatch
{
	GENERATED_BODY()

	UPROPERTY() ERYRingPhase Phase = ERYRingPhase::Idle;
	/** Server clock */
	UPROPERTY() double Since = 0.0;
	UPROPERTY() uint8 Round = 1;
	UPROPERTY() FRYRingSide Red;
	UPROPERTY() FRYRingSide Blue;
	UPROPERTY() bool bDayi = false;
	/** Who fell, lost the round or the match: 0 red, 1 blue, 255 nobody */
	UPROPERTY() uint8 Loser = 255;
	/** The ropes somebody is flying over, 255 none */
	UPROPERTY() uint8 OpenRope = 255;
};

USTRUCT()
struct FRYRingDayi
{
	GENERATED_BODY()

	/** His feet, the hull's space */
	UPROPERTY() FVector3f At = FVector3f::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() ERYRingMove Move = ERYRingMove::Stand;
	UPROPERTY() double Since = 0.0;
};

/**
 * G-363: the podium of the dancer's ship as a ring.
 *
 *   Whoever takes a pair of gloves from the stand waits for somebody to take the other one; if he presses again he fights Dayi. Then the dancer steps
 *   aside, posts and ropes come out from under the podium, Dayi goes to the gong. Best of three. There is no health: hits make dizzy (stars round the
 *   head, bigger pushes). Too dizzy: down, and up again only by pressing fast before he is counted out. Dizzy at the ropes: over them, the round is lost.
 *   What the others throw goes into the bowl under the gong and to the winner. Afterwards the ring sinks and the show goes on where it was.
 *
 *   The server keeps the match, every hit, push and fall, and Dayi's boxing. A client sends only which fist and whether he covers himself.
 *   Where the dancer and the referee stand is a picture every machine makes by itself. Rides on the ship like AClubStage, in the hull's space.
 */
UCLASS()
class ROCKETYARD_API AClubRing : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class AClubStage;
	friend class FRYClubRingTest;

public:
	AClubRing();

	static AClubRing* SpawnFor(AClubStage* Stage);
	static AClubRing* Get(const UObject* WorldContext);
	/** He has gloves on */
	static bool IsFighter(const ACH_Prisoner* Prisoner);

	/** Owning client. False: he does not box */
	static bool HandleClick(ACH_Prisoner* Prisoner);
	static bool HandleGuard(ACH_Prisoner* Prisoner, bool bOn);
	static FText HandsPrompt(const ACH_Prisoner* Prisoner, float& OutProgress);

	/** Server, from the fighter's own RPC */
	void ServerKey(ACH_Prisoner* Prisoner, ERYRingKey Key);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp

	/** The podium belongs to the ring, not to the dance */
	bool IsRunning() const { return Match.Phase >= ERYRingPhase::Ready; }
	const FRYRingMatch& GetMatch() const { return Match; }
	int32 GetPot() const { return Pot; }

protected:
	UPROPERTY(Replicated)
	TObjectPtr<AClubStage> Stage;
	UPROPERTY(Replicated)
	FRYRingMatch Match;
	UPROPERTY(Replicated)
	FRYRingDayi Dayi;
	/** Coins in the bowl */
	UPROPERTY(Replicated)
	int32 Pot = 0;

	/** Looks and sounds only; Side: whose */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Fx(ERYRingFx Fx, uint8 Side, FVector_NetQuantize At);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> BaseMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> PostsMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> RopeMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UBoxComponent>> RopeBlocks;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> StandRoot;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> StandMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GongMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UBoxComponent> StandBox;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UCapsuleComponent> StandBlock;
	/** Nobody walks through Dayi while he boxes */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UCapsuleComponent> DayiBlock;
	/** Rounds won: two red, two blue */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> Lamps;
	/** On the stand: two red, two blue */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> HungGloves;
	/** On the fists: red left, right, blue left, right; in his own view on the hands he sees */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> Gloves;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> Stars;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> CardMesh;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> RulesTable;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Cards;
	UPROPERTY() TMap<FName, TObjectPtr<UAnimSequence>> Clips;
	UPROPERTY() TMap<FName, TObjectPtr<USoundBase>> Sounds;

private:
	/** Where the dancer or Dayi is meant to be while the ring is up */
	enum class EPlace : uint8 { Nowhere, Centre, Aside, Gong, Curtain, Corner };
	struct FWalker
	{
		TArray<FVector> Way;
		FVector At = FVector::ZeroVector;
		float Yaw = 0.f;
		EPlace To = EPlace::Nowhere;
		bool bThere = true;
	};

	const FRYClubRingRow& Rules() const;
	double Now() const;
	float PhaseAge() const;
	FRYRingSide& SideOf(int32 Side) { return Side == 0 ? Match.Red : Match.Blue; }
	const FRYRingSide& SideOf(int32 Side) const { return Side == 0 ? Match.Red : Match.Blue; }
	int32 SideOf(const ACH_Prisoner* Prisoner) const;
	bool GoAboard();
	FVector Podium() const;
	/** How far the ring is up, 0..1 */
	float RingUp() const;
	bool IsUpAndClosed() const;
	void PlaySound(FName Name, const FVector& At, float Volume = 1.f, float Pitch = 1.f) const;

	// ---- server
	void ServerTick(float DeltaSeconds);
	void SetPhase(ERYRingPhase Phase);
	void TakeGloves(ACH_Prisoner* Prisoner);
	void AddToPot(int32 Coins);
	void Begin(bool bAgainstDayi);
	void PutInCorners();
	void ClearPodium();
	bool IsStillThere(const ACH_Prisoner* Prisoner) const;
	void Land(int32 Side);
	void HitSide(int32 Side, const FVector& Direction, float Strength);
	/** The ropes a push this way would take him over, INDEX_NONE when they are too far */
	int32 RopeBehind(const FVector& OnHull, const FVector& Direction) const;
	void KnockDown(int32 Side);
	void ThrowOver(int32 Side, int32 Rope);
	void GetsUp(int32 Side);
	void RoundOver(int32 LoserSide);
	void MatchOver(int32 LoserSide);
	void Finish();
	void DayiTick(float DeltaSeconds);
	void DayiDoes(ERYRingMove Move);
	FVector PlaceOf(int32 Side) const; // the hull's space, the feet

	// ---- looks
	void OnPhase(ERYRingPhase From);
	void UpdateRing(float DeltaSeconds);
	void UpdateBodies(float DeltaSeconds);
	/** The show has both of them again */
	void LeaveBodies() { Walkers[0].To = Walkers[1].To = EPlace::Nowhere; }
	void UpdateGloves(float DeltaSeconds);
	void UpdateStars();
	void UpdateFighterClips();
	void Route(FWalker& Walker, EPlace To) const;
	bool Walk(FWalker& Walker, float Speed, float DeltaSeconds) const;
	void ShowBody(int32 Body, const FVector& At, float Yaw, bool bSee) const;
	void PlayClip(int32 Body, UAnimSequence* Clip, float Time, bool bLoop, float Blend = 0.2f) const;
	UAnimSequence* ClipOf(FName Name) const;
	void PlaceGlove(UStaticMeshComponent* Glove, const class USkinnedMeshComponent* On, const USkeletalMeshComponent* Body, int32 Hand, bool bSee) const;
	void HoldOwnGuard(ACH_Prisoner* Prisoner, int32 Side) const;
	FTransform BowlBill(int32 Bill) const;

	bool bAboard = false;
	float DizzyNow[2] = { 0.f, 0.f };
	int32 Falls[2] = { 0, 0 };
	int32 Presses = 0;
	double NextPunch[2] = { 0.0, 0.0 };
	double NextPress = 0.0;
	bool bPlaced = false;
	bool bWasOpen = false;
	float RoundClock = 0.f;
	TSet<TWeakObjectPtr<ACH_Prisoner>> PaidTonight;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> NextUse;
	FVector DayiSpeedNow = FVector::ZeroVector;
	double DayiNext = 0.0;
	bool bDayiLanded = false;
	bool bDayiGetsUp = false;
	double DayiUpAt = 0.0;
	float DayiCircle = 1.f;

	ERYRingPhase ShownPhase = ERYRingPhase::Idle;
	bool bShownOnce = false;
	FWalker Walkers[2];
	FVector ShownDayi = FVector::ZeroVector;
	float ShownDayiYaw = 0.f;
	float RopeKick[6] = {};
	double GongAt = -100.0;
	int32 CountShown = -1;
	/** By side: since his last punch left the shoulder, and which fist */
	double PunchAt[2] = { -100.0, -100.0 };
	bool bPunchLeft[2] = { false, false };
	bool bNextLeft = false;
	double LocalNextPunch = 0.0;
	float WalkTime[2] = { 0.f, 0.f };
	bool bMoved[2] = { false, false };
	ERYRingMove ShownMove = ERYRingMove::Stand;
	bool bLocalGuard = false;
	TWeakObjectPtr<UAnimMontage> Loops[2];
	FName LoopNames[2];
};
